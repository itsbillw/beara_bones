"""Accessibility: axe-core's WCAG 2.2 A and AA rules on the site's pages, in both themes. Not the admin:
the About me form there is checked in e2e/test_about_me.py.

axe finds what a program can: missing names and labels, poor contrast, wrong roles. It can't
tell whether a page makes sense to someone using a screen reader or only a keyboard. Nor can it
measure contrast where elements overlap, which is much of the football page's text.

    make test-e2e            # or: E2E=1 uv run pytest beara_bones/e2e/test_accessibility.py
"""

from typing import Any

from axe_playwright_python.sync_playwright import Axe
from playwright.sync_api import expect

from .test_fixtures_card import StoryTestCase
from .test_share_menu import APPS, MASCOT, NO_PREVIEW, PREVIEW, REFUSE_COPIES
from .test_smoke import GOLDEN_LEAGUE, GOLDEN_SEASON, BrowserTestCase
from .test_table import dock

RULES = {"runOnly": ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]}
DATA_VIEWS = ("overview", "team")


def problems(response: dict[str, Any]) -> list[str]:
    """One line for each element that breaks a rule: the rule, the element, and why."""
    found = [
        f"{rule['id']}: {node['html'][:160]} {node['failureSummary'].splitlines()[-1].strip()}"
        for rule in response["violations"]
        for node in rule["nodes"]
    ]
    # axe measures the contrast of one-letter text (the W, D and L pills) but won't judge it.
    for rule in response["incomplete"]:
        for node in rule["nodes"] if rule["id"] == "color-contrast" else []:
            data = node["any"][0]["data"]
            ratio = data.get("contrastRatio")  # 0 when it couldn't be measured
            if data.get("messageKey") == "shortTextContent" and 0 < ratio < 4.5:
                found.append(f"color-contrast: {node['html'][:160]} is {ratio}, not 4.5")
    return found


class AxeTestCase(BrowserTestCase):
    """Visit a page, and check it as it stands."""

    def check(self, name: str) -> None:
        """Run axe on the page as it stands, in the light and dark themes."""
        for theme in ("light", "dark"):
            with self.subTest(page=name, theme=theme):
                self.page.evaluate("theme => { document.documentElement.dataset.theme = theme; }", theme)
                # Colours fade from one theme to the other; axe must see the end of it.
                self.page.wait_for_function("() => !document.getAnimations().some(a => a instanceof CSSTransition)")
                found = problems(Axe().run(self.page, options=RULES).response)
                if found:
                    self.fail("\n".join(found))

    def visit(self, path: str) -> None:
        self.page.goto(self.url(path))
        self.page.wait_for_load_state("networkidle")


class AccessibilityTests(AxeTestCase):
    def test_public_pages(self) -> None:
        for path in ("/", "/about", "/data/how-it-works"):
            self.visit(path)
            self.check(path)

    def test_every_view_of_the_football_page(self) -> None:
        self._seed_season()
        user = self.sign_in()  # as staff, to see the refresh buttons too
        user.is_staff = user.is_superuser = True
        user.save()
        for view in DATA_VIEWS:
            self.visit(f"/data?league={GOLDEN_LEAGUE}&season={GOLDEN_SEASON}&view={view}")
            expect(self.page.locator(".fd-team-link").first).to_be_attached()
            self.check(view)


class FixturesCardAccessibilityTests(StoryTestCase, AxeTestCase):
    def test_the_fixtures_card(self) -> None:
        """A matchweek under way, and a finished season's play-offs with who went up and down."""
        for league, season, page in ((39, 2025, "7"), (40, 2024, "playoffs")):
            for width in (1280, 390):
                card = self.open(league, season, width=width)
                expect(card.locator("#fd-fixtures-pick")).to_have_value(page)
                self.page.wait_for_load_state("networkidle")
                self.check(f"{league}/{season} at {width}")


class TableAccessibilityTests(StoryTestCase, AxeTestCase):
    def test_the_table_s_letters_and_footnotes(self) -> None:
        """A finished season, with points off the champion and a club below zero."""

        def change(payload: dict[str, Any]) -> None:
            dock(payload, 11, [0, 1, "paid wages late"])
            dock(payload, 20, [0, 12, "went into administration"])

        self.stub(40, 2024, change)
        for width in (1280, 390):
            self.page.set_viewport_size({"width": width, "height": 900})
            expect(self.page.locator(".fd-star")).to_have_count(2)
            expect(self.page.locator(".fd-letters")).to_have_count(6)
            self.page.wait_for_load_state("networkidle")
            self.check(f"the table at {width}")


class RatingsAccessibilityTests(StoryTestCase, AxeTestCase):
    def test_a_club_s_line_through_both_leagues(self) -> None:
        self._seed_season()
        for width in (1280, 390):
            self.page.set_viewport_size({"width": width, "height": 900})
            self.visit("/data?league=39&season=2025&view=team&team=11")
            expect(self.page.locator("#fd-elo-seasons")).to_have_text("Championship seasons shown: 2024/25.")
            self.check(f"the Team tab of 39/2025 at {width}")


class ShareMenuAccessibilityTests(StoryTestCase, AxeTestCase):
    def test_the_share_menu(self) -> None:
        """With its picture, and with the box for a browser that won't copy."""
        self._seed_season()
        self.context.add_init_script(REFUSE_COPIES["refused"])
        self.context.add_init_script(APPS)
        for width in (1280, 390):
            self.page.set_viewport_size({"width": width, "height": 900})
            self.visit("/data?league=39&season=2025")
            self.page.locator("[data-share=race]").click()
            menu = self.page.get_by_role("dialog")
            expect(menu.get_by_role("img")).to_be_visible()
            self.check(f"the Share menu at {width}")
            menu.get_by_role("button", name="Copy link", exact=True).click()
            expect(menu.get_by_role("textbox")).to_be_visible()
            self.check(f"the Share menu with its box at {width}")

    def test_the_share_menu_without_a_picture(self) -> None:
        self._seed_season()
        self.context.add_init_script(APPS)
        self.context.route(PREVIEW, lambda route: route.fulfill(**MASCOT))
        for width, height in ((1280, 900), (390, 900), (568, 320)):  # the last is a phone held sideways
            self.page.set_viewport_size({"width": width, "height": height})
            self.visit("/data?league=39&season=2025")
            self.page.locator("[data-share=race]").click()
            expect(self.page.get_by_role("dialog").get_by_text(NO_PREVIEW)).to_be_visible()
            self.check(f"the Share menu without a picture at {width}")


class LinkAccessibilityTests(StoryTestCase, AxeTestCase):
    def test_a_page_opened_by_a_link(self) -> None:
        """At an earlier matchweek, on the race and on the table; and on a card of the Team tab."""
        self._seed_season()
        for width in (1280, 390):
            self.page.set_viewport_size({"width": width, "height": 900})
            for card, words, latest in (
                ("race", "show=race&week=6&by=position&clubs=top", 2),
                ("table", "show=table&week=3&table=away", 2),
                ("rating", "view=team&team=1&show=rating", 0),
            ):
                self.visit(f"/data?league=39&season=2025&{words}")
                title = self.page.locator(f"section[data-card={card}] h2, h4[data-card={card}]")
                expect(title).to_be_focused()
                expect(title).to_contain_text("Premier League 2025/26")
                expect(self.page.locator("[data-show-latest]:visible")).to_have_count(latest)
                self.check(f"a link to {card} at {width}")
