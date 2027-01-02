"""Browser tests of links to one part of the football page, over the made-up story.

E2E=1 uv run pytest beara_bones/e2e/test_sharing.py
"""

import re
from collections.abc import Callable
from functools import partial
from html import unescape
from typing import Any
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from data.cache_utils import invalidate_football_dashboard_cache
from data.headlines import words_for
from data.preview_facts import Games, facts_for
from data.serving_payload import published_version, season_payload
from data.share_link import LINK_WORDS, read_link
from data.tests.test_share_link import ADDRESSES
from django.db import connection
from playwright.sync_api import Locator, Page, Route, expect
from playwright.sync_api import TimeoutError as TooLate

from .test_fixtures_card import NOW, StoryTestCase
from .test_smoke import BrowserTestCase

BASE = "/data?league=39&season=2025"
SEASON = "Premier League 2025/26"
WIDTHS = (1280, 390)

LINKS: list[tuple[str, dict[str, str]]] = [  # what the address adds to BASE&show=, and what must then be so
    (
        "race&week=6&by=position&clubs=top",
        {"#fd-scrub": "6", "[data-race-mode=position]": "true", "[data-race-group=top]": "true"},
    ),
    ("race&week=12", {"#fd-scrub": "8"}),  # matchweek 12 has one early game, so it is the eighth in the list
    ("table&week=3&table=away", {"#fd-scrub": "3", "[data-table-view=away]": "true"}),
    ("fixtures&week=5", {"#fd-fixtures-pick": "5", "#fd-scrub": "8"}),
    ("projection", {}),
    ("game-state", {}),
    ("ratings", {}),
    ("attack-defence", {}),
    ("records", {}),
    ("grid", {}),
]
CLUB_LINKS = (("", "club"), ("&show=finish", "finish"), ("&show=position", "position"), ("&show=rating", "rating"))
NOT_STARTED = "/data?league=78&season=2025"
LEADER = "Brighton & Hove Albion"  # of BASE; the Team tab shows the leader until somebody picks a club

SEASONS = re.compile(r"/data/api/season\?")
RATINGS = re.compile(r"/data/api/elo\?")
TABLES = re.compile(r"/data/api/season/tables\?")
HEAD_TO_HEAD = re.compile(r"/data/api/h2h\?")
LANDING = re.compile(r"/season/landing\b")

# Some browsers don't steady the page when something above grows. Chrome does, which could hide a fault of ours.
NO_HELP = """document.addEventListener("readystatechange", () => {
    document.documentElement.style.overflowAnchor = "none";
});"""
FRAMES = """() => new Promise((done) => {
    let left = 4;
    const next = () => (left-- ? requestAnimationFrame(next) : done());
    next();
})"""
# How far a title is under the header, and whether the page is at its very end.
PLACE = """title => {
    const header = document.getElementById("site-header").getBoundingClientRect();
    return {
        gap: title.getBoundingClientRect().top - header.bottom,
        atEnd: scrollY + innerHeight >= document.documentElement.scrollHeight - 1,
    };
}"""
UNDER_THE_HEADER = f"""title => {{
    const {{ gap, atEnd }} = ({PLACE})(title);
    return gap >= 0 && (gap <= 32 || atEnd);
}}"""


class LinkTestCase(StoryTestCase):
    """What the tests of links share."""

    def follow(self, adds: str, width: int = 1280, base: str = BASE) -> None:
        """Open a link, as from a chat."""
        self._seed_season()
        self.page.set_viewport_size({"width": width, "height": 900})
        self.page.goto("about:blank")  # so that a link to the same page is opened afresh
        self.page.goto(self.url(f"{base}{adds}"), wait_until="domcontentloaded")
        expect(self.page.locator("#fd.is-ready")).to_be_attached()

    def title(self, card: str) -> Locator:
        """The title of a card, or of one of the Team tab's charts."""
        return self.page.locator(f"section[data-card={card}] h2, h4[data-card={card}]")

    def hold(self, address: re.Pattern[str]) -> list[Route]:
        """Hold back the answers from an address. Returns them as they are asked for."""
        held: list[Route] = []
        self.page.route(address, held.append)
        return held

    def let_in(self, held: list[Route]) -> None:
        """Let the answers through, and wait until the page has everything."""
        for route in held:
            route.continue_()
        self.everything_in()

    def everything_in(self) -> None:
        expect(self.page.locator(".fd-proj-table")).to_be_attached()
        self.page.wait_for_load_state("networkidle")
        self.page.evaluate(FRAMES)

    def assert_landed(self, card: str) -> None:
        title = self.title(card)
        expect(title).to_be_focused()
        try:
            self.page.wait_for_function(UNDER_THE_HEADER, arg=title.element_handle())
        except TooLate:
            self.fail(f"the title of {card} isn't under the header: {title.evaluate(PLACE)}")
        expect(title).to_be_in_viewport()

    def scrolled(self) -> float:
        return float(self.page.evaluate("scrollY"))

    def push(self) -> None:
        """Make the card above much taller, as a late part of the page would."""
        height = "document.body.offsetHeight"
        before = self.page.evaluate(height)
        self.page.evaluate(
            """() => {
                const card = document.querySelector("[data-card=projection]");
                card.style.paddingBottom = `${parseFloat(getComputedStyle(card).paddingBottom) + 800}px`;
            }"""
        )
        # With reduced motion every change of style is a very short transition, so it may take some frames.
        self.page.wait_for_function(f"expected => {height} === expected", arg=before + 800)
        self.page.evaluate(FRAMES)

    def wheel(self, by: int) -> None:
        """Turn the wheel over the page, and wait until the page has moved."""
        before = self.scrolled()
        self.page.mouse.move(200, 400)
        self.page.mouse.wheel(0, by)
        self.page.wait_for_function("y => Math.abs(scrollY - y) < 2", arg=before + by)


