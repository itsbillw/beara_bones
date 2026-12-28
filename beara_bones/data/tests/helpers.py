"""Helpers shared by the tests of the data app."""

import json
import os
import tempfile
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from datetime import UTC, datetime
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


# Lists with no line about any made-up season, for tests that pin what is published. Made-up games can sit under a
# real league and season, where a new line in a real list would change them.
NO_NOTES_OR_DEDUCTIONS = {
    "league_notes": "league,season,kind,note,source\n",
    "points_deductions": "league,season,team_id,name,points,applies_from,reason,source\n",
}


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


# --- The serving marts read back (Task 9) ----------------------------------------------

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
