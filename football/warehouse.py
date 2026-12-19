"""The working DuckDB file that Soda and dbt check: where it lives and how rows get into it."""

import os
from pathlib import Path

import duckdb

from football.fixtures_table import Rows, load_table

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DUCKDB_PATH = "data/football/football.duckdb"


def duckdb_path() -> Path:
    """FOOTBALL_DUCKDB_PATH (absolute, or relative to the repo root); creates the parent directory."""
    path = Path(os.environ.get("FOOTBALL_DUCKDB_PATH") or DEFAULT_DUCKDB_PATH)
    if not path.is_absolute():
        path = REPO_ROOT / path
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def stage_rows(rows: Rows, path: Path) -> None:
    """Replace table main.fixtures in the DuckDB file at `path` with `rows`."""
    con = duckdb.connect(str(path))
    try:
        con.execute("SET TimeZone = 'UTC'")
        con.execute("DROP TABLE IF EXISTS main.fixtures")
        load_table(con, rows)
    finally:
        con.close()
