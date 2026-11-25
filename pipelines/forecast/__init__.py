"""Forecast accuracy pipeline: synthetic sales orders -> moving-average rolling forecast
(ROFO) -> DuckDB marts -> JSON for the dashboard.

The data is entirely synthetic. It re-creates the shape of a Power BI report that scores a
production-planning forecast against actual sales orders, without any real records.
"""

import datetime as dt
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PACKAGE_DIR = Path(__file__).resolve().parent

# Sales history starts early enough that 2024 has forecasts to compare 2025 against.
START = dt.date(2023, 10, 1)
FIRST_YEAR = 2025
AS_OF = dt.date(2026, 10, 31)
SEED = 20261106

MOVING_AVERAGE_MONTHS = 3  # the planners' rule: next month = mean of the last three
HORIZON_MONTHS = 3  # each forecast run covers the next three months
TOLERANCES = (20, 30)  # accurate when the forecast is within this many percent of sales

DATA_DIR = PROJECT_ROOT / "data" / "forecast"
OUTPUT_FILE = PROJECT_ROOT / "app" / "static" / "data" / "forecast.json"
