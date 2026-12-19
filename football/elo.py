"""Elo ratings for one league, across every season: pure maths, no Django, no dbt.

A World Football Elo style system, ported exactly from the retired data/elo.py: every team
starts at 1500; after each game the winner takes points from the loser, more for a surprise
and more for a bigger margin, with home advantage worth HOME_ADVANTAGE points. Between seasons
ratings drift back toward the average, and a team new to the league starts from the average
rating of the teams that left it.
"""

from typing import NamedTuple

START = 1500.0
K = 20.0
HOME_ADVANTAGE = 60.0
SEASON_CARRY = 0.8  # share of a rating's distance from 1500 kept over the summer


class EloGame(NamedTuple):
    season: int
    day: int  # days since 1970-01-01 of the UTC date
    fixture_id: int
    home: int
    away: int
    home_goals: int
    away_goals: int


class EloPoint(NamedTuple):
    season: int
    day: int
    team: int
    rating: int
    seq: int  # position in the team's series, from 0


class EloSeason(NamedTuple):
    season: int
    start_day: int
    end_day: int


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


def rate(games: list[EloGame]) -> tuple[list[EloPoint], list[EloSeason]]:
    """Every team's rating after each game of one league, plus each season's start point.

    `games` are the league's played, dated games (any stage) in date, fixture_id order.
    """
    by_season: dict[int, list[EloGame]] = {}
    for game in games:
        by_season.setdefault(game.season, []).append(game)

    ratings: dict[int, float] = {}
    counts: dict[int, int] = {}
    points: list[EloPoint] = []
    seasons: list[EloSeason] = []
    previous: set[int] = set()

    def add(season: int, day: int, team: int) -> None:
        points.append(EloPoint(season, day, team, round(ratings[team]), counts.get(team, 0)))
        counts[team] = counts.get(team, 0) + 1

    for year in sorted(by_season):
        season_games = by_season[year]
        teams = {g.home for g in season_games} | {g.away for g in season_games}
        # Over the summer: everyone drifts toward 1500; newcomers take the leavers' average.
        for team in previous & teams:
            ratings[team] = START + SEASON_CARRY * (ratings[team] - START)
        leavers = [START + SEASON_CARRY * (ratings[t] - START) for t in previous - teams]
        newcomer = sum(leavers) / len(leavers) if leavers else START
        for team in teams - previous:
            ratings[team] = newcomer if previous else START

        start_day = season_games[0].day
        for team in sorted(teams):
            add(year, start_day, team)
        for g in season_games:
            ratings[g.home], ratings[g.away] = update(ratings[g.home], ratings[g.away], g.home_goals, g.away_goals)
            add(year, g.day, g.home)
            add(year, g.day, g.away)
        seasons.append(EloSeason(year, start_day, season_games[-1].day))
        previous = teams
    return points, seasons
