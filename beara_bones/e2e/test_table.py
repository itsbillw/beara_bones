"""Browser tests of the league table's letters, asterisks, key and footnotes, and of the page's other numbers
that use points, over the made-up story.

E2E=1 uv run pytest beara_bones/e2e/test_table.py
"""

import itertools
import math
import re
from collections.abc import Callable
from datetime import timedelta
from typing import Any

from playwright.sync_api import Locator, expect

from football.testing import FIXED_LISTS, story_pages

from .test_fixtures_card import NOW, StoryTestCase

KEY = "C champion · P promoted · R relegated"
SOURCES = "https://github.com/itsbillw/beara_bones/blob/main/data_modelling/seeds/points_deductions.csv"


def dock(payload: dict[str, Any], team: int, *lines: list[Any]) -> None:
    """Take points off a club, as the server would: each line is [matchweek it counts from, points, reason]."""
    payload["table_facts"]["deductions"] += [[team, *line] for line in lines]
    next(row for row in payload["table"] if row[0] == team)[7] -= sum(points for _, points, _ in lines)
    payload["table"].sort(key=lambda row: (row[7], row[5] - row[6], row[5]), reverse=True)
    series = next(row for row in payload["series"] if row[0] == team)[2]
    for start, points, _ in lines:
        for k in range(start, len(series)):
            series[k] -= points


def facts(**changed: Any) -> Callable[[dict[str, Any]], None]:
    """Change some of a season's facts."""
    return lambda payload: payload["table_facts"].update(changed)


# A browser's own font can be much wider than this computer's (DejaVu Sans, on Ubuntu). Where the code is
# narrower than it is there, 2.6 times the text size, extra space between the table's letters makes it up.
WIDEN_THE_FONT = """() => {
    const code = [...document.querySelectorAll("#fd-table .fd-team-short")].find((c) => c.textContent === "WOL");
    const range = document.createRange();
    range.selectNodeContents(code);
    const ems = range.getBoundingClientRect().width / parseFloat(getComputedStyle(code).fontSize);
    const style = document.createElement("style");
    style.textContent = `#fd-table, #fd-table button { letter-spacing: ${Math.max(0, 2.6 - ems) / 3}em; }`;
    document.head.append(style);
}"""


class TableTestCase(StoryTestCase):
    """The league table over the made-up story."""

    def _publish_season(self) -> None:
        # No real notes: these tests pin every word under the table, and a new real line mustn't change them.
        from data.tests.helpers import _publish

        _publish(type(self), {**story_pages(NOW)}, run_id="e2e-table", pulled_at=NOW, lists=FIXED_LISTS)

    def row(self, club: str) -> Locator:
        return self.page.locator("#fd-table tbody tr").filter(
            has=self.page.get_by_role("button", name=club, exact=True)
        )

    def slide(self, k: int) -> None:
        """Move the slider to a matchweek, and wait for its table (which may still be on its way)."""
        self.page.locator("#fd-scrub").fill(str(k))
        expect(self.page.locator("#fd-table-sub")).to_contain_text(f"After matchweek {k} ")

    def show_team(self, team: int) -> None:
        """Open a club on the Team tab."""
        self.page.locator("#fd-tab-team").click()
        self.page.locator("#fd-team-select").select_option(str(team))


