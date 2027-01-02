"""Tests of the data app: the fixtures card's facts in the season payload (serving_payload's `fixtures`)."""

import gzip
import json
import shutil
import tempfile
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import connection
from django.test import TestCase, TransactionTestCase, override_settings
from django.urls import reverse

from data import serving_payload
from data.publishing import serving_conninfo
from data.serving_payload import season_payload
from football.serving import publish_marts
from football.testing import FIXED_LISTS, api_page, build_marts, story_pages

from .helpers import _marts_page, _publish, _unpublish

NOW = datetime(2025, 12, 27, 16, tzinfo=UTC)

CARD_TABLES = ("dim_season_fixtures", "fct_fixture_labels", "fct_team_moves")
PATHS = (
    "/data?league=39&season=2025",
    "/data/api/season?league=39&season=2025",
    "/data/api/season/tables?league=39&season=2025",
    "/data/api/elo?league=39",
    "/data/api/h2h?a=1&b=2",
    "/",
    "/_landing/football",
)


def _synthetic_with_play_offs() -> dict[str, Any]:
    """The 380-game season with five play-off games after it, laid out as the story's 40/2024."""
    page = deepcopy(_marts_page("synthetic_380"))
    names = {team["id"]: team["name"] for item in page["response"] for team in item["teams"].values()}
    first_id = max(item["fixture"]["id"] for item in page["response"]) + 1
    last = max(datetime.fromisoformat(item["fixture"]["date"]) for item in page["response"])
    games = (
        (2, "Semi-finals", 45, 42, "FT", (0, 2), (0, 1)),
        (2, "Semi-finals", 44, 43, "FT", (0, 2), (0, 1)),
        (3, "Semi-finals", 42, 45, "FT", (2, 0), (1, 0)),
        (3, "Semi-finals", 43, 44, "FT", (2, 0), (1, 0)),
        (4, "Final", 42, 43, "PEN", (1, 1), (0, 0)),
    )
    rows = [
        {
            "fixture_id": first_id + n,
            "date": last + timedelta(weeks=weeks),
            "league_name": "Synthetic League",
            "league_round": round_name,
            "status_short": status,
            "venue_name": f"{names[home]} Stadium",
            "home_team_id": home,
            "home_team_name": names[home],
            "away_team_id": away,
            "away_team_name": names[away],
            "goals_home": score[0],
            "goals_away": score[1],
            "halftime_home": half_time[0],
            "halftime_away": half_time[1],
        }
        for n, (weeks, round_name, home, away, status, score, half_time) in enumerate(games)
    ]
    page["response"] += api_page(980, 2024, rows)["response"]
    page["results"] = len(page["response"])
    return page


