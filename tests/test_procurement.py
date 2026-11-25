"""Data-quality tests for the procurement pipeline."""

import hashlib
from pathlib import Path

import pytest

from pipelines.procurement.export import ISSUES, export
from pipelines.procurement.generate import generate
from pipelines.procurement.reference import CATEGORIES
from pipelines.procurement.transform import transform


@pytest.fixture(scope="module")
def warehouse(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("procurement")
    generate(tmp / "raw")
    con = transform(tmp / "raw")
    document = export(con, tmp / "procurement.json")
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


def test_receipts_follow_orders_and_inspection_fits_receipts(warehouse):
    con, _, _ = warehouse
    violations = scalar(
        con,
        """select count(*) from stg_po_lines where
             first_gr_date < po_date or last_gr_date < first_gr_date
             or last_gr_date > getvariable('as_of')
             or rejected_qty > inspected_qty or inspected_qty > received_qty
             or (received_qty = 0) <> (last_gr_date is null)""",
    )
    assert violations == 0
    duplicates = scalar(
        con,
        "select count(*) - count(distinct (po_document, po_item)) from stg_po_lines",
    )
    assert duplicates == 0


def test_every_due_line_has_one_issue(warehouse):
    con, _, _ = warehouse
    issues = ", ".join(f"'{i}'" for i in (*ISSUES, "On time in full"))
    violations = scalar(
        con,
        f"""select count(*) from fct_po_line where
              (is_due and delivery_issue not in ({issues}))
              or (not is_due and delivery_issue <> 'Not yet due')
              or (is_due and otif <> (delivery_issue = 'On time in full'))""",
    )
    assert violations == 0


def test_otif_never_exceeds_its_parts(warehouse):
    _, document, _ = warehouse
    for slices in document["slices"].values():
        for data in slices.values():
            k = data["kpi"]
            assert k["otif"] <= min(k["on_time"], k["in_full"]) <= k["lines"]
            for month in data["monthly"]:
                assert month["otif"] <= min(month["on_time"], month["in_full"])


def test_category_slices_add_up_to_the_total(warehouse):
    _, document, _ = warehouse
    for slices in document["slices"].values():
        total = slices["All"]["kpi"]
        for key in ("lines", "on_time", "in_full", "otif", "inspected_qty", "rejected_qty"):
            assert sum(slices[c]["kpi"][key] for c in CATEGORIES) == total[key], key
        assert sum(s["lines"] for s in slices["All"]["suppliers"]) == total["lines"]


def test_year_over_year_stops_at_the_same_date(warehouse):
    con, _, _ = warehouse
    violations = scalar(
        con,
        """select count(*) from fct_line_period l join dim_period p using (year) where
             (l.period = 'current' and l.delivery_date > p.period_end)
             or (l.period = 'previous' and l.delivery_date > p.previous_end)
             or not l.is_due""",
    )
    assert violations == 0


def test_exceptions_are_exactly_the_lines_to_chase(warehouse):
    _, document, _ = warehouse
    for year, table in document["exceptions"].items():
        k = document["slices"][year]["All"]["kpi"]
        issue = table["columns"].index("issue")
        missed = sum(1 for r in table["rows"] if r[issue] != "Rejected at inspection")
        assert missed == k["lines"] - k["otif"]
