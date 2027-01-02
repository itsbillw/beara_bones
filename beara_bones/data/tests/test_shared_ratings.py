"""Tests of the data app: ratings that follow a club between the two English leagues (ADR-0029)."""

import shutil
import tempfile
from pathlib import Path
from typing import Any
from unittest.mock import patch

from django.core.cache import cache
from django.db import connection
from django.test import SimpleTestCase, TestCase, TransactionTestCase, override_settings
from django.urls import reverse

from data.models import League, Season
from data.publishing import serving_conninfo
from data.serving_models import ServingEloRating
from data.serving_payload import _season_words, club_elo, elo_history
from football.seasons import season_label
from football.serving import publish_marts
from football.testing import FIXED_LISTS, build_marts, story_pages

from .helpers import _publish, _unpublish
from .test_fixtures_card import NOW

LEEDS, LEICESTER, ARSENAL, GERMANS = 11, 6, 1, 31  # up in 2025, down in 2025, never moved, in another league
MOVERS = [6, 7, 8, 11, 12, 13]


def _names_in_admin() -> None:
    """The leagues as somebody typed them in the admin, which isn't what the supplier calls them."""
    for order, (league, name) in enumerate(((39, "The Premier League"), (40, "The Championship"), (78, "Bundesliga"))):
        League.objects.update_or_create(id=league, defaults={"name": name, "order": order})


def _run(sql: str, *params: Any) -> None:
    with connection.cursor() as cursor:
        cursor.execute(sql, params)


