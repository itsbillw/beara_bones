"""Test support: build a DuckDB warehouse with the dbt marts from hand-made fixture pages, and publish it.

Lives in the package, not tests/, so the Django tests can use it too. The page builders (api_item,
api_page) live in football.api_pages, for the demo seed; they are re-exported here for the tests.
"""

import shutil
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from unittest.mock import patch

import psycopg

from football.api_pages import api_item, api_page
from football.gates import CURRENT_SELECT, DBT_PROJECT_DIR, run_dbt
from football.raw_store import make_pull_id
from football.serving import publish_marts
from football.warehouse import load_pull, record_outcome

__all__ = [
    "PULLED_AT",
    "MARTS_SELECT",
    "FIXED_LISTS",
    "api_item",
    "api_page",
    "build_marts",
    "league_rows",
    "story_pages",
    "publish_pages",
    "drop_serving",
]

PULLED_AT = datetime(2025, 8, 18, 6, 0, tzinfo=UTC)
MARTS_SELECT = f"+{CURRENT_SELECT}"  # plus the staging models they read

# The hand-kept lists as they stay for the tests, for `lists` below. A test that pins what is published uses these, or
# a list of its own, because a new line in a real list must never need a test changed. No notes and no points.
FIXED_LISTS = {
    "table_places": """league,season_from,season_to,pos_from,pos_to,label,kind
39,,,1,4,Champions League,ucl
39,,,5,5,Europa League,uel
39,,,18,20,Relegation,rel
40,,,1,2,Automatic promotion,ucl
40,,2025,3,6,Promotion play-offs,uel
40,2026,,3,8,Promotion play-offs,uel
40,,,22,24,Relegation,rel
78,,,1,4,Champions League,ucl
78,,,5,5,Europa League,uel
78,,,16,16,Relegation play-off,playoff
78,,,17,18,Relegation,rel
""",
    "league_ladder": "league,league_above,clubs_up,rating_gap\n40,39,3,225\n",
    "league_notes": "league,season,kind,note,source\n",
    "points_deductions": "league,season,team_id,name,points,applies_from,reason,source\n",
    "team_codes": "team_id,name,code\n82,Montpellier,MTP\n1356,Blackpool,BPL\n",
}

PagesByLeagueSeason = Mapping[tuple[int, int], dict[str, Any] | list[dict[str, Any]]]


def _project_with(tmp_path: Path, lists: Mapping[str, str]) -> Path:
    """A copy of the dbt project under `tmp_path`, with these hand-kept lists (name: CSV text) in place of its own."""
    project = tmp_path / "data_modelling"
    shutil.copytree(DBT_PROJECT_DIR, project, ignore=shutil.ignore_patterns("target", "logs", "__pycache__"))
    for name, text in lists.items():
        path = project / "seeds" / f"{name}.csv"
        assert path.exists(), f"no hand-kept list called {name}"
        path.write_text(text)
    return project


@contextmanager
def _lists_in_place(tmp_path: Path, lists: Mapping[str, str] | None) -> Iterator[None]:
    """Point dbt at the project with `lists` for every run made inside: the build's, and the publish's."""
    project = _project_with(tmp_path, lists) if lists else DBT_PROJECT_DIR
    with patch("football.gates.DBT_PROJECT_DIR", project):
        yield


def _build(tmp_path: Path, pages_by_league_season: PagesByLeagueSeason, pulled_at: datetime) -> Path:
    db = tmp_path / "football.duckdb"
    for (league, season), pages in pages_by_league_season.items():
        pull_id = make_pull_id(league, season, pulled_at)
        failures = load_pull(db, pull_id, league, season, pulled_at, [pages] if isinstance(pages, dict) else pages)
        assert failures == [], failures
        record_outcome(db, pull_id, "passed")
    failures = run_dbt(db, None, select=MARTS_SELECT)
    assert failures == [], failures
    return db


def build_marts(
    tmp_path: Path,
    pages_by_league_season: PagesByLeagueSeason,
    *,
    pulled_at: datetime = PULLED_AT,
    lists: Mapping[str, str] | None = None,
) -> Path:
    """Load each (league, season)'s page(s) as a pull passed at `pulled_at`, build the marts, return the DuckDB path.

    `lists` replaces hand-kept lists by name with made-up CSV text, so that a test doesn't depend on the real ones.
    Publishing runs dbt again, on the real lists: to publish made-up ones, use publish_pages."""
    with _lists_in_place(tmp_path, lists):
        return _build(tmp_path, pages_by_league_season, pulled_at)


