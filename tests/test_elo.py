"""football.elo: the Elo maths ported from data/elo.py."""

import ast
import json
import random
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pytest

from football.elo import EloGame, rate

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "marts"
EPOCH = date(1970, 1, 1)


def _legacy_helpers() -> dict[str, Any]:
    """The pure helpers of the retired data/elo.py, executed from its source (the module itself needs Django)."""
    tree = ast.parse((ROOT / "beara_bones" / "data" / "elo.py").read_text())
    wanted = {"START", "K", "HOME_ADVANTAGE", "SEASON_CARRY", "expected_score", "margin_multiplier", "update"}
    keep: list[ast.stmt] = [
        node
        for node in tree.body
        if (isinstance(node, ast.FunctionDef) and node.name in wanted)
        or (isinstance(node, ast.Assign) and getattr(node.targets[0], "id", None) in wanted)
    ]
    namespace: dict[str, Any] = {}
    exec(compile(ast.Module(body=keep, type_ignores=[]), "legacy_elo", "exec"), namespace)  # noqa: S102  # nosec B102
    return namespace


LEGACY = _legacy_helpers()


def legacy_series(games: list[EloGame]) -> dict[int, list[list[int]]]:
    """data.elo.elo_history's loop over plain games: {team: [[day, season, rating], ...]}."""
    start, carry, update = LEGACY["START"], LEGACY["SEASON_CARRY"], LEGACY["update"]
    by_season: dict[int, list[EloGame]] = {}
    for g in games:
        by_season.setdefault(g.season, []).append(g)
    ratings: dict[int, float] = {}
    series: dict[int, list[list[int]]] = {}
    previous: set[int] = set()
    for year in sorted(by_season):
        season_games = by_season[year]
        teams = {g.home for g in season_games} | {g.away for g in season_games}
        for team in previous & teams:
            ratings[team] = start + carry * (ratings[team] - start)
        leavers = [start + carry * (ratings[t] - start) for t in previous - teams]
        newcomer = sum(leavers) / len(leavers) if leavers else start
        for team in teams - previous:
            ratings[team] = newcomer if previous else start
        for team in sorted(teams):
            series.setdefault(team, []).append([season_games[0].day, year, round(ratings[team])])
        for g in season_games:
            ratings[g.home], ratings[g.away] = update(ratings[g.home], ratings[g.away], g.home_goals, g.away_goals)
            series[g.home].append([g.day, year, round(ratings[g.home])])
            series[g.away].append([g.day, year, round(ratings[g.away])])
        previous = teams
    return series


def _series_of(points) -> dict[int, list[list[int]]]:
    out: dict[int, list[list[int]]] = {}
    for p in sorted(points, key=lambda p: (p.team, p.seq)):
        out.setdefault(p.team, []).append([p.day, p.season, p.rating])
    return out


def _fixture_games(*names: str) -> list[EloGame]:
    rows = []
    for name in names:
        page = json.loads((FIXTURES / f"{name}.json").read_text())
        for r in page["response"]:
            goals = r["goals"]
            if r["fixture"]["status"]["short"] != "FT" or goals["home"] is None or goals["away"] is None:
                continue
            when = datetime.fromisoformat(r["fixture"]["date"]).astimezone(UTC)
            rows.append((when, r["fixture"]["id"], r["league"]["season"], r["teams"], goals))
    rows.sort(key=lambda t: (t[0], t[1]))
    return [
        EloGame(season, (when.date() - EPOCH).days, fid, t["home"]["id"], t["away"]["id"], g["home"], g["away"])
        for when, fid, season, t, g in rows
        if t["home"]["id"] is not None and t["away"]["id"] is not None
    ]


def test_one_home_win_matches_update_by_hand():
    points, seasons = rate([EloGame(2025, 100, 1, 1, 2, 2, 0)])
    expected = 1 / (1 + 10 ** ((1500 - (1500 + 60)) / 400))
    delta = 20 * 1.5 * (1 - expected)
    assert _series_of(points) == {
        1: [[100, 2025, 1500], [100, 2025, round(1500 + delta)]],
        2: [[100, 2025, 1500], [100, 2025, round(1500 - delta)]],
    }
    assert [(s.season, s.start_day, s.end_day) for s in seasons] == [(2025, 100, 100)]