class FixturesCardTests(TestCase):
    """The card over the made-up story (football.testing.story_pages), seen at NOW."""

    @classmethod
    def setUpTestData(cls) -> None:
        pages: dict[tuple[int, int], dict | list[dict]] = {**story_pages(NOW)}
        pages[(980, 2024)] = _synthetic_with_play_offs()
        note = '40,2025,playoffs,"One club was expelled, so another took its place.",https://example.org\n'
        lists = FIXED_LISTS | {"league_notes": FIXED_LISTS["league_notes"] + note}
        _publish(cls, pages, run_id="fixtures-card-tests", pulled_at=NOW, lists=lists)

    def setUp(self) -> None:
        cache.clear()

    def card(self, league: int, season: int) -> Any:
        return season_payload(league, season)["fixtures"]

    def test_a_season_under_way(self) -> None:
        payload = season_payload(39, 2025)
        card = payload["fixtures"]
        self.assertEqual((card["open"], card["results"], card["finished"], card["promotes"]), (7, 7, False, False))
        moved = sorted((payload["matches"][m]["round"], payload["matches"][m]["date"]) for m in card["rearranged"])
        self.assertEqual(
            moved, [(5, (NOW + timedelta(hours=2)).isoformat()), (12, (NOW - timedelta(days=8)).isoformat())]
        )
        self.assertEqual((card["moves"], card["playoffs"], card["clubs"]), (None, [], []))

    def test_a_finished_championship(self) -> None:
        payload = season_payload(40, 2024)
        card = payload["fixtures"]
        self.assertEqual((card["open"], card["promotes"]), ("playoffs", True))
        self.assertEqual(card["moves"], {"up": [11, 12, 13], "down": [18, 19, 20], "playoffs": [13]})
        self.assertEqual(
            [(g["name"], g["leg"]) for g in card["playoffs"]],
            [("Semi-finals", 1)] * 2 + [("Semi-finals", 2)] * 2 + [("Final", None)],
        )
        self.assertEqual(
            {m["round"] for m in payload["matches"]}, set(range(1, 19))
        )  # the play-offs stay out of the main list

    def test_a_play_off_game_has_what_a_match_has(self) -> None:
        final = self.card(40, 2024)["playoffs"][-1]
        self.assertEqual(
            {key: value for key, value in final.items() if key not in ("id", "date")},
            {
                "name": "Final",
                "leg": None,
                "home": 13,
                "away": 14,
                "hg": 1,
                "ag": 1,
                "hth": 0,
                "hta": 0,
                "state": "played",
                "status": "PEN",
                "venue": "Sunderland Ground",
            },
        )
        self.assertEqual(final["date"], (NOW - timedelta(weeks=31)).isoformat())

    def test_an_odd_season_carries_its_note(self) -> None:
        self.assertEqual(self.card(40, 2025)["note"], "One club was expelled, so another took its place.")

    def test_a_club_from_another_division_has_a_name_and_a_code(self) -> None:
        card = self.card(78, 2023)
        self.assertEqual([(c["id"], c["name"], c["short"]) for c in card["clubs"]], [(35, "Hamburger SV", "HSV")])
        self.assertEqual(card["clubs"][0]["crest"], reverse("data:crest", args=[35]))
        self.assertEqual(card["moves"], {"up": [], "down": [33, 34], "playoffs": [33]})

    def test_a_finished_season_with_half_a_next_one_names_nobody(self) -> None:
        card = self.card(78, 2024)
        self.assertEqual((card["finished"], card["moves"]), (True, None))

    def test_a_cup_has_no_card(self) -> None:
        self.assertTrue(season_payload(2, 2025)["matches"])
        self.assertIsNone(self.card(2, 2025))

    def test_a_season_without_games_has_no_card(self) -> None:
        self.assertIsNone(self.card(39, 1999))

    def test_facts_about_unknown_games_and_clubs_are_ignored(self) -> None:
        before = self.card(39, 2025), self.card(40, 2024)
        self.assertNotIn(None, before)
        with connection.cursor() as cursor:
            cursor.execute("INSERT INTO serving.fct_fixture_labels VALUES (39, 2025, 999999999, true, null)")
            cursor.execute("INSERT INTO serving.fct_team_moves VALUES (40, 2024, 999999999, 'down', false)")
        cache.clear()
        self.assertEqual((self.card(39, 2025), self.card(40, 2024)), before)

    def test_a_season_with_play_offs_is_within_the_size_limit(self) -> None:
        payload = season_payload(980, 2024)
        self.assertEqual(len(payload["fixtures"]["playoffs"]), 5)
        self.assertLessEqual(len(gzip.compress(json.dumps(payload, separators=(",", ":")).encode(), mtime=0)), 11_176)

    def test_saved_copies_belong_to_one_release(self) -> None:
        keys = set()
        for release in ("old", "new"):
            with patch("data.serving_payload.release_id", return_value=release):
                keys.add(serving_payload._cache_key("season", 39, 2025))
        self.assertEqual(len(keys), 2)


