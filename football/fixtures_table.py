"""
The flat fixtures table: column types, and reading/writing it as Parquet or CSV with DuckDB.

Rows are plain dicts (one per fixture) keyed by the names in COLUMNS. Values are int, str,
an aware UTC datetime (`date`), or None.
"""

import tempfile
from pathlib import Path
from typing import Any

import duckdb

Rows = list[dict[str, Any]]

# Column order and DuckDB types of the table, as written to processed Parquet.
COLUMNS: dict[str, str] = {
    "fixture_id": "BIGINT",
    "date": "TIMESTAMPTZ",
    "timestamp": "BIGINT",
    "venue_id": "BIGINT",
    "venue_name": "VARCHAR",
    "status_short": "VARCHAR",
    "status_long": "VARCHAR",
    "league_id": "BIGINT",
    "league_name": "VARCHAR",
    "league_season": "BIGINT",
    "league_round": "VARCHAR",
    "home_team_id": "BIGINT",
    "home_team_name": "VARCHAR",
    "away_team_id": "BIGINT",
    "away_team_name": "VARCHAR",
    "goals_home": "BIGINT",
    "goals_away": "BIGINT",
    "halftime_home": "BIGINT",
    "halftime_away": "BIGINT",
    "referee": "VARCHAR",
}


def _connect() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    # Write and read `date` in UTC whatever the machine's time zone.
    con.execute("SET TimeZone = 'UTC'")
    return con


def _quote(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def load_table(con: duckdb.DuckDBPyConnection, rows: Rows) -> None:
    """Create table `fixtures` in `con` with the COLUMNS schema and insert rows."""
    columns = ", ".join(f"{_quote(name)} {sql_type}" for name, sql_type in COLUMNS.items())
    con.execute(f"CREATE TABLE fixtures ({columns})")
    if rows:
        placeholders = ", ".join("?" for _ in COLUMNS)
        con.executemany(
            f"INSERT INTO fixtures VALUES ({placeholders})",  # nosec B608
            [[row.get(name) for name in COLUMNS] for row in rows],
        )


def _output_select(rows: Rows) -> str:
    """
    SELECT for writing files. An integer column that holds a null is written as DOUBLE,
    as pandas did, so new files have the same schema as the ones already in the object store.
    """
    parts = []
    for name, sql_type in COLUMNS.items():
        if sql_type == "BIGINT" and any(row.get(name) is None for row in rows):
            parts.append(f"CAST({_quote(name)} AS DOUBLE) AS {_quote(name)}")
        else:
            parts.append(_quote(name))
    return f"SELECT {', '.join(parts)} FROM fixtures"  # nosec B608


def _copy(rows: Rows, path: Path, options: str) -> None:
    con = _connect()
    try:
        load_table(con, rows)
        con.execute(f"COPY ({_output_select(rows)}) TO '{_sql_path(path)}' ({options})")
    finally:
        con.close()


def _sql_path(path: Path) -> str:
    return str(path).replace("'", "''")


def write_parquet(rows: Rows, path: Path) -> None:
    _copy(rows, path, "FORMAT parquet")


def write_csv(rows: Rows, path: Path) -> None:
    _copy(rows, path, "FORMAT csv, HEADER true")


def to_parquet_bytes(rows: Rows) -> bytes:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "fixtures.parquet"
        write_parquet(rows, path)
        return path.read_bytes()


def from_parquet_bytes(data: bytes) -> Rows:
    """
    Read Parquet bytes into rows. Known columns are cast to their COLUMNS type (older files
    hold some ids and goals as DOUBLE); columns missing from the file come back as None.
    """
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "fixtures.parquet"
        path.write_bytes(data)
        con = _connect()
        try:
            source = f"read_parquet('{_sql_path(path)}')"
            present = {row[0] for row in con.execute(f"DESCRIBE SELECT * FROM {source}").fetchall()}  # nosec B608
            select = ", ".join(
                f"TRY_CAST({_quote(name)} AS {sql_type}) AS {_quote(name)}"
                if name in present
                else f"CAST(NULL AS {sql_type}) AS {_quote(name)}"
                for name, sql_type in COLUMNS.items()
            )
            result = con.execute(f"SELECT {select} FROM {source}").fetchall()  # nosec B608
        finally:
            con.close()
    return [dict(zip(COLUMNS, values, strict=True)) for values in result]
