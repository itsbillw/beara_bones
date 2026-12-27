"""
Publish the serving marts: copy each from DuckDB into Postgres `serving.<t>_next` with COPY,
then swap them all in. Django reads `serving.*`; the pipeline owns the schema.

The whole publish is one Postgres transaction, so a reader sees the complete old set or the
complete new set, and a publish that fails (or is killed) mid-copy leaves the old set serving
with no `_next` tables behind. Each `_next` table is analyzed before the swap, so the first
queries on the new set are planned from fresh statistics. The swap waits at most
SWAP_LOCK_TIMEOUT for readers to let go of the old tables; past that, the publish fails cleanly
(PublishBusy) and the old set stays.
"""

import json
import logging
import time
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

import duckdb
import psycopg
from psycopg import sql

from football.gates import CURRENT_SELECT, SERVING_MARTS, GateFailure, run_dbt

logger = logging.getLogger(__name__)

SCHEMA = "serving"
NEXT_SUFFIX = "_next"
FETCH_ROWS = 10_000
# How long the swap may wait for the lock on each old table (a reader's transaction holds one).
SWAP_LOCK_TIMEOUT = "5s"

# DuckDB column type (information_schema.columns.data_type) -> Postgres type. Anything else raises.
PG_TYPES = {
    "BIGINT": "bigint",
    "INTEGER": "integer",
    "VARCHAR": "text",
    "BOOLEAN": "boolean",
    "DOUBLE": "double precision",
    "TIMESTAMP WITH TIME ZONE": "timestamptz",
    "DATE": "date",
}

_LEAGUE_SEASON = ("league", "season")
# The indexes each serving table gets. The Elo tables carry season too, so (league, season) also
# serves lookups by league alone (its leading column). fct_matches also gets the Fixture admin's
# default ordering, whose leading columns serve its league_id/league_season filters.
SERVING_INDEXES: dict[str, list[tuple[str, ...]]] = {
    "fct_matches": [_LEAGUE_SEASON, ("home_team_id",), ("away_team_id",), ("league_id", "league_season", "date")],
    "dim_team": [],
    "dim_team_season": [_LEAGUE_SEASON],
    "dim_league_season": [_LEAGUE_SEASON],
    "fct_matchweeks": [_LEAGUE_SEASON],
    "fct_standings_by_round": [_LEAGUE_SEASON],
    "fct_team_season": [_LEAGUE_SEASON],
    "fct_season_records": [_LEAGUE_SEASON],
    "fct_game_state": [_LEAGUE_SEASON],
    "fct_elo_ratings": [_LEAGUE_SEASON],
    "fct_elo_seasons": [_LEAGUE_SEASON],
    "fct_head_to_head": [("team_a", "team_b")],
    "dim_season_fixtures": [_LEAGUE_SEASON],
    "fct_fixture_labels": [_LEAGUE_SEASON],
    "fct_team_moves": [_LEAGUE_SEASON],
    "fct_points_deductions": [_LEAGUE_SEASON],
    "dim_season_table": [_LEAGUE_SEASON],
}


@dataclass
class PublishResult:
    """`seconds` is the whole publish: `dbt_seconds` (build and test the marts) plus `copy_seconds`
    (copy, index, swap). Only the copy shrinks if publishing changed leagues alone (spec §3's fallback)."""

    rows: dict[str, int]
    seconds: float
    failures: list[GateFailure]
    dbt_seconds: float = 0.0
    copy_seconds: float = 0.0

    @property
    def published(self) -> bool:
        return not self.failures

    def __str__(self) -> str:
        if not self.published:
            return f"not published: {len(self.failures)} failure(s): {self.failures[0]}"
        return (
            f"published {len(self.rows)} tables, {sum(self.rows.values()):,} rows in {self.seconds:.1f}s"
            f" (dbt {self.dbt_seconds:.1f}s, copy {self.copy_seconds:.1f}s)"
        )


class PublishBusy(RuntimeError):
    """The swap could not take a serving table's lock within SWAP_LOCK_TIMEOUT; nothing was published."""


def ensure_serving_schema(conninfo: str) -> None:
    """Create the serving schema and its publish log if they are missing."""
    with psycopg.connect(conninfo) as conn:
        conn.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(sql.Identifier(SCHEMA)))
        conn.execute(
            sql.SQL(
                "CREATE TABLE IF NOT EXISTS {}.publish_log ("
                " id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,"
                " run_id text NOT NULL,"
                " finished_at timestamptz NOT NULL DEFAULT now(),"
                " rows jsonb NOT NULL,"
                " seconds double precision NOT NULL,"
                " dbt_seconds double precision,"
                " copy_seconds double precision)"
            ).format(sql.Identifier(SCHEMA))
        )
        for column in ("dbt_seconds", "copy_seconds"):  # a log made before the split was recorded
            conn.execute(
                sql.SQL("ALTER TABLE {}.publish_log ADD COLUMN IF NOT EXISTS {} double precision").format(
                    sql.Identifier(SCHEMA), sql.Identifier(column)
                )
            )


