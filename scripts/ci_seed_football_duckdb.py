"""Seed DuckDB with a minimal fixtures table for CI dbt/Soda checks."""

from pathlib import Path

import duckdb

from football.fixtures_table import COLUMNS

DB_PATH = Path("data/football/football.duckdb")

CREATE_FIXTURES = (
    "CREATE TABLE IF NOT EXISTS fixtures ("
    + ", ".join(f'"{name}" {sql_type}' for name, sql_type in COLUMNS.items())
    + ")"
)

INSERT_FIXTURE = """
INSERT INTO fixtures VALUES (
    1,
    '2025-01-15 15:00:00+00',
    0,
    1,
    'Test Arena',
    'FT',
    'Match Finished',
    39,
    'Premier League',
    2025,
    'Regular Season - 1',
    1,
    'TeamA',
    2,
    'TeamB',
    2,
    1,
    1,
    0,
    'Test Referee'
)
"""


def main() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()
    con = duckdb.connect(str(DB_PATH))
    try:
        con.execute(CREATE_FIXTURES)
        con.execute(INSERT_FIXTURE)
    finally:
        con.close()


if __name__ == "__main__":
    main()
