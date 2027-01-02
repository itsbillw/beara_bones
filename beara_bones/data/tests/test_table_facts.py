"""Tests of the data app: the league table's facts in the season payload (serving_payload's `table_facts`)."""

import shutil
import tempfile
from copy import deepcopy
from datetime import timedelta
from pathlib import Path
from typing import Any
from unittest.mock import patch

from django.core.cache import cache
from django.db import connection
from django.test import TestCase, TransactionTestCase, override_settings

from data.publishing import serving_conninfo
from data.serving_models import ServingPointsDeduction, ServingSeasonTable
from data.serving_payload import season_payload
from football.serving import publish_marts
from football.testing import FIXED_LISTS, build_marts, story_pages

from .helpers import _publish, _unpublish, leave_a_game
from .test_fixtures_card import NOW, PATHS

TABLE_TABLES = ("dim_season_table", "fct_points_deductions")


class TableFactsTests(TestCase):
    """The table's facts over the made-up story (football.testing.story_pages), seen at NOW."""

    @classmethod
    def setUpTestData(cls) -> None:
        _publish(cls, {**story_pages(NOW)}, run_id="table-facts-tests", pulled_at=NOW, lists=FIXED_LISTS)

    def setUp(self) -> None:
        cache.clear()

    def facts(self, league: int, season: int) -> Any:
        return season_payload(league, season)["table_facts"]

    def test_letters(self) -> None:
        self.assertEqual(self.facts(40, 2024)["letters"],
                         {"11": "CP", "12": "P", "13": "P", "18": "R", "19": "R", "20": "R"})  # fmt: skip
        self.assertEqual(self.facts(39, 2024)["letters"], {"1": "C", "6": "R", "7": "R", "8": "R"})
        waiting = self.facts(78, 2024)
        self.assertEqual((waiting["final"], waiting["waiting"], waiting["letters"]), (True, True, {"31": "C"}))
        under_way = self.facts(39, 2025)
        self.assertEqual((under_way["final"], under_way["waiting"], under_way["letters"]), (False, False, {}))

    def test_letters_are_the_clubs_the_card_names(self) -> None:
        for league, season in ((39, 2024), (40, 2024), (78, 2023)):
            payload = season_payload(league, season)
            for letter, line in (("P", "up"), ("R", "down")):
                with self.subTest(league=league, season=season, letter=letter):
                    letters = payload["table_facts"]["letters"]
                    marked = {int(team) for team, found in letters.items() if letter in found}
                    self.assertEqual(marked, set(payload["fixtures"]["moves"][line]))

    def test_deductions_and_notes(self) -> None:  # club 999 isn't in the season
        with connection.cursor() as cursor:
            cursor.execute("INSERT INTO serving.fct_points_deductions VALUES"
                           " (40, 2024, 20, 3, 9, -6, 'broke spending rules'), (40, 2024, 999, 2, 3, 5, 'x'),"
                           " (40, 2024, 20, 1, 0, 12, 'broke spending rules')")  # fmt: skip
            cursor.execute("UPDATE serving.dim_season_table SET table_note = 'One', ties_note = 'Two', champion = 999"
                           " WHERE league = 40 AND season = 2024")  # fmt: skip
        found = self.facts(40, 2024)
        self.assertEqual(
            found["deductions"], [[20, 0, 12, "broke spending rules"], [20, 9, -6, "broke spending rules"]]
        )
        self.assertEqual(found["notes"], ["One", "Two"])
        self.assertEqual(found["letters"]["11"], "P")  # and no letter for 999
        self.assertNotIn("999", found["letters"])

    def test_a_season_can_have_the_ties_note_alone(self) -> None:
        with connection.cursor() as cursor:
            cursor.execute("UPDATE serving.dim_season_table SET table_note = NULL, ties_note = 'Two'"
                           " WHERE league = 40 AND season = 2024")  # fmt: skip
        self.assertEqual(self.facts(40, 2024)["notes"], ["Two"])

    def test_a_cup_and_a_season_without_games_have_none(self) -> None:
        self.assertTrue(season_payload(2, 2025)["matches"])
        self.assertIsNone(self.facts(2, 2025))
        self.assertIsNone(self.facts(39, 1999))


class GameLeftTests(TestCase):
    """Seasons with one league game left, over the made-up story without the Bundesliga's half-loaded 2025."""

    @classmethod
    def setUpTestData(cls) -> None:
        pages = story_pages(NOW)
        del pages[78, 2025]
        pages[61, 2024] = deepcopy(pages[78, 2024])  # a second league with no season after this one
        for item in pages[61, 2024]["response"]:
            item["league"]["id"] = 61
            item["fixture"]["id"] += 10**9
        days_ago = (NOW - timedelta(days=3)).isoformat()
        for key, status, date in (
            ((78, 2024), "PST", days_ago),
            ((61, 2024), "NS", days_ago),
            ((78, 2023), "NS", (NOW - timedelta(weeks=98)).isoformat()),  # the result never came
            ((39, 2024), "TBD", None),  # and here the game never had a date, so the card still expects it
        ):
            leave_a_game(pages[key], status, date)
        _publish(cls, {**pages}, run_id="table-facts-game-left-tests", pulled_at=NOW, lists=FIXED_LISTS)

    def setUp(self) -> None:
        cache.clear()

    def facts(self, league: int, season: int) -> tuple[bool, bool, dict[str, str]]:
        found = season_payload(league, season)["table_facts"]
        return found["final"], found["waiting"], found["letters"]

    def test_a_season_with_a_game_left_is_not_final(self) -> None:
        for name, league in (("postponed", 78), ("no result after two days", 61)):
            with self.subTest(name):
                self.assertTrue(season_payload(league, 2024)["fixtures"]["finished"])  # the card's own rule
                self.assertEqual(self.facts(league, 2024), (False, False, {}))

    def test_an_old_season_whose_result_never_came_is_final(self) -> None:
        self.assertEqual(self.facts(78, 2023), (True, False, {"31": "C", "33": "R", "34": "R"}))

    def test_a_final_season_the_card_calls_unfinished_promises_no_letters(self) -> None:
        """Next season's fixtures are in, so the key mustn't say that P and R wait for them."""
        card = season_payload(39, 2024)["fixtures"]
        self.assertEqual((card["finished"], card["moves"]), (False, None))
        self.assertEqual(self.facts(39, 2024), (True, False, {"1": "C"}))


