"""Data-quality tests for the forecast accuracy pipeline."""

import hashlib
from pathlib import Path

import pytest

from pipelines.forecast import MOVING_AVERAGE_MONTHS, TOLERANCES
from pipelines.forecast.export import export
from pipelines.forecast.generate import generate
from pipelines.forecast.reference import ABC_CLASSES, CHANNELS
from pipelines.forecast.transform import transform


@pytest.fixture(scope="module")
def warehouse(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("forecast")
    generate(tmp / "raw")
    con = transform(tmp / "raw")
    document = export(con, tmp / "forecast.json")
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


def test_forecast_is_the_moving_average_of_past_sales_only(warehouse):
    con, _, _ = warehouse
    # Recompute each forecast from the sales in the window ending at its forecast month.
    mismatches = scalar(
        con,
        f"""with expected as (
                select r.forecast_month, r.requirement_month, r.material, r.channel, r.rofo_qty,
                       round(coalesce(sum(s.so_qty), 0) / {MOVING_AVERAGE_MONTHS}) as mean
                from stg_rofo r
                left join stg_sales_orders s
                  on s.material = r.material and s.channel = r.channel
                 and s.month > r.forecast_month - interval {MOVING_AVERAGE_MONTHS} month
                 and s.month <= r.forecast_month
                group by all)
            select count(*) from expected where abs(rofo_qty - mean) > 1""",
    )
    assert mismatches == 0
    assert (
        scalar(con, "select count(*) from stg_rofo where requirement_month <= forecast_month") == 0
    )


def test_every_scored_month_has_one_status(warehouse):
    con, _, _ = warehouse
    violations = scalar(
        con,
        """select count(*) from fct_forecast_status where
             status not in ('Accurate', 'Over ROFO', 'Under ROFO', 'No demand')
             or (so_qty = 0 and rofo_qty > 0 and status <> 'Over ROFO')
             or (so_qty = 0 and rofo_qty = 0 and status <> 'No demand')""",
    )
    assert violations == 0
    duplicates = scalar(
        con,
        """select count(*) - count(distinct (tolerance, month, material, channel))
           from fct_forecast_status""",
    )
    assert duplicates == 0


def test_channels_add_up_to_the_material(warehouse):
    con, _, _ = warehouse
    mismatches = scalar(
        con,
        """select count(*) from (
             select month, material,
                    sum(so_qty) filter (where channel <> 'All') as parts,
                    sum(so_qty) filter (where channel = 'All') as whole,
                    sum(rofo_qty) filter (where channel <> 'All') as rofo_parts,
                    sum(rofo_qty) filter (where channel = 'All') as rofo_whole
             from fct_forecast group by month, material)
           where parts <> whole or rofo_parts <> rofo_whole""",
    )
    assert mismatches == 0


def test_status_shares_add_up(warehouse):
    _, document, _ = warehouse
    for by_tolerance in document["slices"].values():
        assert set(by_tolerance) == {str(t) for t in TOLERANCES}
        for by_channel in by_tolerance.values():
            assert set(by_channel) == {"All", *CHANNELS}
            for by_abc in by_channel.values():
                k = by_abc["All"]["kpi"]
                assert k["accurate"] + k["over_rofo"] + k["under_rofo"] == k["scored"]
                assert sum(by_abc[a]["kpi"]["scored"] for a in ABC_CLASSES) == k["scored"]
                monthly = by_abc["All"]["monthly"]
                assert sum(m["accurate"] for m in monthly) == k["accurate"]


def test_wider_tolerance_is_never_less_accurate(warehouse):
    _, document, _ = warehouse
    for by_tolerance in document["slices"].values():
        narrow, wide = (by_tolerance[str(t)] for t in sorted(TOLERANCES))
        for channel, by_abc in narrow.items():
            for abc, data in by_abc.items():
                assert data["kpi"]["accurate"] <= wide[channel][abc]["kpi"]["accurate"]
