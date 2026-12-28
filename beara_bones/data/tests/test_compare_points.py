"""Tests of the data app: compare_points, with a stand-in for the supplier. No test asks the real one."""

import re
from collections.abc import Callable
from functools import partial
from io import StringIO
from typing import Any
from unittest.mock import patch

import httpx
import pytest
from django.core.management import CommandError, call_command
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from data.models import League, Season
from data.serving_models import ServingStanding
from football.locking import is_locked
from football.official import official_points
from football.testing import story_pages

from .helpers import NO_NOTES_OR_DEDUCTIONS, _pipeline_running, _publish, _unpublish
from .test_fixtures_card import NOW

COMMAND = "data.management.commands.compare_points"
KEY = "made-up-key-8675309"
# The story's league-seasons, in the order the command asks for them. All have a table, the cup (2) too.
STORY = [(2, 2025), (39, 2024), (39, 2025), (40, 2024), (40, 2025), (78, 2023), (78, 2024), (78, 2025)]
DEDUCTION = f"40,2024,20,Club,4,{NOW.year - 2}-01-01,broke rules,https://example.org\n"

Reply = httpx.Response | Exception


def table(points: dict[int, int], *, left: int | None = None) -> httpx.Response:
    rows = [{"rank": n, "team": {"id": club}, "points": total} for n, (club, total) in enumerate(points.items(), 1)]
    return httpx.Response(
        200,
        json={"errors": [], "paging": {"current": 1, "total": 1}, "response": [{"league": {"standings": [rows]}}]},
        headers={} if left is None else {"x-ratelimit-requests-remaining": str(left)},
    )


def no_table() -> httpx.Response:
    return httpx.Response(200, json={"errors": [], "paging": {"current": 1, "total": 1}, "response": []})


class Run:
    """One run of the command: what it asked for, printed and waited, and how it ended."""

    def __init__(self, reply: Callable[[int, int], Reply], *args: str) -> None:
        self.asked: list[tuple[int, int]] = []
        self.events: list[Any] = []  # requests and waits, in order
        self.printed_before_asking = ""
        self.error = ""
        out, err = StringIO(), StringIO()

        def supplier(request: httpx.Request) -> httpx.Response:
            if not self.asked:
                self.printed_before_asking = out.getvalue()
            pair = int(request.url.params["league"]), int(request.url.params["season"])
            self.asked.append(pair)
            self.events.append(pair)
            answer = reply(*pair)
            if isinstance(answer, Exception):
                raise answer
            return answer

        with (
            httpx.Client(transport=httpx.MockTransport(supplier)) as http,
            patch(f"{COMMAND}.official_points", partial(official_points, http=http)),
            patch(f"{COMMAND}.time.sleep", self.events.append),
        ):
            try:
                call_command("compare_points", *args, stdout=out, stderr=err)
            except CommandError as exc:
                self.error = str(exc)
        self.out = out.getvalue()
        self.everything = self.out + err.getvalue() + self.error