class TableTests(TableTestCase):
    """What each season's table says besides its rows."""

    def test_a_finished_season_shows_its_letters(self) -> None:
        self.open(40, 2024)
        expect(self.page.locator("#fd-table-sub")).to_have_text("Final table")
        # The browser puts a space between the button's name and the words after it. It can't be heard.
        expect(self.row("Leeds").locator("th")).to_have_accessible_name("Leeds , champion, promoted")
        expect(self.row("Leeds").locator(".fd-letters")).to_contain_text("CP")
        expect(self.row("Cardiff").locator("th")).to_have_accessible_name("Cardiff , relegated")
        expect(self.page.locator("#fd-table-notes")).to_have_text(KEY)
        self.page.locator('[data-table-view="home"]').click()
        expect(self.page.locator(".fd-letters")).to_have_count(0)
        expect(self.page.locator("#fd-table-notes")).to_be_hidden()
        self.assertNoBrowserErrors()

    def test_only_the_overall_view_is_the_final_table(self) -> None:
        """Standings from half-time scores, say, aren't the final table."""
        views = {
            "home": "Home games only",
            "away": "Away games only",
            "form": "Last six games",
            "ht": "If every game had ended at half time",
        }
        self.open(40, 2024)
        for view, words in views.items():
            with self.subTest(view=view):
                self.page.locator(f'[data-table-view="{view}"]').click()
                expect(self.page.locator("#fd-table-sub")).to_have_text(words)
        self.page.locator('[data-table-view="overall"]').click()
        expect(self.page.locator("#fd-table-sub")).to_have_text("Final table")
        self.open(39, 2025)
        self.page.locator('[data-table-view="home"]').click()
        expect(self.page.locator("#fd-table-sub")).to_have_text("As it stands · Home games only")
        self.assertNoBrowserErrors()

    def test_a_goal_difference_below_zero_has_a_minus_sign(self) -> None:
        self.open(40, 2024)
        expect(self.row("Cardiff").locator(".fd-neg-gd")).to_have_text(re.compile(r"^−\d+$"))
        self.show_team(20)
        expect(self.page.locator(".fd-team-line")).to_have_text(re.compile(r"GD −\d+$"))
        self.assertNoBrowserErrors()

    def test_a_deduction_has_an_asterisk_and_a_footnote(self) -> None:
        self.stub(40, 2024, lambda p: dock(p, 20, [0, 12, "went into administration"]))
        star = self.row("Cardiff").locator(".fd-star")
        expect(star).to_have_attribute("title", "12 points taken off (went into administration)")
        expect(self.row("Cardiff").locator("th")).to_have_accessible_name(
            "Cardiff , points taken off, see the note under the table , relegated"
        )
        expect(self.row("Cardiff").locator(".fd-col-pts")).to_have_text("−12")
        self.assertEqual(self.row("Cardiff").locator(".fd-pts-bar").evaluate("bar => bar.clientWidth"), 0)
        notes = self.page.locator("#fd-table-notes")
        expect(notes).to_contain_text("* Cardiff: 12 points taken off (went into administration).")
        expect(notes.get_by_role("link", name="Sources")).to_have_attribute("href", SOURCES)
        self.assertNoBrowserErrors()

    def test_the_lines_come_in_order(self) -> None:
        """The key, the footnotes as the clubs stand in the table, one link to the sources, and the notes."""

        def change(payload: dict[str, Any]) -> None:
            dock(payload, 20, [0, 1, "crowd trouble"])
            dock(payload, 11, [3, 2, "paid wages late"])
            payload["table_facts"]["notes"] = ["The season was stopped early.", "Level clubs may differ."]

        self.stub(40, 2024, change)
        expect(self.page.locator("#fd-table-notes p")).to_have_text(
            [
                KEY,
                "* Leeds: 2 points taken off (paid wages late).",
                "* Cardiff: 1 point taken off (crowd trouble). Sources",
                "The season was stopped early.",
                "Level clubs may differ.",
            ]
        )
        self.assertNoBrowserErrors()

    def test_a_finished_season_waits_for_who_went_up_and_down(self) -> None:
        self.open(78, 2024)
        expect(self.page.locator("#fd-table-sub")).to_have_text("Final table")
        expect(self.page.locator(".fd-letters")).to_have_count(1)
        expect(self.page.locator("#fd-table-notes")).to_have_text(
            "C champion · P and R will show once next season's fixtures are in"
        )
        self.assertNoBrowserErrors()

    def test_a_season_under_way_has_no_letters(self) -> None:
        self.open(39, 2025)
        expect(self.page.locator("#fd-table-sub")).to_have_text("As it stands")
        expect(self.page.locator("#fd-table tbody tr")).to_have_count(8)
        expect(self.page.locator(".fd-letters")).to_have_count(0)
        expect(self.page.locator("#fd-table-notes")).to_be_hidden()
        self.assertNoBrowserErrors()

    def test_the_key_says_which_places_each_colour_covers(self) -> None:
        self.open(40, 2024)
        expect(self.page.locator("#fd-zones li")).to_have_text(
            ["1–2 Automatic promotion", "3–6 Promotion play-offs", "22–24 Relegation"]
        )
        self.pick(78, 2024)
        expect(self.page.locator("#fd-zones li")).to_contain_text(["16 Relegation play-off"])
        self.assertNoBrowserErrors()

    def test_before_a_deduction_s_matchweek_there_is_no_asterisk(self) -> None:
        self.stub(39, 2025, lambda p: dock(p, 13, [5, 3, "broke spending rules"]))
        star, notes = self.row("Sunderland").locator(".fd-star"), self.page.locator("#fd-table-notes")
        expect(star).to_have_count(1)
        self.slide(4)
        expect(star).to_have_count(0)
        expect(notes).to_be_hidden()
        self.slide(5)
        expect(star).to_have_count(1)
        expect(notes).to_have_text("* Sunderland: 3 points taken off (broke spending rules). Sources")
        self.assertNoBrowserErrors()

    def test_an_earlier_matchweek_has_no_letters(self) -> None:
        self.stub(40, 2024, facts(notes=["The season was stopped early."]))
        expect(self.page.locator(".fd-letters")).to_have_count(6)
        self.slide(17)
        expect(self.page.locator(".fd-letters")).to_have_count(0)
        expect(self.page.locator("#fd-table-sub")).not_to_contain_text("Final table")
        expect(self.page.locator("#fd-table-notes")).to_have_text("The season was stopped early.")
        self.page.locator("#fd-scrub").fill("18")
        expect(self.page.locator(".fd-letters")).to_have_count(6)
        expect(self.page.locator("#fd-table-sub")).to_have_text("Final table")
        self.assertNoBrowserErrors()

    def test_only_the_overall_view_shows_an_asterisk(self) -> None:
        self.stub(40, 2024, lambda p: dock(p, 20, [0, 12, "went into administration"]))
        for view in ("home", "away", "form", "ht"):
            with self.subTest(view=view):
                self.page.locator(f'[data-table-view="{view}"]').click()
                expect(self.row("Cardiff").locator(".fd-star")).to_have_count(0)
                expect(self.page.locator("#fd-table-notes")).to_be_hidden()
                self.page.locator('[data-table-view="overall"]').click()
                expect(self.row("Cardiff").locator(".fd-star")).to_have_count(1)
                expect(self.page.locator("#fd-table-notes")).to_be_visible()
        self.assertNoBrowserErrors()

    def assert_as_before_the_facts(self) -> None:
        """The table as it was before it had any facts."""
        expect(self.page.locator("#fd-table tbody tr")).to_have_count(10)
        expect(self.page.locator("#fd-table-sub")).to_have_text("As it stands")
        expect(self.page.locator(".fd-letters, .fd-star")).to_have_count(0)
        expect(self.page.locator("#fd-table-notes")).to_be_hidden()
        expect(self.page.locator("#fd-zones li")).to_have_text(
            ["Automatic promotion", "Promotion play-offs", "Relegation"]
        )

    def test_without_facts_the_table_is_as_before(self) -> None:
        self.stub(40, 2024, lambda p: p.update(table_facts=None))
        self.assert_as_before_the_facts()
        self.assertNoBrowserErrors()

    def test_facts_of_the_wrong_shape_leave_the_whole_page(self) -> None:
        self.stub(40, 2024, facts(letters=7, deductions="x"))
        self.assert_as_before_the_facts()
        for drawn, count in (
            (".fd-race-end", 10),
            ("#fd-fixtures-list > li", 5),
            (".fd-proj-table tbody tr", 10),
            ("#fd-elo li", 10),
            ("#fd-grid tbody tr", 10),
        ):
            expect(self.page.locator(drawn)).to_have_count(count)
        for section in ("#fd-kpis li", "#fd-gamestate > *", "#fd-scatter svg", "#fd-records li"):
            expect(self.page.locator(section).first).to_be_visible()
        self.page.locator("#fd-tab-team").click()
        expect(self.page.locator("#fd-team-body .fd-team-name")).to_be_visible()
        self.assertEqual(len(self.errors), 1, self.errors)
        self.assertIn("league table", self.errors[0])

    def test_a_table_of_clubs_on_zero_or_less_draws(self) -> None:
        """A season that hasn't kicked off, with a deduction from the start (Review Focus 4)."""
        self.stub(78, 2025, lambda p: dock(p, 31, [0, 4, "went into administration"]))
        rows = self.page.locator("#fd-table tbody tr")
        expect(rows).to_have_count(2)
        expect(rows.locator(".fd-col-pts")).to_have_text(["0", "−4"])
        self.assertEqual(rows.locator(".fd-pts-bar").evaluate_all("bars => bars.map(bar => bar.clientWidth)"), [0, 0])
        expect(rows.last.locator(".fd-star")).to_have_count(1)
        expect(self.page.locator("#fd-table-sub")).to_have_text("As it stands")
        self.assertNoBrowserErrors()

    def test_words_from_outside_are_only_ever_text(self) -> None:
        evil = '<img src=x onerror="window.hacked=1">'

        def poison(payload: dict[str, Any]) -> None:
            dock(payload, 20, [0, 1, evil])
            payload["table_facts"]["notes"] = [evil]

        self.stub(40, 2024, poison)
        notes = self.page.locator("#fd-table-notes")
        expect(notes.locator("p").last).to_have_text(evil)
        expect(notes).to_contain_text(f"* Cardiff: 1 point taken off ({evil}).")
        expect(self.page.locator('img[src="x"]')).to_have_count(0)
        self.assertTrue(self.page.evaluate("window.hacked === undefined"))
        self.assertNoBrowserErrors()

    def test_the_marks_fit_beside_every_club(self) -> None:
        """The widest row: a champion that went up with points off, and a club below zero."""

        def change(payload: dict[str, Any]) -> None:
            dock(payload, 11, [0, 1, "paid wages late"])
            dock(payload, 20, [0, 12, "went into administration"])
            wolves = {"name": "Wolverhampton Wanderers", "short": "WOL"}  # a long name and a wide code
            next(team for team in payload["teams"] if team["id"] == 11).update(wolves)

        self.stub(40, 2024, change)
        # The full name from 541 pixels up, its code below; 381 is the narrowest screen with five results.
        widths = (1280, 541, 390, 381, 380, 360, 320)
        for font, width in itertools.product(("this computer's", "a wide one"), widths):
            if font == "a wide one" and width == widths[0]:
                self.page.set_viewport_size({"width": 360, "height": 900})  # the code shows, to be measured
                self.page.evaluate(WIDEN_THE_FONT)
            with self.subTest(font=font, width=width):
                self.page.set_viewport_size({"width": width, "height": 900})
                # Under reduced motion, a new width's text sizes take a few moments to reach every element.
                self.page.wait_for_function("() => !document.getAnimations().some(a => a instanceof CSSTransition)")
                fit = self.page.evaluate(
                    """() => {
                        const table = document.getElementById("fd-table");
                        const wrap = table.parentElement;
                        const box = (e) => e.getBoundingClientRect();
                        const shown = (e) => e && box(e).width > 1;
                        const wrong = [...table.querySelectorAll("tbody tr")].flatMap((row) => {
                            const cell = row.querySelector("th"), found = [];
                            const parts = [".fd-crest", ".fd-team-full", ".fd-team-short", ".fd-star", ".fd-letters"]
                                .map((part) => cell.querySelector(part)).filter(shown);
                            parts.forEach((part, i) => {
                                const { left, right, top, bottom } = box(part);
                                if (left < box(cell).left - 0.5 || right > box(cell).right + 0.5
                                    || top < box(cell).top - 0.5 || bottom > box(cell).bottom + 0.5)
                                    found.push(`${part.className} leaves the cell`);
                                if (i && left < box(parts[i - 1]).right - 0.5)
                                    found.push(`${part.className} overlaps ${parts[i - 1].className}`);
                            });
                            const code = cell.querySelector(".fd-team-short");
                            if (getComputedStyle(code).display !== "none" && code.scrollWidth > code.clientWidth)
                                found.push("the code is cut short");
                            const line = (text) => {  // where the text stands
                                const foot = document.createElement("span");
                                foot.style.display = "inline-block";
                                text.prepend(foot);
                                const { bottom } = box(foot);
                                foot.remove();
                                return bottom;
                            };
                            const name = [...cell.querySelectorAll(".fd-team-link span")].find(shown);
                            cell.querySelectorAll(".fd-club > span > :first-child").forEach((mark) => {
                                if (Math.abs(line(mark) - line(name)) > 0.5)
                                    found.push(`${mark.textContent} isn't level with the name`);
                            });
                            return found.map((problem) => `${code.textContent}: ${problem}`);
                        });
                        const wolves = [...table.querySelectorAll(".fd-team-short")]
                            .find((code) => code.textContent === "WOL");
                        return {
                            wrong,
                            wolves: box(wolves).width / parseFloat(getComputedStyle(wolves).fontSize),
                            marks: table.querySelectorAll(".fd-star, .fd-letters").length,
                            heights: new Set([...table.querySelectorAll("tbody tr")].map((r) => box(r).height)).size,
                            form: [...table.querySelector("tbody tr").querySelectorAll(".fd-pill")]
                                .filter((pill) => box(pill).width).length,
                            sideways: wrap.scrollWidth - wrap.clientWidth,
                            page: document.documentElement.scrollWidth - innerWidth,
                        };
                    }"""
                )
                self.assertEqual(fit["wrong"], [])
                if font == "a wide one" and width <= 540:
                    self.assertGreaterEqual(fit["wolves"], 2.58, "no wider than DejaVu Sans, so nothing is tried")
                self.assertEqual(fit["marks"], 8)  # six clubs with letters, two with an asterisk
                self.assertEqual(fit["heights"], 1, "a row with marks is as high as the others")
                self.assertEqual(fit["form"], 3 if width <= 380 else 5)
                self.assertLessEqual(fit["sideways"], 0, "the league table scrolls sideways")
                self.assertLessEqual(fit["page"], 0, "the page scrolls sideways")
        self.assertNoBrowserErrors()


