"""Load the raw CSVs into DuckDB and run the SQL models in order."""

from pathlib import Path

import duckdb

from ..common import build_warehouse
from . import AS_OF, FIRST_YEAR, PACKAGE_DIR

SQL_DIR = PACKAGE_DIR / "sql"
RAW_TABLES = ("materials", "sales_orders", "rofo")


def transform(raw_dir: Path, database: Path | str = ":memory:") -> duckdb.DuckDBPyConnection:
    variables = {"as_of": AS_OF, "first_year": FIRST_YEAR}
    return build_warehouse(raw_dir, RAW_TABLES, SQL_DIR, variables, database)
