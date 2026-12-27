"""Browser tests of the league table's letters, asterisks, key and footnotes, over the made-up story.

E2E=1 uv run pytest beara_bones/e2e/test_table.py
"""

from collections.abc import Callable
from typing import Any

from playwright.sync_api import Locator, expect

from football.testing import story_pages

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


class TableTestCase(StoryTestCase):
    """The league table over the made-up story."""

    def _publish_season(self) -> None:
        # No real notes: these tests pin every word under the table, and a new real line mustn't change them.
        from data.tests.helpers import NO_NOTES_OR_DEDUCTIONS, _publish

        _publish(type(self), {**story_pages(NOW)}, run_id="e2e-table", pulled_at=NOW, lists=NO_NOTES_OR_DEDUCTIONS)

    def row(self, club: str) -> Locator:
        return self.page.locator("#fd-table tbody tr").filter(
            has=self.page.get_by_role("button", name=club, exact=True)
        )

    def slide(self, k: int) -> None:
        """Move the slider to a matchweek, and wait for its table (which may still be on its way)."""
        self.page.locator("#fd-scrub").fill(str(k))
        expect(self.page.locator("#fd-table-sub")).to_contain_text(f"After matchweek {k} ")


class TableTests(TableTestCase):
    """What each season's table says besides its rows."""

    def test_a_finished_season_shows_its_letters(self) -> None:
        self.open(40, 2024)
        expect(self.page.locator("#fd-table-sub")).to_have_text("Final table")
        expect(self.row("Leeds").locator("th")).to_have_accessible_name("Leeds champion, promoted")
        expect(self.row("Leeds").locator(".fd-letters")).to_contain_text("CP")
        expect(self.row("Cardiff").locator("th")).to_have_accessible_name("Cardiff relegated")
        expect(self.page.locator("#fd-table-notes")).to_have_text(KEY)
        self.page.locator('[data-table-view="home"]').click()
        expect(self.page.locator(".fd-letters")).to_have_count(0)
        expect(self.page.locator("#fd-table-notes")).to_be_hidden()
        self.assertNoBrowserErrors()

    def test_a_deduction_has_an_asterisk_and_a_footnote(self) -> None:
        self.stub(40, 2024, lambda p: dock(p, 20, [0, 12, "went into administration"]))
        star = self.row("Cardiff").locator(".fd-star")
        expect(star).to_have_attribute("title", "12 points taken off (went into administration)")
        expect(self.row("Cardiff").locator("th")).to_have_accessible_name(
            "Cardiff points taken off, see the note under the table relegated"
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
        for width in (1280, 541, 390, 381, 380, 360, 320):
            with self.subTest(width=width):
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
                            return found.map((problem) => `${code.textContent}: ${problem}`);
                        });
                        return {
                            wrong,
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
                self.assertEqual(fit["marks"], 8)  # six clubs with letters, two with an asterisk
                self.assertEqual(fit["heights"], 1, "a row with marks is as high as the others")
                self.assertEqual(fit["form"], 3 if width <= 380 else 5)
                self.assertLessEqual(fit["sideways"], 0, "the league table scrolls sideways")
                self.assertLessEqual(fit["page"], 0, "the page scrolls sideways")
        self.assertNoBrowserErrors()