SUNDERLAND = 13
EXPECTED_AGAINST = "Expected points are compared with the points won on the pitch."


class GameLeftTests(TableTestCase):
    """The Bundesliga with one league game left in each season, and none after 2024 loaded."""

    def _publish_season(self) -> None:
        from data.tests.helpers import _publish, leave_a_game

        pages = {key: page for key, page in story_pages(NOW).items() if key != (78, 2025)}
        leave_a_game(pages[78, 2024], "PST", (NOW + timedelta(weeks=5)).isoformat())
        leave_a_game(pages[78, 2023], "NS", (NOW - timedelta(weeks=98)).isoformat())  # its result never came
        _publish(type(self), {**pages}, run_id="e2e-game-left", pulled_at=NOW, lists=FIXED_LISTS)

    def assert_page_says(self, table: str, tile: str, *, champion: bool, pace: bool) -> None:
        """What the table's heading, the top tile and the Team tab say of Bayern and of a club with a game left."""
        expect(self.page.locator("#fd-table-sub")).to_have_text(table)
        expect(self.page.locator(".fd-letters", has_text="C")).to_have_count(int(champion))
        expect(self.page.locator("#fd-kpis .fd-kpi-label").nth(3)).to_have_text(tile)
        with_a_game_left = self.page.evaluate(
            """() => fetch(`/data/api/season${location.search}`).then((r) => r.json())
                .then((data) => data.matches.find((m) => m.state !== "played").home)"""
        )
        self.show_team(with_a_game_left)
        expect(self.page.locator(".fd-team-tiles > li")).to_have_count(5)
        expect(self.page.get_by_text("On pace for")).to_have_count(int(pace))

    def test_a_season_with_its_last_game_postponed_is_not_over(self) -> None:
        self.open(78, 2024)
        self.assert_page_says("As it stands", "Top of the table", champion=False, pace=True)
        self.assertNoBrowserErrors()

    def test_an_old_season_whose_result_never_came_is_over(self) -> None:
        self.open(78, 2023)
        self.assert_page_says("Final table", "Champions", champion=True, pace=False)
        self.assertNoBrowserErrors()

    def test_without_facts_the_page_goes_by_its_own_games(self) -> None:
        self.stub(78, 2023, lambda payload: payload.update(table_facts=None))
        self.assert_page_says("As it stands", "Top of the table", champion=False, pace=True)
        self.assertNoBrowserErrors()


