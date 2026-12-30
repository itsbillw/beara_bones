"""Tests of the data app: compare_download, which shows what a refused download lacks. The file store is a stand-in."""

import json
import re
from datetime import UTC, datetime, timedelta
from io import StringIO
from typing import Any
from unittest.mock import patch

from django.core.management import CommandError, call_command
from django.test import TestCase

from data.models import League, PipelineRun
from football import raw_store
from football.comparison import Accept, contents, refuse, unreadable
from tests.fakes import FakeMinio

from .helpers import _pipeline_running

BUCKET = "football"
LEAGUE, SEASON = 357, 2026
# 03:05 in Spain on 29 December 2026.
OURS_AT = datetime(2026, 12, 29, 2, 5, tzinfo=UTC)
DAY = timedelta(days=1)

Page = dict[str, Any]


def _page(games: list[tuple[int, str, str]], results: int = 0, *, lost: tuple[int, ...] = ()) -> Page:
    """One page of (number, home, away) games, the first `results` of them with a result, less those in `lost`."""
    items = []
    for place, (number, home, away) in enumerate(games, start=1):
        done = place <= results and number not in lost
        score = 1 if done else None
        items.append(
            {
                "fixture": {"id": number, "status": {"short": "FT" if done else "NS"}},
                "teams": {"home": {"name": home}, "away": {"name": away}},
                "goals": {"home": score, "away": score},
            }
        )
    return {"response": items}


# Four games for each of Bohemians, Dundalk, Shamrock and Derry; games 1, 3, 5 and 7 are Dundalk's.
GAMES = [
    (1, "Dundalk", "Bohemians"),
    (2, "Shamrock", "Derry"),
    (3, "Dundalk", "Shamrock"),
    (4, "Bohemians", "Derry"),
    (5, "Derry", "Dundalk"),
    (6, "Bohemians", "Shamrock"),
    (7, "Shamrock", "Dundalk"),
    (8, "Derry", "Bohemians"),
]
FULL = _page(GAMES, results=6)
NO_DUNDALK = _page([game for game in GAMES if "Dundalk" not in game], results=3)
CUT = _page(GAMES[:4], results=4)
EMPTY: Page = {"response": []}


class CompareDownloadTestCase(TestCase):
    def setUp(self) -> None:
        League.objects.create(id=LEAGUE, name="League of Ireland", order=0, calendar=League.Calendar.CALENDAR)
        self.store = FakeMinio()
        self.limits: list[Any] = []

        def client(**limits: Any) -> FakeMinio:
            self.limits.append(limits)
            return self.store

        for target, stand_in in (
            ("football.object_store.get_s3_client", client),
            ("football.object_store.football_bucket", lambda: BUCKET),
        ):
            patcher = patch(target, stand_in)
            patcher.start()
            self.addCleanup(patcher.stop)

    def pull(self, pulled_at: datetime, page: Page, status: str | None, *, league: int = LEAGUE) -> str:
        """A finished pull of one page; with no status it has no outcome, as a check-only one."""
        pull_id = raw_store.make_pull_id(league, SEASON, pulled_at)
        key = raw_store.page_key(pull_id, 1)
        raw_store.write_once(self.store, BUCKET, key, json.dumps(page).encode())
        manifest = {"pull_id": pull_id, "pages": [{"number": 1, "key": key}]}
        raw_store.write_once(self.store, BUCKET, raw_store.manifest_key(pull_id), json.dumps(manifest).encode())
        if status is not None:
            rows = len(page["response"])
            raw_store.write_outcome(
                self.store, BUCKET, pull_id, status=status, run_id="1", rows=rows, failures=[]  # type: ignore[arg-type]
            )
        return pull_id

    def ours_and_refused(self, ours: Page, refused: Page) -> None:
        self.pull(OURS_AT, ours, "passed")
        self.pull(OURS_AT + DAY, refused, "failed")

    def compare(self, league: int = LEAGUE) -> str:
        out = StringIO()
        call_command("compare_download", "--league", str(league), "--season", str(SEASON), stdout=out)
        return out.getvalue().rstrip("\n")

    def last_line(self) -> str:
        return self.compare().splitlines()[-1]

    def typed(self) -> Accept:
        """The numbers in the line to type."""
        found = re.fullmatch(
            r"make pipeline LEAGUE=357 SEASON=2026 ACCEPT_GAMES=(\d+) ACCEPT_RESULTS=(\d+)", self.last_line()
        )
        assert found, self.compare()
        return Accept(int(found[1]), int(found[2]))


