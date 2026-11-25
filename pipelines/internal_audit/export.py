"""Export the marts as one JSON document shaped for the dashboard.

Every year x area combination the dashboard offers is pre-computed here, so the browser
only picks a slice and draws it; no measure is re-implemented in JavaScript.
"""

from pathlib import Path

import duckdb

from ..common import rows, write_json
from . import AS_OF, RESOLUTION_SLA_DAYS
from .reference import AREAS, CLINIC_TYPES, FINDING_TYPES

# Resolution statuses in reading order: done well, done late, still open.
STATUSES = ("On time", "Late", "Open, within SLA", "Open, overdue")


def by_key(records: list[dict], key: str) -> dict:
    return {r.pop(key): r for r in records}


def quarters_in(year: int) -> list[str]:
    last = 4 if year < AS_OF.year else (AS_OF.month - 1) // 3 + 1
    return [f"Q{q}" for q in range(1, last + 1)]


def area_slice(con: duckdb.DuckDBPyConnection, year: int, area: str) -> dict:
    params = [year, area]
    where = "where year = ? and area = ?"
    kpi = rows(con, f"select * exclude (year, area) from mart_audit_kpi {where}", params)[0]
    if kpi["median_days_to_close"] is not None:
        kpi["median_days_to_close"] = float(kpi["median_days_to_close"])
    quarters = quarters_in(year)

    audits = rows(
        con, f"select quarter, clinic_type, audits from mart_audits_by_quarter {where}", params
    )
    findings_q = by_key(
        rows(con, f"select * exclude (year, area) from mart_findings_by_quarter {where}", params),
        "quarter",
    )
    by_type = by_key(
        rows(
            con,
            f"select finding_type, findings, findings_previous from mart_findings_by_type {where}",
            params,
        ),
        "finding_type",
    )
    by_clinic_type = by_key(
        rows(
            con,
            f"""select category, audits, findings from mart_findings_by_dimension
                {where} and dimension = 'clinic_type'""",
            params,
        ),
        "category",
    )
    resolution = rows(
        con,
        f"select quarter, resolution_status, audits from mart_resolution_by_quarter {where}",
        params,
    )
    empty_quarter = dict.fromkeys(
        ("findings", "findings_previous", "cash_difference", "cash_difference_previous"), 0
    )
    return {
        "kpi": kpi,
        "audits_by_quarter": [
            {
                "quarter": q,
                "values": {r["clinic_type"]: r["audits"] for r in audits if r["quarter"] == q},
            }
            for q in quarters
        ],
        "findings_by_quarter": [
            {"quarter": q, **findings_q.get(q, empty_quarter)} for q in quarters
        ],
        "findings_by_type": [
            {"category": t, **by_type.get(t, {"findings": 0, "findings_previous": 0})}
            for t in FINDING_TYPES
        ],
        "findings_by_clinic_type": [
            {"category": t, **by_clinic_type.get(t, {"audits": 0, "findings": 0})}
            for t in CLINIC_TYPES
        ],
        "resolution_by_quarter": [
            {
                "quarter": q,
                "values": {
                    r["resolution_status"]: r["audits"] for r in resolution if r["quarter"] == q
                },
            }
            for q in quarters
        ],
    }


def year_tables(con: duckdb.DuckDBPyConnection, year: int) -> dict:
    by_area = rows(
        con,
        """select category, audits, findings from mart_findings_by_dimension
           where year = ? and dimension = 'area'""",
        [year],
    )
    resolution = rows(
        con,
        """select area as category, on_time, resolved, median_days_to_close::double
               as median_days_to_close
           from mart_resolution_by_area where year = ?""",
        [year],
    )
    clinics = rows(
        con,
        """select * exclude (year) from mart_clinic_comparison where year = ?
           order by findings desc, clinic_name""",
        [year],
    )
    audits = rows(
        con,
        """select clinic_name, area, clinic_type, audit_type,
                  strftime(audit_date, '%Y-%m-%d') as audit_date,
                  strftime(report_date, '%Y-%m-%d') as report_date,
                  findings, open_findings, days_to_close, resolution_status
           from fct_audit_period
           where year = ? and period = 'current' and findings > 0
           order by report_date""",
        [year],
    )
    return {"findings_by_area": by_area, "resolution_by_area": resolution, "clinics": clinics,
            "audits": audits}  # fmt: skip


def export(con: duckdb.DuckDBPyConnection, output: Path) -> dict:
    years = [r["year"] for r in rows(con, "select year from dim_period order by year")]
    document = {
        "meta": {
            "as_of": AS_OF.isoformat(),
            "years": years,
            "areas": list(AREAS),
            "clinic_types": list(CLINIC_TYPES),
            "finding_types": list(FINDING_TYPES),
            "statuses": list(STATUSES),
            "sla_days": RESOLUTION_SLA_DAYS,
            "note": "Synthetic data generated by a seeded Python script. The clinic network "
            "is fictional; clinic names are the real places they are named after.",
        },
        "slices": {
            str(year): {area: area_slice(con, year, area) for area in ["All", *AREAS]}
            for year in years
        },
        "years": {str(year): year_tables(con, year) for year in years},
    }
    write_json(document, output)
    return document