def dock_to_minus_ten(payload: dict[str, Any]) -> None:
    """Take Sunderland down to minus 10 at matchweek 5."""
    won = next(row for row in payload["table"] if row[0] == SUNDERLAND)[7]
    dock(payload, SUNDERLAND, [5, won + 10, "broke spending rules"])


def pace(payload: dict[str, Any], team: int, games: int) -> int:
    """The points a club would win over so many games if it went on as now."""
    points_per_game = next(row for row in payload["team_stats"] if row[0] == team)[2]
    return math.floor(points_per_game * games + 0.5)


class PointsTests(TableTestCase):
    """Every other number on the page that uses points agrees with the table."""

    def send(self, league: int, season: int, change: Callable[[dict[str, Any]], None]) -> dict[str, Any]:
        """Show a season whose data `change` alters. Returns the data as the page got it."""
        sent: dict[str, Any] = {}

        def keep(payload: dict[str, Any]) -> None:
            change(payload)
            sent.update(payload)

        self.page.unroute_all()
        self.open(2, 2025)
        self.stub(league, season, keep)
        return sent

    def hover_race(self, team: int, k: int) -> Locator:
        """Point at a club's line at a matchweek. Returns the hover box."""
        x, y = self.page.evaluate(
            """([team, k]) => {
                const line = document.querySelector(`.fd-race-line[data-team="${team}"]`);
                const [x, y] = line.getAttribute("d").slice(1).split("L")[k].split(",").map(Number);
                line.ownerSVGElement.scrollIntoView({ block: "center" });
                const point = new DOMPoint(x, y).matrixTransform(line.getScreenCTM());
                return [point.x, point.y];
            }""",
            [team, k],
        )
        self.page.mouse.move(x, y)
        return self.page.locator(".fd-tip")

    def race_scale(self) -> list[tuple[str, float]]:
        """The labels up the race's side, from the bottom, each with its line's height in the drawing."""
        scale = self.page.evaluate(
            """() => {
                const lines = [...document.querySelectorAll(".fd-race-grid line")];
                const labels = [...document.querySelectorAll(".fd-race-grid text[text-anchor=end]")];
                return labels.map((label, i) => [label.textContent, Number(lines[i].getAttribute("y1"))]);
            }"""
        )
        return [(label, height) for label, height in scale]

    def race_line(self, team: int) -> list[float]:
        """The height in the drawing of each point of a club's line."""
        heights: list[float] = self.page.locator(f'.fd-race-line[data-team="{team}"]').evaluate(
            """line => line.getAttribute("d").slice(1).split("L").map((point) => Number(point.split(",")[1]))"""
        )
        return heights

    def test_the_race_reaches_below_zero(self) -> None:
        sent = self.send(39, 2025, dock_to_minus_ten)
        points_off = sent["table_facts"]["deductions"][0][2]
        scale, line = self.race_scale(), self.race_line(SUNDERLAND)
        self.assertEqual([label for label, _ in scale[:3]], ["−10", "0", "10"])
        self.assertAlmostEqual(line[-1], scale[0][1], delta=0.1)
        self.assertAlmostEqual(line[0], scale[1][1], delta=0.1)
        bottom = float(self.page.locator(".fd-race-cursor").get_attribute("y2") or 0)
        self.assertLessEqual(max(line), bottom + 0.1, "the line leaves the drawing")
        tip = self.hover_race(SUNDERLAND, 5)
        expect(tip).to_contain_text(re.compile(r"Matchweek 5 · −\d+ pts"))
        expect(tip).to_contain_text(f"{points_off} points taken off")
        tip = self.hover_race(SUNDERLAND, 6)
        expect(tip).to_contain_text("Matchweek 6")
        expect(tip).not_to_contain_text("taken off")
        self.assertNoBrowserErrors()

    def test_the_race_names_zero_and_the_bottom_when_it_counts_in_twenties(self) -> None:
        def change(payload: dict[str, Any]) -> None:
            dock_to_minus_ten(payload)
            ahead = next(row for row in payload["series"] if row[0] == 1)[2]
            ahead[:] = [points + 80 if k else 0 for k, points in enumerate(ahead)]

        self.send(39, 2025, change)
        for width in (1280, 390, 320):
            with self.subTest(width=width):
                self.page.set_viewport_size({"width": width, "height": 900})
                self.assertEqual([label for label, _ in self.race_scale()[:4]], ["−10", "0", "20", "40"])
                gap = self.page.evaluate(
                    """() => {
                        const [bottom, zero] = [...document.querySelectorAll(".fd-race-grid text[text-anchor=end]")]
                            .map((label) => label.getBoundingClientRect());
                        return bottom.top - zero.bottom;
                    }"""
                )
                self.assertGreater(gap, 0, "the two lowest labels touch")
        self.assertNoBrowserErrors()

    def test_a_race_that_stays_above_zero_starts_there(self) -> None:
        self.open(39, 2025)
        self.assertEqual([label for label, _ in self.race_scale()[:2]], ["0", "10"])
        self.assertNoBrowserErrors()

    def test_the_projection_reaches_below_zero(self) -> None:
        sent = self.send(39, 2025, dock_to_minus_ten)
        points_off = sent["table_facts"]["deductions"][0][2]
        left = sum(SUNDERLAND in (m["home"], m["away"]) and m["state"] in ("upcoming", "live") for m in sent["matches"])
        row = self.page.locator(f'.fd-proj-table tr[data-team="{SUNDERLAND}"]')
        expect(row.locator(".fd-num").first).to_have_text("−10")
        for width in (1280, 390):
            with self.subTest(width=width):
                self.page.set_viewport_size({"width": width, "height": 900})
                outside = row.locator(".fd-range").evaluate(
                    """bar => {
                        const cell = bar.closest("td").getBoundingClientRect();
                        return [...bar.children].filter((mark) => {
                            const { left, right } = mark.getBoundingClientRect();
                            return left < cell.left || right > cell.right;
                        }).map((mark) => mark.className);
                    }"""
                )
                self.assertEqual(outside, [])
        title = row.locator(".fd-range").get_attribute("title") or ""
        now, mean, low, high = (int(n.replace("−", "-")) for n in re.findall(r"−?\d+", title)[:4])
        self.assertEqual(now, -10)
        self.assertTrue(-10 <= low <= mean <= high <= -10 + 3 * left, title)
        self.assertLess(low, 0)
        expected = str(low).replace("-", "−") + " to " + str(high).replace("-", "−")
        self.assertIn(f"({expected} in 8 of 10 runs)", title)
        expect(self.page.locator("#fd-proj")).to_contain_text(
            f"Sunderland: {points_off} points taken off (broke spending rules)"
        )
        leader = self.page.locator(".fd-proj-table .fd-range").first
        self.assertRegex(leader.get_attribute("title") or "", r"\(\d+–\d+ in 8 of 10 runs\)")
        self.show_team(SUNDERLAND)
        expect(self.page.locator("#fd-team-proj")).to_contain_text(f" projected ({expected}).")
        self.assertNoBrowserErrors()

    def test_expected_points_ignore_a_deduction(self) -> None:
        """A punishment for bad accounts isn't bad luck."""
        gap = self.page.locator(f'.fd-proj-table tr[data-team="{SUNDERLAND}"] .fd-proj-diff')
        self.send(39, 2025, dock_to_minus_ten)
        with_deduction = gap.text_content()
        expect(self.page.locator("#fd-proj")).to_contain_text(EXPECTED_AGAINST)
        self.show_team(SUNDERLAND)
        words = self.page.locator("#fd-team-proj")
        expect(words).to_contain_text(re.compile(r"against \d+ won on the pitch"))
        expect(words).not_to_contain_text("actual")
        self.page.unroute_all()
        self.open(39, 2025)
        self.assertEqual(gap.text_content(), with_deduction)
        self.open(40, 2024)
        expect(self.page.locator("#fd-proj-sub")).to_have_text(re.compile("against the points it won on the pitch.$"))
        self.assertNoBrowserErrors()

    def test_the_team_tab_explains_its_points(self) -> None:
        sent = self.send(39, 2025, dock_to_minus_ten)
        points_off = sent["table_facts"]["deductions"][0][2]
        self.show_team(SUNDERLAND)
        expect(self.page.locator(".fd-team-line")).to_contain_text("−10 pts")
        expect(self.page.locator(".fd-team-line + p")).to_have_text(
            f"{points_off} points taken off (broke spending rules)"
        )
        tile = self.page.locator(".fd-team-tiles > li").first
        points_per_game = next(row for row in sent["team_stats"] if row[0] == SUNDERLAND)[2]
        expect(tile.locator(".fd-tile-value")).to_have_text(f"{points_per_game:.2f}")
        total = str(pace(sent, SUNDERLAND, 14) - points_off).replace("-", "−")
        expect(tile.locator(".fd-tile-note")).to_have_text(f"On pace for {total} pts, after {points_off} taken off")
        self.show_team(1)
        expect(self.page.locator("#fd-team-body")).not_to_contain_text("taken off")
        self.assertNoBrowserErrors()

    def test_a_club_s_points_a_game_leave_out_its_deduction(self) -> None:
        """Sunderland has won nothing; Arsenal has, so its pace shows what is taken off it."""
        sent = self.send(39, 2025, lambda payload: dock(payload, 1, [0, 4, "spied on opponents' training"]))
        self.show_team(1)
        tile = self.page.locator(".fd-team-tiles > li").first
        won = pace(sent, 1, 14)
        self.assertGreater(won, 30)
        expect(tile.locator(".fd-tile-value")).to_have_text(f"{won / 14:.2f}")
        expect(tile.locator(".fd-tile-note")).to_have_text(f"On pace for {won - 4} pts, after 4 taken off")
        points = next(row for row in sent["table"] if row[0] == 1)[7]
        expect(self.page.locator(".fd-team-line")).to_contain_text(f"{points} pts")
        expect(self.page.locator("#fd-team-proj")).to_contain_text(f"against {points + 4} won on the pitch")
        self.assertNoBrowserErrors()

    def test_the_pace_counts_the_games_really_scheduled(self) -> None:
        note = self.page.locator(".fd-team-tiles > li").first.locator(".fd-tile-note")

        def twice(payload: dict[str, Any]) -> None:
            payload["matches"] += [dict(match) for match in payload["matches"]]

        def without_one(payload: dict[str, Any]) -> None:
            next(m for m in payload["matches"] if m["home"] == 1 and m["state"] == "upcoming")["state"] = "cancelled"

        for change, games in ((twice, 28), (without_one, 13)):
            with self.subTest(games=games):
                sent = self.send(39, 2025, change)
                self.show_team(1)
                expect(note).to_have_text(f"On pace for {pace(sent, 1, games)} pts")
        self.page.unroute_all()
        self.open(40, 2024)  # every game played
        for team in range(11, 21):
            self.show_team(team)
            expect(self.page.locator(".fd-team-tiles > li")).to_have_count(5)
            expect(note).to_have_count(0)
        self.assertNoBrowserErrors()

    def test_the_championship_s_chances_have_short_names(self) -> None:
        names = self.page.locator(".fd-proj-odds-col")
        self.open(40, 2025)
        expect(names).to_have_text(["Title", "Top two", "Play-offs", "Go down"])
        self.open(39, 2025)
        expect(names).to_have_text(["Title", "Champions League", "Europa League", "Relegation"])
        self.assertNoBrowserErrors()

    def test_a_phone_says_the_chances_scroll(self) -> None:
        self.open(39, 2025)
        hint = self.page.get_by_text("scroll for chances", exact=True)
        expect(self.page.locator(".fd-proj-table")).to_be_visible()
        expect(hint).to_be_hidden()
        self.page.set_viewport_size({"width": 390, "height": 900})
        expect(hint).to_be_visible()
        self.assertTrue(
            hint.evaluate(
                """hint => hint.getBoundingClientRect().bottom
                    <= document.querySelector(".fd-proj-table").getBoundingClientRect().top"""
            ),
            "the hint is above the table",
        )
        self.open(40, 2024, width=390)  # no chances once the season is over
        expect(self.page.locator(".fd-proj-table")).to_be_visible()
        expect(hint).to_have_count(0)
        self.assertNoBrowserErrors()

    def test_the_scroll_hint_shows_whenever_the_table_is_cut_off(self) -> None:
        """Each league's chances have their own headings, so its table has its own width."""

        def one_more_column(payload: dict[str, Any]) -> None:  # as in the Bundesliga
            payload["zones"].insert(-1, {"from": 7, "to": 7, "label": "Relegation play-off", "kind": "playoff"})

        def as_it_is(_: dict[str, Any]) -> None:
            pass

        hint = self.page.get_by_text("scroll for chances", exact=True)
        for change, scrolls_at_720 in ((as_it_is, False), (one_more_column, True)):
            self.page.set_viewport_size({"width": 1280, "height": 900})
            self.send(39, 2025, change)
            expect(self.page.locator(".fd-proj-table")).to_be_visible()
            for width, scrolls in ((390, True), (720, scrolls_at_720), (1280, False)):
                with self.subTest(change=change.__name__, width=width):
                    self.page.set_viewport_size({"width": width, "height": 900})
                    over = self.page.locator("#fd-proj .fd-table-wrap").evaluate("w => w.scrollWidth > w.clientWidth")
                    self.assertEqual(over, scrolls)
                    expect(hint).to_be_visible(visible=scrolls)
        self.page.unroute_all()
        self.assertNoBrowserErrors()

    def test_a_tie_at_the_top_names_no_champion(self) -> None:
        tile = self.page.locator("#fd-kpis .fd-kpi-label").nth(3)
        for name, change, words in (
            ("level at the top", facts(letters={"20": "R"}), "Top of the table"),
            ("a champion", facts(letters={"11": "C"}), "Champions"),
            ("no facts", lambda payload: payload.update(table_facts=None), "Champions"),
        ):
            with self.subTest(name):
                self.send(40, 2024, change)
                expect(tile).to_have_text(words)
        self.assertNoBrowserErrors()

    def test_without_facts_the_words_are_as_before(self) -> None:
        self.send(39, 2025, lambda payload: payload.update(table_facts=None))
        expect(self.page.locator(".fd-proj-table")).to_be_visible()
        expect(self.page.locator("#fd-proj")).not_to_contain_text("won on the pitch")
        self.show_team(1)
        expect(self.page.locator("#fd-team-proj")).to_contain_text(re.compile(r"against \d+ actual"))
        self.send(40, 2024, lambda payload: payload.update(table_facts=None))
        expect(self.page.locator("#fd-proj-sub")).to_have_text(re.compile("against the points it got.$"))
        self.assertNoBrowserErrors()
