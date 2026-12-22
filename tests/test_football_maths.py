"""What must hold for any results at all, not just the ones in the fixtures: the Elo maths and the league table.

Hypothesis makes up the games for the Elo tests and shrinks a failure to the smallest one it can find.
The table is SQL, and a build takes seconds, so that test makes up many seasons and builds them once.
"""

import json
import random
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path

import duckdb
import pytest
from hypothesis import given
from hypothesis import strategies as st

from football.elo import EloGame, expected_score, rate, update
from football.team_keys import team_key
from football.testing import api_page, build_marts

ratings = st.floats(min_value=500, max_value=2500)
goals = st.integers(min_value=0, max_value=15)


@given(ratings, ratings)
def test_the_two_expected_scores_share_one_point(a, b):
    assert 0 < expected_score(a, b) < 1
    assert expected_score(a, b) + expected_score(b, a) == pytest.approx(1)


@given(ratings, ratings, goals, goals)
def test_a_game_moves_points_between_the_teams_and_makes_none(home, away, home_goals, away_goals):
    new_home, new_away = update(home, away, home_goals, away_goals)
    assert new_home + new_away == pytest.approx(home + away)
    if home_goals > away_goals:
        assert new_home > home
    if home_goals < away_goals:
        assert new_home < home


@given(ratings, ratings, goals, st.integers(min_value=1, max_value=10))
def test_a_bigger_win_is_worth_more(home, away, away_goals, margin):
    smaller, _ = update(home, away, away_goals + margin, away_goals)
    bigger, _ = update(home, away, away_goals + margin + 1, away_goals)
    assert bigger > smaller


@st.composite
def league_histories(draw: st.DrawFn) -> list[EloGame]:
    """Up to four seasons of one league, in date order, with teams coming and going between them."""
    games: list[EloGame] = []
    for season in range(2020, 2020 + draw(st.integers(1, 4))):
        day = (season - 1970) * 365
        teams = draw(st.lists(st.integers(1, 12), min_size=2, max_size=8, unique=True))
        for _ in range(draw(st.integers(1, 12))):
            home, away = draw(st.permutations(teams))[:2]
            day += draw(st.integers(0, 7))
            games.append(EloGame(season, day, len(games) + 1, home, away, draw(goals), draw(goals)))
    return games


@given(league_histories())
def test_a_leagues_history_has_every_point_once_and_in_order(games):
    points, seasons = rate(games)
    team_seasons = {(g.season, team) for g in games for team in (g.home, g.away)}
    assert len(points) == len(team_seasons) + 2 * len(games)  # a start for each team, then both sides of each game
    assert [s.season for s in seasons] == sorted({g.season for g in games})
    for team in {team for _, team in team_seasons}:
        series = [p for p in points if p.team == team]
        assert [p.seq for p in series] == list(range(len(series)))
        assert [(p.season, p.day) for p in series] == sorted((p.season, p.day) for p in series)


@given(league_histories())
def test_a_season_ends_with_the_ratings_total_it_started_with(games):
    points, seasons = rate(games)
    for season in seasons:
        start: dict[int, int] = {}
        end: dict[int, int] = {}
        for p in points:
            if p.season == season.season:
                start.setdefault(p.team, p.rating)
                end[p.team] = p.rating
        # The points hold whole numbers, so each can be half a point out at either end.
        assert abs(sum(end.values()) - sum(start.values())) <= len(start)


@given(st.text(), st.integers(min_value=1))
def test_a_made_up_team_key_never_clashes_with_a_real_id(name, team_id):
    assert team_key(None, name) < 0
    assert team_key(None, name) == team_key(None, name)
    assert team_key(team_id, name) == team_id


def _made_up_season(rng: random.Random, league: int) -> tuple[dict, list[tuple[int, int, int, int]]]:
    """A page of fixtures, some not played, and the played ones as (home, away, home goals, away goals)."""
    teams = [league * 100 + n for n in range(rng.randint(2, 7))]
    rows, played = [], []
    kick_off = datetime(2024, 8, 10, 14, tzinfo=UTC)
    pairs = [(h, a) for h in teams for a in teams if h != a]
    rng.shuffle(pairs)
    for n, (home, away) in enumerate(pairs):
        done = n < 2 or rng.random() < 0.8
        score = (rng.choice([0, 0, 1, 1, 2, 3, 7]), rng.choice([0, 0, 1, 1, 2, 4])) if done else (None, None)
        rows.append(
            {
                "fixture_id": league * 1000 + n,
                "date": kick_off + timedelta(days=n // 3 * 7),
                "status_short": "FT" if done else "NS",
                "league_round": f"Regular Season - {n // 3 + 1}",
                "home_team_id": home,
                "home_team_name": f"Team {home}",
                "away_team_id": away,
                "away_team_name": f"Team {away}",
                "goals_home": score[0],
                "goals_away": score[1],
            }
        )
        if done:
            played.append((home, away, *score))
    return api_page(league, 2024, rows), played


def _table(played: list[tuple[int, int, int, int]], view: str) -> dict[int, tuple[int, ...]]:
    """The table worked out the plain way: {team: (played, won, drawn, lost, for, against, points)}."""
    totals: dict[int, Counter[str]] = {}
    for home, away, hg, ag in played:
        for team, scored, conceded, side in ((home, hg, ag, "home"), (away, ag, hg, "away")):
            row = totals.setdefault(team, Counter())
            if view in ("overall", side):
                result = "w" if scored > conceded else "d" if scored == conceded else "l"
                row.update({"p": 1, result: 1, "gf": scored, "ga": conceded})
    return {t: (r["p"], r["w"], r["d"], r["l"], r["gf"], r["ga"], 3 * r["w"] + r["d"]) for t, r in totals.items()}


def test_the_league_table_adds_up_for_any_results(tmp_path: Path):
    rng = random.Random(20)
    seasons = {league: _made_up_season(rng, league) for league in range(900, 910)}
    db = build_marts(tmp_path, {(league, 2024): page for league, (page, _) in seasons.items()})
    with duckdb.connect(str(db), read_only=True) as con:
        rows = con.execute(
            "select league, k, view, team_key, pos, p, w, d, l, gf, ga, gd, pts, form "
            "from main.fct_standings_by_round order by league, k, view, pos"
        ).fetchall()

    tables: dict[tuple[int, int, str], list[tuple]] = {}
    for league, k, view, *row in rows:
        tables.setdefault((league, k, view), []).append(tuple(row))
    last = {league: max(k for lg, k, _ in tables if lg == league) for league in seasons}

    for (league, k, view), table in tables.items():
        order = [(-pts, -gd, -gf) for _, _, _, _, _, _, gf, _, gd, pts, _ in table]
        assert order == sorted(order), (league, k, view)
        for _, _, p, w, d, lost, gf, ga, gd, pts, form in table:
            assert (p, gd, pts) == (w + d + lost, gf - ga, 3 * w + d)
            assert len(json.loads(form)) == min(p, 5)
        if view == "overall":  # every game is in it twice, once for each side
            assert sum(r[6] for r in table) == sum(r[7] for r in table)
            assert sum(r[3] for r in table) == sum(r[5] for r in table)

    for league, (_, played) in seasons.items():
        for view in ("overall", "home", "away"):
            got = {r[0]: (*r[2:8], r[9]) for r in tables[league, last[league], view]}
            want = _table(played, view)
            nothing = (0,) * 7  # a team with no game played yet is still in the table
            assert got == {team: want.get(team, nothing) for team in got}, (league, view)
            assert set(want) <= set(got)
