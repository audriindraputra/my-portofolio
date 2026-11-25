"""Data-quality tests for the warehouse pipeline."""

import datetime as dt
import hashlib
from pathlib import Path

import pytest

from pipelines.warehouse import AS_OF, RESERVATION_SLA_DAYS
from pipelines.warehouse.export import export
from pipelines.warehouse.generate import generate
from pipelines.warehouse.transform import transform


@pytest.fixture(scope="module")
def warehouse(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("warehouse")
    generate(tmp / "raw")
    con = transform(tmp / "raw")
    document = export(con, tmp / "warehouse.json")
    yield con, document, tmp / "raw"
    con.close()


def scalar(con, sql: str):
    return con.execute(sql).fetchall()[0][0]


def digest(folder: Path) -> dict[str, str]:
    return {
        f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(folder.glob("*.csv"))
    }


def test_generator_is_reproducible(warehouse, tmp_path):
    _, _, raw = warehouse
    generate(tmp_path)
    assert digest(tmp_path) == digest(raw)


def test_batches_add_up_to_stock_today(warehouse):
    con, _, _ = warehouse
    mismatches = scalar(
        con,
        """select count(*) from (
             select s.material, s.closing_qty, coalesce(sum(b.qty), 0) as batched
             from stg_stock_monthly s left join stg_batches b using (material)
             where s.month_end = (select max(month_end) from stg_stock_monthly)
             group by all)
           where closing_qty <> batched""",
    )
    assert mismatches == 0
    impossible = scalar(
        con,
        f"""select count(*) from stg_batches where received_date > '{AS_OF}'
              or expiry_date <= received_date or retest_date <= received_date
              or (blocked_since is not null) <> (stock_type = 'Blocked')""",
    )
    assert impossible == 0


def test_one_movement_status_per_material_and_month(warehouse):
    con, _, _ = warehouse
    assert (
        scalar(con, "select count(*) - count(distinct (month_end, material)) from fct_stock_status")
        == 0
    )
    bad = "select count(*) from fct_stock_status where movement not in ('Fast', 'Slow', 'Dead')"
    assert scalar(con, bad) == 0


def test_task_times_and_bins_are_possible(warehouse):
    con, _, _ = warehouse
    negative = """select count(*) from stg_activities where create_to_confirm_hours < 0
                    or confirm_to_gi_hours < 0 or gr_to_create_hours < 0"""
    assert scalar(con, negative) == 0
    assert scalar(con, "select count(*) from mart_bins where occupied > bins") == 0


def test_reservation_sla_counts_working_days(warehouse):
    con, _, _ = warehouse
    # Recount a sample with Python's calendar and compare with the SQL working-day index.
    sample = con.execute(
        """select created_date, completed_date, sla_days, sla_status from fct_reservation
           where is_complete order by reservation limit 300"""
    ).fetchall()
    for created, completed, sla_days, status in sample:
        workdays = sum(
            1
            for n in range(1, (completed - created).days + 1)
            if (created + dt.timedelta(days=n)).weekday() < 5
        )
        assert workdays == sla_days
        assert status == ("On time" if sla_days <= RESERVATION_SLA_DAYS else "Delayed")


def test_inventory_slices_add_up(warehouse):
    _, document, _ = warehouse
    monthly = document["inventory"]["monthly"]
    for month in {m["month"] for m in monthly}:
        rows = [m for m in monthly if m["month"] == month]
        total = next(m for m in rows if m["material_type"] == "All")
        for key in ("fast_value", "slow_value", "dead_value"):
            parts = sum(m[key] or 0 for m in rows if m["material_type"] != "All")
            assert abs(parts - (total[key] or 0)) < 1, (month, key)
