"""Tests of the data app: a link to the football page in words (data/headlines.py) and the page that carries them."""

import json
from collections.abc import Sequence
from datetime import UTC, date, datetime
from io import StringIO
from typing import Any
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.core.cache import cache
from django.core.management import CommandError, call_command
from django.db import connection
from django.http import QueryDict
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils.html import escape
from urllib3 import HTTPResponse
from urllib3.exceptions import MaxRetryError

from data import how_it_works
from data.headlines import Words, words_for
from data.management.commands.list_headlines import headlines_of
from data.models import PipelineRun
from data.serving_payload import elo_history, published_version, season_payload
from data.share_link import CARDS, read_link
from football.testing import FIXED_LISTS, story_pages

from .helpers import _publish, made_up_season
from .test_fixtures_card import NOW

UPDATED = date(2027, 1, 1)
AS_OF = "As of 1 January 2027"
MASCOT_ALT = "itsbillw: a Django playground on a Raspberry Pi"

HEADLINES: list[tuple[dict[str, list[int]], dict[str, Any], str, str, str]] = [
    # points after each matchweek, the season's options, what the address adds, headline, when
    ({"Arsenal": [3, 41], "Chelsea": [3, 36]}, {}, "", "Arsenal lead by 5 points", AS_OF),
    ({"Arsenal": [3, 37], "Chelsea": [3, 36]}, {}, "", "Arsenal lead by 1 point", AS_OF),
    (
        {"Arsenal": [47], "Chelsea": [47], "Hull City": [14]},
        {},
        "",
        "Arsenal and Chelsea are level on 47 points",
        AS_OF,
    ),
    ({"Arsenal": [47], "Chelsea": [47], "Leeds": [47]}, {}, "", "Three clubs are level on 47 points", AS_OF),
    ({f"Club {n}": [3] for n in range(11)}, {}, "", "11 clubs are level on 3 points", AS_OF),
    ({"Arsenal": [6, 9], "Chelsea": [1, 12]}, {}, "&week=1", "Arsenal led by 5 points", "After matchweek 1"),
    (
        {"Arsenal": [3, 6], "Chelsea": [3, 4]},
        {},
        "&week=1",
        "Arsenal and Chelsea were level on 3 points",
        "After matchweek 1",
    ),
    # Matchweek 18 is being played, and a game of 23 was brought forward.
    (
        {"Arsenal": [40, 43], "Chelsea": [38, 41]},
        {"rounds": [18, 23], "open_round": 18},
        "&week=18",
        "Arsenal led by 2 points",
        "Matchweek 18, as of 1 January 2027",
    ),
    (
        {"Arsenal": [70], "Chelsea": [70]},
        {"final": True, "champion": "Arsenal"},
        "",
        "Arsenal won the league",
        "Final table",
    ),
    (
        {"Barcelona": [76], "Real Madrid": [76]},
        {"final": True},
        "",
        "Barcelona and Real Madrid finished level on 76 points",
        "Final table",
    ),
    ({"Arsenal": [85], "Chelsea": [80]}, {"final": True}, "", "Arsenal finished top, with 85 points", "Final table"),
    ({"Arsenal": [85], "Chelsea": [80]}, {"facts": False}, "", "Arsenal are top, with 85 points", AS_OF),
    ({"Arsenal": [47], "Chelsea": [47]}, {"facts": False}, "", "Arsenal and Chelsea are level on 47 points", AS_OF),
    (
        {"Arsenal": [3, 6], "Chelsea": [1, 2]},
        {"facts": False, "card": False},
        "&week=1",
        "Arsenal led by 2 points",
        "After matchweek 1",
    ),
    ({"Arsenal": [0], "Chelsea": [0]}, {"starts": "2027-08-14T19:00:00+00:00"}, "", "Starts on 14 August 2027", AS_OF),
    ({"Arsenal": [0], "Chelsea": [0]}, {"starts": None}, "", "Not started yet", AS_OF),
]
BOTTOM: list[tuple[dict[str, list[int]], dict[str, Any], str, str, str]] = [  # the race with &clubs=bottom
    ({"Arsenal": [41], "Hull City": [14]}, {}, "", "Hull City are bottom, with 14 points", AS_OF),
    ({"Arsenal": [41], "Derby": [-3]}, {}, "", "Derby are bottom, with \u22123 points", AS_OF),
    (
        {"Arsenal": [41], "Hull City": [14], "Leeds": [14]},
        {},
        "",
        "Hull City and Leeds are level at the bottom, on 14 points",
        AS_OF,
    ),
    (
        {"Arsenal": [6, 9], "Hull City": [1, 2]},
        {},
        "&week=1",
        "Hull City were bottom, with 1 point",
        "After matchweek 1",
    ),
    (
        {"Arsenal": [41], "Hull City": [14]},
        {"final": True},
        "",
        "Hull City finished bottom, with 14 points",
        "Final table",
    ),
    (
        {"Arsenal": [41], "Hull City": [14], "Leeds": [14]},
        {"final": True},
        "",
        "Hull City and Leeds finished level at the bottom, on 14 points",
        "Final table",
    ),
]