class MadeUpListsTests(TestCase):
    """Lists given to a test hold through the publish, which runs dbt a second time."""

    @classmethod
    def setUpTestData(cls) -> None:
        lists = {
            "league_notes": "league,season,kind,note,source\n40,2024,table,A made-up note,https://example.org\n",
            "points_deductions": "league,season,team_id,name,points,applies_from,reason,source\n"
            f"40,2024,20,Club,4,{NOW.year - 2}-01-01,broke rules,https://example.org\n",
        }
        _publish(cls, {**story_pages(NOW)}, run_id="table-facts-lists-tests", pulled_at=NOW, lists=lists)

    def test_the_made_up_lines_are_the_published_ones(self) -> None:
        found = ServingSeasonTable.objects.filter(league=40, season=2024).values_list("table_note", flat=True)
        self.assertEqual(list(found), ["A made-up note"])
        rows = ServingPointsDeduction.objects.values_list("league", "season", "team_key", "points")
        self.assertEqual(list(rows), [(40, 2024, 20, 4)])


class TableWithoutItsDataTests(TransactionTestCase):
    """The table's facts absent or broken, and everything else still working.

    A TransactionTestCase: in a TestCase the read holds a lock that the next publish waits for, for ever.
    """

    db: Path

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.addClassCleanup(_unpublish)  # the publishes outlive the tests' transactions
        tmp = Path(tempfile.mkdtemp())
        cls.addClassCleanup(shutil.rmtree, tmp, ignore_errors=True)
        cls.db = build_marts(tmp, story_pages(NOW), pulled_at=NOW, lists=FIXED_LISTS)

    def setUp(self) -> None:
        self.publish()

    def publish(self) -> None:
        # The marts are built once for the class (dbt is most of the time); each publish only copies them.
        with patch("football.serving.run_dbt", return_value=[]):
            publish_marts(self.db, serving_conninfo(), run_id="table-facts-without-data-tests")
        cache.clear()

    def assert_all_works_without_the_facts(self) -> None:
        payload = season_payload(40, 2024)
        self.assertIsNone(payload["table_facts"])
        self.assertIsNotNone(payload["fixtures"])
        self.assertTrue(payload["table"])
        for path in PATHS:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)

    def as_an_older_publish(self) -> None:
        """The newest publish as the code before the table's facts would have logged it."""
        with connection.cursor() as cursor:
            cursor.execute("UPDATE serving.publish_log SET rows = rows - %s::text[]", [list(TABLE_TABLES)])

    def test_new_code_on_old_data(self) -> None:
        self.as_an_older_publish()
        with connection.cursor() as cursor:
            for table in TABLE_TABLES:
                cursor.execute(f"DROP TABLE serving.{table}")
        self.assert_all_works_without_the_facts()

    def test_facts_left_from_before_a_revert_stay_hidden(self) -> None:
        self.as_an_older_publish()  # both tables are still there, with old facts
        self.assert_all_works_without_the_facts()

    def test_the_facts_come_with_the_next_publish(self) -> None:
        self.as_an_older_publish()
        self.assertIsNone(season_payload(40, 2024)["table_facts"])
        self.publish()
        self.assertTrue(season_payload(40, 2024)["table_facts"]["final"])

    def test_a_fault_hides_the_facts_and_tells_the_owner(self) -> None:
        broken = RuntimeError("broken")
        with patch("data.serving_payload._build_table_facts", side_effect=broken):
            # page_failed() itself stays real: it says nothing unless it is called while the error is being handled.
            with override_settings(ERROR_ALERTS=True), patch("home.error_alerts._report") as told:
                with self.assertLogs("data.serving_payload", "ERROR") as logged:
                    self.assertIsNone(season_payload(40, 2024)["table_facts"])
            self.assertEqual([call.args[0] for call in told.call_args_list], [broken])
            self.assertIn("40/2024", logged.output[0])
            cache.clear()
            self.assert_all_works_without_the_facts()

    def test_a_missing_deductions_table_hides_only_the_facts(self) -> None:
        with connection.cursor() as cursor:
            cursor.execute("DROP TABLE serving.fct_points_deductions")
        with self.assertLogs("data.serving_payload", "ERROR"):
            self.assert_all_works_without_the_facts()

    def test_without_a_card_the_champion_is_the_only_letter(self) -> None:
        with patch("data.serving_payload._build_fixtures_card", side_effect=RuntimeError("broken")):
            with self.assertLogs("data.serving_payload", "ERROR"):
                payload = season_payload(40, 2024)
        self.assertIsNone(payload["fixtures"])
        found = payload["table_facts"]
        self.assertEqual((found["final"], found["waiting"], found["letters"]), (True, False, {"11": "C"}))
