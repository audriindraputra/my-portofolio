"""Data-quality tests for the market coverage pipeline."""

import hashlib
from pathlib import Path

import pytest

from pipelines.market_coverage import PACKAGE_DIR
from pipelines.market_coverage.basemap import BASEMAP_FILE
from pipelines.market_coverage.export import export
from pipelines.market_coverage.generate import generate
from pipelines.market_coverage.reference import MAP_HEIGHT, MAP_WIDTH
from pipelines.market_coverage.transform import transform


@pytest.fixture(scope="module")
def warehouse(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("market_coverage")
    generate(tmp / "raw")
    con = transform(tmp / "raw")
    document = export(con, tmp / "market-coverage.json")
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


def test_outlets_are_never_registered_before_they_are_mapped(warehouse):
    con, _, _ = warehouse
    assert scalar(con, "select count(*) from stg_outlets where registered_date < mapped_date") == 0


def test_invoices_belong_to_registered_outlets(warehouse):
    con, _, _ = warehouse
    orphans = scalar(
        con,
        """select count(*) from stg_invoices i join stg_outlets o using (outlet_key)
           where o.registered_date is null or i.invoice_date < o.registered_date""",
    )
    assert orphans == 0


def test_revenue_mart_counts_every_invoice_once(warehouse):
    con, _, _ = warehouse
    assert scalar(con, "select sum(revenue) from mart_revenue_trend") == scalar(
        con, "select sum(amount) from stg_invoices"
    )


def test_city_status_follows_its_definition(warehouse):
    con, _, _ = warehouse
    violations = scalar(
        con,
        """select count(*) from mart_city_status where
             (status = 'Tapped') <> (transacting_outlets > 0)
             or (status = 'White space') <> (outlets_in_market = 0)""",
    )
    assert violations == 0


def test_coverage_is_a_valid_share_everywhere(warehouse):
    _, document, _ = warehouse
    for slices in document["overview"].values():
        for data in slices.values():
            shares = [data["kpi"]["coverage"], data["kpi"]["baseline_coverage"]]
            shares += [t["coverage"] for t in data["coverage_trend"]]
            shares += [r["coverage"] for rows in data["by_attribute"].values() for r in rows]
            shares += [c["coverage"] for c in data["cities"]]
            assert all(0 <= s <= 1 for s in shares)


def test_channel_slices_add_up_to_the_total(warehouse):
    _, document, _ = warehouse
    channels = document["meta"]["channels"]
    for slices in document["overview"].values():
        total = slices["All"]
        for key in ("outlets_in_market", "registered_outlets"):
            assert sum(slices[ch]["kpi"][key] for ch in channels) == total["kpi"][key]
        for month in total["revenue_trend"]:
            per_channel = [
                next(m for m in slices[ch]["revenue_trend"] if m["month"] == month["month"])
                for ch in channels
            ]
            assert sum(sum(m["values"].values()) for m in per_channel) == sum(
                month["values"].values()
            )


def test_basemap_matches_the_projection_and_holds_every_city(warehouse):
    _, document, _ = warehouse
    basemap = document["basemap"]
    # A stale basemap (built with other projection bounds) would misplace every city.
    assert BASEMAP_FILE.parent == PACKAGE_DIR
    assert (basemap["width"], basemap["height"]) == (MAP_WIDTH, MAP_HEIGHT)
    for cities in document["cities"].values():
        for city in cities:
            assert 0 < city["x"] < MAP_WIDTH and 0 < city["y"] < MAP_HEIGHT, city["city"]