def words(
    address: str,
    payload: dict[str, Any],
    *,
    updated: date = UPDATED,
    ratings: dict[str, Any] | None = None,
) -> Words:
    """The words for an address, read as the page reads it."""
    found = read_link(QueryDict(address), payload, 1)
    assert found is not None
    return words_for(found[0], payload, updated, ratings)


def played(points: dict[str, list[int]] | None = None, **options: Any) -> dict[str, Any]:
    """A Premier League 2026/27 on made-up figures; Arsenal lead by 5 points unless told otherwise."""
    payload = made_up_season(points or {"Arsenal": [41], "Leeds United": [36]}, **options)
    payload["season"]["label"] = "2026/27"
    return payload


def rated(**clubs: list[tuple[int, int]]) -> dict[str, Any]:
    """Elo history as elo_history gives it: for each club id ("c1"), its (season, rating) in the order played."""
    return {
        "teams": {
            name[1:]: {"series": [[day, year, rating] for day, (year, rating) in enumerate(games)]}
            for name, games in clubs.items()
        }
    }


class RaceAndTableHeadlineTests(SimpleTestCase):
    def check(self, rows: list[tuple[dict[str, list[int]], dict[str, Any], str, str, str]], *addresses: str) -> None:
        for points, options, adds, headline, when in rows:
            # A matchweek is read only for the race and the table, so the rows that name one stop there.
            also = () if "week" in adds else ("show=grid", "")
            for address in (*addresses, *also):
                with self.subTest(headline=headline, address=address + adds):
                    found = words(address + adds, made_up_season(points, **options))
                    self.assertEqual((found.headline, found.when), (headline, when))
                    self.assertEqual(found.description, f"{headline}. {when}.")

    def test_the_race_and_the_table(self) -> None:
        self.check(HEADLINES, "show=race", "show=table")

    def test_the_bottom_of_the_race(self) -> None:
        for points, options, adds, headline, when in BOTTOM:
            with self.subTest(headline):
                found = words("show=race&clubs=bottom" + adds, made_up_season(points, **options))
                self.assertEqual((found.headline, found.when), (headline, when))

    def test_the_matchweek_being_played_can_be_said_to_be_after_once_the_season_is_over(self) -> None:
        payload = made_up_season({"Arsenal": [3, 6], "Chelsea": [1, 2]}, final=True, open_round=1)
        self.assertEqual(words("show=race&week=1", payload).when, "After matchweek 1")

    def test_the_latest_matchweek_named_by_number_is_not_an_earlier_one(self) -> None:
        payload = made_up_season({"Arsenal": [3, 6], "Chelsea": [1, 2]}, open_round=2)
        found = words("show=race&week=2", payload)
        self.assertEqual((found.headline, found.when), ("Arsenal lead by 4 points", AS_OF))