class SharedRatingsTests(TestCase):
    """The ratings over the made-up story (football.testing.story_pages), seen at NOW."""

    @classmethod
    def setUpTestData(cls) -> None:
        _publish(cls, {**story_pages(NOW)}, run_id="shared-ratings-tests", pulled_at=NOW, lists=FIXED_LISTS)
        _names_in_admin()

    def setUp(self) -> None:
        cache.clear()

    def club(self, league: int, team: int) -> dict[str, Any]:
        found = club_elo(league, team)
        assert found is not None
        return found

    def get(self, **params: Any) -> Any:
        return self.client.get("/data/api/elo/club", params)

    # --- What a league's ratings say about the scale ------------------------------------

    def test_each_league_names_the_two_and_the_clubs_that_moved(self) -> None:
        same = {
            "leagues": ["The Premier League", "The Championship"],
            "since": "2024/25",
            "movers": MOVERS,
            "club_url": "/data/api/elo/club",
        }
        self.assertEqual(elo_history(39)["shared"], {**same, "other": "The Championship"})
        self.assertEqual(elo_history(40)["shared"], {**same, "other": "The Premier League"})

    def test_a_league_on_a_scale_of_its_own_shares_nothing(self) -> None:
        self.assertTrue(elo_history(78)["teams"])
        self.assertIsNone(elo_history(78)["shared"])

    def test_since_is_the_top_leagues_first_rated_season(self) -> None:
        _run("INSERT INTO serving.fct_elo_seasons VALUES (40, 2023, 19600, 19800)")
        for league in (39, 40):
            with self.subTest(league=league):
                cache.clear()
                self.assertEqual(elo_history(league)["shared"]["since"], "2024/25")

    def test_a_season_that_has_not_kicked_off_does_not_end_the_sharing(self) -> None:
        for league in (39, 40):
            before = (elo_history(league)["shared"], club_elo(league, LEEDS))
            _run("UPDATE serving.dim_season_table SET rating_scale = NULL WHERE season = 2025 AND league = %s", league)
            cache.clear()
            with self.subTest(league=league):
                self.assertEqual((elo_history(league)["shared"], club_elo(league, LEEDS)), before)

    def test_a_league_that_is_not_in_the_admin_has_the_suppliers_name(self) -> None:
        League.objects.filter(id=40).delete()
        self.assertEqual(elo_history(39)["shared"]["leagues"], ["The Premier League", "Championship"])

    def test_a_third_league_on_the_scale_is_a_fault_and_not_a_guess(self) -> None:
        _run("UPDATE serving.dim_season_table SET rating_scale = 39 WHERE league = 78")
        with self.assertLogs("data.serving_payload", "ERROR"):
            found = elo_history(39)
        self.assertIsNone(found["shared"])
        self.assertTrue(found["teams"])

    # --- One club's line ----------------------------------------------------------------

    def test_one_line_through_both_leagues(self) -> None:
        for team, first, then in ((LEEDS, 40, 39), (LEICESTER, 39, 40)):
            with self.subTest(team=team):
                expected = [
                    list(row)
                    for league, year in ((first, 2024), (then, 2025))
                    for row in ServingEloRating.objects.filter(league=league, team_key=team, season=year)
                    .order_by("seq")
                    .values_list("day", "season", "rating")
                ]
                found = self.club(39, team)
                self.assertEqual(found["series"], expected)
                self.assertEqual({point[1] for point in found["series"]}, {2024, 2025})
                self.assertEqual(self.club(40, team), found)

    def test_the_line_has_every_season_of_either_league_from_the_earlier_start_to_the_later_end(self) -> None:
        _run("UPDATE serving.fct_elo_seasons SET start_day = 100, end_day = 200 WHERE league = 39 AND season = 2024")
        _run("UPDATE serving.fct_elo_seasons SET start_day = 90, end_day = 190 WHERE league = 40 AND season = 2024")
        _run("UPDATE serving.fct_elo_seasons SET start_day = 300, end_day = 400 WHERE season = 2025")
        _run("INSERT INTO serving.fct_elo_seasons VALUES (39, 2023, 10, 20), (78, 2022, 1, 2)")  # one of the two; other
        self.assertEqual(
            self.club(40, LEEDS)["seasons"],
            [
                {"year": 2023, "label": "2023/24", "start": 10, "end": 20},
                {"year": 2024, "label": "2024/25", "start": 90, "end": 200},
                {"year": 2025, "label": "2025/26", "start": 300, "end": 400},
            ],
        )

    def test_the_lower_league_is_the_same_whichever_page_asks(self) -> None:
        for league in (39, 40):
            with self.subTest(league=league):
                self.assertEqual(
                    self.club(league, LEEDS)["lower"], {"name": "The Championship", "years": [2024], "text": "2024/25"}
                )
                self.assertEqual(self.club(league, LEICESTER)["lower"]["years"], [2025])

    def test_seasons_have_the_labels_of_the_ratings(self) -> None:
        Season.objects.update_or_create(api_year=2024, defaults={"display": "2024-25, as typed"})
        found = self.club(39, LEEDS)
        self.assertEqual([s["label"] for s in found["seasons"]], [s["label"] for s in elo_history(39)["seasons"]])
        self.assertEqual(found["lower"]["text"], "2024-25, as typed")
        self.assertEqual(elo_history(39)["shared"]["since"], "2024-25, as typed")

    def test_the_name_is_the_latest_one(self) -> None:
        _run("UPDATE serving.fct_elo_ratings SET name = 'Old name' WHERE league = 40 AND team_key = %s", LEEDS)
        for league in (39, 40):
            with self.subTest(league=league):
                self.assertEqual(self.club(league, LEEDS)["name"], "Leeds")

    # --- The address --------------------------------------------------------------------

    def test_the_address_gives_the_line(self) -> None:
        self.assertEqual(reverse("data:elo_club_api"), "/data/api/elo/club")
        response = self.get(league=39, team=LEEDS)
        self.assertEqual((response.status_code, response.json()), (200, club_elo(39, LEEDS)))
        self.assertEqual(response["Cache-Control"], "public, no-cache")
        seen = {"If-None-Match": response["ETag"]}
        again = self.client.get("/data/api/elo/club", {"league": 39, "team": LEEDS}, headers=seen)
        self.assertEqual(again.status_code, 304)
        self.assertEqual(self.client.post("/data/api/elo/club").status_code, 405)

    def test_a_found_line_is_kept(self) -> None:
        first = club_elo(39, LEEDS)
        with self.assertNumQueries(0):
            self.assertEqual(club_elo(39, LEEDS), first)

    def test_missing_and_bad_numbers(self) -> None:
        for bad in ({}, {"league": 39}, {"team": LEEDS}, {"league": "x", "team": LEEDS}, {"league": 39, "team": "1.5"}):
            with self.subTest(params=bad):
                response = self.get(**bad)
                self.assertEqual((response.status_code, list(response.json())), (400, ["error"]))
                self.assertNotIn("public", response.get("Cache-Control", ""))

    def test_no_line_to_give(self) -> None:
        for league, team in (
            (78, GERMANS),  # a league that shares no scale
            (39, ARSENAL),  # a club that never moved
            (39, GERMANS),
            (78, LEEDS),  # moved, but not in this league
            (39, 999),
            (4242, LEEDS),
            (10**30, LEEDS),  # numbers the database has no room for
            (39, -(10**30)),
        ):
            with self.subTest(league=league, team=team):
                response = self.get(league=league, team=team)
                self.assertEqual((response.status_code, list(response.json())), (404, ["error"]))
                self.assertFalse(response.has_header("ETag"))
                self.assertNotIn("public", response.get("Cache-Control", ""))

    def test_nothing_is_kept_after_a_404(self) -> None:
        _run("UPDATE serving.dim_season_table SET rating_scale = NULL")
        self.assertEqual(self.get(league=39, team=LEEDS).status_code, 404)
        _run("UPDATE serving.dim_season_table SET rating_scale = 39 WHERE league IN (39, 40)")
        self.assertEqual(self.get(league=39, team=LEEDS).status_code, 200)  # the cache wasn't cleared


