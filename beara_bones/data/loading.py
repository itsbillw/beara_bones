"""
Load fixture rows to the database (Fixture model).
Called from management commands; requires Django to be set up.
"""

import logging
import math
from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any

from django.db import transaction

from football.rounds import round_stage

if TYPE_CHECKING:
    from .models import Fixture

logger = logging.getLogger(__name__)


def _is_missing(value: Any) -> bool:
    return value is None or (isinstance(value, float) and math.isnan(value))


def _int(value: Any, default: int | None = None) -> int | None:
    return default if _is_missing(value) else int(value)


def _str(value: Any) -> str:
    return "" if _is_missing(value) else str(value)


def fixture_from_row(row: Mapping[str, Any], league_id: int, season: int) -> Fixture:
    """An unsaved Fixture from one fixtures-table row; league and season default to the arguments."""
    from .models import Fixture

    return Fixture(
        fixture_id=_int(row.get("fixture_id")),
        date=None if _is_missing(row.get("date")) else row.get("date"),
        timestamp=_int(row.get("timestamp")),
        venue_id=_int(row.get("venue_id")),
        venue_name=_str(row.get("venue_name")),
        status_short=_str(row.get("status_short")),
        status_long=_str(row.get("status_long")),
        league_id=_int(row.get("league_id"), league_id),
        league_name=_str(row.get("league_name")),
        league_season=_int(row.get("league_season"), season),
        league_round=_str(row.get("league_round")),
        stage=round_stage(_str(row.get("league_round"))),
        home_team_id=_int(row.get("home_team_id")),
        home_team_name=_str(row.get("home_team_name")),
        away_team_id=_int(row.get("away_team_id")),
        away_team_name=_str(row.get("away_team_name")),
        goals_home=_int(row.get("goals_home")),
        goals_away=_int(row.get("goals_away")),
        halftime_home=_int(row.get("halftime_home")),
        halftime_away=_int(row.get("halftime_away")),
        referee=_str(row.get("referee")),
    )


def load_fixtures(rows: Sequence[Mapping[str, Any]], league_id: int, season: int) -> int:
    """
    Replace fixtures for (league_id, season) with the given rows (dicts keyed by column name).
    Returns the number of rows inserted.

    Raises ValueError, before touching the database, if there are no rows: an empty list
    would wipe the season. The quality rules live in the Soda contract and dbt tests, not here.
    The delete and insert run in one transaction, so a failed insert leaves the old fixtures
    in place.
    """
    from .models import Fixture

    if not rows:
        raise ValueError("Refusing to replace fixtures with no rows")
    records = [fixture_from_row(row, league_id, season) for row in rows]
    with transaction.atomic():
        Fixture.objects.filter(league_id=league_id, league_season=season).delete()
        Fixture.objects.bulk_create(records)
    logger.info(
        "Loaded %d fixtures for league_id=%s season=%s",
        len(records),
        league_id,
        season,
    )
    return len(records)