def publish_marts(db_path: Path, conninfo: str, *, run_id: str) -> PublishResult:
    """
    Rebuild the marts in the DuckDB file, then copy SERVING_MARTS into Postgres serving.* and
    swap them in at once. dbt failures come back unpublished; any other error rolls back and raises.
    """
    started = time.perf_counter()
    failures = run_dbt(db_path, None, select=CURRENT_SELECT)
    dbt_seconds = time.perf_counter() - started
    if failures:
        return PublishResult(rows={}, seconds=dbt_seconds, failures=failures, dbt_seconds=dbt_seconds)

    ensure_serving_schema(conninfo)
    duck = duckdb.connect(str(db_path), read_only=True)
    try:
        duck.execute("SET TimeZone = 'UTC'")
        # One transaction: the _next tables, the swap and the log row commit together or not at all.
        with psycopg.connect(conninfo) as conn, conn.cursor() as cur:
            rows = {mart: _copy_mart(cur, duck, mart) for mart in SERVING_MARTS}
            try:
                _swap(cur, SERVING_MARTS)
            except psycopg.errors.LockNotAvailable as exc:
                raise PublishBusy(
                    f"a reader held a serving table for over {SWAP_LOCK_TIMEOUT}, so the swap gave up;"
                    " the previous serving tables are still in place"
                ) from exc
            seconds = time.perf_counter() - started
            copy_seconds = seconds - dbt_seconds
            cur.execute(
                sql.SQL(
                    "INSERT INTO {}.publish_log (run_id, finished_at, rows, seconds, dbt_seconds, copy_seconds)"
                    " VALUES (%s, now(), %s, %s, %s, %s)"
                ).format(sql.Identifier(SCHEMA)),
                (run_id, json.dumps(rows), seconds, dbt_seconds, copy_seconds),
            )
    finally:
        duck.close()
    return PublishResult(rows=rows, seconds=seconds, failures=[], dbt_seconds=dbt_seconds, copy_seconds=copy_seconds)


def _table(name: str) -> sql.Composable:
    return sql.Identifier(SCHEMA, name)


def _index_name(mart: str, columns: Iterable[str], *, suffix: str = "") -> str:
    return f"{mart}{suffix}_{'_'.join(columns)}_idx"


def _columns(duck: duckdb.DuckDBPyConnection, mart: str) -> list[tuple[str, str]]:
    """The mart's (column, Postgres type) pairs, in order."""
    found = duck.execute(
        "SELECT column_name, data_type FROM information_schema.columns"
        " WHERE table_schema = 'main' AND table_name = ? ORDER BY ordinal_position",
        [mart],
    ).fetchall()
    if not found:
        raise ValueError(f"mart {mart} is missing from the warehouse")
    columns = []
    for name, duck_type in found:
        if duck_type not in PG_TYPES:
            raise ValueError(f"{mart}.{name}: DuckDB type {duck_type} has no serving type")
        columns.append((name, PG_TYPES[duck_type]))
    return columns


def _copy_mart(cur: psycopg.Cursor, duck: duckdb.DuckDBPyConnection, mart: str) -> int:
    """Create serving.<mart>_next from the mart's column types, COPY its rows in and index it."""
    columns = _columns(duck, mart)
    names = [name for name, _ in columns]
    next_table = _table(mart + NEXT_SUFFIX)
    cur.execute(sql.SQL("DROP TABLE IF EXISTS {}").format(next_table))
    cur.execute(
        sql.SQL("CREATE TABLE {} ({})").format(
            next_table,
            sql.SQL(", ").join(sql.SQL("{} {}").format(sql.Identifier(n), sql.SQL(t)) for n, t in columns),
        )
    )
    column_list = sql.SQL(", ").join(sql.Identifier(n) for n in names)
    result = duck.execute(sql.SQL("SELECT {} FROM main.{}").format(column_list, sql.Identifier(mart)).as_string())
    count = 0
    with cur.copy(sql.SQL("COPY {} ({}) FROM STDIN").format(next_table, column_list)) as copy:
        while batch := result.fetchmany(FETCH_ROWS):
            for row in batch:
                copy.write_row(row)
            count += len(batch)
    for index_columns in SERVING_INDEXES[mart]:
        missing = set(index_columns) - set(names)
        if missing:
            raise ValueError(f"{mart}: index columns {sorted(missing)} are not in the mart")
        cur.execute(
            sql.SQL("CREATE INDEX {} ON {} ({})").format(
                sql.Identifier(_index_name(mart, index_columns, suffix=NEXT_SUFFIX)),
                next_table,
                sql.SQL(", ").join(sql.Identifier(c) for c in index_columns),
            )
        )
    cur.execute(sql.SQL("ANALYZE {}").format(next_table))
    logger.debug("copied %s: %d rows", mart, count)
    return count


def _swap(cur: psycopg.Cursor, marts: Iterable[str]) -> None:
    """Drop each old serving table and rename its _next table (and indexes) into place, waiting at most
    SWAP_LOCK_TIMEOUT for each table's lock (LockNotAvailable past that; the transaction then rolls back)."""
    cur.execute(sql.SQL("SET LOCAL lock_timeout = {}").format(sql.Literal(SWAP_LOCK_TIMEOUT)))
    for mart in marts:
        cur.execute(sql.SQL("DROP TABLE IF EXISTS {}").format(_table(mart)))
        cur.execute(sql.SQL("ALTER TABLE {} RENAME TO {}").format(_table(mart + NEXT_SUFFIX), sql.Identifier(mart)))
        for index_columns in SERVING_INDEXES[mart]:
            cur.execute(
                sql.SQL("ALTER INDEX {} RENAME TO {}").format(
                    _table(_index_name(mart, index_columns, suffix=NEXT_SUFFIX)),
                    sql.Identifier(_index_name(mart, index_columns)),
                )
            )
