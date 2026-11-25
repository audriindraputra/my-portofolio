"""Load the raw CSVs into DuckDB and run the SQL models in order."""

from pathlib import Path

import duckdb

from ..common import build_warehouse
from . import AS_OF, PACKAGE_DIR

SQL_DIR = PACKAGE_DIR / "sql"
RAW_TABLES = ("cities", "outlets", "invoices")


def transform(raw_dir: Path, database: Path | str = ":memory:") -> duckdb.DuckDBPyConnection:
    return build_warehouse(raw_dir, RAW_TABLES, SQL_DIR, {"as_of": AS_OF}, database)
