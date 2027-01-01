"""Helpers shared by the tests of the data app."""

import json
import os
import tempfile
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from io import StringIO
from pathlib import Path
from typing import Any
from unittest.mock import patch

from django.core.management import BaseCommand, CommandError, call_command
from django.test import SimpleTestCase

from data import publishing
from football.gates import GateFailure
from football.locking import LOCK_FILE_ENV, PipelineLock, get_pipeline_lock_file
from football.stages import Source
from football.testing import PULLED_AT


@contextmanager
def _pipeline_running(**info) -> Iterator[PipelineLock]:
    """Hold the pipeline lock, as a run in another process would.

    flock treats each open of the file as a separate holder, so the code under test is
    refused just as it would be by another process. The test settings keep the lock in a
    temp directory (beara_bones/settings/test.py), away from real runs.
    """
    with PipelineLock() as lock:
        if info:
            lock.update_info(**info)
        yield lock


def _row(fixture_id: int, **overrides) -> dict:
    """A fixtures-table row (every column, as read_under_test gives them) that passes the quality checks."""
    from football.fixtures_table import COLUMNS

    when = datetime(2025, 8, 16, 15, tzinfo=UTC)
    row: dict[str, Any] = dict.fromkeys(COLUMNS)
    row.update(
        fixture_id=fixture_id,
        date=when,
        timestamp=int(when.timestamp()),
        league_id=39,
        league_season=2025,
        league_round="Regular Season - 1",
        home_team_name="Arsenal",
        away_team_name="Chelsea",
    )
    row.update(overrides)
    return row


def _publish(
    cls: Any,
    pages: dict[tuple[int, int], dict | list[dict]],
    *,
    run_id: str,
    pulled_at: datetime = PULLED_AT,
    lists: Mapping[str, str] | None = None,
) -> Path:
    """Build the marts from `pages` (pulled at `pulled_at`) and publish them into the test database's serving
    schema, where they stay until the next publish (the serving tables are the pipeline's, outside the test
    transaction). Returns the DuckDB path, in a temp directory removed after the class. `lists` replaces hand-kept
    lists, as in football.testing.build_marts."""
    import shutil

    from data.publishing import serving_conninfo
    from football.testing import publish_pages

    tmp = Path(tempfile.mkdtemp())
    cls.addClassCleanup(shutil.rmtree, tmp, ignore_errors=True)
    return publish_pages(tmp, pages, serving_conninfo(), run_id=run_id, pulled_at=pulled_at, lists=lists)


def leave_a_game(page: dict[str, Any], status: str, date: str | None) -> None:
    """Take the result off a season's last league game, and give it this status and kick-off."""
    game = [item for item in page["response"] if item["league"]["round"].startswith("Regular")][-1]
    game["fixture"].update(date=date, timestamp=None, status={"short": status, "long": status})
    game["goals"] = {"home": None, "away": None}
    game["score"]["halftime"] = {"home": None, "away": None}


def _unpublish() -> None:
    """Drop the serving schema: the test database as before any publish."""
    from data.publishing import serving_conninfo
    from football.testing import drop_serving

    drop_serving(serving_conninfo())


def _page(league: int, season: int, rows: list[dict]) -> dict:
    from football.testing import api_page

    return api_page(league, season, rows)


def _stage_result(
    *failures: str, league: int = 39, season: int = 2025, rows_under_test: list | None = None, empty: bool = False
):
    """A StageResult whose failures are 'tool: check: detail' strings."""
    from football.stages import StageResult

    parsed = [GateFailure(*text.split(": ", 2)) for text in failures]
    return StageResult(
        league,
        season,
        Source.API,
        rows=0 if empty else 1,
        loaded=not parsed and not empty,
        failures=parsed,
        rows_under_test=rows_under_test or [],
        empty=empty,
    )


def _gates_failed(*failures: str):
    from football.stages import GatesFailed

    return GatesFailed(_stage_result(*failures))


# The real publish, kept before the command tests' setUp replaces it, for the tests about what it does.
_REAL_PUBLISH = publishing.publish


def _published(failures=()):
    """A PublishResult for tests: published unless failures are given."""
    from football.serving import PublishResult

    return PublishResult(
        rows={"fct_matches": 3}, seconds=0.1, failures=list(failures), dbt_seconds=0.06, copy_seconds=0.04
    )


