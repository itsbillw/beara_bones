"""Tests of the data app: what a link to the football page shows (data/share_link.py)."""

import re
from pathlib import Path
from typing import Any
from unittest.mock import patch

from django.core.cache import cache
from django.http import QueryDict
from django.test import SimpleTestCase, TestCase, override_settings
from home import error_alerts

from data.serving_payload import published_version, season_payload
from data.share_link import CARDS, CLUB_CHARTS, LINK_WORDS, ShareLink, page_state, place_of, read_link
from football.testing import FIXED_LISTS, story_pages

from .helpers import _publish, made_up_season
from .test_fixtures_card import NOW

BASE = "league=39&season=2025"
POINTS = {"Arsenal": [3, 6, 9, 12], "Chelsea": [1, 2, 3, 4]}
# Matchweek 4 was postponed as a whole, so the fourth in the table's list is matchweek 5.
SEASON = made_up_season(POINTS, rounds=[1, 2, 3, 5], postponed=[4], playoffs=True, half_time=True)

ADDRESSES = [  # (the address, what its canonical query adds to BASE)
    ("", ""),
    ("v=152&week=2&show=race&season=2025&league=39", "&show=race&week=2&v=152"),
    ("show=race&by=position&clubs=bottom", "&show=race&by=position&clubs=bottom"),
    ("show=race&week=5", "&show=race&week=5"),
    ("show=race&week=4", "&show=race"),
    ("show=race&week=0", "&show=race"),
    ("show=race&week=playoffs", "&show=race"),
    ("show=fixtures&week=4", "&show=fixtures&week=4"),
    ("show=fixtures&week=playoffs", "&show=fixtures&week=playoffs"),
    ("show=table&week=2&table=ht", "&show=table&week=2&table=ht"),
    ("show=table&by=position", "&show=table"),
    ("show=records&week=2", "&show=records"),
    ("week=2&by=position", ""),
    ("view=team&team=2&against=1", "&view=team&team=2&against=1"),
    ("view=team&team=2&show=rating&against=1", "&view=team&team=2&show=rating"),
    ("view=team&team=2&against=2", "&view=team&team=2"),
    ("view=team&team=99", ""),
    ("view=team&team=2&show=race", "&view=team&team=2"),
    ("team=2", ""),
    ("view=team", ""),
    ("show=finish", ""),
    ("show=race&v=153", "&show=race"),
    ("show=nonsense&week=1_0&v=-3&by=&table=HT&utm_source=x", ""),
    ("show=race&week=\u0662", "&show=race"),
]


def read(address: str, payload: dict[str, Any] = SEASON, version: int | None = 152) -> tuple[ShareLink, list[str]]:
    found = read_link(QueryDict(address), payload, version)
    assert found is not None
    return found


class ReadLinkTests(SimpleTestCase):
    def test_each_address_has_one_canonical_form(self) -> None:
        for address, adds in ADDRESSES:
            with self.subTest(address):
                self.assertEqual(read(address)[0].query(), BASE + adds)

    def test_the_words_are_the_ones_agreed(self) -> None:
        """Links that people have sent must go on working."""
        self.assertEqual(
            list(CARDS),
            ["race", "table", "fixtures", "projection", "game-state", "ratings", "attack-defence", "records", "grid"],
        )
        self.assertEqual(list(CLUB_CHARTS), ["finish", "position", "rating"])
        self.assertEqual(LINK_WORDS, ("show", "week", "by", "clubs", "table", "against", "v"))

    def test_the_page_s_scripts_know_the_same_words(self) -> None:
        """They take them out of the address bar once the visitor has changed something."""
        script = Path(__file__).parents[1] / "static" / "data" / "js" / "season" / "dom.js"
        found = re.search(r'LINK_WORDS = "(.*?)"', script.read_text())
        assert found is not None
        self.assertEqual(tuple(found[1].split(" ")), LINK_WORDS)

    def test_names_a_part(self) -> None:
        for address, names in (
            ("", False),
            ("view=team&team=2", False),
            ("show=grid", True),
            ("view=team&team=2&against=1", True),
            ("v=1", True),
            ("show=nonsense", False),
        ):
            with self.subTest(address):
                self.assertIs(read(address)[0].names_a_part(), names)

    def test_half_time_needs_half_time_scores(self) -> None:
        without = made_up_season(POINTS)
        self.assertIsNone(read("show=table&table=ht", without)[0].table)
        self.assertEqual(read("show=table&table=away", without)[0].table, "away")

    def test_a_season_without_games_has_no_link(self) -> None:
        empty = {**SEASON, "matches": []}
        self.assertIsNone(read_link(QueryDict("show=race"), empty, 152))

    def test_without_a_publish_number_there_is_no_v(self) -> None:
        self.assertIsNone(read("v=1", version=None)[0].v)
        self.assertIsNone(read("v=0")[0].v)

    def test_numbers_are_plain_and_short(self) -> None:
        for word in ("1_0", "+1", " 1", "1.0", "1\n", "\u0661", "9" * 19, "9" * 5000):
            with self.subTest(word=word[:20]):
                link = read_link({"view": "team", "team": word, "week": word, "show": "race", "v": word}, SEASON, 152)
                assert link is not None
                self.assertEqual(link[0].query(), BASE + "&show=race")

    def test_a_club_s_id_can_be_below_zero(self) -> None:
        payload = {**SEASON, "teams": [{**SEASON["teams"][0], "id": -7}, SEASON["teams"][1]]}
        self.assertEqual(read("view=team&team=-7", payload)[0].team, -7)

    def test_place_of(self) -> None:
        self.assertEqual(place_of(read("show=race&week=5")[0], SEASON), 4)
        self.assertIsNone(place_of(read("show=race")[0], SEASON))
        self.assertIsNone(place_of(read("show=fixtures&week=playoffs")[0], SEASON))

    def test_words_that_don_t_fit_are_named(self) -> None:
        self.assertEqual(read("show=race&week=4")[1], ["week"])
        self.assertEqual(read("utm_source=x&league=39")[1], [])
        self.assertEqual(read("view=team&team=99&show=nonsense")[1], ["view", "team", "show"])
        self.assertEqual(read("show=race&week=2")[1], [])

    def test_without_the_fixtures_card(self) -> None:
        link, misfits = read("show=fixtures&week=2", made_up_season(POINTS, card=False))
        self.assertEqual((link.show, link.week, misfits), (None, None, ["show", "week"]))

    def test_page_state(self) -> None:
        nothing = dict.fromkeys(("k", "page", "by", "clubs", "table", "against"))
        for address, expected in (
            ("", None),
            ("week=2", None),
            ("show=race&week=5&by=position&clubs=top", {"show": "race", "k": 4, "by": "position", "clubs": "top"}),
            ("show=table&week=2&table=away", {"show": "table", "k": 2, "table": "away"}),
            ("show=fixtures&week=2", {"show": "fixtures", "page": 2}),  # the fixtures' week moves nothing else
            ("show=fixtures&week=playoffs", {"show": "fixtures", "page": "playoffs"}),
            ("view=team&team=2", {"show": "club"}),
            ("view=team&team=2&against=1", {"show": "club", "against": 1}),
            ("view=team&team=2&show=rating", {"show": "rating"}),
        ):
            with self.subTest(address):
                state = page_state(read(address)[0], SEASON)
                self.assertEqual(state, None if expected is None else nothing | expected)


