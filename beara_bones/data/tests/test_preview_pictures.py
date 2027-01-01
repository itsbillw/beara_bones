"""Tests of the data app: the pictures that apps show with a link (data/preview_facts.py and preview_picture.py)."""

import io
from itertools import combinations
from typing import Any
from unittest.mock import patch

from django.core.cache import cache
from django.http import QueryDict
from django.test import SimpleTestCase, TestCase
from PIL import Image, ImageFont

from data import preview_picture
from data.headlines import Words, number
from data.preview_facts import (
    Bars,
    BestClub,
    Club,
    Dots,
    Facts,
    Game,
    Games,
    Lines,
    Row,
    Series,
    Table,
    club_colour,
    facts_for,
)
from data.preview_picture import Canvas, TextBox, draw, paint
from data.serving_payload import elo_history, season_payload, season_tables
from data.share_link import CARDS, CLUB_CHARTS, read_link
from football.testing import FIXED_LISTS, story_pages

from .helpers import _publish, made_up_season
from .test_fixtures_card import NOW
from .test_headlines import rated, words

CLUBS = {
    "Arsenal": [3, 6, 9],
    "Chelsea": [0, 3, 7],
    "Leeds United": [1, 2, 5],
    "Hull City": [1, 2, 3],
    "Derby": [0, 0, -3],
}
# The longest names there are, within a point of each other.
LONG = {
    "Borussia M\u00f6nchengladbach": [1, 40, 46],
    "Wolverhampton Wanderers": [3, 41, 45],
    "Eintracht Braunschweig": [0, 38, 45],
    "Hull City": [1, 2, 14],
}
LEVEL = {**LONG, "Wolverhampton Wanderers": [3, 41, 46]}  # so the headline names the first two
# A headline that needs three lines.
LAST_LEVEL = {"Arsenal": [85], "Borussia M\u00f6nchengladbach": [14], "Eintracht Braunschweig": [14]}
LINE_COLOURS = ((0x33, 0x8C, 0xED), (0xE7, 0x66, 0x24), (0x00, 0xA8, 0x88))
MANY = {f"Club {n}": [n * k // 12 for k in range(1, 47)] for n in range(1, 25)}
# The first two are level, and the last has the lowest.
RATINGS = rated(**{f"c{n}": [(2025, 1636 - 10 * max(0, n - 2))] for n in range(1, 25)})
TWENTY = {f"Club {n}": [3] for n in range(1, 21)}
TEAM = "view=team&team=1"
# One address for each kind of picture, and for what changes how it is drawn.
KINDS = (
    "show=race",
    "show=race&clubs=bottom",
    "show=race&by=position",
    "show=race&by=position&clubs=bottom",
    "show=race&week=1",
    "show=table",
    "show=table&week=1",
    "show=fixtures",
    "show=fixtures&week=playoffs",
    "show=attack-defence",
    "show=ratings",
    TEAM,
    "view=team&team=2",
)


def names_and_numbers(found: Facts) -> set[str]:
    """What a picture is about, which is larger than the words around it."""
    match found:
        case Lines():
            return {text for pair in labels(found) for text in pair}
        case Table():
            return {
                text
                for row in found.rows
                for text in (row.club.name, *map(number, (row.place, row.played, row.points)))
            }
        case Games():
            return {text for game in found.games for text in (game.home.name, game.middle, game.away.name)}
        case Dots():
            return {club.name for club in found.named}
        case Bars():
            return {text for club, rating, _ in found.bars for text in (club.name, str(rating))}
    return set()


def long_and_many() -> dict[str, Any]:
    """24 clubs, six play-off games between the longest names, and two of those level for the best attack."""
    payload = made_up_season({**LEVEL, **{f"Club {n}": [0, 1, n % 9] for n in range(20)}}, playoffs=True)
    for row in payload["table"][:2]:
        row[1], row[5], row[6] = 30, 75, 20
    game = payload["fixtures"]["playoffs"][0]
    middles: tuple[dict[str, Any], ...] = (
        {"hg": 10, "ag": 10},
        {"date": "2029-05-30T19:00:00+00:00"},  # the widest day there is
        {"status": "PST"},
        {"state": "cancelled", "status": "CANC"},
        {"state": "cancelled", "status": "ABD"},
        {"date": None},
    )
    payload["fixtures"]["playoffs"] = [
        {**game, "home": 1 + n % 3, "away": 1 + (n + 1) % 3, **middle} for n, middle in enumerate(middles)
    ]
    return payload


def facts(address: str, payload: dict[str, Any], **given: Any) -> Facts:
    """What the picture of an address shows, read as the page reads it."""
    found = read_link(QueryDict(address), payload, 1)
    assert found is not None
    return facts_for(found[0], payload, **given)


def lines(address: str, payload: dict[str, Any]) -> Lines:
    found = facts(address, payload)
    assert isinstance(found, Lines)
    return found


def labels(found: Lines) -> list[tuple[str, str]]:
    return [(series.name, series.label) for series in found.series if series.name]


class RaceFactsTests(SimpleTestCase):
    def test_every_club_has_a_line_and_the_top_three_have_names(self) -> None:
        for address in ("show=race", ""):
            with self.subTest(address):
                found = lines(address, made_up_season(CLUBS))
                self.assertEqual(len(found.series), 5)
                self.assertEqual(labels(found), [("Arsenal", "9"), ("Chelsea", "7"), ("Leeds United", "5")])
                self.assertEqual(found.series[0].values, (0, 3, 6, 9))
                self.assertEqual(found.places, 0)

    def test_the_bottom_three(self) -> None:
        found = lines("show=race&clubs=bottom", made_up_season(CLUBS))
        self.assertEqual(labels(found), [("Leeds United", "5"), ("Hull City", "3"), ("Derby", "\u22123")])
        self.assertEqual(len(found.series), 5)

    def test_by_position_the_lines_are_places(self) -> None:
        found = lines("show=race&by=position", made_up_season(CLUBS))
        self.assertEqual(labels(found), [("Arsenal", "1st"), ("Chelsea", "2nd"), ("Leeds United", "3rd")])
        self.assertEqual(found.series[1].values, (None, 4, 2, 2))  # nobody has a place before the first game
        self.assertEqual(found.places, 5)

    def test_an_earlier_matchweek_cuts_every_line(self) -> None:
        found = lines("show=race&week=1", made_up_season(CLUBS))
        self.assertEqual({len(series.values) for series in found.series}, {2})
        self.assertEqual(labels(found), [("Arsenal", "3"), ("Leeds United", "1"), ("Hull City", "1")])

    def test_a_season_of_two_clubs_names_two(self) -> None:
        payload = made_up_season({"Arsenal": [3], "Chelsea": [0]})
        for address in ("show=race", "show=race&clubs=bottom"):
            with self.subTest(address):
                self.assertEqual(labels(lines(address, payload)), [("Arsenal", "3"), ("Chelsea", "0")])

    def test_the_ends_of_the_axis(self) -> None:
        # A game of matchweek 23 was brought forward, so the last matchweek's number says nothing.
        brought_forward = made_up_season({"Arsenal": [3, 6], "Chelsea": [1, 2]}, rounds=[12, 23], open_round=12)
        for address, payload, end in (
            ("show=race", made_up_season(CLUBS), "Now"),
            ("show=race&week=3", made_up_season(CLUBS), "Now"),
            ("show=race", made_up_season(CLUBS, facts=False), "Now"),
            ("show=race", made_up_season(CLUBS, final=True), "End"),
            ("show=race&week=2", made_up_season(CLUBS, final=True), "Matchweek 2"),
            ("show=race", brought_forward, "Now"),
            ("show=race&week=12", brought_forward, "Matchweek 12"),
        ):
            with self.subTest(address, end=end):
                found = lines(address, payload)
                self.assertEqual((found.start, found.end), ("Start", end))

    def test_before_the_first_game_there_is_nothing_to_draw(self) -> None:
        payload = made_up_season({"Arsenal": [0], "Chelsea": [0]}, starts=None)
        for address in ("show=race", "show=table", "show=attack-defence", "show=ratings", "view=team&team=1", ""):
            with self.subTest(address):
                self.assertIsNone(facts(address, payload, ratings=rated(c1=[(2025, 1636)])))


class TableFactsTests(SimpleTestCase):
    def rows(self, address: str, payload: dict[str, Any], **given: Any) -> list[tuple[int, str, int, int, int]]:
        found = facts(address, payload, **given)
        assert isinstance(found, Table)
        return [(row.place, row.club.name, row.played, row.difference, row.points) for row in found.rows]

    def test_the_first_five_rows(self) -> None:
        payload = made_up_season({**CLUBS, "Luton": [0, 0, -6]})
        for row, goals in zip(payload["table"], ((9, 2), (5, 5), (1, 4), (2, 2), (0, 9), (0, 9)), strict=True):
            row[1], row[5], row[6] = 3, *goals
        expected = [
            (1, "Arsenal", 3, 7, 9),
            (2, "Chelsea", 3, 0, 7),
            (3, "Leeds United", 3, -3, 5),
            (4, "Hull City", 3, 0, 3),
            (5, "Derby", 3, -9, -3),
        ]
        # These cards have no picture of their own.
        for show in ("table", "projection", "game-state", "records", "grid"):
            with self.subTest(show):
                self.assertEqual(self.rows(f"show={show}", payload), expected)

    def test_a_view_or_an_earlier_matchweek_comes_from_every_view_s_tables(self) -> None:
        payload = made_up_season(CLUBS, half_time=True)

        def table(points: int) -> list[list[Any]]:
            return [[2, 1, 0, 0, 1, 1, 4, points, []], [1, 1, 0, 0, 1, 0, 4, 0, []]]

        tables = {
            view: [table(100 * v + k) for k in range(4)]
            for v, view in enumerate(("overall", "home", "away", "form", "ht"))
        }
        for address, points in (
            ("show=table&week=2", 2),
            ("show=table&table=home", 103),
            ("show=table&table=away&week=1", 201),
            ("show=table&table=form", 303),
            ("show=table&table=ht&week=3", 403),
        ):
            with self.subTest(address):
                found = self.rows(address, payload, tables=tables)
                self.assertEqual(found, [(1, "Chelsea", 1, -3, points), (2, "Arsenal", 1, -4, 0)])
                with self.assertRaises(ValueError):  # never today's table under an earlier matchweek's headline
                    facts(address, payload)

    def test_each_club_has_its_code_and_its_badge_s_colour(self) -> None:
        found = facts("show=table", made_up_season(CLUBS))
        assert isinstance(found, Table)
        self.assertEqual(found.rows[0].club, Club("Arsenal", "ARS", club_colour("Arsenal")))
        self.assertEqual(club_colour("New Name"), (166, 48, 148))  # as test_crests.py finds on the badge


class FixturesFactsTests(SimpleTestCase):
    def games(self, address: str, payload: dict[str, Any]) -> Games:
        found = facts(address, payload)
        assert isinstance(found, Games)
        return found

    def homes(self, found: Games) -> list[str]:
        return [game.home.name for game in found.games]

    def test_six_games_by_date_and_how_many_more(self) -> None:
        payload = made_up_season(TWENTY, rounds=[18])
        days = ("05", "02", None, "02", "04", "01", "03", "06", None, "02")
        for game, day in zip(payload["matches"], days, strict=True):
            game["date"] = day and f"2027-01-{day}T15:00:00+00:00"
        found = self.games("show=fixtures", payload)
        # Three on the same day stay in the order they came.
        self.assertEqual(self.homes(found), ["Club 11", "Club 3", "Club 7", "Club 19", "Club 13", "Club 9"])
        self.assertEqual(found.more, 4)
        del payload["matches"][7:]
        found = self.games("show=fixtures", payload)
        self.assertEqual((len(found.games), found.more), (6, 1))
        del payload["matches"][6:]
        found = self.games("show=fixtures", payload)
        self.assertEqual((len(found.games), found.more), (6, 0))
        self.assertEqual(self.homes(found)[-1], "Club 5")  # the one without a date

    def test_the_link_s_page_or_the_one_the_card_opens_on(self) -> None:
        payload = made_up_season({"Arsenal": [3, 6], "Chelsea": [0, 0]}, open_round=1, playoffs=True)
        payload["matches"][-1].update(hg=5, ag=4)  # matchweek 2
        payload["fixtures"]["playoffs"][0].update(hg=7, ag=6)
        for address, middles in (
            ("show=fixtures&week=2", ["5\u20134"]),
            ("show=fixtures&week=playoffs", ["7\u20136"]),
            ("show=fixtures", ["1\u20130", "Sat 16 Aug"]),  # matchweek 1 has a game to come
            ("show=fixtures&week=99", ["1\u20130", "Sat 16 Aug"]),
        ):
            with self.subTest(address):
                self.assertEqual([game.middle for game in self.games(address, payload).games], middles)
        payload["fixtures"]["open"] = "playoffs"
        self.assertEqual([game.middle for game in self.games("show=fixtures", payload).games], ["7\u20136"])

    def test_what_stands_between_the_clubs(self) -> None:
        payload = made_up_season({"Arsenal": [3], "Chelsea": [0]})
        saturday = "2026-01-03T15:00:00+00:00"
        for state, status, score, date, middle in (
            ("played", "FT", (2, 1), saturday, "2\u20131"),
            ("played", "PEN", (1, 1), saturday, "1\u20131"),
            ("live", "2H", (0, 0), saturday, "0\u20130"),
            ("live", "SUSP", (1, 0), saturday, "1\u20130"),
            ("live", "1H", (None, None), saturday, "Sat 3 Jan"),
            ("upcoming", "PST", (None, None), saturday, "Postponed"),
            ("upcoming", "PST", (None, None), None, "Postponed"),
            ("cancelled", "CANC", (None, None), saturday, "Cancelled"),
            ("cancelled", "ABD", (None, None), saturday, "Abandoned"),
            ("upcoming", "NS", (None, None), saturday, "Sat 3 Jan"),
            ("upcoming", "NS", (None, None), None, "TBC"),
            ("upcoming", "TBD", (None, None), saturday, "TBC"),
            # Half past eleven at night in London is the next day in Madrid.
            ("upcoming", "NS", (None, None), "2026-12-31T23:30:00+00:00", "Fri 1 Jan"),
            ("upcoming", "NS", (None, None), "2026-09-30T23:30:00+00:00", "Thu 1 Oct"),
        ):
            with self.subTest(status=status, score=score, date=date):
                payload["matches"][0].update(state=state, status=status, hg=score[0], ag=score[1], date=date)
                self.assertEqual(self.games("show=fixtures", payload).games[0].middle, middle)

    def test_every_day_and_month_by_name(self) -> None:
        payload = made_up_season({"Arsenal": [3], "Chelsea": [0]})
        days = "Mon 5 Jan, Tue 3 Feb, Wed 4 Mar, Thu 2 Apr, Fri 1 May, Sat 6 Jun, Sun 5 Jul, Mon 3 Aug, Tue 1 Sep, "
        days += "Wed 7 Oct, Thu 5 Nov, Fri 4 Dec"
        for month, said in enumerate(days.split(", "), 1):
            with self.subTest(said):
                kick_off = f"2026-{month:02}-{int(said.split()[1]):02}T15:00:00+00:00"
                payload["matches"][0].update(state="upcoming", status="NS", hg=None, ag=None, date=kick_off)
                self.assertEqual(self.games("show=fixtures", payload).games[0].middle, said)

    def test_a_club_from_outside_the_league(self) -> None:
        payload = made_up_season({"Arsenal": [3], "Chelsea": [0]}, playoffs=True)
        payload["fixtures"]["playoffs"][0]["away"] = 99
        payload["fixtures"]["clubs"] = [{"id": 99, "name": "Zelport", "short": "ZEL", "crest": None}]
        game = self.games("show=fixtures&week=playoffs", payload).games[0]
        arsenal = Club("Arsenal", "ARS", club_colour("Arsenal"))
        zelport = Club("Zelport", "ZEL", club_colour("Zelport"))
        self.assertEqual(game, Game(arsenal, "Sat 23 Aug", zelport))

    def test_there_are_fixtures_before_the_first_game(self) -> None:
        clubs = {"Arsenal": [0], "Chelsea": [0]}
        for starts, middle in (("2027-08-14T19:00:00+00:00", "Sat 14 Aug"), (None, "TBC")):
            with self.subTest(middle):
                found = self.games("show=fixtures", made_up_season(clubs, starts=starts))
                self.assertEqual([(game.home.name, game.middle) for game in found.games], [("Arsenal", middle)])


class AttackDefenceFactsTests(SimpleTestCase):
    def dots(self, *goals: tuple[int, int, int]) -> Dots:
        """For clubs A, B, C... with these games, goals scored and goals conceded."""
        payload = made_up_season({letter: [3] for letter in "ABCDEFGH"[: len(goals)]})
        for row, numbers in zip(payload["table"], goals, strict=True):
            row[1], row[5], row[6] = numbers
        found = facts("show=attack-defence", payload)
        assert isinstance(found, Dots)
        return found

    def test_a_dot_for_each_club_that_has_played(self) -> None:
        found = self.dots((10, 20, 5), (4, 6, 9), (0, 0, 0))
        self.assertEqual(found.dots, ((2.0, 0.5), (1.5, 2.25)))

    def test_the_best_attack_and_the_best_defence_have_names(self) -> None:
        attack, defence = {"attack": True}, {"defence": True}
        both = attack | defence
        for why, goals, named in (
            (
                "goals per game, not goals",
                [(11, 21, 9), (10, 20, 10), (10, 5, 5)],
                [(2.0, 1.0, "B", attack), (0.5, 0.5, "C", defence)],
            ),
            ("one club is both, and named once", [(10, 20, 5), (10, 10, 10)], [(2.0, 0.5, "A", both)]),
            (
                "level clubs are all named",
                [(10, 20, 9), (5, 10, 8), (10, 20, 7), (10, 1, 4), (5, 1, 2)],
                [
                    (2.0, 0.9, "A", attack),
                    (2.0, 1.6, "B", attack),
                    (2.0, 0.7, "C", attack),
                    (0.1, 0.4, "D", defence),
                    (0.2, 0.4, "E", defence),
                ],
            ),
            (
                "more than three are not",
                [(1, 2, 3), (1, 2, 4), (1, 2, 5), (1, 2, 6), (1, 1, 1)],
                [(1.0, 1.0, "E", defence)],
            ),
            # A has the best defence too, though that alone would not name it.
            ("nor here", [(1, 2, 0), (1, 1, 0), (1, 0, 0), (2, 1, 0)], [(2.0, 0.0, "A", both)]),
        ):
            with self.subTest(why):
                expected = [BestClub(name, scored, conceded, **best) for scored, conceded, name, best in named]
                self.assertEqual(list(self.dots(*goals).named), expected)


class RatingsFactsTests(SimpleTestCase):
    def bars(self, payload: dict[str, Any], ratings: dict[str, Any]) -> list[tuple[str, int, float]]:
        found = facts("show=ratings", payload, ratings=ratings)
        assert isinstance(found, Bars)
        return [(club.name, rating, round(share, 4)) for club, rating, share in found.bars]

    def test_the_five_highest_with_shares_as_on_the_page(self) -> None:
        payload = made_up_season({name: [3] for name in "ABCDEFGH"})
        ratings = rated(
            c1=[(2025, 1500)],
            c2=[(2024, 1900), (2025, 1800), (2025, 1700), (2026, 1950)],  # the season's last counts
            c3=[(2025, 1600)],
            c4=[(2025, 1300)],  # the league's lowest, which isn't shown, sets the scale
            c5=[(2025, 1600)],
            c6=[(2025, 1400)],
            c7=[(2024, 1990)],  # no rating this season
        )
        expected = [("B", 1700, 1.0), ("C", 1600, 0.7875), ("E", 1600, 0.7875), ("A", 1500, 0.575), ("F", 1400, 0.3625)]
        self.assertEqual(self.bars(payload, ratings), expected)

    def test_few_clubs_and_all_on_one_rating(self) -> None:
        payload = made_up_season({"A": [3], "B": [0]})
        found = self.bars(payload, rated(c1=[(2025, 1500)], c2=[(2025, 1640)]))
        self.assertEqual(found, [("B", 1640, 1.0), ("A", 1500, 0.15)])
        found = self.bars(payload, rated(c1=[(2025, 1500)], c2=[(2025, 1500)]))
        self.assertEqual(found, [("A", 1500, 1.0), ("B", 1500, 1.0)])

    def test_a_season_without_ratings_gets_the_table(self) -> None:
        payload = made_up_season(CLUBS)
        table = facts("show=table", payload)
        for ratings in (None, {"teams": {}}, rated(c1=[(2024, 1636)])):
            with self.subTest(ratings):
                self.assertEqual(facts("show=ratings", payload, ratings=ratings), table)


class ClubFactsTests(SimpleTestCase):
    def test_a_club_and_its_charts_show_its_places_and_record(self) -> None:
        payload = made_up_season(CLUBS)
        row = next(row for row in payload["table"] if row[0] == 2)  # Chelsea
        row[1:5] = 17, 10, 4, 3
        expected = Lines(
            (Series((None, 4, 2, 2), "Chelsea", "2nd"),), 5, "Start", "Now", note="Won 10, drawn 4, lost 3"
        )
        for adds in ("", "&show=finish", "&show=position", "&show=rating", "&against=1"):
            with self.subTest(adds):
                self.assertEqual(facts(f"view=team&team=2{adds}", payload), expected)

    def test_a_finished_season(self) -> None:
        found = lines("view=team&team=5", made_up_season(CLUBS, final=True))
        self.assertEqual((labels(found), found.end), ([("Derby", "5th")], "End"))


class PictureTests(SimpleTestCase):
    def shown(self, address: str, payload: dict[str, Any], ratings: dict[str, Any] = RATINGS) -> Facts:
        tables = {"overall": [payload["table"]] * len(payload["snapshots"])}
        return facts(address, payload, tables=tables, ratings=ratings)

    def canvas(self, address: str, payload: dict[str, Any], ratings: dict[str, Any] = RATINGS) -> Canvas:
        return paint(words(address, payload, ratings=ratings), self.shown(address, payload, ratings))

    def assert_tidy(self, canvas: Canvas) -> None:
        self.assertGreaterEqual(len(canvas.texts), 4)
        for box in canvas.texts:
            self.assertTrue(0 <= box.left < box.right <= 1200 and 0 <= box.top < box.bottom <= 630, box)
        for a, b in combinations(canvas.texts, 2):
            apart = a.right <= b.left or b.right <= a.left or a.bottom <= b.top or b.bottom <= a.top
            self.assertTrue(apart, f"{a} touches {b}")

    def assert_whole(self, canvas: Canvas, headline: str) -> None:
        self.assertEqual(" ".join(box.text for box in canvas.texts if box.size >= 42), headline)

    def box(self, canvas: Canvas, text: str) -> TextBox:
        return next(box for box in canvas.texts if box.text == text)

    def test_a_jpeg_of_the_right_size_and_not_too_heavy(self) -> None:
        payload = made_up_season(MANY, playoffs=True)
        for address in KINDS:
            with self.subTest(address):
                picture = draw(words(address, payload, ratings=RATINGS), self.shown(address, payload))
                self.assertLess(len(picture), 300 * 1024)
                with Image.open(io.BytesIO(picture)) as image:
                    self.assertEqual((image.format, image.size), ("JPEG", (1200, 630)))

    def test_nothing_overlaps_or_runs_off(self) -> None:
        seasons = {
            "long names": made_up_season(LONG),
            "a headline of two long names": made_up_season(LEVEL),
            "finished": made_up_season(LEVEL, final=True),
            "two long names level at the bottom": made_up_season(LAST_LEVEL, final=True),
            "24 clubs and 46 matchweeks": made_up_season(MANY),
            "24 clubs, and play-offs between long names": long_and_many(),
            "one matchweek": made_up_season({"Arsenal": [1], "Chelsea": [1]}),
            "points taken off": made_up_season({"Arsenal": [3], "Derby": [-12]}),
            "not started": made_up_season({"Arsenal": [0], "Chelsea": [0]}, starts=None),
        }
        for season, payload in seasons.items():
            for address in KINDS:
                with self.subTest(season, address=address):
                    canvas = self.canvas(address, payload)
                    self.assert_tidy(canvas)
                    self.assert_whole(canvas, words(address, payload, ratings=RATINGS).headline)

    def test_the_longest_headlines_keep_all_their_words(self) -> None:
        for address, payload, headline, lines_needed in (
            (
                "show=race",
                made_up_season(LEVEL),
                "Borussia M\u00f6nchengladbach and Wolverhampton Wanderers are level on 46 points",
                2,
            ),
            (
                "show=race&clubs=bottom",
                made_up_season(LAST_LEVEL, final=True),
                "Borussia M\u00f6nchengladbach and Eintracht Braunschweig finished level at the bottom, on 14 points",
                3,
            ),
        ):
            with self.subTest(headline):
                canvas = self.canvas(address, payload)
                self.assert_whole(canvas, headline)
                self.assertEqual(sum(box.size == 42 for box in canvas.texts), lines_needed)

    def test_a_headline_or_a_name_too_long_for_its_room_ends_in_dots(self) -> None:
        endless = "Verein f\u00fcr Bewegungsspiele und Leibes\u00fcbungen " * 4
        said = Words("", endless, "Now", "", "", endless)
        club = Club(endless, "VFB", (0, 0, 0))
        for drawn in (
            Lines((Series((0, 3), endless, "3"),), 0, "Start", "Now"),
            Table((Row(1, club, 1, 2, 3),)),
            Games((Game(club, "Postponed", club),), 0),
            Dots(((1.0, 1.0),), (BestClub(endless, 1.0, 1.0, attack=True, defence=True),)),
            Bars(((club, 1500, 1.0),)),
        ):
            with self.subTest(type(drawn).__name__):
                canvas = paint(said, drawn)
                self.assert_tidy(canvas)
                # The line above the headline, the headline's second line at least, and the club.
                self.assertGreaterEqual(sum(box.text.endswith("\u2026") for box in canvas.texts), 3)

    def test_the_sizes_can_be_read_on_a_phone(self) -> None:
        """At 400 pixels wide, a third of these.

        Only a club's code may go under 24, to fit its disc, because the club's whole name always stands beside it.
        """
        wide_codes = made_up_season({**CLUBS, **{f"Club {n}": [0, 0, 1] for n in range(9)}}, playoffs=True)
        wide_codes["teams"][0]["short"], wide_codes["teams"][1]["short"] = "WHA", "WWW"
        for payload in (made_up_season(CLUBS, playoffs=True), made_up_season(LEVEL, playoffs=True), wide_codes):
            codes = {team["short"] for team in payload["teams"]}
            for address in KINDS:
                with self.subTest(address, clubs=len(payload["teams"])):
                    canvas = self.canvas(address, payload)
                    self.assert_whole(canvas, words(address, payload, ratings=RATINGS).headline)
                    for box in canvas.texts:
                        self.assertGreaterEqual(box.size, 18 if box.text in codes else 24, box)
                    for text in names_and_numbers(self.shown(address, payload)):
                        # A number on the axis can be the same as a club's.
                        self.assertGreaterEqual(max(box.size for box in canvas.texts if box.text == text), 28, text)

    def test_every_picture_says_what_it_is_and_where_it_is_from(self) -> None:
        payload, one_highest = made_up_season(CLUBS), rated(c1=[(2025, 1636)])
        for address in ("show=race", "show=table", "show=fixtures", "show=attack-defence", "show=ratings", TEAM):
            with self.subTest(address):
                canvas = self.canvas(address, payload, one_highest)
                said = words(address, payload, ratings=one_highest)
                label, headline, when, site = (
                    self.box(canvas, text) for text in (said.label, said.headline, said.when, "itsbillw.eu")
                )
                self.assertLess(label.bottom, headline.top)
                self.assertEqual(headline.size, 52)
                self.assertLess(headline.bottom, when.top)
                self.assertLess(when.right, site.left)

    def test_the_race_s_names_are_apart_and_in_order_with_their_line_s_colour(self) -> None:
        canvas = self.canvas("show=race", made_up_season(LEVEL))
        names = [self.box(canvas, name) for name in list(LEVEL)[:3]]
        for above, below in zip(names, names[1:], strict=False):
            self.assertGreaterEqual(round(below.bottom - above.bottom), 39)  # an \u00f6 or a g moves the box a little
        picture = canvas.picture()
        for box, colour in zip(names, LINE_COLOURS, strict=True):
            with self.subTest(box.text):
                y = round((box.top + box.bottom) / 2)
                row = [picture.getpixel((x, y)) for x in range(round(box.left) - 30, round(box.left))]
                self.assertIn(colour, row)

    def test_by_position_first_place_is_at_the_top(self) -> None:
        canvas = self.canvas("show=race&by=position", made_up_season(CLUBS))
        tops = [self.box(canvas, text).top for text in ("Arsenal", "Chelsea", "Leeds United")]
        self.assertEqual(tops, sorted(tops))
        self.assertLess(self.box(canvas, "1").top, self.box(canvas, "5").top)  # the numbers on the axis

    def test_by_position_the_lines_start_where_the_axis_does(self) -> None:
        """As on the page, though nobody has a place before the first game: one matchweek would be an empty chart."""
        address = "show=race&by=position"
        picture = self.canvas(address, made_up_season({name: [n] for n, name in enumerate(CLUBS)})).picture()
        for x in (100, 400):
            column = {picture.getpixel((x, y)) for y in range(150, 530)}
            self.assertLessEqual(set(LINE_COLOURS), column, x)

    def test_a_second_line_under_the_headline(self) -> None:
        canvas = paint(words("", made_up_season(CLUBS)), Lines((Series((3, 1)),), 20, "Start", "Now", note="9th"))
        note = self.box(canvas, "9th")
        self.assertGreater(note.top, self.box(canvas, "Arsenal lead by 2 points").bottom)
        self.assert_tidy(canvas)

    def test_the_table_s_numbers_line_up_on_the_right(self) -> None:
        payload = made_up_season({"Arsenal": [100], "Chelsea": [9], "Derby": [-3]})
        canvas = self.canvas("show=table", payload)
        edges = [self.box(canvas, text).right for text in ("100", "9", "\u22123")]
        self.assertLess(max(edges) - min(edges), 3)  # the space beside each figure differs a little

    def test_a_goal_difference_has_its_sign(self) -> None:
        payload = made_up_season({"Arsenal": [41], "Chelsea": [36], "Derby": [20]})
        for row, goals in zip(payload["table"], ((31, 11), (17, 17), (8, 23)), strict=True):
            row[5], row[6] = goals
        canvas = self.canvas("show=table", payload)
        for name, difference in (("Arsenal", "+20"), ("Chelsea", "0"), ("Derby", "\u221215")):
            with self.subTest(name):
                self.assertAlmostEqual(self.box(canvas, difference).top, self.box(canvas, name).top, delta=3)

    def test_each_club_s_code_is_beside_its_name(self) -> None:
        canvas = self.canvas("show=table", made_up_season(CLUBS))
        for code, name in (("ARS", "Arsenal"), ("LEE", "Leeds United"), ("DER", "Derby")):
            with self.subTest(code):
                disc, beside = self.box(canvas, code), self.box(canvas, name)
                self.assertLess(disc.right, beside.left)
                self.assertTrue(beside.top < (disc.top + disc.bottom) / 2 < beside.bottom)

    def test_a_club_s_code_fits_inside_its_disc(self) -> None:
        """Also the widest there are, and with a long headline, which leaves the rows less room."""
        colour = (166, 48, 148)
        rows = tuple(Row(n, Club("Club", code, colour), 1, 2, 3) for n, code in enumerate(("WHA", "WWW", "MUN"), 1))
        for headline in ("Short", "Two lines " * 7, "Three lines " * 10):
            canvas = paint(Words("", headline.strip(), "Now", "", "", "Label"), Table(rows))
            self.assert_whole(canvas, headline.strip())
            picture = canvas.picture()
            for row in rows:
                with self.subTest(row.club.code, headline=headline):
                    box = self.box(canvas, row.club.code)
                    corners = [(x, y) for x in (box.left - 1, box.right + 1) for y in (box.top - 1, box.bottom + 1)]
                    self.assertEqual({picture.getpixel((round(x), round(y))) for x, y in corners}, {colour})

    def test_a_game_s_clubs_stand_on_either_side_of_its_score(self) -> None:
        canvas = self.canvas("show=fixtures&week=playoffs", long_and_many())
        first, second = list(LEVEL)[:2]  # the longest names, and both are whole
        home, score, away = (self.box(canvas, text) for text in (first, "10\u201310", second))
        self.assertTrue(home.right < score.left < score.right < away.left)
        self.assertAlmostEqual((score.left + score.right) / 2, 600, delta=2)
        below = self.box(canvas, "Wed 30 May")
        self.assertLess(max(home.bottom, score.bottom, away.bottom), below.top)

    def test_how_many_more_games_goes_under_the_games(self) -> None:
        canvas = self.canvas("show=fixtures", made_up_season(TWENTY))
        more = self.box(canvas, "and 4 more")
        self.assertGreater(more.top, self.box(canvas, "Club 11").bottom)
        self.assertNotIn("Club 13", [box.text for box in canvas.texts])
        for clubs in (12, 2):  # six games and one
            payload = made_up_season({f"Club {n}": [3] for n in range(1, clubs + 1)})
            texts = [box.text for box in self.canvas("show=fixtures", payload).texts]
            self.assertEqual([text for text in texts if "more" in text], [])

    def test_a_dot_stands_at_its_goals_with_few_conceded_at_the_top(self) -> None:
        dots = ((3.5, 1.25), (2.25, 0.5), (2.0, 1.5), (3.0, 1.0))
        canvas = paint(
            Words("", "Headline", "Now", "", "", "Label"),
            Dots(dots, (BestClub("Arsenal", 3.5, 1.25, attack=True), BestClub("Chelsea", 2.25, 0.5, defence=True))),
        )
        boxes = [self.box(canvas, text) for text in ("2.0", "3.0", "0.5", "1.5")]
        two, three = ((box.left + box.right) / 2 for box in boxes[:2])
        half, one_and_a_half = ((box.top + box.bottom) / 2 for box in boxes[2:])
        self.assertLess(half, one_and_a_half)
        picture = canvas.picture()
        seen = []
        for scored, conceded in dots:
            x = two + (three - two) * (scored - 2)
            y = half + (one_and_a_half - half) * (conceded - 0.5)
            seen.append(picture.getpixel((round(x), round(y))))
        self.assertEqual(seen[2], seen[3])
        self.assertEqual(len({*seen, picture.getpixel((5, 5))}), 4)  # the two named, the others, the background
        for axis in ("Goals scored per game", "Goals conceded per game"):
            self.box(canvas, axis)
        # Each name is under what it is best at, in the order of the dots.
        tops = [self.box(canvas, text).top for text in ("Best defence", "Chelsea", "Best attack", "Arsenal")]
        self.assertEqual(tops, sorted(tops))

    def test_the_names_beside_the_dots_say_what_each_is_best_at(self) -> None:
        a, b, c = list(LEVEL)[:3]
        attack, defence, both = (3.0, 1.0), (2.0, 0.5), (3.0, 0.5)
        for headline, named, said in (
            ("Arsenal have the best attack", [(*both, "Arsenal")], {"Best attack and defence"}),
            # As many names as there can be.
            (
                "Three clubs have the best attack",
                [(*attack, a), (*attack, b), (*attack, c), *((*defence, name) for name in ("Luton", "Derby", "Leeds"))],
                {"Best attack", "Best defence"},
            ),
            (
                "Three clubs have the best attack",
                [(*both, a), (*attack, b), (*attack, c), (*defence, "Luton"), (*defence, "Derby")],
                {"Best attack", "Best defence", "Best attack and defence"},
            ),
            (
                f"{a} and {b} have the best attack",
                [(*both, a), (*attack, b), (*defence, c), (*defence, "Derby")],
                {"Best attack", "Best defence", "Best attack and defence"},
            ),
        ):
            with self.subTest(headline, names=len(named)):
                clubs = tuple(
                    BestClub(name, scored, conceded, attack=scored == 3.0, defence=conceded == 0.5)
                    for scored, conceded, name in named
                )
                found = Dots(((1.0, 2.0), *((club.scored, club.conceded) for club in clubs)), clubs)
                canvas = paint(Words("", headline, "Now", "", "", "Label"), found)
                self.assert_tidy(canvas)
                texts = [box.text for box in canvas.texts]
                self.assertLessEqual({name for _, _, name in named}, set(texts))
                self.assertEqual({text for text in texts if text.startswith("Best")}, said)

    def test_the_bars_are_as_long_as_their_share(self) -> None:
        clubs = [Club(name, name[:3].upper(), club_colour(name)) for name in (*list(LEVEL)[:2], "Arsenal")]
        shares = (1.0, 0.5, 0.15)
        bars = tuple((club, 1700 - 100 * n, share) for n, (club, share) in enumerate(zip(clubs, shares, strict=True)))
        canvas = paint(Words("", "Headline", "Now", "", "", "Label"), Bars(bars))
        picture = canvas.picture()
        longest = 0
        for club, rating, share in bars:
            with self.subTest(club.name):
                name, number_ = self.box(canvas, club.name), self.box(canvas, str(rating))
                y = round((number_.top + number_.bottom) / 2)
                row = [picture.getpixel((x, y)) for x in range(round(name.right), round(number_.left))]
                length = sum(pixel == LINE_COLOURS[0] for pixel in row)
                longest = longest or length
                self.assertGreater(longest, 200)
                self.assertAlmostEqual(length / longest, share, delta=0.02)

    def test_every_letter_has_a_shape(self) -> None:
        letters = (
            "M\u00f6nchengladbach, K\u00f6ln, H\u00e9rcules, Be\u015fikta\u015f, \u0141\u00f3d\u017a, "
            "T\u00e2rgu Mure\u0219, Saint-\u00c9tienne, Br\u00f8ndby, \u22123, 2\u20131, \u201c\u2026\u201d"
        )
        for weight in (preview_picture.MEDIUM, preview_picture.BOLD):
            font = preview_picture.font(weight, 40)
            missing = bytes(font.getmask("\uffff"))
            for letter in sorted(set(letters) - {" "}):
                with self.subTest(letter, weight=weight):
                    self.assertNotEqual(bytes(font.getmask(letter)), missing)

    def test_every_font_is_laid_out_without_the_computer_s_own_libraries(self) -> None:
        """Pillow's other engine needs FriBiDi, which the Pi may not have."""
        loaded: list[ImageFont.FreeTypeFont] = []
        load = ImageFont.truetype

        def keep(*args: Any, **kwargs: Any) -> ImageFont.FreeTypeFont:
            loaded.append(load(*args, **kwargs))
            return loaded[-1]

        preview_picture.font.cache_clear()
        with patch.object(ImageFont, "truetype", keep):
            for address in KINDS:
                self.canvas(address, made_up_season(LEVEL))
        self.assertGreater(len(loaded), 2)
        self.assertEqual({font.layout_engine for font in loaded}, {ImageFont.Layout.BASIC})


class PublishedPicturesTests(TestCase):
    """Over the made-up story as it is published, in case a field there differs from the figures made up above."""

    @classmethod
    def setUpTestData(cls) -> None:
        _publish(cls, {**story_pages(NOW)}, run_id="preview-tests", pulled_at=NOW, lists=FIXED_LISTS)

    def setUp(self) -> None:
        cache.clear()

    def test_every_card_and_club_chart_of_every_season(self) -> None:
        seasons = [(39, 2024), (39, 2025), (40, 2024), (40, 2025), (78, 2023), (78, 2024), (78, 2025), (2, 2025)]
        drawn = set()
        for league, season in seasons:
            payload = season_payload(league, season)
            tables, ratings = season_tables(league, season), elo_history(league)
            club = payload["teams"][0]["id"]
            addresses = ["", "show=fixtures&week=playoffs", "show=race&by=position&clubs=bottom", "show=race&week=2"]
            addresses += ["show=table&week=2", *(f"show=table&table={view}" for view in ("home", "away", "form", "ht"))]
            addresses += [f"show={card}" for card in CARDS]
            addresses += [f"view=team&team={club}{adds}" for adds in ("", *(f"&show={chart}" for chart in CLUB_CHARTS))]
            for address in addresses:
                with self.subTest(address, league=league, season=season):
                    said = words(address, payload, ratings=ratings)
                    shown = facts(address, payload, tables=tables, ratings=ratings)
                    drawn.add(type(shown).__name__)
                    with Image.open(io.BytesIO(draw(said, shown))) as image:
                        self.assertEqual(image.size, (1200, 630))
                    for text in names_and_numbers(shown):
                        self.assertNotIn("None", text)
                    # What the picture shows is what its headline says.
                    match shown:
                        case Dots():
                            best = [club.name for club in shown.named if club.attack]
                            if len(best) in (1, 2):  # the headline counts more than two
                                self.assertTrue(said.headline.startswith(f"{' and '.join(best)} ha"))
                        case Bars():
                            self.assertTrue(said.headline.endswith(f"on {shown.bars[0][1]}"))
                        case Lines() if address.startswith("view=team"):
                            [(name, place)] = labels(shown)
                            self.assertIn(name, said.headline)
                            self.assertIn(f" {place}", said.headline)
        self.assertEqual(drawn, {"Lines", "Table", "Games", "Dots", "Bars", "NoneType"})

    def test_the_play_offs_name_a_club_from_another_league(self) -> None:
        found = facts("show=fixtures&week=playoffs", season_payload(78, 2023))
        assert isinstance(found, Games)
        self.assertEqual(
            [(game.home.name, game.middle, game.away.name) for game in found.games],
            [("Hamburger SV", "3\u20130", "VfB Stuttgart"), ("VfB Stuttgart", "1\u20131", "Hamburger SV")],
        )