class OpeningALinkTests(LinkTestCase):
    """The page opens on the card that the link names, set as it says, and stays there until somebody touches it."""

    # --- Landing ---------------------------------------------------------------

    def assert_every_link_lands(self, width: int) -> None:
        links = [(f"&show={adds}", adds.split("&")[0], sets) for adds, sets in LINKS]
        links += [(f"&view=team&team=1{adds}", card, {}) for adds, card in CLUB_LINKS]
        held = self.hold(RATINGS)
        for adds, card, sets in links:
            with self.subTest(adds):
                held.clear()
                self.follow(adds, width)
                self.assert_landed(card)
                # Nothing else on the screen says whose chart it is.
                whose = "Arsenal · " if card in ("finish", "position", "rating") else ""
                expect(self.title(card)).to_have_text(re.compile(f"[a-z] {whose}{SEASON}$"))
                self.let_in(held)
                self.assert_landed(card)
                for control, value in sets.items():
                    if control.startswith("#"):
                        expect(self.page.locator(control)).to_have_value(value)
                    else:
                        expect(self.page.locator(control)).to_have_attribute("aria-pressed", value)
        self.assertNoBrowserErrors()

    def test_every_link_opens_on_its_card_on_a_computer(self) -> None:
        self.assert_every_link_lands(1280)

    def test_every_link_opens_on_its_card_on_a_phone(self) -> None:
        self.assert_every_link_lands(390)

    def test_a_link_sets_the_whole_card(self) -> None:
        """Not only the buttons: the race's sentence, the table's rows and the words on both."""
        self.follow("&show=race&week=6&by=position&clubs=top")
        expect(self.page.locator("[data-card=race] .fd-card-sub")).to_contain_text("League position after every")
        expect(self.page.locator("#fd-mw")).to_have_text("Matchweek 6")
        expect(self.page.locator(".fd-race-line.is-muted")).to_have_count(2)  # all but the top six of eight
        self.follow("&show=table&week=3&table=away")
        expect(self.page.locator("#fd-table-sub")).to_have_text(re.compile("^After matchweek 3 · Away games only"))
        expect(self.page.locator("#fd-table tbody tr")).to_have_count(8)
        expect(self.page.locator("#fd-table tbody tr").first).to_be_visible()
        self.assertNoBrowserErrors()

    def test_a_link_to_the_play_offs(self) -> None:
        self.follow("&show=fixtures&week=playoffs", base="/data?league=40&season=2024")
        expect(self.page.locator("#fd-fixtures-pick")).to_have_value("playoffs")
        self.assert_landed("fixtures")
        # They are where the card opens anyway, so once more with a matchweek.
        self.follow("&show=fixtures&week=4", base="/data?league=40&season=2024")
        expect(self.page.locator("#fd-fixtures-pick")).to_have_value("4")
        self.assertNoBrowserErrors()

    def test_a_link_to_a_club_and_an_opponent(self) -> None:
        self.follow("&view=team&team=1&against=3")
        expect(self.page.locator("#fd-h2h-select")).to_have_value("3")
        expect(self.page.locator("#fd-h2h-select option:checked")).to_have_text("Chelsea")
        expect(self.page.locator("#fd-h2h-body")).to_contain_text("Chelsea")
        self.assertNoBrowserErrors()

    def test_another_season_is_shown_as_usual(self) -> None:
        self.follow("&show=race&week=6")
        expect(self.title("race")).to_have_text(f"The season race {SEASON}")
        self.pick(39, 2024)
        expect(self.title("race")).to_have_text("The season race")
        expect(self.page.locator("#fd-scrub")).to_have_value("14")
        self.assertNoBrowserErrors()

    def test_a_page_without_a_card_opens_at_the_top(self) -> None:
        landing: list[str] = []
        self.page.on("request", lambda request: LANDING.search(request.url) and landing.append(request.url))
        for adds in ("", "&team=1", "&view=team", "&show=nonsense"):
            with self.subTest(adds):
                self.follow(adds)
                self.everything_in()
                self.assertEqual(landing, [], "a script that only a link needs")
                self.assertEqual(self.scrolled(), 0)
                self.assertTrue(self.page.evaluate("document.activeElement === document.body"))
                expect(self.page.locator("h2, h4").filter(has_text=SEASON)).to_have_count(0)
        self.assertNoBrowserErrors()

    def test_an_old_link_to_the_fixtures_still_jumps_there(self) -> None:
        """A # goes before the card that the address names, as it always did."""
        for adds in ("#fd-fixtures", "&show=grid#fd-fixtures"):
            with self.subTest(adds):
                self.follow(adds)
                self.everything_in()
                self.on_screen(self.page.locator("#fd-fixtures-title"))
                expect(self.title("grid")).not_to_be_focused()
        self.assertNoBrowserErrors()

    def test_nonsense_in_the_address_breaks_nothing(self) -> None:
        for address, _ in ADDRESSES:
            with self.subTest(address):
                self.errors.clear()
                self.follow(f"&{address}")
                self.everything_in()
                self.assertNoBrowserErrors()

    def test_a_season_not_started_breaks_nothing(self) -> None:
        for adds in (
            "show=race&by=position",
            "show=race&by=position&clubs=top&week=1",
            "show=table&week=1&table=away",
            "show=fixtures&week=1",
            *(f"show={adds}" for adds, _ in LINKS[4:]),
        ):
            with self.subTest(adds):
                self.errors.clear()
                self.follow(f"&{adds}", base=NOT_STARTED)
                self.page.wait_for_load_state("networkidle")
                self.assert_landed(adds.split("&")[0].removeprefix("show="))
                self.assertNoBrowserErrors()

    def test_the_race_by_position_before_the_season(self) -> None:
        """The clubs are in the order of the table below, and pointing at one names it."""
        self.follow("&show=race&by=position", base=NOT_STARTED)
        names = self.page.locator(".fd-race-label").evaluate_all(
            """labels => labels.map(label => [label.getBoundingClientRect().top, label.textContent])
                .sort((a, b) => a[0] - b[0]).map(([, name]) => name)"""
        )
        table = self.page.locator("#fd-table tbody .fd-team-full").all_text_contents()
        self.assertGreater(len(table), 1)
        self.assertEqual(names, table)
        self.page.locator(".fd-race-end circle").first.hover(force=True)
        expect(self.page.locator(".fd-tip-meta").first).to_contain_text("0 pts")
        self.assertNoBrowserErrors()

    # --- Staying there, and letting go -----------------------------------------

    def assert_lets_go(self, act: Callable[[], object]) -> None:
        """Once somebody has done this, nothing that arrives moves the page."""
        for width in WIDTHS:
            with self.subTest(width=width):
                self.follow("&show=attack-defence", width)
                self.assert_landed("attack-defence")
                act()
                self.page.evaluate(FRAMES)
                there = self.scrolled()
                self.push()
                self.assertEqual(self.scrolled(), there)

    def test_the_wheel_lets_go(self) -> None:
        self.page.add_init_script(NO_HELP)
        self.hold(RATINGS)
        self.assert_lets_go(lambda: self.wheel(-150))

    def test_a_tap_lets_go(self) -> None:
        self.page = self._new_page(self._new_context(has_touch=True))
        self.addCleanup(self.page.context.close)
        self.page.add_init_script(NO_HELP)
        self.hold(RATINGS)
        self.assert_lets_go(lambda: self.title("attack-defence").tap())

    def test_a_key_lets_go(self) -> None:
        self.page.add_init_script(NO_HELP)
        self.hold(RATINGS)
        self.assert_lets_go(lambda: self.page.keyboard.press("a"))

    def test_a_dragged_scroll_bar_lets_go(self) -> None:
        self.page.add_init_script(NO_HELP)
        self.hold(RATINGS)
        self.assert_lets_go(lambda: self.page.evaluate("scrollBy(0, -150)"))

    def test_assistive_technology_lets_go(self) -> None:
        """Some only send a click, or only move the focus."""
        self.page.add_init_script(NO_HELP)
        self.hold(RATINGS)
        for act in ("click()", "focus({ preventScroll: true })"):
            with self.subTest(act):
                self.assert_lets_go(partial(self.page.evaluate, f"document.getElementById('fd-scrub').{act}"))

    def test_the_focus_on_the_title_does_not_let_go(self) -> None:
        """It comes again when the visitor returns to the tab of the link."""
        self.page.add_init_script(NO_HELP)
        self.hold(RATINGS)
        self.follow("&show=attack-defence")
        self.assert_landed("attack-defence")
        self.title("attack-defence").evaluate("title => { title.blur(); title.focus({ preventScroll: true }); }")
        self.push()
        self.assert_landed("attack-defence")

    def assert_left_alone(self, act: Callable[[], object], label: str = f" {SEASON}") -> None:
        """Do something before the script that goes to the card has come, as on a slow connection."""
        held = self.hold(LANDING)
        self.follow("&show=grid")
        act()
        focus = "document.activeElement.outerHTML.slice(0, 80)"
        before = self.scrolled(), self.page.evaluate(focus)
        with self.page.expect_response(LANDING):
            held[0].continue_()
        self.everything_in()
        expect(self.title("grid")).to_have_text(f"Results grid{label}")
        self.assertEqual((self.scrolled(), self.page.evaluate(focus)), before)
        self.assertNoBrowserErrors()

    def test_a_visitor_who_scrolled_first_is_left_alone(self) -> None:
        self.assert_left_alone(lambda: self.wheel(300))

    def test_a_visitor_who_used_the_keyboard_first_is_left_alone(self) -> None:
        self.assert_left_alone(lambda: [self.page.keyboard.press("Tab") for _ in range(4)])

    def test_a_visitor_who_clicked_first_is_left_alone(self) -> None:
        self.assert_left_alone(lambda: self.page.locator("#fd-season").click())

    def test_a_visitor_who_picked_a_season_first_is_left_alone(self) -> None:
        """The title doesn't name that season either: the link never did."""
        self.assert_left_alone(lambda: self.pick(39, 2024), label="")

    def test_without_the_script_the_page_opens_at_its_top(self) -> None:
        self.page.route(LANDING, lambda route: route.abort())
        self.follow("&show=grid")
        self.everything_in()
        self.assertEqual(self.scrolled(), 0)
        expect(self.title("grid")).to_have_text("Results grid")
        self.assertEqual([error for error in self.errors if error.startswith("page error")], [])

    def test_it_holds_on_until_everything_is_in_and_no_longer(self) -> None:
        self.page.add_init_script(NO_HELP)
        held = self.hold(RATINGS)
        for width in WIDTHS:
            with self.subTest(width=width):
                held.clear()
                self.follow("&show=attack-defence", width)
                self.assert_landed("attack-defence")
                self.push()
                self.assert_landed("attack-defence")
                self.let_in(held)
                self.assert_landed("attack-defence")
                self.page.wait_for_timeout(1000)  # it may take a moment to let go, and no longer
                there = self.scrolled()
                self.push()
                self.assertEqual(self.scrolled(), there)
        self.assertNoBrowserErrors()

    def test_the_head_to_head_may_come_last(self) -> None:
        """It is above the club's rating chart, and comes on its own."""
        self.page.add_init_script(NO_HELP)
        held = self.hold(HEAD_TO_HEAD)
        for width in WIDTHS:
            with self.subTest(width=width):
                held.clear()
                self.follow("&view=team&team=1&show=rating", width)
                expect(self.page.locator("#fd-team-elo svg").first).to_be_attached()
                expect(self.page.locator("#fd-team-proj svg")).to_be_attached()
                self.page.wait_for_timeout(1000)  # longer than it takes to let go once the rest is in
                self.assert_landed("rating")
                before = self.page.evaluate("document.body.offsetHeight")
                # Arsenal never met their next opponents, Leeds (11), in the story. Against Chelsea (3) the box is tall.
                held[0].continue_(url=held[0].request.url.replace("b=11", "b=3"))
                self.everything_in()
                expect(self.page.locator(".fd-h2h-summary")).to_be_attached()
                self.assertGreater(self.page.evaluate("document.body.offsetHeight"), before + 50)
                self.assert_landed("rating")
        self.assertNoBrowserErrors()

    # --- The space that late parts need ------------------------------------------

    def heights(self) -> dict[str, float]:
        script = "card => document.querySelector(`[data-card=${card}]`).getBoundingClientRect().height"
        return {card: self.page.evaluate(script, card) for card in ("projection", "ratings")}

    def assert_steady(self, answer: Callable[[Route], None], words: str) -> None:
        """Scroll first and then answer for the ratings: what was under the header is still there."""
        self.page.add_init_script(NO_HELP)
        held = self.hold(RATINGS)
        for width in WIDTHS:
            with self.subTest(width=width):
                held.clear()
                self.follow("&show=attack-defence", width)
                self.assert_landed("attack-defence")
                self.wheel(60)
                title = self.title("attack-defence")
                there, heights = title.evaluate(PLACE)["gap"], self.heights()
                answer(held[0])
                self.everything_in()
                expect(self.page.locator("#fd-elo")).to_contain_text(words)
                self.assertAlmostEqual(title.evaluate(PLACE)["gap"], there, delta=24)
                for card, height in self.heights().items():
                    self.assertAlmostEqual(height, heights[card], delta=24, msg=card)

    def test_the_page_is_steady_when_the_ratings_come(self) -> None:
        self.assert_steady(lambda route: route.continue_(), "Arsenal")
        self.assertNoBrowserErrors()

    def test_the_page_is_steady_when_the_ratings_fail(self) -> None:
        self.assert_steady(lambda route: route.fulfill(status=500), "Couldn't load the ratings just now.")

    def test_the_page_is_steady_when_there_are_no_ratings(self) -> None:
        def none(route: Route) -> None:
            ratings = route.fetch().json()
            route.fulfill(json=ratings | {"teams": {}})

        self.assert_steady(none, "No ratings for this season yet.")
        self.assertNoBrowserErrors()

    def test_the_page_is_steady_when_an_earlier_table_comes(self) -> None:
        self.page.add_init_script(NO_HELP)
        held = self.hold(TABLES)
        for width in WIDTHS:
            with self.subTest(width=width):
                held.clear()
                self.follow("&show=race&week=6", width)
                self.assert_landed("race")
                expect(self.page.locator("#fd-table").get_by_role("button", name="Arsenal")).to_have_count(0)
                card = self.page.locator("[data-card=table]")
                expect(card.get_by_text("Loading the table…")).to_be_visible()
                expect(card.get_by_role("table")).to_have_count(0)  # not one without rows
                self.wheel(60)
                there = self.title("fixtures").evaluate(PLACE)["gap"]
                self.let_in(held)
                expect(card.get_by_text("Loading the table…")).to_be_hidden()
                expect(card.get_by_role("row")).to_have_count(9)
                expect(self.page.locator("#fd-table").get_by_role("button", name="Arsenal")).to_be_visible()
                self.assertAlmostEqual(self.title("fixtures").evaluate(PLACE)["gap"], there, delta=24)
        self.assertNoBrowserErrors()

    def test_an_earlier_table_that_fails_gives_way_to_the_latest(self) -> None:
        self.page.route(TABLES, lambda route: route.fulfill(status=500))
        self.follow("&show=table&week=3")
        expect(self.page.locator("#fd-table-sub")).to_have_text("As it stands")
        expect(self.page.locator("#fd-table").get_by_role("button", name="Arsenal")).to_be_visible()
        expect(self.page.get_by_text("Loading the table…")).to_be_hidden()

    def test_ratings_that_fail_late_leave_another_league_alone(self) -> None:
        held = self.hold(RATINGS)
        self.follow("")
        self.pick(40, 2024)
        held[1].continue_()
        rows = self.page.locator("#fd-elo .fd-elo-row")
        expect(rows.first).to_be_visible()
        before = rows.count()
        with self.page.expect_response(RATINGS):
            held[0].fulfill(status=500)
        self.page.evaluate(FRAMES)
        expect(rows).to_have_count(before)
        expect(self.page.get_by_text("Couldn't load the ratings just now.")).to_have_count(0)

    def test_the_space_is_empty_for_screen_readers(self) -> None:
        held = self.hold(RATINGS)
        self.follow("&show=projection")
        cards = self.page.locator("[data-card=projection], [data-card=ratings]")
        for role in ("button", "row", "table"):
            expect(cards.get_by_role(role)).to_have_count(0)
        expect(cards.get_by_role("listitem")).to_have_text("Loading ratings…")
        expect(self.page.get_by_text("Simulating the rest of the season…")).to_be_visible()
        self.let_in(held)
        expect(cards.get_by_role("row")).to_have_count(9)
        expect(cards.get_by_role("listitem")).to_have_count(8)
        expect(self.page.get_by_text("Simulating the rest of the season…")).to_have_count(0)
        self.assertNoBrowserErrors()

    def test_a_season_not_started_keeps_no_space(self) -> None:
        self.hold(RATINGS)
        for width in WIDTHS:
            self.follow("", width, base=NOT_STARTED)
            expect(self.page.locator("#fd-elo")).to_have_text("Loading ratings…")
            expect(self.page.locator("#fd-proj")).to_contain_text("Projections start once")
            for card, height in self.heights().items():
                with self.subTest(card=card, width=width):
                    if card == "projection" or width == 390:  # on a computer the ratings are as high as their neighbour
                        self.assertLess(height, 160)
        self.assertNoBrowserErrors()

    def test_a_fault_in_the_projection_costs_only_that_card(self) -> None:
        def broken(route: Route) -> None:
            script = route.fetch().text()
            start = "export function fitStrengths("
            self.assertIn(start, script)
            fault = """export function fitStrengths(...given) {
                if (window.broken) throw new Error("made up");
                return fitted(...given);
            }
            function fitted("""
            route.fulfill(content_type="text/javascript", body=script.replace(start, fault))

        def only_its_message() -> None:
            self.page.wait_for_load_state("networkidle")
            expect(self.page.locator("#fd-proj")).to_have_text("Simulating the rest of the season…")
            expect(self.page.locator("#fd-proj p")).to_be_visible()
            expect(self.page.locator("#fd-proj-sub")).to_have_text("")
            self.assertTrue(self.errors and all("made up" in error for error in self.errors), self.errors)

        self.page.route("**/goals_model*.js", broken)
        self.page.add_init_script("window.broken = true;")
        self.follow("&show=grid")
        expect(self.page.locator("#fd-elo").get_by_role("button", name="Arsenal")).to_be_visible()
        expect(self.page.locator("#fd-table tbody tr")).to_have_count(8)
        only_its_message()
        self.assert_landed("grid")
        # Nor does the card keep the words of a season that went well.
        self.page.evaluate("window.broken = false")
        self.pick(39, 2024)
        expect(self.page.locator("#fd-proj-sub")).to_contain_text("Season complete")
        self.errors.clear()
        self.page.evaluate("window.broken = true")
        self.pick(39, 2025)
        only_its_message()

    def test_no_space_is_left_over_from_another_season(self) -> None:
        """Neither from one whose ratings never came, nor from one still waiting for them."""
        held = self.hold(RATINGS)
        self.follow("", base=NOT_STARTED)
        height = self.heights()["projection"]
        for answer in ("none", "late"):
            with self.subTest(answer):
                held.clear()
                self.follow("")
                expect(self.page.get_by_text("Simulating the rest of the season…")).to_be_visible()
                if answer == "none":
                    held[0].fulfill(status=500)
                    self.everything_in()
                self.pick(78, 2025)
                message = self.page.locator("#fd-proj").get_by_text("Projections start once")
                expect(message).to_be_visible()
                self.assertEqual(self.heights()["projection"], height)
                expect(message).to_have_css("position", "static")

    # --- Coming back -------------------------------------------------------------

    def assert_where_it_was(self, there: float) -> None:
        """The page is where the visitor left it, not at the grid's title, and the grid still says its season."""
        self.everything_in()
        try:
            self.page.wait_for_function("y => Math.abs(scrollY - y) <= 24", arg=there)
        except TooLate:
            self.fail(f"left at {there}, back at {self.scrolled()}")
        expect(self.title("grid")).to_contain_text(SEASON)

    def leave_the_grid(self) -> float:
        # On the real clock: with a fixed one, Playwright also hides from the page how the visitor came.
        self.page = BrowserTestCase._new_page(self, self._new_context())
        self.addCleanup(self.page.context.close)
        self.follow("&show=grid")
        self.assertEqual(self.page.evaluate("performance.getEntriesByType('navigation')[0].type"), "navigate")
        self.everything_in()
        self.assert_landed("grid")
        self.wheel(-600)
        self.page.evaluate(FRAMES)
        return self.scrolled()

    def test_reloading_stays_where_the_visitor_was(self) -> None:
        there = self.leave_the_grid()
        self.page.reload()
        self.assert_where_it_was(there)
        self.assertNoBrowserErrors()

    def test_the_back_button_goes_to_where_the_visitor_was(self) -> None:
        there = self.leave_the_grid()
        # Not a click of the mouse, which would scroll up to the link first.
        with self.page.expect_navigation(url="**/data/how-it-works"):
            self.page.get_by_role("link", name="How this works").evaluate("link => link.click()")
        self.page.go_back()
        self.assert_where_it_was(there)
        self.assertNoBrowserErrors()

    def test_what_the_address_names_is_still_set_after_reloading(self) -> None:
        self.follow("&show=race&week=6&by=position")
        self.page.reload()
        expect(self.page.locator("#fd.is-ready")).to_be_attached()
        expect(self.page.locator("#fd-scrub")).to_have_value("6")
        expect(self.page.locator("[data-race-mode=position]")).to_have_attribute("aria-pressed", "true")
        self.assertNoBrowserErrors()

    # --- An address that stays true ------------------------------------------------

    RACE = "&show=race&week=6&by=position&v=1"

    def told(self, page: Page) -> dict[str, str]:
        """What the browser's tab and other apps are told that the page is."""
        tags: dict[str, str] = page.evaluate(
            """() => ({
                title: document.title,
                canonical: document.querySelector("link[rel=canonical]").href,
                url: document.querySelector("meta[property='og:url']").content,
            })"""
        )
        return tags

    def assert_address(self, adds: str, base: str = BASE) -> None:
        self.assertEqual(self.page.url, self.url(f"{base}{adds}"))

    def assert_true(self, title: str, canonical: str, opened: str | None = None) -> None:
        """No word of a link is left in the address. The tags are these, and the ones that a second tab has for
        the canonical address, or for `opened`."""
        self.assertEqual(set(parse_qs(urlsplit(self.page.url).query)) & set(LINK_WORDS), set(), self.page.url)
        address = self.url(canonical)
        shown = self.told(self.page)
        self.assertEqual(shown, {"title": title, "canonical": address, "url": address})
        second = self._new_page(self.page.context)
        second.goto(self.url(opened or canonical))
        expect(second.locator("#fd")).to_be_attached()
        self.assertEqual(self.told(second), shown)
        second.close()

    def test_what_a_visitor_changes_leaves_the_address(self) -> None:
        def press(name: str) -> Callable[[], None]:
            return lambda: self.page.locator("#fd-panel-overview").get_by_role("button", name=name, exact=True).click()

        def show_the_latest() -> None:
            self.latest("race").click()

        league = f"Football data: {SEASON}"
        acts: list[tuple[str, Callable[[], object], str, str]] = [
            ("a season", lambda: self.pick(39, 2024), "Football data: Premier League 2024/25", "&season=2024"),
            ("a league", lambda: self.pick(40, 2025), "Football data: Championship 2025/26", "&league=40"),
            ("the Team tab", self.page.locator("#fd-tab-team").click, f"{LEADER}: {SEASON}", "&view=team&team=2"),
            (
                "a club",
                self.page.locator("#fd-table").get_by_role("button", name="Leeds").click,
                f"Leeds: {SEASON}",
                "&view=team&team=11",
            ),
            ("the slider", lambda: self.page.locator("#fd-scrub").fill("3"), league, ""),
            ("Play", press("Play the season"), league, ""),
            ("Show the latest", show_the_latest, league, ""),
            ("Points", press("Points"), league, ""),
            ("Top six", press("Top six"), league, ""),
            ("a table view", press("Away"), league, ""),
            ("the next matchweek", self.page.locator("#fd-fixtures-next").click, league, ""),
            ("a matchweek", lambda: self.page.locator("#fd-fixtures-pick").select_option("3"), league, ""),
        ]
        for name, act, title, adds in acts:
            with self.subTest(name):
                self.follow(self.RACE)
                act()
                canonical = {"&season=2024": "/data?league=39&season=2024", "&league=40": "/data?league=40&season=2025"}
                self.assert_true(title, canonical.get(adds, f"{BASE}{adds}"))
        self.assertNoBrowserErrors()

    def test_another_opponent_leaves_the_address(self) -> None:
        for name, act in (
            ("the list", lambda: self.page.locator("#fd-h2h-select").select_option("11")),
            ("a game", self.page.locator("#fd-team-body [data-h2h='11']").first.click),
        ):
            with self.subTest(name):
                self.follow("&view=team&team=1&against=3")
                act()
                expect(self.page.locator("#fd-h2h-select")).to_have_value("11")
                self.assert_address("&view=team&team=1")
                self.assert_true(f"Arsenal: {SEASON}", f"{BASE}&view=team&team=1")
        self.assertNoBrowserErrors()

    def test_another_club_on_the_team_tab_leaves_the_address(self) -> None:
        self.follow("&view=team&team=1&show=rating&v=1")
        expect(self.title("rating")).to_contain_text("Arsenal")
        self.page.locator("#fd-team-select").select_option("3")
        self.assert_address("&view=team&team=3")
        self.assert_true(f"Chelsea: {SEASON}", f"{BASE}&view=team&team=3")
        expect(self.title("rating")).not_to_contain_text("Arsenal")
        self.assertNoBrowserErrors()

    def test_back_from_a_club_brings_no_old_words_back(self) -> None:
        self.follow("&show=race&week=6")
        self.page.locator("#fd-table").get_by_role("button", name="Leeds").click()
        self.assert_true(f"Leeds: {SEASON}", f"{BASE}&view=team&team=11")
        self.page.go_back()
        expect(self.page.locator("#fd-panel-overview")).to_be_visible()
        self.assert_true(f"Football data: {SEASON}", BASE)
        self.page.go_forward()
        expect(self.page.locator("#fd-panel-team")).to_be_visible()
        self.assert_true(f"Leeds: {SEASON}", f"{BASE}&view=team&team=11")
        # The same once the scripts have started afresh, and know nothing of what came before.
        self.page.reload()
        expect(self.page.locator("#fd.is-ready")).to_be_attached()
        self.page.go_back()
        expect(self.page.locator("#fd-panel-overview")).to_be_visible()
        self.assert_true(f"Football data: {SEASON}", BASE)
        self.assertNoBrowserErrors()

    def test_back_over_two_pages_brings_no_old_words_back(self) -> None:
        """Then the server opens the page again, as the address says."""
        self.follow("&show=race&week=6")
        self.page.locator("#fd-tab-team").click()
        with self.page.expect_navigation(url="**/data/how-it-works"):
            self.page.get_by_role("link", name="How this works").click()
        with self.page.expect_navigation(url=self.url(BASE)):
            self.page.evaluate("() => { setTimeout(() => history.go(-2)); }")
        self.assert_true(f"Football data: {SEASON}", BASE)
        self.assertNoBrowserErrors()

    def test_back_to_another_club_names_that_club(self) -> None:
        self.follow("&show=race&week=6")
        for club in ("Leeds", "Everton"):
            self.page.locator("#fd-tab-overview").click()
            self.page.locator("#fd-table").get_by_role("button", name=club).click()
        self.assert_true(f"Everton: {SEASON}", f"{BASE}&view=team&team=4")
        self.page.go_back()
        expect(self.page.locator("#fd-panel-overview")).to_be_visible()
        self.page.go_back()
        expect(self.page.locator("#fd-tab-team-name")).to_have_text("Leeds")
        self.assert_true(f"Leeds: {SEASON}", f"{BASE}&view=team&team=11")
        self.assertNoBrowserErrors()

    def test_moving_about_the_page_keeps_the_link(self) -> None:
        """Nothing that the link names has changed."""
        top = self.page.get_by_role("link", name="Back to top")
        skip = self.page.get_by_role("link", name="Skip to content")
        next_up = self.page.locator("#fd-kpis").get_by_role("link")
        table, rating = "&show=table&week=6&table=away&v=1", "&view=team&team=1&show=rating&v=1"
        for adds, link, place in (
            (table, top, "#top"),
            (table, skip, "#main"),
            (table, next_up, "#fd-fixtures"),
            (rating, top, "#top"),
            (rating, skip, "#main"),
            ("", top, "#top"),
        ):
            with self.subTest(adds=adds, place=place):
                self.follow(adds)
                opened = self.told(self.page)
                link.focus()  # the skip link shows only then
                self.page.keyboard.press("Enter")
                self.assert_address(f"{adds}{place}")
                self.assertEqual(self.told(self.page), opened)
                self.page.go_back()
                self.assert_address(adds)
                self.assertEqual(self.told(self.page), opened)
        with self.subTest("the plain page"):
            self.follow("", base="/data")
            top.click()
            self.assertEqual(self.told(self.page)["canonical"], self.url("/data"))
        self.assertNoBrowserErrors()

    def test_back_from_a_jump_after_a_change_brings_no_old_words_back(self) -> None:
        for reloads in (False, True):
            with self.subTest(reloads=reloads):
                self.follow("&show=race&week=6")
                self.page.locator("#fd-kpis").get_by_role("link").click()
                self.page.locator("#fd-scrub").fill("3")
                self.assert_address("#fd-fixtures")
                if reloads:
                    self.page.reload()
                    expect(self.page.locator("#fd.is-ready")).to_be_attached()
                self.page.go_back()
                expect(self.page).not_to_have_url(re.compile("#"))
                self.assert_true(f"Football data: {SEASON}", BASE)
        self.assertNoBrowserErrors()

    def test_forward_to_the_team_tab_from_a_link_opened_again(self) -> None:
        """Away from the site and back over two places, the link is opened afresh."""
        self.follow("&show=race&week=6")
        self.page.locator("#fd-kpis").get_by_role("link").click()
        self.page.locator("#fd-tab-team").click()
        with self.page.expect_navigation(url="**/data/how-it-works"):
            self.page.get_by_role("link", name="How this works").click()
        with self.page.expect_navigation(url=self.url(f"{BASE}&show=race&week=6")):
            self.page.evaluate("() => { setTimeout(() => history.go(-3)); }")
        expect(self.page.locator("#fd.is-ready")).to_be_attached()
        self.page.evaluate("() => { setTimeout(() => history.go(2)); }")
        expect(self.page.locator("#fd-panel-team")).to_be_visible()
        self.assert_true(f"{LEADER}: {SEASON}", f"{BASE}&view=team&team=2")
        self.assertNoBrowserErrors()

    def test_only_the_link_s_words_leave_the_address(self) -> None:
        self.follow("&utm=a%20b&show=race&x&week=6&y=%7E")
        expect(self.page.locator("#fd-scrub")).to_have_value("6")
        self.page.locator("#fd-scrub").fill("3")
        self.assert_address("&utm=a%20b&x&y=%7E")
        self.assertNoBrowserErrors()

    def test_a_browser_that_refuses_the_address_costs_only_the_address(self) -> None:
        """Safari does, after many changes in a short time."""
        refuse = "() => { history.replaceState = () => { throw new Error('refused'); }; }"
        with self.subTest("Play"):
            self.follow("&show=race&week=3")
            self.page.evaluate(refuse)
            self.page.get_by_role("button", name="Play the season").click()
            expect(self.page.locator("#fd-scrub")).not_to_have_value("3")
        with self.subTest("a club"):
            self.follow("&view=team&team=1&show=rating")
            self.page.evaluate(refuse)
            self.page.locator("#fd-team-select").select_option("3")
            expect(self.page.locator(".fd-team-name")).to_have_text("Chelsea")
            expect(self.page.locator("#fd-tab-team-name")).to_have_text("Chelsea")
        with self.subTest("the tables"):
            held = self.hold(TABLES)
            self.follow("&show=table&table=away")
            self.page.evaluate(refuse)
            held[0].fulfill(status=500)
            expect(self.page.get_by_text("Couldn't load the earlier tables")).to_be_visible()

    def test_a_club_outlasts_a_season_without_games(self) -> None:
        self.follow("&view=team&team=1")
        self.pick(39, 2023)
        expect(self.page.locator("#fd-empty")).to_be_visible()
        self.pick(39, 2025)
        self.assert_address("&view=team&team=1")
        self.assert_true(f"Arsenal: {SEASON}", f"{BASE}&view=team&team=1")
        self.assertNoBrowserErrors()

    def test_a_season_without_games_has_the_plain_page_s_address(self) -> None:
        self.follow(self.RACE)
        self.pick(40, 2023)
        expect(self.page.locator("#fd-empty")).to_be_visible()
        # By itself, /data opens on a season that has games.
        self.assert_true("itsbillw - Football data", "/data", opened="/data?league=40&season=2023")
        self.pick(40, 2024)
        self.assert_true("Football data: Championship 2024/25", "/data?league=40&season=2024")
        self.assertNoBrowserErrors()

    def test_the_slider_leaves_a_plain_address_as_it_was(self) -> None:
        for adds in ("", "&from=a%20friend"):
            with self.subTest(adds):
                self.follow(adds)
                # Nor is it written again each time: Safari soon refuses that, with an error.
                self.page.evaluate("() => { history.replaceState = () => { throw new Error('written again'); }; }")
                for k in ("3", "4"):
                    self.page.locator("#fd-scrub").fill(k)
                self.assert_address(adds)
        self.assertNoBrowserErrors()

    def test_a_table_that_fails_leaves_the_address(self) -> None:
        self.page.route(TABLES, lambda route: route.fulfill(status=500))
        self.follow("&show=table&table=away")
        expect(self.page.locator("[data-table-view=overall]")).to_have_attribute("aria-pressed", "true")
        self.assert_address("")
        self.assertEqual(self.told(self.page)["title"], f"Football data: {SEASON}")

    def test_a_season_that_fails_to_load_changes_nothing(self) -> None:
        self.page.route("**/data/api/season?*", lambda route: route.fulfill(status=500))
        self.follow(self.RACE)
        opened = self.told(self.page)
        self.assertEqual(opened["title"], f"The season race: {SEASON}")
        self.page.locator("#fd-season").select_option("2024")
        expect(self.page.get_by_text("Couldn't load that season.")).to_be_visible()
        self.assert_address(self.RACE)
        self.assertEqual(self.told(self.page), opened)

    def test_a_link_that_was_only_opened_keeps_what_the_server_wrote(self) -> None:
        links = [f"&show={adds}" for adds, _ in LINKS] + [f"&view=team&team=1{adds}" for adds, _ in CLUB_LINKS]
        for adds in links:
            with self.subTest(adds):
                self.follow(f"{adds}&v=1")
                self.everything_in()
                address = self.url(f"{BASE}{adds}&v=1")
                shown = self.told(self.page)
                self.assertEqual((shown["canonical"], shown["url"]), (address, address))
                self.assertIn(f"<title>{shown['title']}</title>", self.page.request.get(address).text())
                self.assert_address(f"{adds}&v=1")
        self.assertNoBrowserErrors()

    def test_the_team_tab_without_a_club_names_the_one_it_shows(self) -> None:
        for base, adds in (("/data?view=team", ""), (BASE, "&view=team&team=99")):
            with self.subTest(adds):
                self.follow(adds, base=base)
                self.assert_address(adds, base)
                self.assert_true(f"{LEADER}: {SEASON}", f"{BASE}&view=team&team=2")
        self.assertNoBrowserErrors()

    # --- "Show the latest" ---------------------------------------------------------

    def latest(self, card: str) -> Locator:
        return self.page.locator(f"[data-card={card}]").get_by_text("Show the latest", exact=True)

    def assert_offered(self, offered: bool) -> None:
        for card in ("race", "table"):
            expect(self.latest(card)).to_be_visible(visible=offered)

    def test_show_the_latest(self) -> None:
        for width in WIDTHS:
            for card in ("race", "table"):
                with self.subTest(width=width, card=card):
                    self.follow(f"&show={card}&week=3", width)
                    self.assert_offered(True)
                    box = self.latest(card).bounding_box()
                    assert box is not None
                    self.assertGreaterEqual(min(box["width"], box["height"]), 24 if width == 1280 else 44)
                    self.latest(card).focus()
                    self.page.keyboard.press("Enter")
                    self.assert_offered(False)
                    expect(self.page.locator("#fd-scrub")).to_have_value("8")
                    if width == 1280:  # a phone has room for the matchweek only
                        expect(self.page.locator("#fd-mw")).to_contain_text("latest")
                    expect(self.page.locator("#fd-table-sub")).to_have_text("As it stands")
                    expect(self.title(card)).to_be_focused()
                    self.on_screen(self.title(card))
        self.assertNoBrowserErrors()

    def test_the_slider_offers_the_latest_and_moves_nothing(self) -> None:
        places = """() => ["fd-scrub", "fd-table-title"].map(
            (id) => document.getElementById(id).getBoundingClientRect().top + scrollY
        )"""
        for width in WIDTHS:
            with self.subTest(width=width):
                self.follow("", width)
                self.assert_offered(False)
                before = self.page.evaluate(places)
                self.page.locator("#fd-scrub").fill("5")
                self.assert_offered(True)
                self.assertEqual(self.page.evaluate(places), before)
                self.page.locator("#fd-scrub").fill("8")
                self.assert_offered(False)
        self.assertNoBrowserErrors()

    def test_the_latest_is_not_offered_while_the_race_plays(self) -> None:
        self.follow("&show=race&week=3")
        self.assert_offered(True)
        self.page.get_by_role("button", name="Play the season").click()
        self.assert_offered(False)
        self.page.get_by_role("button", name="Pause").click()
        self.assert_offered(True)
        self.assertNoBrowserErrors()

    # --- The picture and the card ------------------------------------------------

    def test_the_picture_and_the_fixtures_card_agree(self) -> None:
        """The same games in the same order, with the same scores and days, as a visitor in Madrid sees them."""
        for league, season, week in ((39, 2025, "7"), (39, 2025, "6"), (39, 2025, "8"), (40, 2024, "playoffs")):
            with self.subTest(league=league, week=week):
                self.follow(f"&show=fixtures&week={week}", base=f"/data?league={league}&season={season}")
                card = self.page.locator("#fd-fixtures")
                expect(card.locator("#fd-fixtures-pick")).to_have_value(week)
                shown: list[Any] = card.locator("#fd-fixtures-list > li").evaluate_all(
                    """rows => rows.map(row => {
                        const words = (name) => row.querySelector(name).textContent;
                        const middle = words(".fd-fix-mid");
                        return [
                            words(".fd-fix-side--home .fd-team-full"),
                            middle.includes("–") ? middle : words(".fd-fix-day"),
                            words(".fd-fix-side--away .fd-team-full"),
                        ];
                    })"""
                )
                payload = season_payload(league, season)
                found = read_link({"show": "fixtures", "week": week}, payload, None)
                assert found is not None
                picture = facts_for(found[0], payload)
                assert isinstance(picture, Games)
                self.assertEqual([[g.home.name, g.middle, g.away.name] for g in picture.games], shown[:6])
                self.assertEqual(picture.more, max(0, len(shown) - 6))
                dates = words_for(found[0], payload, NOW.date()).headline.split(": ")[1]
                expect(card.locator("#fd-fixtures-sub")).to_have_text(re.compile(f"^{dates} · "))
        self.assertNoBrowserErrors()