class OpponentWithoutAnIdTests(TestCase):
    """The story with Hamburger SV's id removed, as the supplier sometimes leaves a club."""

    @classmethod
    def setUpTestData(cls) -> None:
        story = story_pages(NOW)
        for page in story.values():
            for item in page["response"]:
                for team in item["teams"].values():
                    if team["id"] == 35:
                        team["id"] = None
        _publish(cls, {**story}, run_id="fixtures-card-no-id-tests", pulled_at=NOW)

    def setUp(self) -> None:
        cache.clear()

    def test_an_opponent_without_an_id_shows_by_name(self) -> None:
        [club] = season_payload(78, 2023)["fixtures"]["clubs"]
        self.assertEqual((club["name"], club["crest"]), ("Hamburger SV", None))


class CardWithoutItsDataTests(TransactionTestCase):
    """The card absent or broken, and everything else still working.

    A TransactionTestCase: in a TestCase the read holds a lock that the next publish waits for, for ever.
    """

    db: Path

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.addClassCleanup(_unpublish)  # the publishes outlive the tests' transactions
        tmp = Path(tempfile.mkdtemp())
        cls.addClassCleanup(shutil.rmtree, tmp, ignore_errors=True)
        cls.db = build_marts(tmp, story_pages(NOW), pulled_at=NOW)

    def setUp(self) -> None:
        self.publish()

    def publish(self) -> None:
        # The marts are built once for the class (dbt is most of the time); each publish only copies them.
        with patch("football.serving.run_dbt", return_value=[]):
            publish_marts(self.db, serving_conninfo(), run_id="fixtures-card-without-data-tests")
        cache.clear()

    def assert_all_works_without_a_card(self) -> None:
        payload = season_payload(39, 2025)
        self.assertEqual((payload["fixtures"], len(payload["matches"])), (None, 56))
        self.client.force_login(get_user_model().objects.create_superuser("a", "a@b.com", "pass"))
        for path in (*PATHS, reverse("admin:data_fixture_changelist")):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)

    def as_an_older_publish(self) -> None:
        """The newest publish as the code before the card would have logged it."""
        with connection.cursor() as cursor:
            cursor.execute("UPDATE serving.publish_log SET rows = rows - %s::text[]", [list(CARD_TABLES)])

    def test_new_code_on_old_data(self) -> None:
        self.as_an_older_publish()
        with connection.cursor() as cursor:
            for table in CARD_TABLES:
                cursor.execute(f"DROP TABLE serving.{table}")
        self.assert_all_works_without_a_card()

    def test_facts_left_from_before_a_revert_stay_hidden(self) -> None:
        self.as_an_older_publish()  # the three tables are still there, with old facts
        self.assert_all_works_without_a_card()

    def test_the_card_comes_with_the_next_publish(self) -> None:
        self.as_an_older_publish()
        self.assertIsNone(season_payload(39, 2025)["fixtures"])
        self.publish()
        self.assertEqual(season_payload(39, 2025)["fixtures"]["open"], 7)

    def test_a_fault_in_the_card_hides_the_card_and_tells_the_owner(self) -> None:
        broken = RuntimeError("broken")
        with patch("data.serving_payload._build_fixtures_card", side_effect=broken):
            # page_failed() itself stays real: it says nothing unless it is called while the error is being handled.
            with override_settings(ERROR_ALERTS=True), patch("home.error_alerts._report") as told:
                with self.assertLogs("data.serving_payload", "ERROR") as logged:
                    self.assertIsNone(season_payload(39, 2025)["fixtures"])
            self.assertEqual([call.args[0] for call in told.call_args_list], [broken])
            self.assertIn("39/2025", logged.output[0])
            cache.clear()
            self.assert_all_works_without_a_card()

    def test_a_table_without_a_column_hides_only_the_card(self) -> None:
        with connection.cursor() as cursor:
            cursor.execute("ALTER TABLE serving.dim_season_fixtures DROP COLUMN results_round")
        self.assert_all_works_without_a_card()