class OtherCardTests(SimpleTestCase):
    def test_the_table_s_views_claim_nothing(self) -> None:
        for view, headline in (
            ("home", "League table: home games"),
            ("away", "League table: away games"),
            ("form", "League table: last six games"),
            ("ht", "League table: if games ended at half time"),
        ):
            for final, when in ((False, AS_OF), (True, "At the end of the season")):
                with self.subTest(view, final=final):
                    found = words(f"show=table&table={view}", played(half_time=True, final=final))
                    self.assertEqual((found.headline, found.when), (headline, when))
        earlier = played({"Arsenal": [3, 6], "Chelsea": [1, 2]}, final=True)
        self.assertEqual(words("show=table&table=home&week=1", earlier).when, "After matchweek 1")

    def fixtures_headline(self, dates: Sequence[str | None], **change: Any) -> str:
        """The headline for matchweek 18 with one game on each of `dates`; `change` alters its last game."""
        payload = made_up_season({f"Club {n}": [3] for n in range(2 * len(dates))}, rounds=[18])
        for game, day in zip(payload["matches"], dates, strict=True):
            game["date"] = None if day is None else f"{day}+00:00"
        payload["matches"][-1].update(change)
        return words("show=fixtures&week=18", payload).headline

    def test_fixtures_dates(self) -> None:
        for dates, headline in (
            (["2026-12-29T20:00:00", "2026-12-30T20:00:00"], "Matchweek 18: 29 to 30 December"),
            (["2027-01-02T15:00:00", "2026-12-30T20:00:00"], "Matchweek 18: 30 December to 2 January"),
            (["2027-04-30T15:00:00", "2027-05-02T15:00:00"], "Matchweek 18: 30 April to 2 May"),
            # Half past eleven at night in London is the next day in Madrid.
            (["2026-12-31T23:30:00", "2027-01-01T15:00:00"], "Matchweek 18: 1 January"),
            ([None, None], "Matchweek 18"),
        ):
            with self.subTest(headline):
                self.assertEqual(self.fixtures_headline(dates), headline)

    def test_a_moved_game_doesn_t_date_the_matchweek_unless_all_moved(self) -> None:
        both = ["2026-12-29T20:00:00", "2027-03-02T20:00:00"]
        for change in ({"status": "PST"}, {"state": "cancelled"}):
            with self.subTest(change):
                self.assertEqual(self.fixtures_headline(both, **change), "Matchweek 18: 29 December")
                self.assertEqual(self.fixtures_headline(["2027-03-02T20:00:00"], **change), "Matchweek 18: 2 March")
        payload = made_up_season({f"Club {n}": [3] for n in range(4)}, rounds=[18])
        payload["matches"][0]["date"] = "2026-12-29T20:00:00+00:00"
        payload["matches"][1]["date"] = "2027-03-02T20:00:00+00:00"
        payload["fixtures"]["rearranged"] = [1]
        self.assertEqual(words("show=fixtures", payload).headline, "Matchweek 18: 29 December")

    def test_fixtures_of_the_play_offs_and_of_a_finished_season(self) -> None:
        payload = made_up_season({"Arsenal": [3], "Chelsea": [1]}, playoffs=True, final=True)
        game = payload["fixtures"]["playoffs"][0]
        payload["fixtures"]["playoffs"] = [
            {**game, "date": "2027-05-10T19:00:00+00:00"},
            {**game, "date": "2027-05-24T14:00:00+00:00"},
        ]
        found = words("show=fixtures&week=playoffs", payload)
        self.assertEqual((found.headline, found.when), ("Play-offs: 10 to 24 May", AS_OF))
        payload["fixtures"]["open"] = "playoffs"
        self.assertEqual(words("show=fixtures", payload).headline, "Play-offs: 10 to 24 May")

    def attack(self, goals: list[tuple[int, int]], names: list[str] | None = None, **options: Any) -> Words:
        """The words for attack and defence, with each club's (games, goals scored)."""
        names = names or ["Arsenal", "Chelsea", "Leeds", "Hull City"][: len(goals)]
        payload = made_up_season({name: [3] for name in names}, **options)
        for row, (games, scored) in zip(payload["table"], goals, strict=True):
            row[1], row[5] = games, scored
        return words("show=attack-defence", payload)

    def test_best_attack_is_goals_per_game(self) -> None:
        for goals, headline in (
            ([(11, 21), (10, 20)], "Chelsea have the best attack"),
            ([(10, 20), (5, 10), (10, 1)], "Arsenal and Chelsea have the best attack"),
            ([(10, 20), (5, 10), (1, 2)], "Three clubs have the best attack"),
            ([(10, 20), (0, 0)], "Arsenal have the best attack"),
        ):
            with self.subTest(headline):
                found = self.attack(goals)
                self.assertEqual((found.headline, found.when), (headline, AS_OF))
        over = self.attack([(10, 20), (10, 10)], final=True)
        self.assertEqual((over.headline, over.when), ("Arsenal had the best attack", "At the end of the season"))

    def test_ratings_come_from_each_club_s_last_of_the_season(self) -> None:
        ratings = rated(c1=[(2025, 1700), (2025, 1636), (2026, 1900)], c2=[(2024, 1800), (2025, 1500)])
        found = words("show=ratings", played(), ratings=ratings)
        self.assertEqual((found.headline, found.when), ("Arsenal are rated highest, on 1636", AS_OF))
        over = words("show=ratings", played(final=True), ratings=ratings)
        self.assertEqual(
            (over.headline, over.when), ("Arsenal were rated highest, on 1636", "At the end of the season")
        )
        level = rated(c1=[(2025, 1636)], c2=[(2025, 1636)])
        self.assertEqual(
            words("show=ratings", played(), ratings=level).headline,
            "Arsenal and Leeds United are rated highest, on 1636",
        )

    def test_a_season_without_ratings_gets_the_table_s_words(self) -> None:
        for ratings in (None, rated(c1=[(2024, 1636)]), {"teams": {}}):
            for final in (False, True):
                with self.subTest(ratings=ratings, final=final):
                    payload = played(final=final)
                    found = words("show=ratings", payload, ratings=ratings)
                    table = words("show=table", payload)
                    self.assertEqual(
                        (found.headline, found.label, found.alt, found.when),
                        (table.headline, table.label, table.alt, table.when),
                    )
                    self.assertEqual(found.title, "Elo ratings: Premier League 2026/27")

    def test_a_club_and_its_charts(self) -> None:
        points = {f"Club {n}": [60 - n] for n in range(8)} | {"Leeds United": [34]}
        for adds in ("", "&show=finish", "&show=position", "&show=rating"):
            with self.subTest(adds):
                found = words(f"view=team&team=9{adds}", played(points))
                self.assertEqual((found.headline, found.when), ("Leeds United: 9th with 34 points", AS_OF))
        over = words("view=team&team=9", played(points, final=True))
        self.assertEqual((over.headline, over.when), ("Leeds United finished 9th, with 34 points", "Final table"))

    def test_places_are_said_as_they_are_read(self) -> None:
        payload = played({f"Club {n}": [60 - n] for n in range(24)})
        for club, place in ((1, "1st"), (2, "2nd"), (3, "3rd"), (4, "4th"), (11, "11th"), (13, "13th"), (22, "22nd")):
            with self.subTest(place):
                self.assertIn(f": {place} with ", words(f"view=team&team={club}", payload).headline)

    def test_every_card_but_the_fixtures_waits_for_the_first_game(self) -> None:
        for starts, headline in (("2027-08-14T19:00:00+00:00", "Starts on 14 August 2027"), (None, "Not started yet")):
            payload = made_up_season({"Arsenal": [0], "Chelsea": [0]}, starts=starts)
            addresses = [f"show={card}" for card in CARDS if card != "fixtures"]
            for address in [*addresses, "", "view=team&team=1", "view=team&team=1&show=rating"]:
                with self.subTest(address, starts=starts):
                    found = words(address, payload, ratings=rated(c1=[(2025, 1636)]))
                    self.assertEqual((found.headline, found.when), (headline, AS_OF))
                    # There is no chart yet, so nothing is described as one.
                    self.assertEqual(found.alt, found.description)
        fixtures = words("show=fixtures", made_up_season({"Arsenal": [0], "Chelsea": [0]}, starts=None))
        self.assertEqual(fixtures.headline, "Matchweek 1")


