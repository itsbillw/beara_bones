"""Browser tests of the Share button on the football page's cards, over the made-up story.

E2E=1 uv run pytest beara_bones/e2e/test_share_menu.py
"""

import re
from base64 import b64decode
from functools import partial
from typing import Any
from urllib.parse import parse_qsl, urlsplit

from data.serving_payload import published_version
from playwright.sync_api import FloatRect, Locator, Route, expect

from .test_sharing import FRAMES, NOT_STARTED, RATINGS, LinkTestCase

CARDS = {
    "race": "The season race",
    "table": "League table",
    "fixtures": "Fixtures and results",
    "projection": "Projected finish",
    "game-state": "Game state",
    "ratings": "Elo ratings",
    "attack-defence": "Attack vs defence",
    "records": "Season records",
    "grid": "Results grid",
}
CLUB_CARDS = {
    "club": "Team spotlight",
    "finish": "Projected finish",
    "position": "League position",
    "rating": "Elo rating, every stored season",
}
CLUB = "&view=team&team=1"
LATEST = "Link copied. It will show the latest figures"
NO_PREVIEW = "Couldn't draw the preview just now. Your link will still work."

SCRIPT = re.compile(r"/season/share\b")
PREVIEW = re.compile(r"/data/preview\.jpg\?")
# A whole picture, so that only its type can give it away.
MASCOT: dict[str, Any] = {
    "content_type": "image/png",
    "body": b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGNgYGAAAAAEAAH2FzhVAAAAAElFTkSuQmCC"),
}

# What is copied or sent goes here. The computer's own clipboard is one for all the tests that run at once.
NOTE_COPIES = """
    window.copied = [];
    Object.defineProperty(navigator, "clipboard", {
        configurable: true,
        value: { writeText: async (text) => { window.copied.push(text); } },
    });
"""
REFUSE_COPIES = {
    "refused": """Object.defineProperty(navigator, "clipboard", {
        value: { writeText: async () => { throw new DOMException("no", "NotAllowedError"); } },
    });""",
    "no clipboard": 'Object.defineProperty(navigator, "clipboard", { value: undefined });',
}
# The device's own menu: it stays open until the test calls window.answer with what happened.
APPS = """
    window.sent = [];
    navigator.share = (data) => {
        window.sent.push(data);
        return new Promise((done, fail) => {
            window.answer = (name) => (name ? fail(new DOMException("made up", name)) : done());
        });
    };
"""
# A browser from before menus could be placed by their button. Each test also takes away the style that does it.
NO_PLACING = """
    const supports = CSS.supports.bind(CSS);
    CSS.supports = (...given) => !String(given[0]).includes("position-area") && supports(...given);
"""
NOT_PLACED = ".dropdown-menu { position-area: none !important; }"
# One that can, but doesn't take showPopover's word for which button it is.
NO_SOURCE = """
    const show = HTMLElement.prototype.showPopover;
    HTMLElement.prototype.showPopover = function () { show.call(this); };
"""
NO_APPS = "delete Navigator.prototype.share;"


