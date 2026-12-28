"""football.elo: the Elo maths (ported from the retired data/elo.py, whose numbers are frozen below)."""

import json
import random
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from football.elo import EloGame, rate, rate_together

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "marts"
EPOCH = date(1970, 1, 1)


# Expected values below were computed once with the retired data/elo.py (the Django-side Elo that this
# module replaced) and are frozen here as {team: (points in series, final rating, sum of ratings)}.
FIXTURE_EXPECTED = {
    ("league39_six_teams",): {
        1: (6, 1506, 9007),
        2: (6, 1518, 9044),
        3: (6, 1499, 8967),
        4: (6, 1497, 8976),
        5: (6, 1517, 9053),
        6: (6, 1463, 8881),
    },
    ("league998_ten_teams",): {
        1: (10, 1522, 15065),
        2: (10, 1511, 15034),
        3: (10, 1530, 15167),
        4: (10, 1489, 14804),
        5: (10, 1510, 15059),
        6: (10, 1514, 15007),
        7: (10, 1472, 14764),
        8: (10, 1507, 15043),
        9: (10, 1513, 15054),
        10: (10, 1433, 14626),
    },
    ("league39_six_teams", "league997_six_teams"): {
        1: (11, 1511, 16522),
        2: (11, 1533, 16645),
        3: (11, 1498, 16373),
        4: (11, 1495, 16417),
        5: (11, 1530, 16680),
        6: (11, 1434, 16091),
    },
}
# random.Random(7), ten seasons of eight teams drawn from 1..29 (see the test below).
RANDOM_EXPECTED = {
    1: (63, 1474, 95962), 2: (84, 1458, 125325), 3: (105, 1510, 159431), 4: (63, 1532, 94603),
    5: (84, 1449, 126412), 6: (42, 1569, 63605), 7: (84, 1504, 127018), 8: (21, 1463, 30689),
    9: (63, 1467, 93989), 11: (84, 1521, 125951), 12: (84, 1550, 125615), 13: (63, 1503, 91849),
    14: (84, 1500, 124854), 15: (42, 1453, 61228), 16: (42, 1415, 61457), 17: (84, 1563, 126197),
    18: (42, 1490, 63227), 19: (84, 1478, 127348), 20: (42, 1440, 62016), 21: (84, 1495, 127038),
    22: (63, 1529, 95343), 23: (21, 1517, 32107), 24: (21, 1463, 30608), 25: (21, 1438, 31599),
    26: (42, 1434, 62919), 27: (105, 1473, 158819), 28: (21, 1592, 32153), 29: (42, 1483, 62648),
}  # fmt: skip


def _summary(points) -> dict[int, tuple[int, int, int]]:
    return {team: (len(s), s[-1][2], sum(p[2] for p in s)) for team, s in sorted(_series_of(points).items())}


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
    exact = 1500 + 20 * 1.75 * (1 - 1 / (1 + 10 ** (-60 / 400)))
    assert after_first == round(exact)
    assert start_second == round(1500 + 0.8 * (exact - 1500))


def test_a_newcomer_starts_at_the_leavers_carried_average():
    games = [EloGame(2024, 10, 1, 1, 2, 2, 0), EloGame(2025, 400, 2, 3, 4, 0, 0)]
    points, _ = rate(games)
    delta = 20 * 1.5 * (1 - 1 / (1 + 10 ** (-60 / 400)))
    one, two = 1500 + delta, 1500 - delta
    average = (1500 + 0.8 * (one - 1500) + 1500 + 0.8 * (two - 1500)) / 2
    starts = {p.team: p.rating for p in points if p.season == 2025 and p.seq == 0 if p.team in (3, 4)}
    assert starts == {3: round(average), 4: round(average)}


def test_matches_legacy_elo_on_the_fixtures():
    for names, expected in FIXTURE_EXPECTED.items():
        games = _fixture_games(*names)
        assert games
        points, _ = rate(games)
        assert _summary(points) == expected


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
    assert _summary(points) == RANDOM_EXPECTED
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


TOP, BELOW = 39, 40
START_AT = {TOP: 1500, BELOW: 1275}


def game(season, day, home, away, home_goals, away_goals) -> EloGame:
    return EloGame(season, day, day, home, away, home_goals, away_goals)


def opening(result, league, team, season) -> int:
    """The club's first rating of that season in that league."""
    points, _ = result[league]
    return next(p.rating for p in points if (p.team, p.season) == (team, season))


def near(rating):
    return pytest.approx(rating, abs=1)  # ratings are published whole


LEAGUES = {
    TOP: [game(2010, 1, 1, 2, 3, 0), game(2011, 400, 1, 3, 1, 1), game(2012, 800, 1, 4, 2, 0)],
    BELOW: [game(2011, 390, 2, 4, 0, 2), game(2012, 790, 2, 5, 1, 0), game(2013, 1200, 3, 5, 1, 0)],
}


def test_a_club_keeps_its_rating_when_it_changes_league():
    result = rate_together(LEAGUES, START_AT)
    last = {(lg, p.team, p.season): p.rating for lg, (points, _) in result.items() for p in points}
    assert opening(result, TOP, 1, 2010) == opening(result, TOP, 2, 2010) == 1500  # the first season of all
    assert opening(result, BELOW, 2, 2011) == near(1275 + 0.8 * (last[TOP, 2, 2010] - 1275))  # went down
    assert opening(result, TOP, 4, 2012) == near(1500 + 0.8 * (last[BELOW, 4, 2011] - 1500))  # went up
    assert opening(result, BELOW, 4, 2011) == opening(result, BELOW, 5, 2012) == 1275  # new to both
    assert opening(result, TOP, 3, 2011) == 1275  # new to both, and joins the top one
    assert opening(result, BELOW, 3, 2013) == 1275  # a season in neither


def test_each_league_has_its_own_series_and_season_dates():
    result = rate_together(LEAGUES, START_AT)
    assert [p.seq for p in result[BELOW][0] if p.team == 2] == [0, 1, 2, 3]
    assert [(s.season, s.start_day, s.end_day) for s in result[TOP][1]] == [
        (2010, 1, 1),
        (2011, 400, 400),
        (2012, 800, 800),
    ]


def test_in_the_first_season_of_all_each_league_has_its_own_start():
    result = rate_together({TOP: [game(2010, 1, 1, 2, 1, 1)], BELOW: [game(2010, 1, 3, 4, 1, 1)]}, START_AT)
    assert opening(result, TOP, 1, 2010) == 1500
    assert opening(result, BELOW, 3, 2010) == 1275