class OtherWordTests(SimpleTestCase):
    def test_every_card_s_title_is_its_name_then_the_season(self) -> None:
        for card, name in CARDS.items():
            with self.subTest(card):
                found = words(f"show={card}", played())
                self.assertEqual(found.title, f"{name}: Premier League 2026/27")

    def test_title_and_label(self) -> None:
        season = "Premier League 2026/27"
        for address, title, label in (
            ("", "Football data", "The season race"),
            ("show=race", "The season race", "The season race"),
            ("show=projection", "Projected finish", "League table"),
            ("view=team&team=2", "Leeds United", "League position"),
            ("view=team&team=2&show=rating", "Leeds United, Elo rating", "League position"),
            ("show=table", "League table", "League table"),
            ("show=game-state", "Game state", "League table"),
            ("show=records", "Season records", "League table"),
            ("show=grid", "Results grid", "League table"),
            ("show=fixtures", "Fixtures and results", "Fixtures and results"),
            ("show=attack-defence", "Attack vs defence", "Attack vs defence"),
        ):
            with self.subTest(address):
                found = words(address, played())
                self.assertEqual((found.title, found.label), (f"{title}: {season}", f"{season} \u00b7 {label}"))
        ratings = words("show=ratings", played(), ratings=rated(c1=[(2025, 1636)]))
        self.assertEqual(ratings.label, f"{season} \u00b7 Elo ratings")

    def test_description_and_alt(self) -> None:
        said = "Arsenal lead by 5 points. As of 1 January 2027."
        self.assertEqual(words("show=race", played()).description, said)
        for address, picture in (
            ("", "A chart of every club's points"),
            ("show=race", "A chart of every club's points"),
            ("show=race&by=position", "A chart of every club's place"),
            ("show=table", "The top of the league table"),
            ("show=records", "The top of the league table"),
            ("show=fixtures", "A list of games"),
            ("show=attack-defence", "A chart of goals scored and conceded per game"),
            ("show=ratings", "The five highest Elo ratings"),
            ("view=team&team=2", "A chart of the club's place through the season"),
        ):
            with self.subTest(address):
                found = words(address, played(), ratings=rated(c1=[(2025, 1636)]))
                self.assertEqual(found.alt, f"{picture}: {found.description}")


