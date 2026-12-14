"""League/season defaults and command-line options shared by the pipeline entry points.

API-Football names a season by the year it starts: 2026 is the 2026/27 season.
"""

from __future__ import annotations

import argparse
from datetime import date

DEFAULT_LEAGUE = 39  # Premier League
# European seasons start in August and fixtures are published in June; from July,
# "the current season" means the one about to start.
SEASON_START_MONTH = 7


def current_season(today: date | None = None) -> int:
    """API season year for the season in progress (or about to start) on `today`."""
    today = today or date.today()
    return today.year if today.month >= SEASON_START_MONTH else today.year - 1


def resolve_season(season: int | None) -> int:
    return current_season() if season is None else season


def season_label(season: int) -> str:
    """2026 -> '2026/27'."""
    return f"{season}/{(season + 1) % 100:02d}"


def league_season_parser(description: str) -> argparse.ArgumentParser:
    """ArgumentParser with --league and --season, defaulting to the Premier League, current season."""
    current = current_season()
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument(
        "--league",
        type=int,
        default=DEFAULT_LEAGUE,
        help=f"API-Football league id (default: {DEFAULT_LEAGUE}, Premier League)",
    )
    parser.add_argument(
        "--season",
        type=int,
        default=None,
        help=f"Season start year, e.g. {current} for {season_label(current)} (default: current season, {current})",
    )
    return parser
