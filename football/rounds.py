"""Which stage of a season a fixture belongs to, from API-Football's round name.

League rounds are named "Regular Season - 18". Anything else ("Final", "Semi-finals",
"Play-offs", "Relegation Round", ...) is a playoff or post-season stage, which doesn't
count towards the league table. A blank round is treated as regular season: some sources
leave it empty, and those fixtures are ordinary league games.
"""

from __future__ import annotations

REGULAR = "regular"
PLAYOFF = "playoff"

REGULAR_SEASON_PREFIX = "Regular Season"


def is_regular_season(league_round: str | None) -> bool:
    name = (league_round or "").strip()
    return not name or name.lower().startswith(REGULAR_SEASON_PREFIX.lower())


def round_stage(league_round: str | None) -> str:
    """'Regular Season - 18' -> 'regular'; 'Final' -> 'playoff'."""
    return REGULAR if is_regular_season(league_round) else PLAYOFF