class ListHeadlinesTests(SimpleTestCase):
    def test_a_line_for_each_league_and_season(self) -> None:
        page = (
            '<select name="league" id="fd-league">'
            '<option value="39" data-calendar="split" selected>Premier League</option>'
            '<option value="140">La Liga</option></select>'
            '<select name="season" id="fd-season">'
            '<option value="2025" selected>2025/26</option></select>'
        )
        season = played({"Arsenal": [41], "Hull City": [14]})
        empty = {"matches": [], "season": {"label": "2025/26"}}
        asked: list[str] = []

        def fetch(path: str) -> str:
            asked.append(path)
            if path == "/data":
                return page
            parts = urlsplit(path)
            league = parse_qs(parts.query)["league"][0]
            if parts.path == "/data/api/elo":
                return json.dumps(rated(c1=[(2025, 1636)]))
            return json.dumps(season if league == "39" else empty)

        self.assertEqual(
            list(headlines_of(fetch)),
            [
                "Premier League 2026/27 | Arsenal lead by 27 points | Hull City are bottom, with 14 points"
                " | Arsenal have the best attack | Arsenal are rated highest, on 1636",
                "La Liga 2025/26 | no games",
            ],
        )
        self.assertEqual(asked[0], "/data")
        self.assertIn("/data/api/season?league=39&season=2025", asked)
        self.assertEqual(asked.count("/data/api/elo?league=39"), 1)

    def test_a_page_without_the_lists_is_an_error_not_an_empty_list(self) -> None:
        with self.assertRaises(ValueError):
            list(headlines_of(lambda path: "<html></html>"))

    def test_an_address_that_isn_t_a_web_address_is_refused(self) -> None:
        with self.assertRaisesMessage(CommandError, "http"):
            call_command("list_headlines", "itsbillw.eu", stdout=StringIO())

    def test_a_site_that_can_t_be_read_fails_the_command(self) -> None:
        down = MaxRetryError(None, "/data")  # type: ignore[arg-type]
        for answer in ({"side_effect": down}, {"return_value": HTTPResponse(status=500)}):
            with self.subTest(answer), patch("urllib3.PoolManager.request", **answer):
                with patch("data.management.commands.list_headlines.getproxies", return_value={}):
                    with self.assertRaisesMessage(CommandError, "http://site.invalid/data"):
                        call_command("list_headlines", "http://site.invalid/", stdout=StringIO())