class ShareMenuTests(LinkTestCase):
    """Every card has a Share button, and its menu gives a link to the card as it stands."""

    def setUp(self) -> None:
        super().setUp()
        self.context.add_init_script(NOTE_COPIES)
        self.asked: list[str] = []
        self.context.on("request", lambda request: self.asked.append(request.url))

    def tearDown(self) -> None:
        # Nothing from another company, in any of these tests.
        others = [url for url in self.asked if not url.startswith((self.live_server_url, "data:"))]
        super().tearDown()
        self.assertEqual(others, [])

    # --- Helpers ---------------------------------------------------------------

    def button(self, card: str) -> Locator:
        return self.page.locator(f"[data-share={card}]")

    @property
    def menu(self) -> Locator:
        return self.page.get_by_role("dialog")

    def item(self, name: str) -> Locator:
        return self.menu.get_by_role("button", name=name, exact=True)

    def no_preview(self) -> None:
        """For tests that aren't about the picture: the site draws only so many in a minute."""
        self.page.route(PREVIEW, lambda route: route.fulfill(**MASCOT))

    def open_menu(self, card: str) -> None:
        self.button(card).click()
        # Not the menu of the card before, which may still be fading.
        expect(self.button(card)).to_have_attribute("aria-expanded", "true")
        expect(self.menu).to_be_visible()

    def still(self, name: str) -> FloatRect:
        """Where a button of the menu is, once the menu has slid in."""
        expect(self.item(name)).to_be_in_viewport(ratio=1)
        self.page.wait_for_function("() => !document.querySelector('.fd-share-menu').getAnimations().length")
        box = self.item(name).bounding_box()
        assert box is not None
        return box

    def press_at(self, box: FloatRect) -> None:
        self.page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)

    def press(self, name: str) -> None:
        """A press with the mouse. Playwright's own click may scroll the page first, and with it the menu."""
        self.press_at(self.still(name))

    def copy(self, card: str) -> tuple[str, str]:
        """Press Share and Copy link. Returns the address, and what the menu says."""
        self.open_menu(card)
        self.press("Copy link")
        expect(self.menu.get_by_role("status")).not_to_be_empty()
        said = self.said()
        self.page.keyboard.press("Escape")
        expect(self.menu).to_have_count(0)
        return self.page.evaluate("window.copied.at(-1)"), said

    def said(self) -> str:
        return self.page.locator(".fd-share-said").text_content() or ""

    def fresh_page(self) -> None:
        """One without what the last part of a test added to it."""
        self.page.close()
        self.page = self._new_page(self.context)

    def assert_copies(self, card: str, words: str, message: str = LATEST) -> None:
        """The link has these words and no others, after the league and season and before the update."""
        address, said = self.copy(card)
        league, season = self.page.locator("#fd-league").input_value(), self.page.locator("#fd-season").input_value()
        words = f"league={league}&season={season}&{words}{'&' if words else ''}v={published_version()}"
        self.assertEqual(address, self.url(f"/data?{words}"))
        self.assertEqual(said, message)

    # --- The link ----------------------------------------------------------------

    def assert_every_link_lands(self, width: int) -> None:
        self.no_preview()
        for base, cards in (("", CARDS), (CLUB, CLUB_CARDS)):
            for card in cards:
                with self.subTest(card):
                    self.follow(base, width)
                    self.everything_in()
                    address, _ = self.copy(card)
                    words = dict(parse_qsl(urlsplit(address).query))
                    self.assertEqual((words["league"], words["season"]), ("39", "2025"))
                    self.assertEqual(words["v"], str(published_version()))
                    self.page.goto("about:blank")
                    self.page.goto(address)
                    self.assert_landed(card)
                    self.everything_in()
                    self.assert_landed(card)
        self.assertNoBrowserErrors()

    def test_every_card_s_link_opens_on_that_card_on_a_computer(self) -> None:
        self.assert_every_link_lands(1280)

    def test_every_card_s_link_opens_on_that_card_on_a_phone(self) -> None:
        self.assert_every_link_lands(390)

    def test_the_race_s_link_says_how_it_is_set(self) -> None:
        self.no_preview()
        self.follow("")
        slider = self.page.locator("#fd-scrub")
        self.assert_copies("race", "show=race")
        slider.fill("6")
        self.assert_copies("race", "show=race&week=6", "Link copied. It opens at matchweek 6")
        self.page.locator("[data-race-mode=position]").click()
        self.page.locator("[data-race-group=top]").click()
        self.assert_copies("race", "show=race&week=6&by=position&clubs=top", "Link copied. It opens at matchweek 6")
        slider.fill("8")
        self.page.locator("[data-race-group=bottom]").click()
        self.assert_copies("race", "show=race&by=position&clubs=bottom")
        self.page.locator("[data-race-mode=points]").click()
        self.page.locator("[data-race-group=all]").click()
        slider.fill("0")
        expect(self.page.locator("#fd-mw")).to_have_text("Kick-off")
        self.assert_copies("race", "show=race")
        self.assertNoBrowserErrors()

    def test_the_matchweek_is_its_own_number(self) -> None:
        """Not its place in the list: the two differ once a whole matchweek has been postponed."""
        self.no_preview()

        def postponed(payload: dict[str, Any]) -> None:
            payload["snapshots"][6][:3] = ["Matchweek 9", "MW9", 9]

        self.stub(39, 2025, postponed)
        self.page.locator("#fd-scrub").fill("6")
        self.assert_copies("race", "show=race&week=9", "Link copied. It opens at matchweek 9")
        self.assertNoBrowserErrors()

    def test_the_table_s_link_says_how_it_is_set(self) -> None:
        self.no_preview()
        self.follow("")
        self.assert_copies("table", "show=table")
        self.page.locator("#fd-scrub").fill("3")
        self.page.locator("[data-table-view=away]").click()
        self.assert_copies("table", "show=table&week=3&table=away", "Link copied. It opens at matchweek 3")
        self.assert_copies("grid", "show=grid")  # the slider moves the race and the table only
        self.assertNoBrowserErrors()

    def test_the_fixtures_link_always_has_its_matchweek(self) -> None:
        self.no_preview()
        self.follow("")
        self.assert_copies("fixtures", "show=fixtures&week=7", "Link copied. It opens at matchweek 7")
        self.page.locator("#fd-fixtures-next").click()
        self.assert_copies("fixtures", "show=fixtures&week=8", "Link copied. It opens at matchweek 8")
        self.pick(40, 2024)
        self.assert_copies("fixtures", "show=fixtures&week=playoffs", "Link copied. It opens at the play-offs")
        self.assertNoBrowserErrors()

    def test_the_club_s_link_keeps_an_opponent_that_was_picked(self) -> None:
        self.no_preview()
        self.follow(CLUB)
        opponent = self.page.locator("#fd-h2h-select")
        self.assert_copies("club", "view=team&team=1")  # nobody picked the next opponent
        opponent.select_option("3")
        self.assert_copies("club", "view=team&team=1&against=3")
        self.assert_copies("position", "view=team&team=1&show=position")
        self.page.locator("#fd-team-select").select_option("4")
        self.assert_copies("club", "view=team&team=4")
        # Also when it is the one that the page showed by itself.
        usual = opponent.input_value()
        self.page.locator(f"[data-h2h='{usual}']").first.click()
        self.assert_copies("club", f"view=team&team=4&against={usual}")
        self.follow(f"{CLUB}&against=3")
        self.assert_copies("club", "view=team&team=1&against=3")
        self.assertNoBrowserErrors()

    def test_an_opponent_stays_with_its_club_and_season(self) -> None:
        """Clubs 1 to 5 are in both of the Premier League's seasons here, 11 to 13 only in this one."""
        self.no_preview()
        opponent = self.page.locator("#fd-h2h-select")
        cases = (
            # the club, the opponent, the season that is picked next, whether both are in it
            (1, 3, (39, 2024), True),
            (1, 12, (39, 2024), False),
            (11, 3, (39, 2024), False),  # the leader takes the club's place
            (11, 1, (39, 2024), False),  # and is the opponent
            (1, 3, (78, 2024), False),
        )
        for club, against, (league, season), both in cases:
            with self.subTest(club=club, against=against, season=(league, season)):
                self.follow(f"&view=team&team={club}&against={against}")
                expect(opponent).to_have_value(str(against))
                self.pick(league, season)
                expect(opponent).to_have_value(re.compile(r"^\d+$"))  # never blank
                shown = self.page.locator("#fd-team-select").input_value()
                self.assertEqual(shown == "1", league == 39)
                self.assertNotEqual(opponent.input_value(), shown)
                self.assert_copies("club", f"view=team&team={shown}{f'&against={against}' if both else ''}")
        self.assertNoBrowserErrors()

    # --- Copying is refused, and the device's own menu -----------------------------

    def test_the_address_shows_when_copying_is_refused(self) -> None:
        self.no_preview()
        for why, script in REFUSE_COPIES.items():
            with self.subTest(why):
                self.fresh_page()
                self.no_preview()
                self.page.add_init_script(script)
                self.follow("")
                self.open_menu("grid")
                box = self.menu.get_by_role("textbox")
                expect(box).to_have_count(0)
                self.page.keyboard.press("Enter")
                expect(box).to_be_focused()
                expect(box).to_have_accessible_name("Couldn't copy the link. Copy it from this box:")
                expect(box).to_have_js_property("readOnly", True)
                address = self.url(f"/data?league=39&season=2025&show=grid&v={published_version()}")
                expect(box).to_have_value(address)
                self.assertEqual(self.page.evaluate("getSelection().toString()"), address)
                expect(self.menu).to_be_visible()
                expect(self.menu.get_by_role("status")).to_be_empty()
                # Another card's menu starts afresh.
                self.page.keyboard.press("Escape")
                self.open_menu("records")
                expect(box).to_have_count(0)
        self.assertNoBrowserErrors()

    def test_sharing_with_an_app_only_where_the_device_can(self) -> None:
        self.page.add_init_script(NO_APPS)
        self.no_preview()
        self.follow("")
        self.open_menu("race")
        expect(self.item("Copy link")).to_be_visible()
        expect(self.menu.get_by_role("button")).to_have_count(1)
        self.assertNoBrowserErrors()

    def test_sharing_with_an_app(self) -> None:
        self.page.add_init_script(APPS)
        self.no_preview()
        version = published_version()
        for base, card, title, words in (
            ("", "race", "The season race", "&show=race"),
            (CLUB, "club", "Arsenal", CLUB),
            (CLUB, "rating", "Arsenal, Elo rating", f"{CLUB}&show=rating"),
        ):
            for outcome in ("", "AbortError"):  # sent, or the device's menu was closed
                with self.subTest(card, outcome=outcome):
                    self.follow(base)
                    self.everything_in()
                    self.open_menu(card)
                    app = self.item("Share link with an app…")
                    app.dblclick()
                    sent = {
                        "title": f"{title}: Premier League 2025/26",
                        "url": self.url(f"/data?league=39&season=2025{words}&v={version}"),
                    }
                    self.assertEqual(self.page.evaluate("window.sent"), [sent])
                    self.page.evaluate("name => window.answer(name)", outcome)
                    expect(self.menu).to_have_count(0)
                    expect(self.button(card)).to_be_focused()
                    expect(self.page.locator(".toast")).to_have_count(0)
                    self.assertEqual(self.said(), "")
        self.assertNoBrowserErrors()

    def test_an_app_menu_that_fails_says_what_to_do(self) -> None:
        self.page.add_init_script(APPS)
        self.no_preview()
        self.follow("")
        self.open_menu("race")
        for _ in range(2):  # it can be tried again
            self.press("Share link with an app…")
            self.page.evaluate("window.answer('NotAllowedError')")
            expect(self.menu.get_by_role("status")).to_have_text(
                "Couldn't open your apps just now. Copy the link instead."
            )
        self.assertEqual(self.page.evaluate("window.sent.length"), 2)

    # --- The preview ---------------------------------------------------------------

    def test_the_preview(self) -> None:
        held = self.hold(PREVIEW)
        for width in (1280, 390, 320):
            with self.subTest(width=width):
                held.clear()
                self.follow("&show=attack-defence", width)
                self.everything_in()
                self.open_menu("attack-defence")
                expect(self.menu).to_contain_text("How your link will look")
                expect(self.menu.get_by_text("Drawing the preview…")).to_be_visible()
                before = self.still("Copy link")
                query = f"league=39&season=2025&show=attack-defence&v={published_version()}"
                self.assertEqual([route.request.url for route in held], [self.url(f"/data/preview.jpg?{query}")])
                held[0].continue_()
                picture = self.menu.get_by_role("img")
                self.page.unroute(PREVIEW)
                expect(picture).to_be_visible()
                expect(picture).to_have_js_property("naturalWidth", 1200)
                expect(picture).to_have_accessible_name("Preview of Attack vs defence: Premier League 2025/26")
                expect(self.menu.get_by_text("Drawing the preview…")).to_have_count(0)
                self.assertEqual(self.item("Copy link").bounding_box(), before)
                box = picture.bounding_box()
                assert box is not None
                self.assertAlmostEqual(box["width"] / box["height"], 1200 / 630, delta=0.02)
                self.page.route(PREVIEW, held.append)
        self.assertNoBrowserErrors()

    def test_without_a_preview_nothing_moves(self) -> None:
        answers: dict[str, dict[str, Any]] = {
            "refused": {"status": 500},
            "not found": {"status": 404, "content_type": "text/plain", "body": "There is no such picture."},
            "the mascot": MASCOT,
            "broken": {"content_type": "image/jpeg", "body": b"not a picture"},
        }
        for width in (1280, 320):
            for why, answer in answers.items():
                with self.subTest(why, width=width):
                    self.fresh_page()
                    held = self.hold(PREVIEW)
                    self.follow("", width)
                    self.everything_in()
                    self.open_menu("race")
                    before, menu = self.still("Copy link"), self.menu.bounding_box()
                    self.page.route(PREVIEW, partial(Route.fulfill, **answer))  # for a second request
                    held[0].fulfill(**answer)
                    instead = self.menu.get_by_text(NO_PREVIEW)
                    expect(instead).to_be_visible()
                    expect(self.menu.get_by_text("How your link will look")).to_be_visible()
                    expect(self.menu.get_by_text("Drawing the preview…")).to_have_count(0)
                    expect(self.menu.get_by_role("img")).to_have_count(0)
                    self.assertEqual((self.still("Copy link"), self.menu.bounding_box()), (before, menu))
                    self.assertTrue(
                        instead.evaluate("p => p.parentElement.scrollWidth <= p.parentElement.clientWidth"), "cut off"
                    )
                    expect(self.item("Copy link")).to_be_focused()
                    self.press_at(before)
                    expect(self.menu.get_by_role("status")).to_have_text(LATEST)

    def test_a_late_preview_stays_out_of_another_card_s_menu(self) -> None:
        held = self.hold(PREVIEW)
        self.follow("")
        for card in ("race", "table"):
            self.open_menu(card)
            self.page.keyboard.press("Escape")
        self.open_menu("grid")
        held[0].continue_()
        held[1].fulfill(status=500)
        self.page.wait_for_timeout(500)
        expect(self.menu.get_by_text("Drawing the preview…")).to_be_visible()
        expect(self.menu.get_by_role("img")).to_have_count(0)

    # --- A slow or lost connection ---------------------------------------------------

    def test_the_button_is_busy_while_the_menu_loads(self) -> None:
        self.no_preview()
        held = self.hold(SCRIPT)
        self.follow("")
        button = self.button("race")
        button.dblclick()
        expect(button).to_have_attribute("aria-busy", "true")
        expect(self.menu).to_have_count(0)
        self.assertEqual(len(held), 1)
        held[0].continue_()
        expect(self.menu).to_be_visible()
        expect(button).not_to_have_attribute("aria-busy", re.compile(".*"))
        self.assertNoBrowserErrors()

    def test_a_club_picked_while_the_menu_loads_has_working_buttons(self) -> None:
        self.no_preview()
        self.follow(CLUB)
        held = self.hold(SCRIPT)
        self.button("club").click()
        expect(self.button("club")).to_have_attribute("aria-busy", "true")
        self.page.locator("#fd-team-select").evaluate(
            "select => { select.value = '2'; select.dispatchEvent(new Event('change', { bubbles: true })); }"
        )
        held[0].continue_()
        expect(self.menu).to_be_visible()
        self.page.keyboard.press("Escape")
        self.assert_copies("position", "view=team&team=2&show=position")

    def test_a_menu_that_comes_late_opens_nothing_on_another_tab(self) -> None:
        self.no_preview()
        held = self.hold(SCRIPT)
        self.follow("")
        self.button("race").click()
        self.page.get_by_role("tab", name="Team").click()
        held[0].continue_()
        expect(self.button("race")).not_to_have_attribute("aria-busy", re.compile(".*"))
        expect(self.menu).to_have_count(0)
        self.assertNoBrowserErrors()

    def test_a_menu_that_cannot_load_says_what_to_do(self) -> None:
        self.no_preview()
        first = "Couldn't open that just now. Please try again."
        second = "Still couldn't open that. Check your connection, then reload the page."
        self.follow("")
        toast = self.page.locator(".toast").last
        self.page.route(SCRIPT, lambda route: route.abort())
        self.button("race").click()
        expect(toast).to_contain_text(first)
        expect(self.button("race")).not_to_have_attribute("aria-busy", re.compile(".*"))
        self.button("table").click()
        expect(toast).to_contain_text(second)
        # The connection is back.
        self.page.unroute(SCRIPT)
        self.button("race").click()
        expect(self.menu).to_be_visible()

    def test_one_failure_and_then_the_menu(self) -> None:
        self.no_preview()
        self.follow("")
        self.page.route(SCRIPT, lambda route: route.abort(), times=1)
        self.button("race").click()
        expect(self.page.locator(".toast")).to_contain_text("Please try again.")
        self.open_menu("race")

    # --- When there is a button ------------------------------------------------------

    def test_nothing_to_show_no_button(self) -> None:
        for width in (1280, 390):
            self.follow("", width, base=NOT_STARTED)
            self.page.wait_for_load_state("networkidle")
            for card in CARDS:
                with self.subTest(card, width=width):
                    expect(self.button(card)).to_be_visible(visible=card in ("table", "fixtures"))
                    box = self.button(card).bounding_box()
                    assert box is not None
                    self.assertGreaterEqual(box["height"], 24)  # its space stays
            self.follow("&view=team&team=61", width, base=NOT_STARTED)
            self.page.wait_for_load_state("networkidle")
            for card in CLUB_CARDS:
                with self.subTest(card, width=width):
                    # The club has ratings from earlier seasons.
                    expect(self.button(card)).to_be_visible(visible=card in ("club", "rating"))
        # A season that has started, picked on the same page, has them all.
        self.follow("", base=NOT_STARTED)
        self.pick(39, 2025)
        for card in CARDS:
            expect(self.button(card)).to_be_visible()
        self.pick(78, 2025)
        expect(self.button("projection")).to_be_hidden()
        self.assertNoBrowserErrors()

    def test_late_cards_get_theirs_when_they_are_drawn(self) -> None:
        held = self.hold(RATINGS)
        for base, cards in (("", ("projection", "ratings")), (CLUB, ("finish", "rating"))):
            held.clear()
            self.follow(base)
            places = [self.button(card).bounding_box() for card in cards]
            for card in cards:
                expect(self.button(card)).to_be_hidden()
            self.let_in(held)
            for card in cards:
                expect(self.button(card)).to_be_visible()
            for card, place in zip(cards, places, strict=True):
                now = self.button(card).bounding_box()
                assert now is not None and place is not None
                self.assertEqual((now["x"], now["width"], now["height"]), (place["x"], place["width"], place["height"]))
        self.assertNoBrowserErrors()

    # --- Names, keys and presses -------------------------------------------------------

    def test_each_button_and_its_menu_are_named_after_the_card(self) -> None:
        self.no_preview()
        for base, cards in (("&show=race", CARDS), (f"{CLUB}&show=rating", CLUB_CARDS)):
            self.follow(base)
            self.everything_in()
            for card, title in cards.items():
                with self.subTest(card):
                    expect(self.button(card)).to_have_accessible_name(f"Share {title}")
                    self.open_menu(card)
                    expect(self.menu).to_have_accessible_name(f"Share {title}")
                    self.page.keyboard.press("Escape")
        self.assertNoBrowserErrors()

    def test_all_of_it_by_keyboard(self) -> None:
        self.page.add_init_script(APPS)
        self.no_preview()
        for width in (1280, 390):
            with self.subTest(width=width):
                self.follow("&show=race", width)
                button, copy, app = self.button("race"), self.item("Copy link"), self.item("Share link with an app…")
                expect(self.title("race")).to_be_focused()
                self.page.keyboard.press("Tab")
                expect(button).to_be_focused()
                self.page.keyboard.press("Tab")
                expect(self.page.locator("[data-race-mode=points]")).to_be_focused()
                self.page.keyboard.press("Shift+Tab")
                self.page.keyboard.press("Enter")
                expect(copy).to_be_focused()
                expect(button).to_have_attribute("aria-expanded", "true")
                for key, stop in (("Tab", app), ("Tab", copy), ("Shift+Tab", app), ("Shift+Tab", copy)):
                    self.page.keyboard.press(key)
                    expect(stop).to_be_focused()
                self.page.keyboard.press("Enter")
                expect(self.menu.get_by_role("status")).to_have_text(LATEST)
                expect(copy).to_be_focused()
                self.page.keyboard.press("Escape")
                expect(self.menu).to_have_count(0)
                expect(button).to_be_focused()
                expect(button).to_have_attribute("aria-expanded", "false")
        self.assertNoBrowserErrors()

    def test_pressing_the_button_again_closes_the_menu(self) -> None:
        self.no_preview()
        self.follow("")
        button = self.button("race")
        for _ in range(2):
            self.open_menu("race")
            self.page.wait_for_timeout(600)  # longer than a double click
            button.click()
            expect(self.menu).to_have_count(0)
            expect(button).to_have_attribute("aria-expanded", "false")
        self.open_menu("race")
        self.page.wait_for_timeout(600)
        button.evaluate("button => button.click()")  # as a screen reader may press it
        expect(self.menu).to_have_count(0)
        # Straight to another card's, and a press anywhere else.
        self.open_menu("race")
        self.open_menu("table")
        expect(self.menu).to_have_accessible_name("Share League table")
        expect(button).to_have_attribute("aria-expanded", "false")
        self.page.mouse.click(5, 300)
        expect(self.menu).to_have_count(0)
        self.assertNoBrowserErrors()

    def test_a_press_that_slides_off_the_button_is_forgotten(self) -> None:
        self.no_preview()
        self.follow("")
        button = self.button("race")
        self.open_menu("race")
        self.page.wait_for_timeout(600)  # longer than a double click
        button.hover()
        self.page.mouse.down()
        self.page.mouse.move(5, 300)
        self.page.mouse.up()
        expect(self.menu).to_have_count(0)
        button.focus()
        self.page.keyboard.press("Enter")
        expect(self.menu).to_be_visible()
        expect(self.item("Copy link")).to_be_focused()
        self.assertNoBrowserErrors()

    def test_a_double_click_opens_the_menu(self) -> None:
        self.no_preview()
        self.follow("")
        for card in ("race", "fixtures", "race"):  # the first time the menu is still to come
            with self.subTest(card):
                self.button(card).dblclick()
                self.page.wait_for_timeout(300)
                expect(self.menu).to_be_visible()
                self.page.keyboard.press("Escape")
        self.assertNoBrowserErrors()

    # --- Size and place ------------------------------------------------------------------

    def test_the_buttons_fit(self) -> None:
        for width, least in ((1280, 24), (1000, 24), (760, 24), (390, 44), (320, 44)):
            for base, cards in (("&show=race", CARDS), (f"{CLUB}&show=rating", CLUB_CARDS)):
                self.follow(base, width)
                self.everything_in()
                for card in cards:
                    with self.subTest(card, width=width):
                        measured = self.button(card).evaluate(
                            """button => {
                                const card = button.closest("section");
                                const title = document.querySelector(`section[data-card=${button.dataset.share}] h2,
                                    h4[data-card=${button.dataset.share}]`);
                                const box = button.getBoundingClientRect();
                                const words = document.createRange();
                                words.selectNodeContents(title);
                                const text = words.getBoundingClientRect();
                                const inner = card.getBoundingClientRect();
                                const others = [...card.querySelectorAll("button, select")].filter((other) => {
                                    if (other === button) return false;
                                    const its = other.getBoundingClientRect();
                                    return its.left < box.right && its.right > box.left
                                        && its.top < box.bottom && its.bottom > box.top;
                                });
                                return {
                                    size: [box.width, box.height],
                                    inside: box.right <= inner.right && box.left >= inner.left,
                                    titleFits: title.scrollWidth <= title.clientWidth,
                                    clearOfTitle: text.right <= box.left,
                                    inTitleRow: box.top < text.bottom && box.bottom > text.top,
                                    over: others.length,
                                };
                            }"""
                        )
                        self.assertGreaterEqual(min(measured.pop("size")), least)
                        self.assertEqual(
                            measured,
                            {"inside": True, "titleFits": True, "clearOfTitle": True, "inTitleRow": True, "over": 0},
                        )
                        expect(self.button(card).get_by_text("Share")).to_be_visible(visible=width > 720)
                wide = "document.documentElement.scrollWidth - document.documentElement.clientWidth"
                self.assertEqual(self.page.evaluate(wide), 0)
        self.assertNoBrowserErrors()

    def assert_menu_by(self, card: str, width: int) -> None:
        menu, button = self.menu.bounding_box(), self.button(card).bounding_box()
        assert menu is not None and button is not None
        self.assertGreaterEqual(menu["x"], 8)  # clear of the screen's edge
        self.assertLessEqual(menu["x"] + menu["width"], width)
        gap = max(menu["y"] - button["y"] - button["height"], button["y"] - menu["y"] - menu["height"])
        self.assertTrue(0 <= gap <= 12, f"{gap} pixels from the button")

    def test_the_menu_is_by_its_button(self) -> None:
        self.page.add_init_script(APPS)
        self.no_preview()
        for width in (1280, 390, 320):
            for base, cards in (("", CARDS), (CLUB, CLUB_CARDS)):
                self.follow(base, width)
                self.everything_in()
                for card in cards:
                    with self.subTest(card, width=width):
                        self.open_menu(card)
                        self.assert_menu_by(card, width)
                        for name in ("Copy link", "Share link with an app…"):
                            box = self.item(name).bounding_box()
                            assert box is not None
                            self.assertGreaterEqual(box["height"], 44)
                            expect(self.item(name)).to_be_in_viewport(ratio=1)
                        self.page.keyboard.press("Escape")
        self.assertNoBrowserErrors()

    def assert_whole(self, card: str, part: str) -> FloatRect:
        """All of the menu is on the screen, and no part of it is cut off. Returns where its picture is."""
        self.page.evaluate(FRAMES)
        self.still("Copy link")
        menu, size = self.menu.bounding_box(), self.page.viewport_size
        assert menu is not None and size is not None
        with self.subTest(card, part=part, size=size):
            self.assertGreaterEqual(min(menu["x"], menu["y"]), 0)
            self.assertLessEqual(menu["x"] + menu["width"], size["width"])
            self.assertLessEqual(menu["y"] + menu["height"], size["height"])
            self.assertTrue(self.menu.evaluate("menu => menu.scrollHeight <= menu.clientHeight"), "cut off")
        picture = self.menu.locator(".fd-share-picture").bounding_box()
        assert picture is not None
        return picture

    def test_all_of_the_menu_shows_on_a_low_screen(self) -> None:
        """A phone held sideways, a small laptop and a phone held upright; wherever on the screen the button is."""
        self.page.add_init_script(APPS)
        self.no_preview()
        # The least height of the picture. It is 158 pixels high where there is room.
        for width, height, least in ((568, 320, 100), (844, 390, 158), (1366, 650, 158), (390, 664, 80)):
            self.follow("", width)
            self.page.set_viewport_size({"width": width, "height": height})
            self.everything_in()
            for card in ("race", "game-state", "records"):
                for place in (100, height // 2, height - 50):
                    self.button(card).evaluate(
                        """(button, place) => scrollBy({
                            top: button.getBoundingClientRect().top - place, behavior: "instant",
                        })""",
                        place,
                    )
                    self.open_menu(card)
                    expect(self.menu.get_by_text("How your link will look")).to_be_visible()
                    self.assertGreaterEqual(self.assert_whole(card, "open")["height"], least - 1)
                    before = self.still("Copy link")
                    self.press_at(before)
                    expect(self.menu.get_by_role("status")).to_have_text(LATEST)
                    self.assert_whole(card, "copied")
                    after = self.still("Copy link")  # in its place, so that a double click can't press another
                    self.assertAlmostEqual(after["y"], before["y"], delta=1)
                    self.page.keyboard.press("Escape")
                    expect(self.menu).to_have_count(0)
        self.assertNoBrowserErrors()

    def test_on_a_computer_s_screen_the_menu_keeps_its_size_and_place(self) -> None:
        self.no_preview()
        self.follow("", 1280)
        self.page.set_viewport_size({"width": 1280, "height": 800})
        self.everything_in()
        for card in ("race", "game-state", "records"):
            self.open_menu(card)
            picture = self.assert_whole(card, "open")
            self.assert_menu_by(card, 1280)
            self.assertAlmostEqual(picture["width"], 302, delta=1)
            self.assertAlmostEqual(picture["height"], 302 * 630 / 1200, delta=1)
            expect(self.page.locator(".fd-share-said")).to_have_css("height", "0px")
            self.page.keyboard.press("Escape")
            expect(self.menu).to_have_count(0)
        self.assertNoBrowserErrors()

    def test_the_picture_and_the_address_box_on_a_low_screen(self) -> None:
        self.page.add_init_script(APPS)
        self.page.add_init_script(REFUSE_COPIES["refused"])
        for placed in (True, False):
            for width, height in ((568, 320), (844, 390)):
                if not placed:
                    self.page.add_init_script(NO_PLACING)
                self.follow("", width)
                self.page.set_viewport_size({"width": width, "height": height})
                self.everything_in()
                if not placed:
                    self.page.add_style_tag(content=NOT_PLACED)
                self.open_menu("race")
                picture = self.menu.get_by_role("img")
                expect(picture).to_be_visible()
                expect(picture).to_have_css("object-fit", "contain")  # all of it, and never squeezed
                room, shown = self.assert_whole("race", "open"), picture.bounding_box()
                self.assertEqual(shown, room)
                self.press("Copy link")
                expect(self.menu.get_by_role("textbox")).to_be_focused()
                room, shown = self.assert_whole("race", "with the box"), picture.bounding_box()
                self.assertEqual(shown, room)
        self.assertNoBrowserErrors()

    def test_a_browser_that_cannot_place_menus(self) -> None:
        self.page.add_init_script(NO_PLACING)
        self.no_preview()
        for width in (1280, 390):
            self.follow("", width)
            self.everything_in()
            self.page.add_style_tag(content=NOT_PLACED)
            for card in ("race", "ratings"):
                with self.subTest(card, width=width):
                    self.open_menu(card)
                    self.assert_menu_by(card, width)
                    self.page.keyboard.press("Escape")
        self.assertNoBrowserErrors()

    def test_scrolling_closes_a_menu_that_cannot_follow_its_button(self) -> None:
        self.page.add_init_script(NO_PLACING)
        self.no_preview()
        for width in (1280, 390):
            with self.subTest(width=width):
                self.follow("", width)
                self.everything_in()
                self.page.add_style_tag(content=NOT_PLACED)
                for card in ("race", "records"):  # the second is far down: the page scrolls to it, then opens it
                    self.open_menu(card)
                    # Word of the page's move to the button may come this late.
                    self.page.evaluate("dispatchEvent(new Event('scroll'))")
                    self.page.wait_for_timeout(300)
                    expect(self.menu).to_be_visible()
                    self.assert_menu_by(card, width)
                    self.page.mouse.move(200, 400)
                    self.page.mouse.wheel(0, 120)
                    expect(self.menu).to_have_count(0)
                    expect(self.button(card)).to_have_attribute("aria-expanded", "false")
        self.assertNoBrowserErrors()

    def test_the_address_box_stays_open_where_scrolling_closes_the_menu(self) -> None:
        self.page.add_init_script(NO_PLACING)
        self.page.add_init_script(REFUSE_COPIES["refused"])
        self.no_preview()
        box = self.menu.get_by_role("textbox")
        # Room below the button for the menu, but not with the box too; and a screen that is too short for both.
        for height, bottom in ((900, 620), (300, 120)):
            with self.subTest(height=height):
                self.follow("", 390)
                self.page.set_viewport_size({"width": 390, "height": height})
                self.everything_in()
                self.page.add_style_tag(content=NOT_PLACED)
                self.button("records").evaluate(
                    """(button, bottom) => scrollBy({
                        top: button.getBoundingClientRect().bottom - bottom, behavior: "instant",
                    })""",
                    bottom,
                )
                self.open_menu("records")
                before = self.scrolled()
                self.page.keyboard.press("Enter")
                expect(box).to_be_focused()
                self.page.wait_for_timeout(300)
                expect(box).to_be_visible()
                self.assertEqual(self.scrolled(), before)
                if height == 900:
                    expect(box).to_be_in_viewport(ratio=1)
                    self.assert_menu_by("records", 390)
        self.assertNoBrowserErrors()

    def test_a_menu_that_follows_its_button_stays_open(self) -> None:
        self.no_preview()
        self.follow("")
        self.everything_in()
        self.open_menu("race")
        self.wheel(120)
        expect(self.menu).to_be_visible()
        self.still("Copy link")
        self.assert_menu_by("race", 1280)
        self.assertNoBrowserErrors()

    def test_a_browser_that_ignores_which_button_opened_the_menu(self) -> None:
        self.page.add_init_script(NO_SOURCE)
        self.no_preview()
        for width in (1280, 390):
            self.follow("", width)
            self.everything_in()
            for card in ("ratings", "race"):
                with self.subTest(card, width=width):
                    self.open_menu(card)
                    self.still("Copy link")
                    self.assert_menu_by(card, width)
                    self.page.keyboard.press("Escape")
            # The charts' buttons are copies of the race's, which was the last to be open.
            self.page.get_by_role("tab", name="Team").click()
            self.page.locator("#fd-team-select").select_option("4")
            for card in CLUB_CARDS:
                with self.subTest(card, width=width):
                    self.open_menu(card)
                    self.still("Copy link")
                    self.assert_menu_by(card, width)
                    self.page.keyboard.press("Escape")
        self.assertNoBrowserErrors()

    # --- What must not happen --------------------------------------------------------------

    def test_resting_the_mouse_on_it_loads_nothing(self) -> None:
        self.page.add_init_script(APPS)
        self.no_preview()
        for base, cards in (("", CARDS), (CLUB, CLUB_CARDS)):
            self.follow(base)
            self.everything_in()
            self.asked.clear()
            for card in cards:
                self.button(card).hover()
                self.page.wait_for_timeout(1000)
            self.open_menu(next(iter(cards)))
            for name in ("Copy link", "Share link with an app…"):
                self.item(name).hover()
                self.page.wait_for_timeout(1000)
            pages = [url for url in self.asked if urlsplit(url).path.rstrip("/") == "/data"]
            self.assertEqual(pages, [])
        self.assertNoBrowserErrors()

    def test_nothing_offers_a_data_file(self) -> None:
        self.page.add_init_script(APPS)
        for base, card in (("", "race"), (CLUB, "club")):
            self.follow(base)
            self.everything_in()
            self.open_menu(card)
            offers = self.page.evaluate(
                """[...document.querySelectorAll("a, button, area, form")].filter((node) => node.matches("[download]")
                    || [...node.attributes].some(({ value }) => value.includes("/data/api/"))).map(n => n.outerHTML)"""
            )
            self.assertEqual(offers, [])
        self.assertNoBrowserErrors()