@patch.dict("os.environ", {"RAPIDAPI_KEY": KEY})
class ComparePointsTests(TestCase):
    ours: dict[tuple[int, int], dict[int, int]]

    @classmethod
    def setUpTestData(cls) -> None:
        lists = NO_NOTES_OR_DEDUCTIONS | {
            "points_deductions": NO_NOTES_OR_DEDUCTIONS["points_deductions"] + DEDUCTION,
        }
        _publish(cls, {**story_pages(NOW)}, run_id="compare-points-tests", pulled_at=NOW, lists=lists)
        cls.ours = {}
        rows = ServingStanding.objects.filter(view="overall").order_by("league", "season", "k")
        for league, season, club, points in rows.values_list("league", "season", "team_key", "pts"):
            cls.ours.setdefault((league, season), {})[club] = points  # the last matchweek's is the one that stays
        for league, name in ((39, "Premier League"), (40, "Championship"), (78, "Bundesliga")):
            League.objects.update_or_create(id=league, defaults={"name": name, "calendar": "split"})
        for year in (2023, 2024, 2025):
            Season.objects.update_or_create(api_year=year, defaults={"display": str(year), "is_current": year == 2025})

    @pytest.fixture(autouse=True)
    def _logs(self, caplog: pytest.LogCaptureFixture) -> None:
        caplog.set_level("DEBUG")
        self.caplog = caplog

    def agrees(self, league: int, season: int) -> httpx.Response:
        return table(self.ours[league, season])

    def agrees_but(self, replies: dict[tuple[int, int], Reply]) -> Callable[[int, int], Reply]:
        return lambda league, season: replies.get((league, season)) or self.agrees(league, season)

    def test_every_season_with_a_table_is_asked_for_once_a_second_apart(self) -> None:
        run = Run(self.agrees)
        self.assertEqual(run.asked, STORY)
        self.assertEqual(run.events, [event for pair in STORY for event in (pair, 1)][:-1])
        self.assertIn("8 requests", run.printed_before_asking)
        self.assertEqual(run.error, "")
        self.assertIn("Compared 8 of 8 seasons: 0 with differences, 0 not compared.", run.out)

    def test_clubs_that_differ_are_listed_with_both_totals(self) -> None:
        ours = self.ours[40, 2024]
        theirs = ours | {11: ours[11] - 12, 999: 5}
        del theirs[12]
        run = Run(self.agrees_but({(40, 2024): table(theirs)}))
        names = dict(re.findall(r"^  (.+) \(club (\d+)\): (?:.+)$", run.out, re.M))
        self.assertEqual(sorted(names.values()), ["11", "12", "999"])
        self.assertIn("Championship 2024/25 (league 40, season 2024): 3 differences\n", run.out)
        self.assertIn(f" (club 11): {ours[11]} points in ours, {ours[11] - 12} in the supplier's\n", run.out)
        self.assertIn(f" (club 12): {ours[12]} points in ours, not in the supplier's\n", run.out)
        self.assertIn("  Unknown name (club 999): not in ours, 5 points in the supplier's\n", run.out)
        self.assertIn("Compared 8 of 8 seasons: 1 with differences, 0 not compared.", run.out)
        self.assertEqual(run.error, "")

    def test_our_points_have_the_deductions_taken_off(self) -> None:
        """What the command is for: with the line missing from our list, the club would be 4 points apart."""
        season = ServingStanding.objects.filter(league=40, season=2024, team_key=20, view="overall").latest("k")
        played = season.w * 3 + season.d
        run = Run(lambda *_: table(self.ours[40, 2024] | {20: played}), "--league", "40", "--season", "2024")
        self.assertIn(f" (club 20): {played - 4} points in ours, {played} in the supplier's\n", run.out)

    def test_options_choose_the_seasons(self) -> None:
        for args, expected in (
            (["--league", "40"], [(40, 2024), (40, 2025)]),
            (["--season", "2024"], [(39, 2024), (40, 2024), (78, 2024)]),
            (["--league", "40", "--season", "2024"], [(40, 2024)]),
            (["--current"], [(39, 2025), (40, 2025), (78, 2025)]),
            (["--current", "--league", "39"], [(39, 2025)]),
        ):
            with self.subTest(args=args):
                run = Run(self.agrees, *args)
                self.assertEqual(run.asked, expected)
                self.assertIn(f"{len(expected)} request", run.printed_before_asking)

    def test_current_follows_each_leagues_calendar(self) -> None:
        League.objects.filter(id=78).update(calendar="calendar")
        season = Season.objects.get(api_year=2024)
        season.is_current_calendar = True
        season.save()  # which takes the flag off any other
        self.assertEqual(Run(self.agrees, "--current").asked, [(39, 2025), (40, 2025), (78, 2024)])

    def test_current_names_a_league_whose_season_has_no_table_on_the_site(self) -> None:
        League.objects.exclude(id__in=(39, 40, 78)).delete()
        League.objects.create(id=999, name="Made-up League")
        line = "Made-up League 2025/26 (league 999, season 2025): not compared, the site has no table for it\n"
        run = Run(self.agrees, "--current")
        self.assertEqual(run.asked, [(39, 2025), (40, 2025), (78, 2025)])
        self.assertIn("3 requests", run.printed_before_asking)
        self.assertIn(line, run.out)
        self.assertIn("Compared 3 of 4 seasons: 0 with differences, 1 not compared.", run.out)
        self.assertEqual(run.error, "")

        self.assertNotIn("Made-up League", Run(self.agrees, "--current", "--league", "39").out)
        self.assertNotIn("Made-up League", Run(self.agrees, "--league", "39").out)

        alone = Run(self.agrees, "--current", "--league", "999")
        self.assertEqual(alone.asked, [])
        self.assertIn(line, alone.out)
        self.assertIn("no league table", alone.error)

    def test_season_and_current_exclude_each_other(self) -> None:
        run = Run(self.agrees, "--current", "--season", "2024")
        self.assertIn("not allowed with", run.error)
        self.assertEqual(run.asked, [])

    def test_a_season_without_a_table_of_ours_is_an_error(self) -> None:
        for args in (["--league", "999"], ["--season", "1999"]):
            with self.subTest(args=args):
                run = Run(self.agrees, *args)
                self.assertIn("no league table", run.error)
                self.assertEqual(run.asked, [])

    def test_a_season_the_supplier_has_no_table_for_is_named(self) -> None:
        """Also many in a row: the supplier did answer, so they aren't failures."""
        run = Run(self.agrees_but({pair: no_table() for pair in STORY[:5]}))
        self.assertEqual(run.asked, STORY)
        self.assertIn("Championship 2024/25 (league 40, season 2024): not compared, the supplier has no table", run.out)
        self.assertIn("Compared 3 of 8 seasons: 0 with differences, 5 not compared.", run.out)
        self.assertEqual(run.error, "")

    def test_one_failed_season_is_named_and_the_rest_go_on(self) -> None:
        run = Run(self.agrees_but({(40, 2024): httpx.Response(500), (39, 2024): httpx.ReadTimeout("slow")}))
        self.assertEqual(run.asked, STORY)  # one try each
        self.assertIn("Championship 2024/25 (league 40, season 2024): not compared, HTTP 500\n", run.out)
        self.assertIn("Premier League 2024/25 (league 39, season 2024): not compared, ReadTimeout\n", run.out)
        self.assertIn("Compared 6 of 8 seasons: 0 with differences, 2 not compared.", run.out)
        self.assertIn("2 seasons failed", run.error)

    def test_a_surprising_answer_is_a_failure_not_a_match(self) -> None:
        odd = httpx.Response(200, json={"paging": {"current": 1}, "response": [{"league": {"standings": None}}]})
        run = Run(self.agrees_but({(40, 2024): odd}), "--league", "40", "--season", "2024")
        self.assertIn("Compared 0 of 1 season: 0 with differences, 1 not compared.", run.out)
        self.assertIn("1 season failed", run.error)

    def test_three_failures_in_a_row_stop_it(self) -> None:
        replies: dict[tuple[int, int], Reply] = {
            pair: httpx.Response(500) for pair in ((39, 2024), (39, 2025), (40, 2025), (78, 2023), (78, 2024))
        }
        changed = {club: points + 1 for club, points in self.ours[40, 2024].items()}
        run = Run(self.agrees_but(replies | {(40, 2024): table(changed)}))
        self.assertEqual(run.asked, STORY[:-1])
        self.assertIn("Compared 2 of 8 seasons: 1 with differences, 6 not compared.", run.out)  # what it found so far
        self.assertIn("Stopped early", run.error)
        self.assertIn("three failures in a row", run.error)

    def test_too_many_requests_stops_it_at_once(self) -> None:
        run = Run(self.agrees_but({(39, 2025): httpx.Response(429)}))
        self.assertEqual(run.asked, STORY[:3])
        self.assertIn("Compared 2 of 8 seasons: 0 with differences, 6 not compared.", run.out)
        self.assertIn("Stopped early", run.error)
        self.assertIn("too many requests", run.error)

    def test_too_few_requests_left_stop_it(self) -> None:
        """After the first answer seven more are needed, and 50 are to stay for the nightly update."""
        for left, asked in ((56, STORY[:1]), (57, STORY)):
            with self.subTest(left=left):
                run = Run(self.agrees_but({STORY[0]: table(self.ours[STORY[0]], left=left)}))
                self.assertEqual(run.asked, asked)
                self.assertEqual("56 requests left" in run.error, left == 56)

    def test_few_requests_left_after_the_last_answer_do_not_matter(self) -> None:
        run = Run(lambda *pair: table(self.ours[pair], left=0), "--league", "40", "--season", "2024")
        self.assertEqual(run.error, "")

    def test_the_key_is_never_shown(self) -> None:
        echo = httpx.Response(200, json={"errors": {"token": f"Unknown key {KEY}"}})
        for reply in (
            echo,
            httpx.LocalProtocolError(f"Illegal header value b'{KEY}'"),
            httpx.Response(429, text=KEY),
            self.agrees(*STORY[0]),
        ):
            with self.subTest(reply=repr(reply)[:20]):
                run = Run(self.agrees_but({STORY[0]: reply}))
                self.assertNotIn(KEY, run.everything)
                self.assertNotIn(KEY, self.caplog.text)

    def test_it_refuses_while_another_job_holds_the_lock(self) -> None:
        with _pipeline_running():
            run = Run(self.agrees)
        self.assertIn("Another pipeline run is in progress", run.error)
        self.assertEqual(run.asked, [])

    def test_it_holds_the_lock_while_it_asks(self) -> None:
        held = []

        def reply(league: int, season: int) -> httpx.Response:
            held.append(is_locked())
            return self.agrees(league, season)

        Run(reply, "--league", "40")
        self.assertEqual(held, [True, True])
        self.assertFalse(is_locked())

    def test_the_lock_is_free_after_a_run_that_ends_badly(self) -> None:
        stopped = Run(lambda *_: httpx.Response(429))
        self.assertIn("Stopped early", stopped.error)
        self.assertFalse(is_locked())
        no_table_of_ours = Run(self.agrees, "--league", "999")
        self.assertIn("no league table", no_table_of_ours.error)
        self.assertFalse(is_locked())

    def test_it_writes_nothing(self) -> None:
        changed = {club: points + 1 for club, points in self.ours[40, 2024].items()}
        with (
            CaptureQueriesContext(connection) as queries,
            patch("football.raw_store.write_once") as write,
            patch("football.object_store.get_s3_client") as store,
        ):
            Run(self.agrees_but({(40, 2024): table(changed)}))
        self.assertEqual([q["sql"] for q in queries if not q["sql"].startswith("SELECT")], [])
        write.assert_not_called()
        store.assert_not_called()

    def test_each_statement_reads_one_serving_table(self) -> None:  # ADR-0008
        with CaptureQueriesContext(connection) as queries:
            Run(self.agrees)
        for query in queries:
            self.assertLessEqual(len(set(re.findall(r'"serving"\."(\w+)"', query["sql"]))), 1, query["sql"])


class NothingPublishedTests(TestCase):
    def test_it_says_so_and_asks_nothing(self) -> None:
        _unpublish()
        run = Run(lambda *_: no_table())
        self.assertIn("no league table", run.error)
        self.assertEqual(run.asked, [])
