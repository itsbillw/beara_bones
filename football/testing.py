"""Test support: build a DuckDB warehouse with the dbt marts from hand-made fixture pages, and publish it.

Lives in the package, not tests/, so the Django tests (and the demo seed) can use it too.
"""

from collections.abc import Iterable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import psycopg

from football.gates import CURRENT_SELECT, run_dbt
from football.raw_store import make_pull_id
from football.serving import publish_marts
from football.warehouse import SOURCE_FIELDS, load_pull, record_outcome

PULLED_AT = datetime(2025, 8, 18, 6, 0, tzinfo=UTC)
MARTS_SELECT = f"+{CURRENT_SELECT}"  # plus the staging models they read


def api_item(row: Mapping[str, Any]) -> dict[str, Any]:
    """An API-Football fixture item holding a fixtures-table row (fixtures_table.COLUMNS keys; missing = null).

    `date` may be an aware datetime; `timestamp` defaults to it, `status_long` to `status_short`.
    """
    values = dict(row)
    when = values.get("date")
    if isinstance(when, datetime):
        values["date"] = when.astimezone(UTC).isoformat()
        values.setdefault("timestamp", int(when.timestamp()))
    values.setdefault("status_long", values.get("status_short"))
    item: dict[str, Any] = {}
    for name, path in SOURCE_FIELDS.items():
        node = item
        for key in path[:-1]:
            node = node.setdefault(key, {})
        node[path[-1]] = values.get(name)
    return item


def api_page(league: int, season: int, rows: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """One page of API fixtures for (league, season); each row's league and season default to those."""
    items = [api_item({"league_id": league, "league_season": season, **row}) for row in rows]
    return {
        "get": "fixtures",
        "parameters": {"league": str(league), "season": str(season)},
        "errors": [],
        "results": len(items),
        "paging": {"current": 1, "total": 1},
        "response": items,
    }


PagesByLeagueSeason = Mapping[tuple[int, int], dict | list[dict]]


def build_marts(tmp_path: Path, pages_by_league_season: PagesByLeagueSeason) -> Path:
    """Load each (league, season)'s page(s) as a passed pull, build the marts, return the DuckDB path."""
    db = tmp_path / "football.duckdb"
    for (league, season), pages in pages_by_league_season.items():
        pull_id = make_pull_id(league, season, PULLED_AT)
        failures = load_pull(db, pull_id, league, season, PULLED_AT, [pages] if isinstance(pages, dict) else pages)
        assert failures == [], failures
        record_outcome(db, pull_id, "passed")
    failures = run_dbt(db, None, select=MARTS_SELECT)
    assert failures == [], failures
    return db


def publish_pages(tmp_path: Path, pages_by_league_season: PagesByLeagueSeason, conninfo: str, *, run_id: str) -> Path:
    """build_marts, then publish them into `conninfo`'s serving schema. Returns the DuckDB path."""
    db = build_marts(tmp_path, pages_by_league_season)
    result = publish_marts(db, conninfo, run_id=run_id)
    assert result.published, result.failures
    return db


def drop_serving(conninfo: str) -> None:
    """Remove the serving schema and its publish log: as a database that has never been published to."""
    with psycopg.connect(conninfo) as conn:
        conn.execute("DROP SCHEMA IF EXISTS serving CASCADE")