def _leave_lock_file_behind() -> None:
    """Put a lock file on disk with no run holding it, as a crashed run leaves."""
    path = get_pipeline_lock_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('{"total_pairs": 99}')


def _assert_refused_when_lock_moves_after_import(test: SimpleTestCase, command: BaseCommand) -> None:
    """``command`` is already imported; it must still take the lock at the path set now."""
    with tempfile.TemporaryDirectory() as tmp:
        moved = Path(tmp) / "moved.lock"
        with (
            patch.dict(os.environ, {LOCK_FILE_ENV: str(moved)}),
            PipelineLock(moved),
            test.assertRaises(CommandError),
        ):
            call_command(command, stdout=StringIO())


# --- The serving marts read back -------------------------------------------------------

MARTS_FIXTURES = Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "marts"


def _marts_page(name: str) -> dict:
    page: dict = json.loads((MARTS_FIXTURES / f"{name}.json").read_text())
    return page


def _earlier_season(page: dict, league: int, season: int, *, id_offset: int, rename: dict[int, int]) -> dict:
    """The page moved a year back into (league, season), with new fixture ids and some teams swapped for others."""
    from copy import deepcopy
    from datetime import datetime, timedelta

    moved = deepcopy(page)
    moved["parameters"] = {"league": str(league), "season": str(season)}
    for item in moved["response"]:
        item["fixture"]["id"] += id_offset
        when = datetime.fromisoformat(item["fixture"]["date"]) - timedelta(days=365)
        item["fixture"]["date"] = when.isoformat()
        item["fixture"]["timestamp"] = int(when.timestamp())
        item["league"].update(id=league, season=season)
        for side in ("home", "away"):
            team = item["teams"][side]
            if team["id"] in rename:
                team["id"] = rename[team["id"]]
                team["name"] = f"Team {team['id']}"
    return moved


# --- A season payload made up in memory -------------------------------------------------

_NOT_GIVEN: Any = object()
_KICK_OFF = datetime(2025, 8, 16, 14, tzinfo=UTC)