def publish_pages(
    tmp_path: Path,
    pages_by_league_season: PagesByLeagueSeason,
    conninfo: str,
    *,
    run_id: str,
    pulled_at: datetime = PULLED_AT,
    lists: Mapping[str, str] | None = None,
) -> Path:
    """Build the marts as build_marts does, then publish them into `conninfo`'s serving schema, on the same
    `lists`. Returns the DuckDB path."""
    with _lists_in_place(tmp_path, lists):
        db = _build(tmp_path, pages_by_league_season, pulled_at)
        result = publish_marts(db, conninfo, run_id=run_id)
    assert result.published, result.failures
    return db


def drop_serving(conninfo: str) -> None:
    """Remove the serving schema and its publish log: as a database that has never been published to."""
    with psycopg.connect(conninfo) as conn:
        conn.execute("DROP SCHEMA IF EXISTS serving CASCADE")


def _fixture(
    fixture_id: int,
    when: datetime | None,
    round_name: str,
    teams: Mapping[int, str],
    home: int,
    away: int,
    league_name: str,
    *,
    status: str = "NS",
    score: tuple[int, int] | None = None,
    half_time: tuple[int, int] | None = None,
) -> dict[str, Any]:
    """One fixtures-table row of the made-up story."""
    row: dict[str, Any] = {"fixture_id": fixture_id, "date": when, "league_round": round_name, "status_short": status}
    row |= {"league_name": league_name, "venue_name": f"{teams[home]} Ground"}
    row |= {"home_team_id": home, "home_team_name": teams[home]}
    row |= {"away_team_id": away, "away_team_name": teams[away]}
    if score is not None:
        row["goals_home"], row["goals_away"] = score
    if half_time is not None:
        row["halftime_home"], row["halftime_away"] = half_time
    return row


def _round_robin(clubs: list[int]) -> list[list[tuple[int, int]]]:
    """The (home, away) pairs of each matchweek of a double round robin, for an even number of clubs."""
    order = list(clubs)
    half = len(order) // 2
    first_half = []
    for week in range(len(order) - 1):
        pairs = [(order[i], order[-1 - i]) for i in range(half)]
        first_half.append(pairs if week % 2 == 0 else [(away, home) for home, away in pairs])
        order.insert(1, order.pop())  # the first club stays put and the rest move round
    return first_half + [[(away, home) for home, away in pairs] for pairs in first_half]


def league_rows(
    teams: Mapping[int, str], *, first: datetime, now: datetime, league_name: str, first_id: int
) -> list[dict[str, Any]]:
    """A double round robin, one matchweek a week from `first`, the last game of each a day later.

    A game kicked off before `now` is full time, 2-0 to the lower team id (1-0 at half time)."""
    rows: list[dict[str, Any]] = []
    for week, pairs in enumerate(_round_robin(list(teams))):
        for game, (home, away) in enumerate(pairs):
            when = first + timedelta(weeks=week, days=1 if game == len(pairs) - 1 else 0)
            row = _fixture(
                first_id + len(rows),
                when,
                f"Regular Season - {week + 1}",
                teams,
                home,
                away,
                league_name,
            )
            if when < now:
                _finish(row)
            rows.append(row)
    return rows


def _finish(row: dict[str, Any]) -> None:
    """Full time, as the story scores it: the lower team id wins 2-0, 1-0 at half time."""
    home_wins = row["home_team_id"] < row["away_team_id"]
    row["status_short"] = "FT"
    row["goals_home"], row["goals_away"] = (2, 0) if home_wins else (0, 2)
    row["halftime_home"], row["halftime_away"] = (1, 0) if home_wins else (0, 1)


_CLUBS = {
    1: "Arsenal", 2: "Brighton & Hove Albion", 3: "Chelsea", 4: "Everton", 5: "Fulham", 6: "Leicester",
    7: "Ipswich", 8: "Southampton", 11: "Leeds", 12: "Burnley", 13: "Sunderland", 14: "Bristol City",
    15: "Sheffield Utd", 16: "Coventry", 17: "Millwall", 18: "Luton", 19: "Plymouth", 20: "Cardiff",
    21: "Wrexham", 22: "Birmingham", 23: "Wycombe", 31: "Bayern München", 32: "Borussia Dortmund",
    33: "VfB Stuttgart", 34: "Hertha BSC", 35: "Hamburger SV", 36: "Heidenheim", 41: "Real Madrid", 42: "Inter",
}  # fmt: skip