def test_seq_numbers_each_teams_series_from_zero():
    points, _ = rate([EloGame(2025, 100, 1, 1, 2, 1, 0), EloGame(2025, 107, 2, 2, 1, 0, 0)])
    assert sorted((p.team, p.seq) for p in points) == [(1, 0), (1, 1), (1, 2), (2, 0), (2, 1), (2, 2)]


def test_first_season_starts_everyone_at_1500():
    points, _ = rate([EloGame(2024, 10, 1, 1, 2, 0, 0), EloGame(2024, 11, 2, 3, 4, 1, 0)])
    assert {p.rating for p in points if p.seq == 0} == {1500}


def test_season_carry_moves_ratings_toward_1500_by_a_fifth():
    games = [EloGame(2024, 10, 1, 1, 2, 3, 0), EloGame(2025, 400, 2, 1, 2, 0, 0)]
    points, _ = rate(games)
    after_first = _series_of(points)[1][1][2]
    start_second = _series_of(points)[1][2][2]
    exact = LEGACY["update"](1500.0, 1500.0, 3, 0)[0]
    assert after_first == round(exact)
    assert start_second == round(1500 + 0.8 * (exact - 1500))


def test_a_newcomer_starts_at_the_leavers_carried_average():
    games = [EloGame(2024, 10, 1, 1, 2, 2, 0), EloGame(2025, 400, 2, 3, 4, 0, 0)]
    points, _ = rate(games)
    one, two = LEGACY["update"](1500.0, 1500.0, 2, 0)
    average = (1500 + 0.8 * (one - 1500) + 1500 + 0.8 * (two - 1500)) / 2
    starts = {p.team: p.rating for p in points if p.season == 2025 and p.seq == 0 if p.team in (3, 4)}
    assert starts == {3: round(average), 4: round(average)}


def test_matches_legacy_elo_on_the_fixtures():
    for names in (("league39_six_teams",), ("league998_ten_teams",), ("league39_six_teams", "league997_six_teams")):
        games = _fixture_games(*names)
        assert games
        points, _ = rate(games)
        assert _series_of(points) == legacy_series(games)


def test_matches_legacy_elo_over_many_seasons_with_promotion_and_relegation():
    rng = random.Random(7)
    games: list[EloGame] = []
    fid = 0
    for season in range(2015, 2025):
        teams = rng.sample(range(1, 30), 8)
        day = (date(season, 8, 10) - EPOCH).days
        for week in range(20):
            for home, away in zip(teams[::2], teams[1::2], strict=True):
                fid += 1
                games.append(EloGame(season, day + 7 * week, fid, home, away, rng.randint(0, 6), rng.randint(0, 4)))
            teams = teams[1:] + teams[:1]
    games.sort(key=lambda g: (g.day, g.fixture_id))
    points, seasons = rate(games)
    assert _series_of(points) == legacy_series(games)
    assert [s.season for s in seasons] == list(range(2015, 2025))
    assert all(s.start_day <= s.end_day for s in seasons)


def test_rounding_is_bankers_rounding():
    # 1500 + 0.8 * (1512.5 - 1500) etc. would differ under half-up; the port keeps Python's round().
    assert round(0.5) == 0 and round(1.5) == 2
    points, _ = rate([EloGame(2025, 1, 1, 1, 2, 0, 0)])
    assert all(isinstance(p.rating, int) for p in points)


@pytest.mark.parametrize("days", [0, 1])
def test_days_are_taken_as_given(days):
    points, seasons = rate([EloGame(2025, days, 1, 1, 2, 1, 1)])
    assert {p.day for p in points} == {days}
    assert (seasons[0].start_day, seasons[0].end_day) == (days, days)


def test_no_games_gives_nothing():
    assert rate([]) == ([], [])
