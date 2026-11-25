"""Warehouse pipeline: synthetic stock, batches, warehouse tasks, bins and production
reservations -> DuckDB marts -> JSON for the dashboard.

The data is entirely synthetic. It re-creates the shape of a Power BI report on a cosmetics
warehouse without any real records.
"""

import datetime as dt
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PACKAGE_DIR = Path(__file__).resolve().parent

START = dt.date(2024, 1, 1)  # history needed to judge 2025 stock movement
FIRST_YEAR = 2025
AS_OF = dt.date(2026, 10, 31)
SEED = 20261110

# Stock movement by the last consumption: fast within 3 months, slow within 12, else dead.
FAST_MONTHS = 3
DEAD_MONTHS = 12
OVERSTOCK_MONTHS = 6  # stock above this many months of average consumption
RESERVATION_SLA_DAYS = 3  # working days from reservation to everything issued

DATA_DIR = PROJECT_ROOT / "data" / "warehouse"
OUTPUT_FILE = PROJECT_ROOT / "app" / "static" / "data" / "warehouse.json"