def made_up_season(
    points: dict[str, list[int]],
    *,
    rounds: list[int] | None = None,
    postponed: list[int] | None = None,
    open_round: int | None = None,
    final: bool = False,
    champion: str | None = None,
    facts: bool = True,
    card: bool = True,
    playoffs: bool = False,
    half_time: bool = False,
    starts: str | None = _NOT_GIVEN,
) -> dict[str, Any]:
    """A season payload (data/serving_payload.py) made up in memory, for tests that need no published figures.

    `points` is each club's total after each matchweek; clubs have ids 1, 2, 3... in that order. `rounds` are
    those matchweeks' numbers, `postponed` the numbers of matchweeks with no game played yet, and `open_round`
    the one the fixtures card opens on, which keeps a game to come. `champion` is a club's name. `facts=False`
    leaves out `table_facts` and `card=False` leaves out `fixtures`. Passing `starts` (a kick-off, or None for
    no date) gives a season with no game played.

    Each club's record is made to fit its points, not the scores of the games.
    """
    names = list(points)
    ids = list(range(1, len(names) + 1))
    started = starts is _NOT_GIVEN
    weeks = len(points[names[0]])
    numbers = rounds or list(range(1, weeks + 1))
    pairs = [(ids[i], ids[(i + 1) % len(ids)]) for i in range(0, len(ids), 2)]
    played = numbers if started else []

    def kick_off(number: int) -> str | None:
        if started:
            return (_KICK_OFF + timedelta(weeks=number - 1)).isoformat()
        if starts is None:
            return None
        return (datetime.fromisoformat(starts) + timedelta(weeks=number - numbers[0])).isoformat()

    def match(number: int, home: int, away: int, *, k: int | None, status: str) -> dict[str, Any]:
        score: tuple[int | None, int | None] = (None, None)
        if k is not None:
            gains = [points[names[c - 1]][k - 1] - (points[names[c - 1]][k - 2] if k > 1 else 0) for c in (home, away)]
            score = (int(gains[0] >= gains[1]), int(gains[1] >= gains[0]))
        halves = (0, 0) if half_time and k is not None else (None, None)
        return {
            "id": len(matches) + 1,
            "date": kick_off(number),
            "round": number,
            "home": home,
            "away": away,
            "hg": score[0],
            "ag": score[1],
            "hth": halves[0],
            "hta": halves[1],
            "state": "upcoming" if k is None else "played",
            "status": status,
            "venue": "",
            "k": k,
        }

    matches: list[dict[str, Any]] = []
    for number in sorted([*numbers, *(postponed or [])]):
        k = played.index(number) + 1 if number in played else None
        status = "FT" if k else "PST" if number in (postponed or []) else "NS"
        for home, away in pairs:
            matches.append(match(number, home, away, k=k, status=status))
        if k and number == open_round:
            matches.append(match(number, *pairs[0], k=None, status="NS"))

    snapshots: list[list[Any]] = [["Start", None, 0, "1970-01-01T00:00:00.000+00:00", 0]]
    for number in played:
        count = sum(m["state"] == "played" and m["round"] <= number for m in matches)
        cutoff = (_KICK_OFF + timedelta(weeks=number - 1, hours=8)).isoformat(timespec="milliseconds")
        snapshots.append([f"Matchweek {number}", f"MW{number}", number, cutoff, count])

    def record(club: int, k: int) -> list[Any]:
        """A table row for the club after k matchweeks: [team, p, w, d, l, gf, ga, pts, form]."""
        pts = points[names[club - 1]][k - 1] if k else 0
        won, drawn = divmod(max(pts, 0), 3)
        games = max(k, won + drawn)
        form = [i for i, m in enumerate(matches) if m["k"] and m["k"] <= k and club in (m["home"], m["away"])]
        return [club, games, won, drawn, games - won - drawn, won, games - won - drawn, pts, form[-5:]]

    tables = [
        sorted((record(club, k) for club in ids), key=lambda row: (-row[7], row[0])) for k in range(len(snapshots))
    ]
    series: list[list[Any]] = []
    for club in ids:
        places = [[row[0] for row in table].index(club) + 1 for table in tables]
        rows = [record(club, k) for k in range(len(snapshots))]
        series.append([club, [None, *places[1:]], [row[7] for row in rows], [row[5] - row[6] for row in rows]])

    team_stats = []
    for club in ids:
        _, games, won, drawn, lost, goals_for, goals_against, pts, _ = tables[-1][
            [row[0] for row in tables[-1]].index(club)
        ]
        ppg = round(pts / games, 2) if games else 0.0
        team_stats.append([club, games, ppg, ppg, ppg, ppg, 0, 0, goals_for, goals_against, won, won + drawn, None,
                           None, None])  # fmt: skip

    fixtures = None
    if card:
        play_off = {"id": 10_000, "date": kick_off(numbers[-1] + 1), "name": "Semi-finals", "leg": 1, "home": 1,
                    "away": 2, "hg": None, "ag": None, "hth": None, "hta": None, "state": "upcoming", "status": "NS",
                    "venue": ""}  # fmt: skip
        fixtures = {
            "open": open_round or numbers[-1 if started else 0],
            "results": played[-1] if played else None,
            "finished": final,
            "promotes": False,
            "rearranged": [],
            "moves": None,
            "note": None,
            "playoffs": [play_off] if playoffs else [],
            "clubs": [],
        }
    table_facts = None
    if facts:
        letters = {str(names.index(champion) + 1): "C"} if champion else {}
        table_facts = {"final": final, "letters": letters, "waiting": False, "deductions": [], "notes": []}

    return {
        "league": {"id": 39, "name": "Premier League"},
        "season": {"year": 2025, "label": "2025/26"},
        "teams": [
            {"id": club, "name": name, "short": name[:3].upper(), "crest": f"/data/crest/{club}/"}
            for club, name in zip(ids, names, strict=True)
        ],
        "matches": matches,
        "zones": [],
        "total_rounds": max([*numbers, *(postponed or [])]),
        "h2h_url": "/data/api/h2h",
        "elo_url": "/data/api/elo",
        "snapshots": snapshots,
        "table": tables[-1],
        "series": series,
        "team_stats": team_stats,
        "records": [],
        "game_state": {"teams": [], "league": None},
        "fixtures": fixtures,
        "table_facts": table_facts,
    }
