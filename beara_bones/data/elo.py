"""Elo ratings for one league, across every stored season.

A World Football Elo style system: every team starts at 1500; after each game the winner
takes points from the loser, more for a surprise and more for a bigger margin, with home
advantage worth HOME_ADVANTAGE points. Between seasons ratings drift a little back toward
the average, and a team new to the league (promoted) starts from the average rating of the
teams that left it.

Ratings only count games in this league, so a team's history has gaps where it was away.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from django.conf import settings
from django.core.cache import cache

from football.seasons import season_label

from .models import Fixture, Season
from .season import _cache_key, match_state, team_key

START = 1500.0
K = 20.0
HOME_ADVANTAGE = 60.0
SEASON_CARRY = 0.8  # share of a rating's distance from 1500 kept over the summer


def expected_score(rating: float, opponent: float) -> float:
    """Chance-like expected result (win 1, draw 0.5) for `rating` against `opponent`."""
    return float(1 / (1 + 10 ** ((opponent - rating) / 400)))


def margin_multiplier(goal_difference: int) -> float:
    """Bigger wins move ratings further: x1 for one goal, x1.5 for two, (11+N)/8 above."""
    n = abs(goal_difference)
    if n <= 1:
        return 1.0
    if n == 2:
        return 1.5
    return (11 + n) / 8


def update(home: float, away: float, home_goals: int, away_goals: int) -> tuple[float, float]:
    """Both ratings after one game."""
    result = 1.0 if home_goals > away_goals else 0.5 if home_goals == away_goals else 0.0
    delta = K * margin_multiplier(home_goals - away_goals) * (result - expected_score(home + HOME_ADVANTAGE, away))
    return home + delta, away - delta


def _epoch_day(d: date) -> int:
    return (d - date(1970, 1, 1)).days


def elo_history(league_id: int) -> dict[str, Any]:
    """Every team's rating after each game of every stored season of the league. Cached.

    Returns {"seasons": [{year, label, start, end}], "teams": {id: {name, series}}}, with
    dates as days since 1970-01-01 and each series point [day, season year, rating].
    """
    key = _cache_key("elo", league_id)
    cached = cache.get(key)
    if cached is not None:
        return dict(cached)

    rows = (
        Fixture.objects.filter(league_id=league_id, date__isnull=False)
        .order_by("date", "fixture_id")
        .values(
            "league_season",
            "date",
            "status_short",
            "home_team_id",
            "home_team_name",
            "away_team_id",
            "away_team_name",
            "goals_home",
            "goals_away",
        )
    )
    by_season: dict[int, list[dict[str, Any]]] = {}
    for row in rows:
        # Same ids as the season payload, so the page can match teams up.
        row["home_team_id"] = team_key(row["home_team_id"], row["home_team_name"])
        row["away_team_id"] = team_key(row["away_team_id"], row["away_team_name"])
        if match_state(row["status_short"], row["goals_home"], row["goals_away"]) != "played":
            continue
        by_season.setdefault(row["league_season"], []).append(row)

    labels = dict(Season.objects.values_list("api_year", "display"))
    ratings: dict[int, float] = {}
    names: dict[int, str] = {}
    series: dict[int, list[list[int]]] = {}
    seasons = []
    previous: set[int] = set()
    for year in sorted(by_season):
        games = by_season[year]
        teams = {g["home_team_id"] for g in games} | {g["away_team_id"] for g in games}
        # Over the summer: everyone drifts toward 1500; newcomers take the leavers' average.
        for team in previous & teams:
            ratings[team] = START + SEASON_CARRY * (ratings[team] - START)
        leavers = [START + SEASON_CARRY * (ratings[t] - START) for t in previous - teams]
        newcomer = sum(leavers) / len(leavers) if leavers else START
        for team in teams - previous:
            ratings[team] = newcomer if previous else START

        start_day = _epoch_day(games[0]["date"].date())
        for team in sorted(teams):
            series.setdefault(team, []).append([start_day, year, round(ratings[team])])
        for g in games:
            home, away = g["home_team_id"], g["away_team_id"]
            names[home], names[away] = g["home_team_name"], g["away_team_name"]
            ratings[home], ratings[away] = update(ratings[home], ratings[away], g["goals_home"], g["goals_away"])
            day = _epoch_day(g["date"].date())
            series[home].append([day, year, round(ratings[home])])
            series[away].append([day, year, round(ratings[away])])
        seasons.append(
            {
                "year": year,
                "label": labels.get(year) or season_label(year),
                "start": start_day,
                "end": _epoch_day(games[-1]["date"].date()),
            },
        )
        previous = teams

    result = {
        "league": league_id,
        "seasons": seasons,
        "teams": {str(team): {"name": names[team], "series": points} for team, points in series.items()},
    }
    cache.set(key, result, timeout=getattr(settings, "FOOTBALL_DASHBOARD_CACHE_TIMEOUT", 600))
    return result
