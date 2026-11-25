"""Data-quality tests for the internal audit pipeline."""

import hashlib
from pathlib import Path

import pytest

from pipelines.internal_audit import AS_OF
from pipelines.internal_audit.export import STATUSES, export
from pipelines.internal_audit.generate import generate
from pipelines.internal_audit.reference import AREAS
from pipelines.internal_audit.transform import transform


@pytest.fixture(scope="module")
def warehouse(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("internal_audit")
    generate(tmp / "raw")
    con = transform(tmp / "raw")
    document = export(con, tmp / "internal-audit.json")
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


def test_findings_belong_to_audits(warehouse):
    con, _, _ = warehouse
    orphans = scalar(
        con,
        "select count(*) from stg_findings where audit_id not in (select audit_id from stg_audits)",
    )
    assert orphans == 0


def test_reports_follow_audits_and_resolutions_follow_reports(warehouse):
    con, _, _ = warehouse
    assert scalar(con, "select count(*) from stg_audits where report_date < audit_date") == 0
    assert scalar(con, f"select count(*) from stg_audits where report_date > '{AS_OF}'") == 0
    early = scalar(
        con,
        """select count(*) from stg_findings join stg_audits using (audit_id)
           where resolved_date < report_date or resolved_date > getvariable('as_of')""",
    )
    assert early == 0


def test_every_audit_has_one_resolution_status(warehouse):
    con, _, _ = warehouse
    statuses = ", ".join(f"'{s}'" for s in STATUSES)
    violations = scalar(
        con,
        f"""select count(*) from fct_audit where
              (findings = 0) <> (resolution_status = 'No findings')
              or (findings > 0 and resolution_status not in ({statuses}))
              or ((open_findings = 0) <> (closed_date is not null) and findings > 0)""",
    )
    assert violations == 0
    assert scalar(con, "select count(*) - count(distinct audit_id) from fct_audit") == 0


def test_year_over_year_stops_at_the_same_date(warehouse):
    con, _, _ = warehouse
    violations = scalar(
        con,
        """select count(*) from fct_audit_period ap join dim_period p using (year) where
             (ap.period = 'current' and ap.audit_date > p.period_end)
             or (ap.period = 'previous' and ap.audit_date > p.previous_end)
             or p.previous_end <> (p.period_end - interval 1 year)::date""",
    )
    assert violations == 0


def test_area_slices_add_up_to_the_total(warehouse):
    _, document, _ = warehouse
    for slices in document["slices"].values():
        total = slices["All"]
        for key in (
            "audits",
            "findings",
            "findings_previous",
            "cash_difference",
            "on_time",
            "late",
        ):
            assert sum(slices[a]["kpi"][key] for a in AREAS) == total["kpi"][key], key
        for i, quarter in enumerate(total["findings_by_quarter"]):
            assert (
                sum(slices[a]["findings_by_quarter"][i]["findings"] for a in AREAS)
                == (quarter["findings"])
            )


def test_kpis_match_the_detail_tables(warehouse):
    _, document, _ = warehouse
    for year, tables in document["years"].items():
        kpi = document["slices"][year]["All"]["kpi"]
        assert sum(c["findings"] for c in tables["clinics"]) == kpi["findings"]
        assert sum(r["audits"] for r in tables["findings_by_area"]) == kpi["audits"]
        assert len(tables["audits"]) == kpi["audits_with_findings"]
        assert 0 < kpi["clinics_audited"] <= kpi["clinics_active"]
