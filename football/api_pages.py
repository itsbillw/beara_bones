"""API-Football-shaped fixture pages built from fixtures-table rows: what a real pull would save.

Used by the demo seed (`seed_demo_football`) and by the tests, through football.testing.
"""

from collections.abc import Iterable, Mapping
from datetime import UTC, datetime
from typing import Any

from football.warehouse import SOURCE_FIELDS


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