class CompareDownloadTests(CompareDownloadTestCase):
    def test_it_shows_both_copies_the_missing_games_by_club_and_the_line_to_type(self) -> None:
        self.ours_and_refused(FULL, NO_DUNDALK)
        self.assertEqual(
            self.compare(),
            """League of Ireland 2026

Our copy, the one in use:
  downloaded 29 December 2026, 03:05 Spain time
  8 games, 6 with a result

The refused download:
  downloaded 30 December 2026, 03:05 Spain time
  4 games, 3 with a result

Why it was refused: The new download has 4 games, and ours has 8. 3 games with a result are missing.

Games of ours that the refused download doesn't have, by club:
  Dundalk: 4 of 4 missing
  Shamrock: 2 of 4 missing
  Bohemians: 1 of 4 missing
  Derry: 1 of 4 missing

Games with a result in our copy that have none in the refused download: 3

Nothing has been changed.
To accept a download of this size, type the line below. It downloads again,
and takes the new answer only if it has at least these numbers:

make pipeline LEAGUE=357 SEASON=2026 ACCEPT_GAMES=4 ACCEPT_RESULTS=3""",
        )

    def test_results_that_have_gone_with_every_game_still_there(self) -> None:
        self.ours_and_refused(FULL, _page(GAMES, results=6, lost=(1, 2, 3)))
        said = self.compare()
        self.assertIn("Why it was refused: 3 games that had a result no longer have one.", said)
        self.assertIn("Every game of ours is in the refused download.", said)
        self.assertIn("Games with a result in our copy that have none in the refused download: 3", said)
        self.assertNotIn("by club", said)
        self.assertEqual(self.typed(), Accept(8, 3))

    def test_the_numbers_it_gives_let_that_download_through(self) -> None:
        for name, refused in (("games gone", NO_DUNDALK), ("results gone", _page(GAMES, results=6, lost=(1, 2, 3)))):
            with self.subTest(name):
                self.store.objects.clear()
                self.ours_and_refused(FULL, refused)
                new, ours = contents([refused]), contents([FULL])
                self.assertIsNotNone(refuse(new, ours))
                self.assertIsNone(refuse(new, ours, self.typed()))

    def test_no_result_at_all_is_typed_as_0(self) -> None:
        self.ours_and_refused(FULL, _page(GAMES[:4]))
        self.assertEqual(self.typed(), Accept(4, 0))

    def test_a_later_download_that_failed_another_check_is_passed_over(self) -> None:
        self.ours_and_refused(FULL, NO_DUNDALK)
        self.pull(OURS_AT + 2 * DAY, FULL, "failed")
        said = self.compare()
        self.assertIn("downloaded 30 December 2026", said)
        self.assertEqual(self.typed(), Accept(4, 3))

    def test_a_later_check_only_download_is_passed_over(self) -> None:
        self.ours_and_refused(FULL, NO_DUNDALK)
        self.pull(OURS_AT + 2 * DAY, EMPTY, None)
        self.assertEqual(self.typed(), Accept(4, 3))

    def test_the_newest_of_two_refused_downloads_is_shown(self) -> None:
        self.ours_and_refused(FULL, NO_DUNDALK)
        self.pull(OURS_AT + 2 * DAY, _page(GAMES[:2], results=2), "failed")
        self.assertEqual(self.typed(), Accept(2, 2))

    def test_nothing_was_refused(self) -> None:
        self.pull(OURS_AT - DAY, CUT, "failed")  # refused before our copy came: done with
        self.pull(OURS_AT, FULL, "passed")
        self.pull(OURS_AT + DAY, CUT, None)  # a check-only one
        self.assertEqual(self.compare(), "League of Ireland 2026\n\nNothing was refused: our copy is the newest download.")

    def test_a_newer_download_that_failed_only_another_check(self) -> None:
        self.ours_and_refused(FULL, FULL)
        self.assertEqual(
            self.compare(),
            "League of Ireland 2026\n\nNothing to accept: a newer download failed, "
            "but not for having lost games or results.",
        )

    def test_an_empty_answer_cannot_be_accepted(self) -> None:
        self.ours_and_refused(FULL, EMPTY)
        said = self.compare()
        self.assertIn("Why it was refused: The new download is empty, and ours has 8 games.", said)
        self.assertEqual(said.splitlines()[-1], "An empty answer can't be accepted.")
        self.assertNotIn("make pipeline", said)

    def test_our_copy_that_cannot_be_read(self) -> None:
        self.ours_and_refused(FULL, NO_DUNDALK)
        del self.store.objects[raw_store.page_key(raw_store.make_pull_id(LEAGUE, SEASON, OURS_AT), 1)]
        with self.assertLogs("data.management.commands.compare_download", "WARNING"):
            said = self.compare()
        self.assertIn("Why it was refused: Our copy couldn't be read (S3Error: ", said)
        self.assertIn("NoSuchKey", said)
        self.assertIn("4 games, 3 with a result", said)
        self.assertNotIn("by club", said)
        with self.assertLogs("data.management.commands.compare_download", "WARNING"):
            typed = self.typed()
        self.assertEqual(typed, Accept(4, 3))
        new = contents([NO_DUNDALK])
        self.assertIsNotNone(unreadable(new, "gone"))
        self.assertIsNone(unreadable(new, "gone", typed))

    def test_a_record_of_our_copy_that_cannot_be_read(self) -> None:
        self.ours_and_refused(FULL, NO_DUNDALK)
        ours = raw_store.make_pull_id(LEAGUE, SEASON, OURS_AT)
        self.store.objects[raw_store.outcome_key(ours)] = b"not json"
        with self.assertLogs("data.management.commands.compare_download", "WARNING"):
            said = self.compare()
        self.assertIn("Our copy couldn't be read", said)
        self.assertEqual(said.splitlines()[-1], "make pipeline LEAGUE=357 SEASON=2026 ACCEPT_GAMES=4 ACCEPT_RESULTS=3")

    def test_we_have_no_copy_of_the_season(self) -> None:
        nothing = "League of Ireland 2026\n\nWe have no copy of this season yet, so there is nothing to compare with."
        self.assertEqual(self.compare(), nothing)
        self.pull(OURS_AT, CUT, "failed")
        self.assertEqual(self.compare(), nothing)

    def test_a_league_that_is_not_in_admin_is_named_by_its_number(self) -> None:
        self.pull(OURS_AT, FULL, "passed", league=4242)
        self.assertEqual(self.compare(league=4242).splitlines()[0], "League 4242 2026/27")

    def test_it_asks_the_supplier_nothing_writes_nothing_and_takes_no_lock(self) -> None:
        self.ours_and_refused(FULL, NO_DUNDALK)
        before = dict(self.store.objects)
        with (
            patch("football.extract.pull_fixtures") as ask,
            patch("football.stages.pull_fixtures") as ask_too,
            _pipeline_running(),
        ):
            self.typed()
        ask.assert_not_called()
        ask_too.assert_not_called()
        self.assertEqual(self.store.objects, before)
        self.assertFalse(PipelineRun.objects.exists())
        pool = self.limits[0]["http_client"]  # it gives up on the store, and doesn't wait for ever
        self.assertEqual(pool.connection_pool_kw["timeout"].read_timeout, 30)

    def test_a_file_store_that_cannot_be_reached(self) -> None:
        self.ours_and_refused(FULL, NO_DUNDALK)

        def gone(*args: Any, **kwargs: Any) -> Any:
            raise ConnectionError("no route\nand a long trace")

        for method in ("list_objects", "get_object"):
            with self.subTest(method), patch.object(self.store, method, gone):
                with self.assertRaises(CommandError) as caught, self.assertLogs("data", "WARNING"):
                    self.compare()
                self.assertEqual(
                    str(caught.exception),
                    "The file store couldn't be read, so nothing can be compared (ConnectionError: no route). "
                    "Try again in a few minutes.",
                )

    def test_a_store_that_is_not_set_up(self) -> None:
        from football.object_store import ObjectStoreNotConfigured

        def unset(**_limits: Any) -> Any:
            raise ObjectStoreNotConfigured("Set S3_ENDPOINT, S3_ACCESS_KEY and S3_SECRET_KEY")

        with (
            patch("football.object_store.get_s3_client", unset),
            self.assertRaisesMessage(CommandError, "The file store couldn't be read"),
            self.assertLogs("data", "WARNING"),
        ):
            self.compare()

    def test_it_needs_one_league_and_one_season(self) -> None:
        wanted = (
            "To look at a refused download, type both the league and the season: "
            "make compare-download LEAGUE=357 SEASON=2026"
        )
        for args in (
            [],
            ["--league", "357"],
            ["--season", "2026"],
            ["--league", "357", "--league", "39", "--season", "2026"],
            ["--league", "357", "--season", "2026", "--season", "2025"],
        ):
            with self.subTest(args=args):
                with self.assertRaises(CommandError) as caught:
                    call_command("compare_download", *args, stdout=StringIO())
                self.assertEqual(str(caught.exception), wanted)
