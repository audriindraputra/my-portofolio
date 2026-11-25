"""Data-quality tests for the manufacturing pipeline."""

import hashlib
from pathlib import Path

import pytest

from pipelines.manufacturing.export import export
from pipelines.manufacturing.generate import generate
from pipelines.manufacturing.reference import PLANTS
from pipelines.manufacturing.transform import transform


@pytest.fixture(scope="module")
def warehouse(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("manufacturing")
    generate(tmp / "raw")
    con = transform(tmp / "raw")
    document = export(con, tmp / "manufacturing.json")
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


def test_operations_follow_the_stage_order(warehouse):
    con, _, _ = warehouse
    violations = scalar(
        con,
        """with o as (
             select *, case stage when 'Mixing' then 1 when 'Filling' then 2 else 3 end as step
             from stg_operations)
           select count(*) from o a join o b
             on a.process_order = b.process_order and b.step = a.step + 1
           where b.started_at < a.ended_at or a.ended_at is null and b.started_at is not null""",
    )
    assert violations == 0
    backwards = "select count(*) from stg_operations where ended_at < started_at"
    assert scalar(con, backwards) == 0


def test_finished_orders_have_every_stage_and_one_status(warehouse):
    con, _, _ = warehouse
    incomplete = scalar(
        con,
        """select count(*) from fct_pro p where is_closed and 3 <> (
             select count(ended_at) from stg_operations o
             where o.process_order = p.process_order)""",
    )
    assert incomplete == 0
    statuses = scalar(
        con,
        """select count(*) from fct_pro where
             delivery_status not in ('On time', 'Delayed', 'In progress', 'Overdue')
             or is_closed <> (delivery_status in ('On time', 'Delayed'))
             or is_closed <> (recipe_status is not null)""",
    )
    assert statuses == 0


def test_machine_hours_fit_in_the_month(warehouse):
    con, _, _ = warehouse
    assert (
        scalar(con, "select count(*) from mart_machine_month where run_hours > calendar_hours") == 0
    )


def test_plant_slices_add_up_to_the_total(warehouse):
    _, document, _ = warehouse
    for slices in document["pro"].values():
        total = slices["All"]
        for key in ("closed", "delivered_qty", "on_time", "good", "delivered_previous"):
            assert sum(slices[p]["kpi"][key] for p in PLANTS) == total["kpi"][key], key
        for i, month in enumerate(total["monthly"]):
            assert (
                sum(slices[p]["monthly"][i]["delivered_qty"] for p in PLANTS)
                == (month["delivered_qty"])
            )


def test_returns_are_positive_and_waiting_lines_have_no_idn(warehouse):
    con, document, _ = warehouse
    bad = (
        "select count(*) from fct_return where return_qty <= 0 or idn_created_date < recorded_date"
    )
    assert scalar(con, bad) == 0
    areas = {a["storage_area"]: a for a in document["returns"]["areas"]}
    assert len(document["returns"]["pending"]["rows"]) == areas["All"]["pending"]
