"""Load the raw CSVs into DuckDB and run the SQL models in order."""

from pathlib import Path

import duckdb

from ..common import build_warehouse
from . import (
    AS_OF,
    FIRST_YEAR,
    LEAD_TIME_TARGET_DAYS,
    PACKAGE_DIR,
    RECIPE_TOLERANCE,
    SHIFT_HOURS,
)

SQL_DIR = PACKAGE_DIR / "sql"
RAW_TABLES = ("materials", "machines", "process_orders", "operations", "goods_receipts",
              "returns")  # fmt: skip


def transform(raw_dir: Path, database: Path | str = ":memory:") -> duckdb.DuckDBPyConnection:
    variables = {
        "as_of": AS_OF,
        "first_year": FIRST_YEAR,
        "lead_target": LEAD_TIME_TARGET_DAYS,
        "tolerance": RECIPE_TOLERANCE,
        "shift_hours": SHIFT_HOURS,
    }
    return build_warehouse(raw_dir, RAW_TABLES, SQL_DIR, variables, database)
