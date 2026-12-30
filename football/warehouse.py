"""
The DuckDB warehouse: where it lives, the dlt load of raw pulls into it, and reading the pull under test.

dlt appends each pull's fixture items to `raw_api_football.fixtures` and one row per pull to
`raw_api_football.pulls`. Outcomes go to `raw_api_football.pull_outcomes`, a plain table this module owns.
"""

import copy
import json
import logging
import os
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

import duckdb

from football.fixtures_table import COLUMNS, Rows
from football.gates import ERROR_DETAIL_LIMIT, GateFailure

if TYPE_CHECKING:
    from dlt.common.schema.typing import TSchemaContractDict

os.environ.setdefault("RUNTIME__DLTHUB_TELEMETRY", "false")
os.environ.setdefault("DLT_USE_JSON", "simplejson")  # not orjson, while its faults are unfixed (ADR-0021)

logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DUCKDB_PATH = "data/football/football.duckdb"

PIPELINE_NAME = "api_football"
DATASET = "raw_api_football"
SCHEMA_CONTRACT: TSchemaContractDict = {"columns": "evolve", "data_type": "freeze"}

# Path in an API item of the value behind each fixtures_table.COLUMNS name (what stg_fixtures reads).
SOURCE_FIELDS: dict[str, tuple[str, ...]] = {
    "fixture_id": ("fixture", "id"),
    "date": ("fixture", "date"),
    "timestamp": ("fixture", "timestamp"),
    "venue_id": ("fixture", "venue", "id"),
    "venue_name": ("fixture", "venue", "name"),
    "status_short": ("fixture", "status", "short"),
    "status_long": ("fixture", "status", "long"),
    "league_id": ("league", "id"),
    "league_name": ("league", "name"),
    "league_season": ("league", "season"),
    "league_round": ("league", "round"),
    "home_team_id": ("teams", "home", "id"),
    "home_team_name": ("teams", "home", "name"),
    "away_team_id": ("teams", "away", "id"),
    "away_team_name": ("teams", "away", "name"),
    "goals_home": ("goals", "home"),
    "goals_away": ("goals", "away"),
    "halftime_home": ("score", "halftime", "home"),
    "halftime_away": ("score", "halftime", "away"),
    "referee": ("fixture", "referee"),
}

# Declared so they exist even when every value is null, and so dlt never detects them as timestamps.
_FIXTURE_COLUMNS: dict[str, Any] = {
    **{"__".join(path): {"data_type": "text", "nullable": True} for path in SOURCE_FIELDS.values()},
    "_pull_id": {"data_type": "text", "nullable": False},
    "_league": {"data_type": "bigint", "nullable": False},
    "_season": {"data_type": "bigint", "nullable": False},
    "_page": {"data_type": "bigint", "nullable": False},
}
_PULL_COLUMNS: dict[str, Any] = {
    "pull_id": {"data_type": "text", "nullable": False},
    "league": {"data_type": "bigint", "nullable": False},
    "season": {"data_type": "bigint", "nullable": False},
    "pulled_at": {"data_type": "timestamp", "nullable": False},
    "legacy_import": {"data_type": "bool", "nullable": False},
}


def duckdb_path() -> Path:
    """FOOTBALL_DUCKDB_PATH (absolute, or relative to the repo root); creates the parent directory."""
    path = Path(os.environ.get("FOOTBALL_DUCKDB_PATH") or DEFAULT_DUCKDB_PATH)
    if not path.is_absolute():
        path = REPO_ROOT / path
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _connect(path: Path) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(str(path))
    con.execute("SET TimeZone = 'UTC'")
    return con


def _table_exists(con: duckdb.DuckDBPyConnection, schema: str, table: str) -> bool:
    found = con.execute(
        "SELECT count(*) FROM information_schema.tables WHERE table_schema = ? AND table_name = ?",
        [schema, table],
    ).fetchone()
    return bool(found and found[0])


