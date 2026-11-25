"""Load the raw CSVs into DuckDB and run the SQL models in order."""

from pathlib import Path

import duckdb

from ..common import build_warehouse
from . import (
    AS_OF,
    DEAD_MONTHS,
    FAST_MONTHS,
    FIRST_YEAR,
    OVERSTOCK_MONTHS,
    PACKAGE_DIR,
    RESERVATION_SLA_DAYS,
)

SQL_DIR = PACKAGE_DIR / "sql"
RAW_TABLES = ("materials", "stock_monthly", "batches", "activities", "bins", "reservations")


def transform(raw_dir: Path, database: Path | str = ":memory:") -> duckdb.DuckDBPyConnection:
    variables = {
        "as_of": AS_OF,
        "first_year": FIRST_YEAR,
        "fast_months": FAST_MONTHS,
        "dead_months": DEAD_MONTHS,
        "overstock_months": OVERSTOCK_MONTHS,
        "sla_days": RESERVATION_SLA_DAYS,
    }
    return build_warehouse(raw_dir, RAW_TABLES, SQL_DIR, variables, database)