def update_with_two_points_off(club: str) -> None:
    """Do what an update does: other figures, another publish, and the cached figures dropped."""
    with connection.cursor() as cursor:
        cursor.execute(
            "UPDATE serving.fct_standings_by_round SET pts = pts - 2"
            " WHERE league = 39 AND season = 2025"
            " AND team_key = (SELECT team_key FROM serving.dim_team WHERE name = %s)",
            [club],
        )
        assert cursor.rowcount, f"no standings for {club}"
        cursor.execute(
            "INSERT INTO serving.publish_log (run_id, rows, seconds)"
            " SELECT 'again', rows, seconds FROM serving.publish_log ORDER BY id DESC LIMIT 1"
        )
    invalidate_football_dashboard_cache()


class UpdatedSinceTests(LinkTestCase):
    """A link that was sent before an update stays its own link, and apps that ask again get the new picture."""

    def setUp(self) -> None:
        super().setUp()
        # Not the computer's own clipboard, which is one for all the tests that run at once.
        self.context.add_init_script(
            """window.copied = [];
            Object.defineProperty(navigator, "clipboard", {
                configurable: true,
                value: { writeText: async (text) => { window.copied.push(text); } },
            });"""
        )

    def copy_the_race(self) -> str:
        self.page.locator("[data-share=race]").click()
        menu = self.page.get_by_role("dialog")
        menu.get_by_role("button", name="Copy link").click()
        expect(menu.get_by_role("status")).not_to_be_empty()
        copied: str = self.page.evaluate("window.copied.at(-1)")
        return copied

    def an_app_reads(self, link: str) -> tuple[str, bytes]:
        """The canonical address and the picture that an app gets, which runs none of the page's scripts."""
        html = self.page.request.get(link).text()
        canonical = re.search(r'<link rel="canonical" href="([^"]*)"', html)
        picture = re.search(r'<meta property="og:image" content="([^"]*)"', html)
        assert canonical is not None and picture is not None
        answer = self.page.request.get(unescape(picture[1]))
        self.assertEqual(answer.headers["content-type"], "image/jpeg")
        return unescape(canonical[1]), answer.body()

    def press_share(self) -> tuple[str, bytes]:
        """Press the race's Share button. Returns the link's update, and the picture the menu then shows."""
        with self.page.expect_response(re.compile(r"/data/preview\.jpg\?")) as answer:
            self.page.locator("[data-share=race]").click()
        address, picture = answer.value.url, answer.value.body()
        shown = self.page.get_by_role("dialog").get_by_role("img")
        expect(shown).to_be_visible()
        expect(shown).to_have_attribute("src", address.removeprefix(self.live_server_url))
        self.page.keyboard.press("Escape")
        update = parse_qs(urlsplit(self.copy_the_race()).query)["v"]
        self.page.keyboard.press("Escape")
        self.assertEqual(parse_qs(urlsplit(address).query)["v"], update)
        return update[0], picture

    def refresh(self) -> None:
        """What the page is told when the owner's own pipeline run has finished (data/js/pipeline_status.js)."""
        with self.page.expect_response(SEASONS):
            self.page.evaluate("document.dispatchEvent(new CustomEvent('football:refresh'))")
        expect(self.page.locator("#fd.is-loading")).to_have_count(0)

    def points(self) -> str:
        row = self.page.locator("#fd-table tbody tr", has_text=LEADER)
        return row.locator(".fd-col-pts").inner_text()

    def test_a_page_that_stays_open_shares_the_latest_update(self) -> None:
        """After the owner's own run, and after picking a season."""
        for why in ("a refresh", "a season"):
            with self.subTest(why):
                type(self)._published = False  # afresh, without the points taken off by the last test
                self.addCleanup(setattr, type(self), "_published", False)
                self.follow("")
                points, (update, picture) = self.points(), self.press_share()
                self.assertEqual(update, str(published_version()))
                update_with_two_points_off(LEADER)
                if why == "a refresh":
                    self.refresh()
                else:
                    self.pick(40, 2024)
                    self.pick(39, 2025)
                self.assertNotEqual(self.points(), points)
                now, redrawn = self.press_share()
                self.assertEqual(now, str(published_version()))
                self.assertNotEqual(now, update)
                self.assertNotEqual(redrawn, picture)
        self.assertNoBrowserErrors()

    def test_a_season_that_the_browser_kept_still_names_its_update(self) -> None:
        """The server then only says that nothing changed, and the browser takes the season from its own store."""
        self.addCleanup(setattr, type(self), "_published", False)
        self.follow("")
        update_with_two_points_off(LEADER)
        self.pick(40, 2024)
        self.pick(39, 2025)
        self.page.evaluate("document.getElementById('fd').dataset.update = '1'")
        with patch("data.views.season_payload", wraps=season_payload) as built:
            self.pick(40, 2024)
            built.assert_not_called()
            link = self.copy_the_race()
            self.pick(78, 2023)  # which the browser doesn't have
            built.assert_called()
        self.assertIn(f"league=40&season=2024&show=race&v={published_version()}", link)
        self.assertNoBrowserErrors()

    def test_an_answer_that_names_no_update_keeps_the_number(self) -> None:
        """The web server writes W/ before the tag of an answer that it compresses (docs/deployment.md)."""
        self.follow("")
        number = self.page.locator("#fd").get_attribute("data-update")
        answer: dict[str, Any] = {}

        def changed(route: Route) -> None:
            response = route.fetch()
            headers = {name: value for name, value in response.headers.items() if name != "etag"}
            route.fulfill(response=response, headers=headers | answer["headers"], body=answer.get("body"))

        self.page.route(SEASONS, changed)
        for tag, expected in (
            ('W/"712-5-abc-1"', "712"),
            (None, "712"),
            ('"712"', "712"),
            ('"0-5-abc-1"', "712"),
            ('"abc-713-5"', "712"),
            ('"714-5-abc-1"', "714"),
        ):
            with self.subTest(tag):
                answer["headers"] = {} if tag is None else {"etag": tag}
                self.refresh()
                self.assertIn(f"&v={expected}", self.copy_the_race())
                self.page.keyboard.press("Escape")
        self.assertNotEqual(number, "714")
        self.assertNoBrowserErrors()
        # A season that isn't taken into use leaves the number of the one on the screen.
        answer.update(headers={"etag": '"715-5-abc-1"'}, body="half a sea")
        self.refresh()
        self.assertIn("&v=714", self.copy_the_race())

    def test_a_late_answer_brings_its_own_number(self) -> None:
        """The link's update is always that of the figures on the screen, also when two seasons cross on the way."""
        self.follow("")
        held = self.hold(SEASONS)
        for league in ("40", "39"):
            with self.page.expect_request(SEASONS):
                self.page.locator("#fd-league").select_option(league)
            self.page.evaluate(FRAMES)  # the request is held a moment later
        for place, tag in ((1, "801"), (0, "800")):
            with self.page.expect_response(SEASONS):
                answer = held[place].fetch()
                held[place].fulfill(response=answer, headers=answer.headers | {"etag": f'"{tag}-5-abc-1"'})
            self.page.evaluate(FRAMES)
        self.everything_in()
        words = parse_qs(urlsplit(self.copy_the_race()).query)
        self.assertIn((words["league"], words["v"]), ((["40"], ["800"]), (["39"], ["801"])))
        self.assertNoBrowserErrors()

    def test_links_copied_before_and_after_two_updates(self) -> None:
        # The next test of this class publishes afresh, without the points taken off here.
        self.addCleanup(setattr, type(self), "_published", False)
        self.follow("")
        links = [self.copy_the_race()]
        _, first_picture = self.an_app_reads(links[0])
        for _ in range(2):  # as on a day with two updates
            update_with_two_points_off(LEADER)
            self.page.reload()
            expect(self.page.locator("#fd.is-ready")).to_be_attached()
            links.append(self.copy_the_race())
        updates = [parse_qs(urlsplit(link).query)["v"][0] for link in links]
        self.assertEqual(len(set(updates)), 3, links)
        read = [self.an_app_reads(link) for link in links]
        self.assertEqual([canonical for canonical, _ in read], links)
        self.assertNotEqual(read[0][1], first_picture)
        self.assertEqual(read[0][1], read[-1][1])
        self.assertNoBrowserErrors()