def pull_loaded(db_path: Path, pull_id: str) -> bool:
    """True if dlt completed a load holding this pull's `pulls` row."""
    if not db_path.exists():
        return False
    con = _connect(db_path)
    try:
        if not (_table_exists(con, DATASET, "pulls") and _table_exists(con, DATASET, "_dlt_loads")):
            return False
        found = con.execute(
            f"SELECT count(*) FROM {DATASET}.pulls p JOIN {DATASET}._dlt_loads l "  # nosec B608
            "ON l.load_id = p._dlt_load_id WHERE p.pull_id = ? AND l.status = 0",
            [pull_id],
        ).fetchone()
        return bool(found and found[0])
    finally:
        con.close()


def _ensure_outcomes(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(f"CREATE SCHEMA IF NOT EXISTS {DATASET}")
    con.execute(
        f"CREATE TABLE IF NOT EXISTS {DATASET}.pull_outcomes "
        "(pull_id VARCHAR NOT NULL, status VARCHAR NOT NULL, decided_at TIMESTAMPTZ NOT NULL)"
    )


def record_outcome(db_path: Path, pull_id: str, status: str) -> None:
    """Insert a row into raw_api_football.pull_outcomes."""
    con = _connect(db_path)
    try:
        _ensure_outcomes(con)
        con.execute(
            f"INSERT INTO {DATASET}.pull_outcomes VALUES (?, ?, ?)",  # nosec B608
            [pull_id, status, datetime.now(UTC)],
        )
    finally:
        con.close()


def pull_outcome(db_path: Path, pull_id: str) -> str | None:
    """The pull's latest outcome in the warehouse (failed wins a tie, as in fixtures_current), or None."""
    if not db_path.exists():
        return None
    con = _connect(db_path)
    try:
        if not _table_exists(con, DATASET, "pull_outcomes"):
            return None
        found = con.execute(
            f"SELECT status FROM {DATASET}.pull_outcomes WHERE pull_id = ? "  # nosec B608
            "ORDER BY decided_at DESC, CASE WHEN status = 'passed' THEN 1 ELSE 0 END LIMIT 1",
            [pull_id],
        ).fetchone()
        return str(found[0]) if found else None
    finally:
        con.close()


def holds_passed_pull(db_path: Path, league: int, season: int) -> bool:
    """True if the warehouse holds a pull of the league-season that passed, as fixtures_current counts one."""
    if not db_path.exists():
        return False
    con = _connect(db_path)
    try:
        if not (_table_exists(con, DATASET, "pulls") and _table_exists(con, DATASET, "pull_outcomes")):
            return False
        found = con.execute(
            "WITH latest AS (SELECT pull_id, status, row_number() OVER (PARTITION BY pull_id "  # nosec B608
            "ORDER BY decided_at DESC, CASE WHEN status = 'passed' THEN 1 ELSE 0 END) AS place "
            f"FROM {DATASET}.pull_outcomes) "
            f"SELECT count(*) FROM {DATASET}.pulls p JOIN latest l ON l.pull_id = p.pull_id "
            "WHERE l.place = 1 AND l.status = 'passed' AND p.league = ? AND p.season = ?",
            [league, season],
        ).fetchone()
        return bool(found and found[0])
    finally:
        con.close()


def drop_under_test(db_path: Path) -> None:
    """Drop main.fixtures_under_test if present, so a failed gate build leaves no earlier pull's rows."""
    if not db_path.exists():
        return
    con = _connect(db_path)
    try:
        con.execute("DROP TABLE IF EXISTS main.fixtures_under_test")
    finally:
        con.close()


def delete_pulls(db_path: Path, pull_ids: list[str]) -> None:
    """Delete these pulls' rows from fixtures, pulls and pull_outcomes (any that exist)."""
    if not pull_ids:
        return
    con = _connect(db_path)
    try:
        for table, column in (("fixtures", "_pull_id"), ("pulls", "pull_id"), ("pull_outcomes", "pull_id")):
            if _table_exists(con, DATASET, table):
                con.execute(
                    f"DELETE FROM {DATASET}.{table} WHERE {column} IN (SELECT unnest(?))",  # nosec B608
                    [pull_ids],
                )
    finally:
        con.close()


def _stringify_source_fields(item: dict[str, Any]) -> dict[str, Any]:
    """A copy of `item` with the value at every SOURCE_FIELDS path as text (None stays None)."""
    out = copy.deepcopy(item)
    for path in SOURCE_FIELDS.values():
        parent: Any = out
        for key in path[:-1]:
            parent = parent.get(key) if isinstance(parent, dict) else None
        if not isinstance(parent, dict) or parent.get(path[-1]) is None:
            continue
        value = parent[path[-1]]
        parent[path[-1]] = json.dumps(value) if isinstance(value, dict | list) else str(value)
    return out


def _contract_violation(exc: BaseException) -> BaseException | None:
    from dlt.common.schema.exceptions import DataValidationError

    seen: set[int] = set()
    current: BaseException | None = exc
    while current is not None and id(current) not in seen:
        if isinstance(current, DataValidationError):
            return cast(BaseException, current)
        seen.add(id(current))
        current = current.__cause__ or current.__context__
    return None


def load_pull(
    db_path: Path,
    pull_id: str,
    league: int,
    season: int,
    pulled_at: datetime,
    pages: list[dict[str, Any]],
    *,
    legacy_import: bool = False,
) -> list[GateFailure]:
    """
    Append a pull's items and its `pulls` row with dlt; a no-op if the pull is already loaded.
    A schema-contract refusal is returned as a gate failure; any other error propagates.
    """
    if pull_loaded(db_path, pull_id):
        return []
    # Rows left by an interrupted earlier load of this pull.
    delete_pulls(db_path, [pull_id])

    import dlt
    from dlt.pipeline.exceptions import PipelineStepFailed

    pipeline = dlt.pipeline(
        pipeline_name=PIPELINE_NAME,
        destination=dlt.destinations.duckdb(str(db_path)),
        dataset_name=DATASET,
        pipelines_dir=str(db_path.parent / "dlt"),
    )
    if pipeline.has_pending_data:
        # Otherwise run() would load the stale package and skip extracting this pull.
        pipeline.abort_packages()

    @dlt.resource(
        name="fixtures", write_disposition="append", columns=_FIXTURE_COLUMNS, schema_contract=SCHEMA_CONTRACT
    )
    def fixtures() -> Iterator[Any]:
        yield dlt.mark.materialize_table_schema()  # the table exists even for a pull with no items
        for page_number, page in enumerate(pages, start=1):
            for item in page.get("response") or []:
                yield {
                    **_stringify_source_fields(item),
                    "_pull_id": pull_id,
                    "_league": league,
                    "_season": season,
                    "_page": page_number,
                }

    @dlt.resource(name="pulls", write_disposition="append", columns=_PULL_COLUMNS, schema_contract=SCHEMA_CONTRACT)
    def pulls() -> Iterator[dict[str, Any]]:
        yield {
            "pull_id": pull_id,
            "league": league,
            "season": season,
            "pulled_at": pulled_at,
            "legacy_import": legacy_import,
        }

    try:
        pipeline.run([fixtures(), pulls()])
    except PipelineStepFailed as exc:
        violation = _contract_violation(exc)
        if violation is None:
            raise
        pipeline.abort_packages()
        logger.warning("dlt refused pull %s: %s", pull_id, violation)
        return [GateFailure("dlt", "schema contract", str(violation)[:ERROR_DETAIL_LIMIT])]
    if not pull_loaded(db_path, pull_id):
        raise RuntimeError(f"dlt finished without loading pull {pull_id}")
    logger.info("dlt loaded pull %s into %s", pull_id, db_path)
    return []


def read_under_test(db_path: Path, pull_id: str | None = None) -> Rows:
    """
    The rows of main.fixtures_under_test in COLUMNS order; `date` is an aware UTC datetime.
    With `pull_id`, only that pull's rows, so a table left by an earlier dbt run never counts.
    """
    select = ", ".join(f'"{name}"' for name in COLUMNS)
    sql = f"SELECT {select} FROM main.fixtures_under_test"  # nosec B608
    params: list[str] = []
    if pull_id is not None:
        sql += " WHERE pull_id = ?"
        params.append(pull_id)
    con = _connect(db_path)
    try:
        result = con.execute(sql, params).fetchall()
    finally:
        con.close()
    rows = [dict(zip(COLUMNS, values, strict=True)) for values in result]
    for row in rows:
        if row["date"] is not None:
            row["date"] = row["date"].astimezone(UTC)
    return rows
