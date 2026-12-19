"""
The flat fixtures table: its column names and types.

Rows are plain dicts (one per fixture) keyed by the names in COLUMNS. Values are int, str,
an aware UTC datetime (`date`), or None. dbt's stg_fixtures produces exactly these columns.
"""

from typing import Any

Rows = list[dict[str, Any]]

# Column order and DuckDB types of the table.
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
