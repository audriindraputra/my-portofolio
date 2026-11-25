"""Helpers shared by the dashboard pipelines."""

import csv
import json
from pathlib import Path

import duckdb


def write_csv(path: Path, records: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)


def build_warehouse(
    raw_dir: Path, tables: tuple[str, ...], sql_dir: Path, variables: dict, database=":memory:"
) -> duckdb.DuckDBPyConnection:
    """Load raw CSVs as raw_<name> tables, set SQL variables, then run sql_dir/*.sql in order."""
    con = duckdb.connect(str(database))
    for name in tables:
        # all_varchar: staging owns the typing, so a bad value fails there, loudly.
        con.read_csv(str(raw_dir / f"{name}.csv"), all_varchar=True).create(f"raw_{name}")
    for key, value in variables.items():
        con.execute(f"set variable {key} = ?", [value])
    for sql_file in sorted(sql_dir.glob("*.sql")):
        con.execute(sql_file.read_text(encoding="utf-8"))
    return con


def rows(con: duckdb.DuckDBPyConnection, sql: str, params: list | None = None) -> list[dict]:
    cursor = con.execute(sql, params or [])
    columns = [c[0] for c in cursor.description]
    return [dict(zip(columns, values, strict=True)) for values in cursor.fetchall()]


def write_json(document: dict, output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(document, separators=(",", ":")), encoding="utf-8")
