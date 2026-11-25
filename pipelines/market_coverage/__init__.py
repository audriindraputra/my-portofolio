"""Market coverage pipeline: synthetic outlet data -> DuckDB marts -> JSON for the dashboard.

The data is entirely synthetic. It re-creates the shape of a Power BI report built on a
live SSAS model (outlet universe, registrations, invoices) without any real records.
"""

import datetime as dt
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PACKAGE_DIR = Path(__file__).resolve().parent

# Fixed reporting window so every run produces identical output, whatever today's date is.
START = dt.date(2025, 1, 1)
AS_OF = dt.date(2026, 10, 31)
SEED = 20261031

DATA_DIR = PROJECT_ROOT / "data" / "market_coverage"
OUTPUT_FILE = PROJECT_ROOT / "app" / "static" / "data" / "market-coverage.json"