def story_pages(now: datetime) -> dict[tuple[int, int], dict[str, Any]]:
    """A made-up story of eight league-seasons as seen at `now`, for the fixtures card's tests.

    Publish it with pulled_at=now. It holds finished seasons with and without play-offs, two seasons in
    play, one barely loaded and a cup.
    """

    def clubs(*ids: int) -> dict[int, str]:
        return {i: _CLUBS[i] for i in ids}

    def season(league: int, year: int, ids: tuple[int, ...], first: datetime, league_name: str) -> list[dict[str, Any]]:
        return league_rows(
            clubs(*ids), first=first, now=now, league_name=league_name, first_id=(league * 10000 + year) * 1000
        )

    def add_game(
        rows: list[dict[str, Any]], when: datetime, round_name: str, home: int, away: int, **result: Any
    ) -> None:
        rows.append(
            _fixture(
                rows[-1]["fixture_id"] + 1,
                when,
                round_name,
                _CLUBS,
                home,
                away,
                rows[-1]["league_name"],
                **result,
            )
        )

    year_ago = now - timedelta(weeks=52)
    week = timedelta(weeks=1)

    top_2024 = season(39, 2024, (1, 2, 3, 4, 5, 6, 7, 8), year_ago, "Premier League")

    # A finished Championship season with play-offs.
    second_2024 = season(40, 2024, tuple(range(11, 21)), year_ago, "Championship")
    last = year_ago + 17 * week
    for when, round_name, home, away in (
        (last + 2 * week, "Semi-finals", 16, 13),
        (last + 2 * week, "Semi-finals", 15, 14),
        (last + 3 * week, "Semi-finals", 13, 16),
        (last + 3 * week, "Semi-finals", 14, 15),
    ):
        add_game(second_2024, when, round_name, home, away)
        _finish(second_2024[-1])
    add_game(second_2024, last + 4 * week, "Final", 13, 14, status="PEN", score=(1, 1), half_time=(0, 0))

    # A Premier League season in play, with each way a game can leave its matchweek.
    top_first = now - timedelta(weeks=6, hours=4)
    top_2025 = season(39, 2025, (1, 2, 3, 4, 5, 11, 12, 13), top_first, "Premier League")

    def first_game(matchweek: int) -> dict[str, Any]:
        return next(r for r in top_2025 if r["league_round"] == f"Regular Season - {matchweek}")

    def unplayed(matchweek: int, status: str, score: tuple[int, int] | None = None) -> None:
        row = first_game(matchweek)
        for name in ("goals_home", "goals_away", "halftime_home", "halftime_away"):
            row.pop(name, None)
        row["status_short"] = status
        if score is not None:
            row["goals_home"], row["goals_away"] = score

    unplayed(3, "NS")  # no result long after kick-off
    unplayed(4, "SUSP", (1, 0))
    unplayed(5, "NS")
    first_game(5)["date"] = now + timedelta(hours=2)  # moved: still to come
    unplayed(9, "PST")
    unplayed(10, "TBD")
    early = first_game(12)
    early["date"] = now - timedelta(days=8)
    _finish(early)

    second_2025 = season(
        40, 2025, (14, 15, 16, 17, 6, 7, 8, 21, 22, 23), now - timedelta(weeks=6, days=3), "Championship"
    )
    next(r for r in second_2025 if r["league_round"] == "Regular Season - 18")["date"] = None

    # A finished Bundesliga season with a two-legged game against a club from below.
    german_first = now - timedelta(weeks=104)
    german_2023 = season(78, 2023, (31, 32, 33, 34), german_first, "Bundesliga")
    last = german_first + 5 * week
    add_game(german_2023, last + 2 * week, "Relegation Round", 35, 33, status="FT", score=(3, 0), half_time=(1, 0))
    add_game(german_2023, last + 3 * week, "Relegation Round", 33, 35, status="FT", score=(1, 1), half_time=(0, 0))

    german_2024 = season(78, 2024, (31, 32, 35, 36), year_ago, "Bundesliga")
    german_2025 = season(78, 2025, (31, 32), now + 4 * week, "Bundesliga")[:1]  # only half loaded

    # A cup: no matchweeks, so no card.
    cup: list[dict[str, Any]] = []
    for n, (home, away) in enumerate(((41, 42), (42, 41))):
        when = now - (3 - n) * week
        cup.append(_fixture(20000 + n, when, "Round of 16", _CLUBS, home, away, "UEFA Champions League"))
        _finish(cup[-1])

    seasons = {
        (39, 2024): top_2024,
        (39, 2025): top_2025,
        (40, 2024): second_2024,
        (40, 2025): second_2025,
        (78, 2023): german_2023,
        (78, 2024): german_2024,
        (78, 2025): german_2025,
        (2, 2025): cup,
    }
    return {(league, year): api_page(league, year, rows) for (league, year), rows in seasons.items()}
