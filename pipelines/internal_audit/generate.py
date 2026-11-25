"""Generate the raw extracts the internal audit report would read from its source systems.

  clinics.csv   master data: clinic, area, format, opening date
  audits.csv    one row per audit visit; the report reaches the clinic a few days later
  findings.csv  one row per finding; cash findings carry the counted difference (selisih)
                in IDR, and resolved_date stays empty while the finding is open

Everything is drawn from one seeded random generator, so every run writes identical files.
"""

import datetime as dt
import math
import random
from pathlib import Path

from ..common import write_csv
from . import AS_OF, SEED, START
from .reference import AREAS, CLINIC_TYPES, FINDING_TYPES

# Audit visits lean towards the middle of the year, as audit plans usually do.
QUARTER_WEIGHTS = (0.2, 0.28, 0.3, 0.22)
# Findings fall as clinics act on earlier audits; resolution speeds up as follow-up tightens.
YEAR_FINDING_FACTOR = {2024: 1.15, 2025: 1.0, 2026: 0.82}
YEAR_RESOLUTION_FACTOR = {2024: 1.2, 2025: 1.05, 2026: 0.85}
# Remote areas wait longer for stock and sign-off, so they take longer to close findings.
AREA_RESOLUTION_FACTOR = {
    "Greater Jakarta": 0.9,
    "West Java": 0.95,
    "Central Java & DIY": 1.0,
    "East Java & Bali": 1.0,
    "Sumatra": 1.15,
    "Kalimantan & Sulawesi": 1.35,
}
# Some findings need a doctor, a supplier or a permit renewal, so they close later.
SLOW_FINDINGS = {"Medical": 2, "Regulatory": 3, "Pharmacy": 1}
# A few findings stall for weeks (a permit renewal, a supplier recall); regulatory ones most.
STALL_CHANCE = {"Regulatory": 0.15, "Medical": 0.06}
STALL_DEFAULT = 0.02
FOLLOW_UP_THRESHOLD = 9  # findings in one audit that trigger a follow-up audit


def poisson(rng: random.Random, mean: float) -> int:
    limit, k, p = math.exp(-mean), 0, rng.random()
    while p > limit:
        k += 1
        p *= rng.random()
    return k


def random_date(rng: random.Random, start: dt.date, end: dt.date) -> dt.date:
    return start + dt.timedelta(days=rng.randint(0, max(0, (end - start).days)))


def generate_clinics(rng: random.Random) -> list[dict]:
    types = list(CLINIC_TYPES)
    shares = [share for share, _ in CLINIC_TYPES.values()]
    clinics = []
    for area, names in AREAS.items():
        for name in names:
            if rng.random() < 0.8:
                opened = random_date(rng, dt.date(2015, 1, 1), dt.date(2023, 12, 31))
            else:
                opened = random_date(rng, START, dt.date(2026, 6, 30))
            clinics.append(
                {
                    "clinic_id": f"CL{len(clinics) + 1:03d}",
                    "clinic_name": name,
                    "area": area,
                    "clinic_type": rng.choices(types, shares)[0],
                    "opened_date": opened.isoformat(),
                    # Latent, not exported: how well-run the clinic is.
                    "_risk": rng.lognormvariate(0, 0.35),
                }
            )
    return clinics


def audit_findings(rng, clinic: dict, year: int, follow_up: bool) -> list[str]:
    scope = CLINIC_TYPES[clinic["clinic_type"]][1]
    factor = clinic["_risk"] * scope * YEAR_FINDING_FACTOR[year] * (0.6 if follow_up else 1.0)
    return [t for t, mean in FINDING_TYPES.items() for _ in range(poisson(rng, mean * factor))]


def resolve(rng, clinic: dict, finding_types: list[str], report: dt.date) -> list[str]:
    """Resolution dates for one audit's findings ('' while still open at AS_OF)."""
    year = report.year
    median = 3.2 * AREA_RESOLUTION_FACTOR[clinic["area"]] * YEAR_RESOLUTION_FACTOR[year]
    response = rng.lognormvariate(math.log(median * clinic["_risk"] ** 0.5), 0.45)
    dates = []
    for finding_type in finding_types:
        days = response + rng.uniform(0, 2) + SLOW_FINDINGS.get(finding_type, 0) * rng.random()
        if rng.random() < STALL_CHANCE.get(finding_type, STALL_DEFAULT):
            days += rng.randint(20, 120)
        days = round(days)
        resolved = report + dt.timedelta(days=days)
        dates.append(resolved.isoformat() if resolved <= AS_OF else "")
    return dates


def generate_audits(rng, clinics: list[dict]) -> tuple[list[dict], list[dict]]:
    audits, findings = [], []

    def add_audit(clinic: dict, day: dt.date, audit_type: str) -> int:
        report = day + dt.timedelta(days=rng.randint(2, 6))
        if report > AS_OF:  # not reported yet: invisible to the report
            return 0
        audit_id = f"AU{len(audits) + 1:05d}"
        audits.append(
            {
                "audit_id": audit_id,
                "clinic_id": clinic["clinic_id"],
                "audit_type": audit_type,
                "audit_date": day.isoformat(),
                "report_date": report.isoformat(),
            }
        )
        types = audit_findings(rng, clinic, day.year, audit_type == "Follow-up")
        for finding_type, resolved in zip(types, resolve(rng, clinic, types, report), strict=True):
            # Cash counts are rounded to the nearest thousand rupiah before they are recorded.
            amount = round(rng.lognormvariate(math.log(350_000), 0.9), -3)
            findings.append(
                {
                    "finding_id": f"FI{len(findings) + 1:06d}",
                    "audit_id": audit_id,
                    "finding_type": finding_type,
                    "amount_idr": int(amount) if finding_type == "Cash management" else "",
                    "resolved_date": resolved,
                }
            )
        return len(types)

    for year in range(START.year, AS_OF.year + 1):
        for clinic in clinics:
            # A new clinic gets two months to settle in before its first audit.
            earliest = max(dt.date(year, 1, 1), dt.date.fromisoformat(clinic["opened_date"]))
            earliest += dt.timedelta(days=60 if earliest.year == year else 0)
            quarter = rng.choices(range(4), QUARTER_WEIGHTS)[0]
            q_start = dt.date(year, 3 * quarter + 1, 1)
            q_end = dt.date(year, 3 * quarter + 3, 28)
            day = random_date(rng, max(q_start, earliest), max(q_end, earliest))
            if day.year != year or day > AS_OF:
                continue
            if add_audit(clinic, day, "Scheduled") >= FOLLOW_UP_THRESHOLD:
                follow_up = day + dt.timedelta(days=rng.randint(75, 120))
                if follow_up.year == year:
                    add_audit(clinic, follow_up, "Follow-up")
    return audits, findings


def generate(raw_dir: Path) -> dict[str, int]:
    """Write clinics.csv, audits.csv and findings.csv to raw_dir; return row counts."""
    rng = random.Random(SEED)
    raw_dir.mkdir(parents=True, exist_ok=True)
    clinics = generate_clinics(rng)
    audits, findings = generate_audits(rng, clinics)
    public = [{k: v for k, v in c.items() if not k.startswith("_")} for c in clinics]
    for name, records in (("clinics", public), ("audits", audits), ("findings", findings)):
        write_csv(raw_dir / f"{name}.csv", records)
    return {"clinics": len(clinics), "audits": len(audits), "findings": len(findings)}
