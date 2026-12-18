"""
Quality checks on fixture rows, run before a load replaces what is in the database.

The same rules as the Soda contract (football/soda/contracts/fixtures.yaml): at least
one row, every fixture has an id, a date, its league and season and both team names,
and no fixture id appears twice. Goals, team ids and venue may be empty (unplayed
fixtures, gaps in the API).
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Mapping, Sequence
from typing import Any

REQUIRED = ("fixture_id", "date", "league_id", "league_season", "home_team_name", "away_team_name")


class QualityCheckFailed(ValueError):
    """Rows failed the checks; nothing was loaded."""

    def __init__(self, failures: list[str]) -> None:
        self.failures = failures
        super().__init__(f"Quality checks failed, so nothing was replaced: {'; '.join(failures)}")


def _missing(value: Any) -> bool:
    return value is None or (isinstance(value, float) and math.isnan(value))


def _rows(n: int, what: str) -> str:
    return f"{n} {'row' if n == 1 else 'rows'} {what}"


def check_fixtures(rows: Sequence[Mapping[str, Any]]) -> list[str]:
    """Return what is wrong with the rows, or an empty list if they pass."""
    if not rows:
        return ["no fixtures"]
    failures = []
    ids = Counter(row.get("fixture_id") for row in rows if not _missing(row.get("fixture_id")))
    duplicates = sum(count - 1 for count in ids.values())
    if duplicates:
        failures.append(f"{duplicates} duplicate fixture_id {'value' if duplicates == 1 else 'values'}")
    for column in REQUIRED:
        missing = sum(1 for row in rows if _missing(row.get(column)))
        if missing:
            failures.append(_rows(missing, f"missing {column}"))
    return failures


def require_fixtures_ok(rows: Sequence[Mapping[str, Any]]) -> None:
    """Raise QualityCheckFailed if the rows fail any check."""
    failures = check_fixtures(rows)
    if failures:
        raise QualityCheckFailed(failures)
