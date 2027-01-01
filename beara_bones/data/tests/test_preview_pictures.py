"""Tests of the data app: the pictures that apps show with a link (data/preview_facts.py and preview_picture.py)."""

import io
from itertools import combinations
from typing import Any
from unittest.mock import patch

from django.http import QueryDict
from django.test import SimpleTestCase
from PIL import Image, ImageFont

from data import preview_picture
from data.headlines import Words, number
from data.preview_facts import Club, Facts, Lines, Row, Series, Table, club_colour, facts_for
from data.preview_picture import Canvas, TextBox, draw, paint
from data.share_link import read_link

from .helpers import made_up_season
from .test_headlines import words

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
        for address in ("show=race", "show=table", ""):
            with self.subTest(address):
                self.assertIsNone(facts(address, payload))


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


class PictureTests(SimpleTestCase):
    def canvas(self, address: str, payload: dict[str, Any], **given: Any) -> Canvas:
        return paint(words(address, payload), facts(address, payload, **given))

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
        payload = made_up_season(MANY)
        for address in ("show=race", "show=race&by=position&clubs=bottom", "show=table"):
            with self.subTest(address):
                picture = draw(words(address, payload), facts(address, payload))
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
            "one matchweek": made_up_season({"Arsenal": [1], "Chelsea": [1]}),
            "points taken off": made_up_season({"Arsenal": [3], "Derby": [-12]}),
            "not started": made_up_season({"Arsenal": [0], "Chelsea": [0]}, starts=None),
        }
        for season, payload in seasons.items():
            tables = {"overall": [payload["table"]] * len(payload["snapshots"])}
            for address in (
                "show=race",
                "show=race&clubs=bottom",
                "show=race&by=position",
                "show=race&by=position&clubs=bottom",
                "show=race&week=1",
                "show=table",
                "show=table&week=1",
            ):
                with self.subTest(season, address=address):
                    canvas = self.canvas(address, payload, tables=tables)
                    self.assert_tidy(canvas)
                    self.assert_whole(canvas, words(address, payload).headline)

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
        for drawn in (Lines((Series((0, 3), endless, "3"),), 0, "Start", "Now"), Table((Row(1, club, 1, 2, 3),))):
            with self.subTest(type(drawn).__name__):
                canvas = paint(said, drawn)
                self.assert_tidy(canvas)
                # The line above the headline, the headline's second line at least, and the club.
                self.assertGreaterEqual(sum(box.text.endswith("\u2026") for box in canvas.texts), 3)

    def test_the_sizes_can_be_read_on_a_phone(self) -> None:
        """At 400 pixels wide, a third of these."""
        for payload in (made_up_season(CLUBS), made_up_season(LEVEL)):
            race, table = facts("show=race", payload), facts("show=table", payload)
            assert isinstance(race, Lines) and isinstance(table, Table)
            in_rows = {row.club.name for row in table.rows}
            in_rows |= {number(n) for row in table.rows for n in (row.place, row.played, row.points)}
            for found, data in ((race, {text for pair in labels(race) for text in pair}), (table, in_rows)):
                said = words("show=race", payload)
                with self.subTest(said.headline, kind=type(found).__name__):
                    canvas = paint(said, found)
                    boxes = canvas.texts
                    self.assert_whole(canvas, said.headline)
                    self.assertGreaterEqual(min(box.size for box in boxes), 24)
                    for text in data:  # a number on the axis can be the same as a club's
                        self.assertGreaterEqual(max(box.size for box in boxes if box.text == text), 28, text)

    def test_every_picture_says_what_it_is_and_where_it_is_from(self) -> None:
        payload = made_up_season(CLUBS)
        for address in ("show=race", "show=table"):
            with self.subTest(address):
                canvas = self.canvas(address, payload)
                said = words(address, payload)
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
            for address in ("show=race", "show=table"):
                self.canvas(address, made_up_season(LEVEL))
        self.assertGreater(len(loaded), 2)
        self.assertEqual({font.layout_engine for font in loaded}, {ImageFont.Layout.BASIC})