class PublishedWordsTests(TestCase):
    """Over the made-up story, with 10 points taken off Leicester in the Championship."""

    @classmethod
    def setUpTestData(cls) -> None:
        deduction = "40,2025,6,Leicester,10,2025-12-01,made up,https://example.com/x\n"
        lists = FIXED_LISTS | {"points_deductions": FIXED_LISTS["points_deductions"] + deduction}
        _publish(cls, {**story_pages(NOW)}, run_id="headlines-tests", pulled_at=NOW, lists=lists)

    def setUp(self) -> None:
        cache.clear()

    def test_points_taken_off_are_counted(self) -> None:
        payload = season_payload(40, 2025)
        for adds, headline in (
            ("", "Ipswich and Southampton are level on 18 points"),
            ("&week=4", "Southampton led by 3 points"),
            ("&week=3", "Three clubs were level on 9 points"),
        ):
            with self.subTest(adds):
                self.assertEqual(words(f"league=40&season=2025&show=race{adds}", payload).headline, headline)

    # ------------------------------------------------------------- the date

    def published_at(self, when: datetime) -> None:
        with connection.cursor() as cursor:
            cursor.execute("UPDATE serving.publish_log SET finished_at = %s", [when])

    def run_of(self, fetched: str, finished: datetime, **fields: Any) -> None:
        values: dict[str, Any] = {"status": PipelineRun.Status.SUCCESS, "rows": 10} | fields
        pull_id = f"league=39/season=2026/pulled_at={fetched}" if fetched else ""
        PipelineRun.objects.create(league_id=39, season_year=2026, pull_id=pull_id, finished_at=finished, **values)

    def test_the_date_is_when_the_league_was_fetched(self) -> None:
        new_year = datetime(2027, 1, 1, 0, 30, tzinfo=UTC)
        self.published_at(new_year)
        self.assertEqual(how_it_works.updated_on(39, 2026), date(2027, 1, 1))  # no runs: the publish's day
        # 22:45 in London is 23:45 in Madrid, still the old year, though the publish ended after it.
        self.run_of("20261231T224500Z", datetime(2026, 12, 31, 23, 0, tzinfo=UTC))
        fetched = date(2026, 12, 31)
        self.assertEqual(how_it_works.updated_on(39, 2026), fetched)

        later = datetime(2027, 1, 1, 0, 10, tzinfo=UTC)
        for why, fields in (
            ("failed", {"status": PipelineRun.Status.FAILED}),
            ("no games sent", {"rows": 0}),
        ):
            with self.subTest(why):
                self.run_of("20270101T000000Z", later, **fields)
                self.assertEqual(how_it_works.updated_on(39, 2026), fetched)
        self.run_of("", later)  # no pull to date it by
        self.assertEqual(how_it_works.updated_on(39, 2026), fetched)
        self.run_of("20270101T010000Z", datetime(2027, 1, 1, 1, 0, tzinfo=UTC))  # not published yet
        self.assertEqual(how_it_works.updated_on(39, 2026), fetched)
        self.run_of("20270101T000000Z", later, rows=None)  # from before rows were counted
        self.assertEqual(how_it_works.updated_on(39, 2026), date(2027, 1, 1))

    def test_without_a_publish_there_is_no_date(self) -> None:
        with patch("data.how_it_works.published_version", return_value=None):
            self.assertIsNone(how_it_works.updated_on(39, 2026))

    # ------------------------------------------------------------- the page

    def assert_picture(self, html: str, address: str) -> None:
        self.assertIn(f'<meta property="og:image" content="http://testserver{escape(address)}" />', html)

    def assert_words(self, html: str, title: str, description: str, alt: str) -> None:
        self.assertIn(f"<title>{escape(title)}</title>", html)
        self.assertIn(f'content="{escape(description)}"', html)
        self.assertIn(f'<meta property="og:image:alt" content="{escape(alt)}" />', html)

    def test_the_page_carries_the_words(self) -> None:
        html = self.client.get("/data?league=39&season=2025&show=race").content.decode()
        updated = how_it_works.updated_on(39, 2025)
        assert updated is not None
        found = words("league=39&season=2025&show=race", season_payload(39, 2025), updated=updated)
        self.assertEqual(found.title, "The season race: Premier League 2025/26")
        self.assert_words(html, found.title, found.description, found.alt)
        self.assert_picture(html, f"/data/preview.jpg?league=39&season=2025&show=race&v={published_version()}")

    def test_a_season_without_games_and_the_home_page_keep_their_own(self) -> None:
        empty = self.client.get("/data?league=39&season=1999&show=race").content.decode()
        self.assertIn("<title>itsbillw - Football data</title>", empty)
        self.assertIn('content="An animated season race,', empty)
        self.assertIn(f'<meta property="og:image:alt" content="{MASCOT_ALT}" />', empty)
        self.assert_picture(empty, "/static/home/images/og-card.png")
        home = self.client.get("/").content.decode()
        self.assertIn(f'<meta property="og:image:alt" content="{MASCOT_ALT}" />', home)
        self.assertNotIn("Football data:", home)

    def test_only_the_ratings_card_reads_the_ratings(self) -> None:
        club = season_payload(39, 2025)["teams"][0]["id"]
        with patch("data.views.elo_history", wraps=elo_history) as read:
            for query in ("", "&show=race", "&show=table", f"&view=team&team={club}&show=rating"):
                self.client.get(f"/data?league=39&season=2025{query}")
            read.assert_not_called()
            html = self.client.get("/data?league=39&season=2025&show=ratings").content.decode()
            read.assert_called_once_with(39)
        self.assertIn("rated highest, on ", html)

    def test_a_fault_keeps_today_s_words_and_tells_the_owner(self) -> None:
        """The rest of the link still works."""
        for target, card in (
            ("data.views.words_for", "race"),
            ("data.how_it_works.updated_on", "race"),
            ("data.views.elo_history", "ratings"),
        ):
            broken = RuntimeError(target)
            with self.subTest(target), patch(target, side_effect=broken):
                with override_settings(ERROR_ALERTS=True), patch("home.error_alerts._report") as told:
                    with self.assertLogs("data.views", "ERROR"):
                        response = self.client.get(f"/data?league=39&season=2025&show={card}")
                self.assertEqual(response.status_code, 200)
                address = f"http://testserver/data?league=39&amp;season=2025&amp;show={card}"
                self.assertContains(response, f'<link rel="canonical" href="{address}" />')
                self.assertContains(response, '<meta name="robots" content="noindex">')
                self.assertContains(response, f'<script id="fd-link" type="application/json">{{"show": "{card}", ')
                html = response.content.decode()
                self.assertIn("<title>itsbillw - Football data</title>", html)
                self.assertIn('content="An animated season race,', html)
                self.assertIn('content="http://testserver/static/home/images/og-card.png"', html)
                self.assertIn(f'<meta property="og:image:alt" content="{MASCOT_ALT}" />', html)
                self.assertEqual([call.args[0] for call in told.call_args_list], [broken])