class SeasonWordsTests(SimpleTestCase):
    def test_seasons_in_a_sentence(self) -> None:
        for years, words in (
            ([*range(2011, 2020), 2023, 2024], "2011/12 to 2019/20, 2023/24 and 2024/25"),
            ([2024], "2024/25"),
            ([2023, 2024], "2023/24 and 2024/25"),
            ([2022, 2023, 2024], "2022/23 to 2024/25"),
            ([2011, 2013, 2015], "2011/12, 2013/14 and 2015/16"),
            ([2011, 2012, 2013, 2020, 2021, 2022], "2011/12 to 2013/14 and 2020/21 to 2022/23"),
        ):
            with self.subTest(years=years):
                self.assertEqual(_season_words({year: season_label(year) for year in years}), words)


class SharedRatingsWithoutTheirDataTests(TransactionTestCase):
    """The shared scale absent or broken, and the league's own ratings still showing.

    A TransactionTestCase, as in test_table_facts.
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
        with patch("football.serving.run_dbt", return_value=[]):
            publish_marts(self.db, serving_conninfo(), run_id="shared-ratings-without-data-tests")
        cache.clear()

    def assert_only_the_league_s_own_ratings(self) -> None:
        for league in (39, 40):
            with self.subTest(league=league):
                response = self.client.get("/data/api/elo", {"league": league})
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.json()["teams"])
                self.assertIsNone(response.json()["shared"])

    def as_an_older_publish(self) -> None:
        """The newest publish as the code before the table's facts would have logged it."""
        _run("UPDATE serving.publish_log SET rows = rows - 'dim_season_table'")

    def test_an_update_from_before_the_tables(self) -> None:
        self.as_an_older_publish()  # the table is still there, as after a revert
        self.assert_only_the_league_s_own_ratings()
        self.assertEqual(self.client.get("/data/api/elo/club", {"league": 39, "team": LEEDS}).status_code, 404)
        cache.clear()
        _run("DROP TABLE serving.dim_season_table")  # and as on the live site today
        self.assert_only_the_league_s_own_ratings()
        self.assertEqual(self.client.get("/data/api/elo/club", {"league": 39, "team": LEEDS}).status_code, 404)

    def test_a_fault_hides_only_the_sharing_and_tells_the_owner(self) -> None:
        broken = RuntimeError("broken")
        with patch("data.serving_payload._build_shared_ratings", side_effect=broken):
            # page_failed() itself stays real: it says nothing unless it is called while the error is being handled.
            with override_settings(ERROR_ALERTS=True), patch("home.error_alerts._report") as told:
                with self.assertLogs("data.serving_payload", "ERROR") as logged:
                    self.assert_only_the_league_s_own_ratings()
        self.assertEqual([call.args[0] for call in told.call_args_list], [broken, broken])
        self.assertEqual(len(logged.output), 2)
        self.assertIn("league 39", logged.output[0])