class LinkPageTests(TestCase):
    """The page's tags, over the made-up story (football.testing.story_pages)."""

    @classmethod
    def setUpTestData(cls) -> None:
        _publish(cls, {**story_pages(NOW)}, run_id="share-link-tests", pulled_at=NOW, lists=FIXED_LISTS)

    def setUp(self) -> None:
        cache.clear()

    def assert_address(self, path: str, canonical: str) -> str:
        """The page answers, with `canonical` as its canonical address and og:url; returns its HTML."""
        response = self.client.get(path)
        self.assertEqual(response.status_code, 200)
        written = f"http://testserver{canonical}".replace("&", "&amp;")
        self.assertContains(response, f'<link rel="canonical" href="{written}" />')
        self.assertContains(response, f'<meta property="og:url" content="{written}" />')
        return response.content.decode()

    def test_canonical_address(self) -> None:
        for path, canonical in (
            ("/data", "/data"),
            ("/data?league=39&season=2025", f"/data?{BASE}"),
            ("/data?season=2025&show=race&league=39", f"/data?{BASE}&show=race"),
            ("/data?league=39", f"/data?{BASE}"),
            ("/data?show=race", f"/data?{BASE}&show=race"),
            ("/data?utm_source=x", "/data"),
            ("/data?show=nonsense&view=team&team=999", "/data"),
            ("/data?league=40", "/data?league=40&season=2025"),
        ):
            with self.subTest(path):
                self.assert_address(path, canonical)

    def test_a_league_and_season_are_read_as_in_a_link(self) -> None:
        """What isn't a plain number isn't there, for the page and for its canonical address alike."""
        for odd in ("%2040", "40%20", "%2B40", "4_0", "\u0664\u0660", "9" * 19, "forty", ""):
            with self.subTest(league=odd):
                self.assert_address(f"/data?league={odd}", "/data")
                self.assertEqual(self.client.get(f"/data?league={odd}").context["league_id"], 39)
                self.assertEqual(self.client.get(f"/data/api/season?league={odd}").json()["league"]["id"], 39)
        for odd in ("%202024", "2_024", "9" * 19):
            with self.subTest(season=odd):
                self.assert_address(f"/data?league=40&season={odd}", "/data?league=40&season=2025")
                self.assertEqual(self.client.get(f"/data?league=40&season={odd}").context["season"], 2025)

    def test_the_page_tells_its_scripts_what_a_link_needs(self) -> None:
        """The update's number, also when a season without games is open: another may be picked from it."""
        for query in ("", f"?{BASE}&show=race&v=1", "?league=39&season=1999"):
            with self.subTest(query):
                response = self.client.get(f"/data{query}")
                self.assertContains(response, f'data-update="{published_version()}"')
                self.assertContains(response, 'data-page-url="/data"')
                self.assertContains(response, 'data-preview-url="/data/preview.jpg"')

    def test_a_fault_costs_the_link_its_update_and_not_the_page(self) -> None:
        with patch("data.views.published_version", side_effect=ValueError("made up")), self.assertLogs("data.views"):
            self.assertContains(self.client.get("/data"), 'data-update=""')

    def test_noindex_only_for_a_part_of_the_page(self) -> None:
        club = season_payload(39, 2025)["teams"][0]["id"]
        tag = '<meta name="robots" content="noindex">'
        for query, there in (
            ("", False),
            (f"?{BASE}", False),
            (f"?{BASE}&view=team&team={club}", False),
            (f"?{BASE}&show=grid", True),
            (f"?{BASE}&v={published_version()}", True),
        ):
            with self.subTest(query):
                html = self.client.get(f"/data{query}").content.decode()
                self.assertEqual(html.count(tag), int(there))

    def test_the_scripts_are_told_what_to_open(self) -> None:
        response = self.client.get(f"/data?{BASE}&show=race&by=position")
        self.assertContains(
            response,
            '<script id="fd-link" type="application/json">{"show": "race", "k": null, "page": null, '
            '"by": "position", "clubs": null, "table": null, "against": null}</script>',
        )
        self.assertNotContains(self.client.get(f"/data?{BASE}"), 'id="fd-link"')
        self.assertNotContains(self.client.get("/data"), 'id="fd-link"')

    def test_the_page_opens_on_the_link_s_club_or_on_none(self) -> None:
        club = season_payload(39, 2025)["teams"][0]["id"]
        for word, team in (
            (f"{club}", club),
            ("-7", -7),  # no club of this season, which the scripts see
            (f"%2B{club}", None),
            (f"%20{club}", None),
            (f"{club}_0", None),
            ("\u0661", None),
            ("9" * 30, None),
            ("", None),
        ):
            for view in ("", "&view=team"):  # the page also takes a club without the tab
                with self.subTest(word, view=view):
                    response = self.client.get(f"/data?{BASE}{view}&team={word}")
                    self.assertContains(response, f'data-team="{"" if team is None else team}"')

    def test_a_season_without_games_keeps_today_s_tags(self) -> None:
        html = self.assert_address("/data?league=39&season=1999&show=race", "/data")
        self.assertNotIn('name="robots"', html)
        self.assertNotIn('id="fd-link"', html)

    def test_odd_addresses_still_answer(self) -> None:
        for query in (
            "league=999999999999999999999",
            "league=39&season=999999999999999999999",
            f"league={'9' * 18}&season={'9' * 18}",
            "league=-999999999999&season=-1",
            "league=%2039&season=%202025",
            "team=abc",
            "view=team&team=abc",
            "week[]=1",
            f"{BASE}&show=race&week=999999999999999999999",
            f"{BASE}&show=race&show=grid",
            "by=" + "x" * 5000,
        ):
            with self.subTest(query[:60]):
                self.assertEqual(self.client.get(f"/data?{query}").status_code, 200)

    def test_a_fault_hides_the_link_and_tells_the_owner(self) -> None:
        broken = RuntimeError("broken")
        with patch("data.views.read_link", side_effect=broken):
            # page_failed() itself stays real: it says nothing unless it is called while the error is being handled.
            with override_settings(ERROR_ALERTS=True), patch("home.error_alerts._report") as told:
                with self.assertLogs("data.views", "ERROR"):
                    for path in ("/data", f"/data?{BASE}&show=race"):
                        with self.subTest(path):
                            html = self.assert_address(path, "/data")
                            self.assertNotIn('name="robots"', html)
                            self.assertNotIn('id="fd-link"', html)
        self.assertEqual([call.args[0] for call in told.call_args_list], [broken, broken])

    @override_settings(ERROR_ALERTS=True)
    def test_the_owner_s_message_names_the_page(self) -> None:
        error_alerts._recent.clear()
        with (
            patch("home.error_alerts.notify", return_value=True) as notify,
            patch("data.views.read_link", side_effect=RuntimeError("broken")),
            self.assertLogs(level="ERROR"),
        ):
            self.client.get(f"/data?{BASE}&show=race")
            error_alerts.wait()
        notify.assert_called_once()
        self.assertIn("Page: GET /data\n", notify.call_args.args[0])

    def test_the_made_up_season_has_the_shape_of_a_real_one(self) -> None:
        real = season_payload(39, 2025)
        self.assertEqual(SEASON.keys(), real.keys())
        for part in ("league", "season", "fixtures", "table_facts", "game_state"):
            with self.subTest(part):
                self.assertEqual(SEASON[part].keys(), real[part].keys())
        for part in ("teams", "matches"):
            with self.subTest(part):
                self.assertEqual(SEASON[part][0].keys(), real[part][0].keys())
        for part in ("snapshots", "table", "series", "team_stats"):
            with self.subTest(part):
                self.assertEqual(len(SEASON[part][0]), len(real[part][0]))
        playoffs = season_payload(40, 2024)["fixtures"]["playoffs"]
        self.assertEqual(SEASON["fixtures"]["playoffs"][0].keys(), playoffs[0].keys())
