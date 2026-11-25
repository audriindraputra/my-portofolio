"""Internal audit pipeline: synthetic clinic audits -> DuckDB marts -> JSON for the dashboard.

The data is entirely synthetic. It re-creates the shape of a Power BI report built on a
live SSAS model (audits, findings by type, finding resolution) without any real records.
"""

import datetime as dt
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PACKAGE_DIR = Path(__file__).resolve().parent

# 2024 exists only as the comparison year for 2025; the dashboard reports from FIRST_YEAR.
START = dt.date(2024, 1, 1)
FIRST_YEAR = 2025
AS_OF = dt.date(2026, 10, 31)
SEED = 20261104

# Findings must be resolved within this many days of the audit report reaching the clinic.
RESOLUTION_SLA_DAYS = 7

DATA_DIR = PROJECT_ROOT / "data" / "internal_audit"
OUTPUT_FILE = PROJECT_ROOT / "app" / "static" / "data" / "internal-audit.json"
