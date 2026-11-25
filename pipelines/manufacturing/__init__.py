"""Manufacturing pipeline: synthetic process orders, machine operations and material returns
-> DuckDB marts -> JSON for the dashboard.

The data is entirely synthetic. It re-creates the shape of a Power BI report on production
(process orders), machines and returns of leftover material to the warehouse, without any
real records.
"""

import datetime as dt
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PACKAGE_DIR = Path(__file__).resolve().parent

# 2024 exists only as the comparison year for 2025; the dashboard reports from FIRST_YEAR.
START = dt.date(2024, 1, 1)
FIRST_YEAR = 2025
AS_OF = dt.date(2026, 10, 31)
SEED = 20261107

LEAD_TIME_TARGET_DAYS = 14  # release to goods receipt
RECIPE_TOLERANCE = 0.10  # actual hours within ±10% of the recipe standard is GOOD
SHIFT_HOURS = 8

DATA_DIR = PROJECT_ROOT / "data" / "manufacturing"
OUTPUT_FILE = PROJECT_ROOT / "app" / "static" / "data" / "manufacturing.json"
