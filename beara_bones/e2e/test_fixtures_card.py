"""Browser tests of the "Fixtures and results" card, over the made-up story (football.testing.story_pages).

E2E=1 uv run pytest beara_bones/e2e/test_fixtures_card.py
"""

import re
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import Locator, Route, expect

from football.testing import story_pages

from .test_smoke import BrowserTestCase

# A Saturday afternoon: matchweek 7 of 39/2025 has one game to go.
NOW = datetime(2025, 12, 27, 16, tzinfo=UTC)

LEAGUES = {2: "Champions League", 40: "Championship", 78: "Bundesliga"}
SEASONS = {2023: "2023/24", 2024: "2024/25"}

# season, page, row, date, home, away, middle, label, extra (computer only), winner
ROWS = [
    ((39, 2025), "7", 0, "Sat 27 Dec", ("Arsenal", "ARS"), ("Brighton & Hove Albion", "BHO"),
     "2–0", "", "Half time 1–0", ("Arsenal", "ARS")),
    ((39, 2025), "7", 3, "Sun 28 Dec", ("Fulham", "FUL"), ("Leeds", "LEE"), "13:00", "", "Fulham Ground", None),
    ((39, 2025), "3", 0, "Sat 29 Nov", ("Arsenal", "ARS"), ("Leeds", "LEE"), "13:00", "Result not in yet", "", None),
    ((39, 2025), "4", 0, "Sat 6 Dec", ("Fulham", "FUL"), ("Arsenal", "ARS"), "1–0", "Suspended", "", None),
    ((39, 2025), "5", 3, "Sat 27 Dec", ("Arsenal", "ARS"), ("Everton", "EVE"), "19:00", "Rearranged", "", None),
    ((39, 2025), "9", 0, "Sat 10 Jan", ("Arsenal", "ARS"), ("Burnley", "BUR"), "P", "Postponed", "", None),
    ((39, 2025), "10", 0, "Sat 17 Jan", ("Leeds", "LEE"), ("Arsenal", "ARS"), "TBC", "", "Leeds Ground", None),
    ((39, 2025), "12", 0, "Fri 19 Dec", ("Everton", "EVE"), ("Arsenal", "ARS"),
     "0–2", "Rearranged", "", ("Arsenal", "ARS")),
    ((40, 2024), "playoffs", 4, "Sat 24 May", ("Sunderland", "SUN"), ("Bristol City", "BCI"),
     "1–1", "Final, decided on penalties", "", None),
]  # fmt: skip


class StoryTestCase(BrowserTestCase):
    """The football page over the made-up story, as a visitor in Madrid sees it at NOW."""

    def _seed_season(self) -> None:
        from data.models import League, Season

        super()._seed_season()
        for order, (league, name) in enumerate(LEAGUES.items(), 2):
            League.objects.get_or_create(id=league, defaults={"name": name, "order": order})
        for order, (year, label) in enumerate(SEASONS.items(), 2):
            Season.objects.get_or_create(api_year=year, defaults={"display": label, "order": order})

    def _publish_season(self) -> None:
        from data.tests.helpers import _publish

        _publish(type(self), {**story_pages(NOW)}, run_id="e2e-fixtures-card", pulled_at=NOW)

    def _new_context(self, **options):
        # An hour ahead of the stored times, so a card that showed those would be caught.
        return super()._new_context(timezone_id="Europe/Madrid", locale="en-GB", **options)

    def _new_page(self, context):
        page = super()._new_page(context)
        page.clock.set_fixed_time(NOW)
        return page

    def open(self, league: int, season: int, width: int = 1280) -> Locator:
        """Load a season's page. Returns the card."""
        self._seed_season()
        self.page.set_viewport_size({"width": width, "height": 900})
        self.page.goto(self.url(f"/data?league={league}&season={season}"))
        expect(self.page.locator("#fd.is-ready")).to_be_attached()
        return self.page.locator("#fd-fixtures")

    def pick(self, league: int, season: int) -> None:
        """Choose a league and season in the page's own lists, and wait until the page shows them."""
        for name, value in (("league", str(league)), ("season", str(season))):
            choice = self.page.locator(f"#fd-{name}")
            if choice.input_value() == value:
                continue
            with self.page.expect_response(lambda r: "/data/api/season?" in r.url):
                choice.select_option(value)
            expect(self.page.locator("#fd.is-loading")).to_have_count(0)

    def stub(self, league: int, season: int, change: Callable[[dict[str, Any]], None]) -> Locator:
        """Pick a season whose data `change` alters on its way to the page. Returns the card."""
        if self.page.url == "about:blank":
            self.open(2, 2025)  # somewhere to pick it from; it has no card

        def answer(route: Route) -> None:
            query = parse_qs(urlsplit(route.request.url).query)
            if (query["league"], query["season"]) != ([str(league)], [str(season)]):
                route.continue_()
                return
            payload = route.fetch().json()
            change(payload)
            route.fulfill(json=payload)

        self.page.route("**/data/api/season?*", answer)
        self.pick(league, season)
        return self.page.locator("#fd-fixtures")

    def place(self, control: Locator) -> dict[str, float]:
        """Where a control is and how big, in pixels from the card's own corner."""
        box: dict[str, float] = control.evaluate(
            """node => {
                const box = node.getBoundingClientRect();
                const card = node.closest("#fd-fixtures").getBoundingClientRect();
                return { left: box.left - card.left, top: box.top - card.top, width: box.width, height: box.height };
            }"""
        )
        return {name: round(value, 2) for name, value in box.items()}


class FixturesCardTests(StoryTestCase):
    """What the card shows for each season of the story, and how it turns its pages."""

    def test_it_opens_on_the_matchweek_under_way(self) -> None:
        card = self.open(39, 2025)
        expect(card.locator("#fd-fixtures-tag")).to_have_text("Under way")
        expect(card.locator("#fd-fixtures-sub")).to_have_text(re.compile(r"· 3 played, 1 to come$"))
        expect(card.locator("#fd-fixtures-list > li")).to_have_count(4)
        expect(card.locator("#fd-fixtures-list > li.is-next")).to_have_count(1)
        expect(card.locator("#fd-fixtures-jump")).to_be_hidden()
        expect(card.locator("#fd-fixtures-after")).to_contain_text(
            re.compile(r"Also coming up: .+ v .+ \(matchweek 5\)")
        )
        order = self.page.evaluate("[...document.querySelectorAll('#fd-panel-overview h2')].map(h => h.textContent)")
        self.assertEqual(
            order[order.index("Fixtures and results") - 1 :][:3],
            ["League table", "Fixtures and results", "Projected finish"],
        )
        self.assertNoBrowserErrors()

    def test_every_kind_of_row_reads_right(self) -> None:
        for width in (1280, 390):
            phone = width < 720
            name = ".fd-team-short" if phone else ".fd-team-full"
            for season, page, n, date, home, away, middle, label, extra, winner in ROWS:
                with self.subTest(width=width, season=season, page=page, row=n):
                    card = self.open(*season, width=width)
                    card.locator("#fd-fixtures-pick").select_option(page)
                    row = card.locator("#fd-fixtures-list > li").nth(n)
                    day = row.locator(".fd-fix-day-short" if phone else ".fd-fix-day")
                    expect(day).to_have_text(date.split(" ", 1)[1] if phone else date)
                    expect(day).to_be_visible()
                    expect(row.locator(name)).to_have_text([home[phone], away[phone]])  # home first
                    expect(row.locator(".fd-fix-mid")).to_have_text(middle)
                    if label:
                        expect(row.locator(".fd-fix-label")).to_have_text(label)
                        expect(row.locator(".fd-fix-label")).to_be_visible()
                    if extra:
                        expect(row.locator(".fd-fix-extra")).to_have_text(extra)
                        expect(row.locator(".fd-fix-extra")).to_be_visible(visible=not phone)
                    won = row.locator(".is-winner").locator(name)
                    expect(won).to_have_text([winner[phone]] if winner else [])
                    if winner:
                        self.assertGreaterEqual(int(won.evaluate("e => getComputedStyle(e).fontWeight")), 600)
        self.assertNoBrowserErrors()

    def test_the_list_names_every_page_with_its_dates(self) -> None:
        weeks = """15 to 16 Nov, 22 to 23 Nov, 29 to 30 Nov, 6 to 7 Dec, 13 to 14 Dec, 20 to 21 Dec, 27 to 28 Dec,
            3 to 4 Jan, 10 to 11 Jan, 17 to 18 Jan, 24 to 25 Jan, 31 Jan to 1 Feb, 7 to 8 Feb, 14 to 15 Feb"""
        expect(self.open(39, 2025).locator("#fd-fixtures-pick option")).to_have_text(
            [f"Matchweek {n} · {dates.strip()}" for n, dates in enumerate(weeks.split(","), 1)]
        )
        options = self.open(40, 2024).locator("#fd-fixtures-pick option")
        expect(options).to_have_count(19)
        expect(options.last).to_have_text("Play-offs · 10 to 24 May")
        self.assertNoBrowserErrors()

    def test_the_arrows_say_where_they_go(self) -> None:
        card = self.open(40, 2024, width=390)
        prev, next_, pick = (card.locator(f"#fd-fixtures-{name}") for name in ("prev", "next", "pick"))
        for page, back, on in (
            ("playoffs", "Previous: matchweek 18", "No later matchweek"),
            ("18", "Previous: matchweek 17", "Next: play-offs"),
            ("1", "No earlier matchweek", "Next: matchweek 2"),
        ):
            pick.select_option(page)
            expect(prev).to_have_accessible_name(back)
            expect(next_).to_have_accessible_name(on)
        self.assertNoBrowserErrors()

    def test_the_arrows_show_a_number_on_a_computer_only(self) -> None:
        for width in (1280, 390):
            with self.subTest(width=width):
                number = self.open(39, 2025, width=width).locator("#fd-fixtures-next span")
                expect(number).to_have_text("8")
                expect(number).to_be_visible(visible=width >= 720)
        self.assertNoBrowserErrors()

    def test_a_game_with_no_result_is_counted_as_waiting(self) -> None:
        card = self.open(39, 2025)
        card.locator("#fd-fixtures-pick").select_option("3")
        expect(card.locator("#fd-fixtures-sub")).to_have_text(re.compile(r"· 3 played, 1 awaiting results$"))
        self.assertNoBrowserErrors()

    def test_a_twelve_game_matchweek_shows_twelve(self) -> None:
        def move_to_matchweek_18(payload: dict[str, Any]) -> None:
            week = {n: [m for m in payload["matches"] if m["round"] == n] for n in (16, 17)}
            for match in week[17] + week[16][:2]:
                match["round"] = 18

        card = self.stub(40, 2024, move_to_matchweek_18)
        card.locator("#fd-fixtures-pick").select_option("18")
        expect(card.locator("#fd-fixtures-list > li")).to_have_count(12)
        self.assertNoBrowserErrors()

    def test_a_cup_shows_no_card(self) -> None:
        card = self.open(2, 2025)
        expect(card).to_be_attached()  # so that a change of season can show it
        expect(card).to_be_hidden()
        self.assertNoBrowserErrors()

    def _below_the_card(self) -> list[str]:
        """The text of every section after the card, once the last of them (worked out late) are in."""
        for late in (".fd-proj-table tbody tr", "#fd-elo li"):
            expect(self.page.locator(late)).to_have_count(8)
        text: list[str] = self.page.evaluate(
            "[...document.querySelectorAll('#fd-fixtures ~ *')].map(e => e.textContent)"
        )
        self.assertIn("Biggest win", " ".join(text))
        return text

    def test_a_broken_card_leaves_the_rest_of_the_page(self) -> None:
        self.open(39, 2025)
        whole = self._below_the_card()
        self.assertNoBrowserErrors()
        self.pick(39, 2024)
        card = self.stub(39, 2025, lambda payload: payload.update(fixtures={"open": 7}))
        expect(card).to_be_hidden()
        self.assertEqual(self._below_the_card(), whole)
        self.assertEqual(len(self.errors), 1, self.errors)

    def test_a_fault_on_a_later_page_hides_the_card_too(self) -> None:
        card = self.stub(78, 2023, lambda payload: payload["fixtures"].update(clubs=[]))  # who is club 35?
        expect(card).to_be_visible()
        card.locator("#fd-fixtures-pick").select_option("playoffs")
        expect(card).to_be_hidden()
        self.assertEqual(len(self.errors), 1, self.errors)
        self.pick(78, 2024)
        expect(card).to_be_visible()

    def test_names_from_outside_are_only_ever_text(self) -> None:
        evil = '<img src=x onerror="window.hacked=1">'

        def poison(payload: dict[str, Any]) -> None:
            fixtures = payload["fixtures"]
            fixtures["note"] = evil
            fixtures["clubs"][0].update(name=evil, short=evil)
            for game in fixtures["playoffs"]:
                game["name"] = evil

        card = self.stub(78, 2023, poison)
        card.locator("#fd-fixtures-pick").select_option("playoffs")
        row = card.locator("#fd-fixtures-list > li").first
        expect(row.locator(".fd-fix-label")).to_have_text(f"{evil}, first leg")
        expect(row.locator(".fd-team-full").first).to_have_text(evil)
        expect(row.locator(".fd-team-short").first).to_have_text(evil)
        expect(card.locator("#fd-fixtures-after")).to_contain_text(evil)
        expect(card.locator('img[src="x"]')).to_have_count(0)
        self.assertTrue(self.page.evaluate("window.hacked === undefined"))
        self.assertNoBrowserErrors()

    def test_between_matchweeks_it_links_to_the_last_results_and_back(self) -> None:
        card = self.open(40, 2025)
        expect(card.locator("#fd-fixtures-tag")).to_have_text("Up next")
        # Across New Year, and still no years.
        expect(card.locator("#fd-fixtures-pick option:checked")).to_have_text("Matchweek 8 · 31 Dec to 1 Jan")
        expect(card.locator("#fd-fixtures-sub")).to_have_text("31 December to 1 January · 5 to come")
        jump, pick = card.locator("#fd-fixtures-jump"), card.locator("#fd-fixtures-pick")
        expect(card.locator("#fd-fixtures-live")).to_have_text("")
        expect(jump).to_have_text("See matchweek 7's results")
        jump.click()
        expect(pick).to_have_value("7")
        expect(pick).to_be_focused()
        expect(card.locator("#fd-fixtures-live")).to_have_text("Matchweek 7")
        expect(card.locator("#fd-fixtures-tag")).to_be_hidden()
        expect(jump).to_have_text("Back to matchweek 8")
        jump.click()
        expect(pick).to_have_value("8")
        expect(card.locator("#fd-fixtures-after")).not_to_contain_text("Dates and times can change")
        pick.select_option("18")
        expect(card.locator("#fd-fixtures-list > li").last).to_contain_text("Date TBC")  # Review Focus 3
        expect(card.locator("#fd-fixtures-after")).to_contain_text("Dates and times can change")
        self.assertNoBrowserErrors()

    def test_a_double_click_on_the_link_stays_on_the_results(self) -> None:
        """The way back takes the link's place, so the second click must not press that."""
        card = self.open(40, 2025)
        card.locator("#fd-fixtures-jump").dblclick()
        expect(card.locator("#fd-fixtures-pick")).to_have_value("7")
        expect(card.locator("#fd-fixtures-jump")).to_have_text("Back to matchweek 8")
        self.assertNoBrowserErrors()

    def test_a_finished_championship_opens_on_its_play_offs(self) -> None:
        card = self.open(40, 2024)
        expect(card.locator("#fd-fixtures-pick")).to_have_value("playoffs")
        expect(card.locator("#fd-fixtures-list > li")).to_have_count(5)
        after = card.locator("#fd-fixtures-after")
        expect(after).to_contain_text("Went up: Leeds, Burnley, Sunderland (won the play-offs)")
        expect(after).to_contain_text("Went down: Luton, Plymouth, Cardiff")
        expect(after).not_to_contain_text("These games decide")
        expect(card.locator("#fd-fixtures-list > li").last).to_contain_text("Final, decided on penalties")
        expect(card.locator("#fd-fixtures-list > li").last.locator(".is-winner")).to_have_count(0)
        card.locator("#fd-fixtures-pick").select_option("18")
        expect(after).to_contain_text("Went up: Leeds, Burnley, Sunderland (won the play-offs)")
        expect(card.locator("#fd-fixtures-jump")).to_have_text("Back to the play-offs")
        card.locator("#fd-fixtures-pick").select_option("17")
        expect(after).to_have_text("")
        self.assertNoBrowserErrors()

    def test_a_finished_season_s_last_matchweek_has_no_tag(self) -> None:
        """The tag never gives up on a game with no result, and no more are coming."""

        def no_result(payload: dict[str, Any]) -> None:
            last = max(payload["matches"], key=lambda m: (m["round"], m["date"]))
            last.update(state="upcoming", status="NS", hg=None, ag=None, hth=None, hta=None)

        card = self.stub(39, 2024, no_result)
        expect(card.locator("#fd-fixtures-pick")).to_have_value("14")
        expect(card.locator("#fd-fixtures-sub")).to_have_text(re.compile("1 awaiting results$"))
        expect(card.locator("#fd-fixtures-tag")).to_be_hidden()
        self.assertNoBrowserErrors()

    def test_a_finished_season_still_tags_a_play_off_to_come(self) -> None:
        def final_to_come(payload: dict[str, Any]) -> None:
            payload["fixtures"]["playoffs"][-1].update(state="upcoming", status="NS", date="2025-12-30T15:00:00+00:00")

        card = self.stub(40, 2024, final_to_come)
        expect(card.locator("#fd-fixtures-pick")).to_have_value("playoffs")
        expect(card.locator("#fd-fixtures-tag")).to_have_text("Under way")
        self.assertNoBrowserErrors()

    def test_a_relegation_play_off_shows_the_outsider_without_a_link(self) -> None:
        card = self.open(78, 2023)
        expect(card.locator("#fd-fixtures-pick")).to_have_value("6")
        card.locator("#fd-fixtures-pick").select_option("playoffs")
        expect(card.locator("#fd-fixtures-list")).to_contain_text("Hamburger SV")
        expect(card.locator('#fd-fixtures-list button[data-team="35"]')).to_have_count(0)
        expect(card.locator("#fd-fixtures-after")).to_contain_text(
            "These games decide who plays in this league next season"
        )
        expect(card.locator("#fd-fixtures-after")).to_contain_text("VfB Stuttgart (lost the play-offs)")
        self.page.set_viewport_size({"width": 390, "height": 800})
        self.assertIn("Hamburger SV", card.locator("#fd-fixtures-list").aria_snapshot())  # not only "HSV"
        self.assertNoBrowserErrors()

    def test_a_season_whose_next_one_is_half_loaded_says_so(self) -> None:
        expect(self.open(78, 2024).locator("#fd-fixtures-after")).to_contain_text(
            "Clubs going up and down will show here once next season's fixtures are in"
        )
        self.assertNoBrowserErrors()

    def test_the_arrows_stay_put_and_stop_at_both_ends(self) -> None:
        for width in (1280, 390, 360, 320):
            with self.subTest(width=width):
                card = self.open(40, 2024, width=width)  # 18 matchweeks and the play-offs
                prev, next_ = card.locator("#fd-fixtures-prev"), card.locator("#fd-fixtures-next")
                expect(next_).to_have_attribute("aria-disabled", "true")
                home = (self.place(prev), self.place(next_))
                for page in [str(n) for n in range(18, 0, -1)]:
                    prev.click()
                    expect(card.locator("#fd-fixtures-pick")).to_have_value(page)
                    self.assertEqual((self.place(prev), self.place(next_)), home)
                expect(prev).to_have_attribute("aria-disabled", "true")
                prev.click(force=True)  # it does nothing now, and Playwright waits for a button that would
                expect(card.locator("#fd-fixtures-pick")).to_have_value("1")
                expect(prev).to_be_focused()
                self.assertGreaterEqual(min(box["height"] for box in home), 44)
                between = self.open(40, 2025, width=width)  # this one has the link to the last results
                for name in ("pick", "jump"):
                    self.assertGreaterEqual(self.place(between.locator(f"#fd-fixtures-{name}"))["height"], 44, name)
        self.assertNoBrowserErrors()

    def test_codes_show_in_full_on_the_narrowest_phone(self) -> None:
        card = self.open(40, 2024, width=320)
        cut_short = """codes => codes.filter(e => !e.checkVisibility() || e.scrollWidth > e.clientWidth)
            .map(e => e.textContent)"""
        for page, games in (("playoffs", 5), ("18", 5)):
            with self.subTest(page=page):
                card.locator("#fd-fixtures-pick").select_option(page)
                codes = card.locator("#fd-fixtures-list .fd-team-short")
                expect(codes).to_have_count(2 * games)
                self.assertEqual(codes.evaluate_all(cut_short), [])
                over = card.locator("#fd-fixtures-list").evaluate("list => list.scrollWidth - list.clientWidth")
                self.assertLessEqual(over, 0, "the list scrolls sideways")
                for extra in card.locator(".fd-fix-extra").all():
                    expect(extra).to_be_hidden()
        expect(card.locator(".fd-fix-extra")).to_have_count(5)  # matchweek 18's half-time scores, there but hidden
        card.locator("#fd-fixtures-pick").select_option("playoffs")
        for label in card.locator(".fd-fix-label").all():
            expect(label).to_be_visible()
        expect(card.locator(".fd-fix-label")).to_have_count(5)
        expect(card.locator("#fd-fixtures-list").get_by_role("button", name="Bristol City")).to_have_count(3)
        self.assertNoBrowserErrors()

    def test_a_club_opens_its_team_and_the_card_waits(self) -> None:  # Review Focus 2
        card = self.open(39, 2025)
        pick = card.locator("#fd-fixtures-pick")
        pick.select_option("3")
        card.locator("#fd-fixtures-list button[data-team]").first.click()
        expect(self.page.locator("#fd-tab-team")).to_have_attribute("aria-selected", "true")
        self.page.go_back()
        expect(pick).to_have_value("3")
        expect(card.locator("#fd-fixtures-list > li").first).to_contain_text("Sat 29 Nov")
        self.assertNoBrowserErrors()

    def test_a_club_is_a_button_as_high_as_its_row(self) -> None:
        for width in (1280, 390):
            with self.subTest(width=width):
                row = self.open(39, 2025, width=width).locator("#fd-fixtures-list > li").first
                heights = [self.place(club)["height"] for club in row.locator("button").all()]
                self.assertEqual(len(heights), 2)
                self.assertGreaterEqual(min(heights), 44)
                self.assertGreaterEqual(min(heights), self.place(row)["height"] - 1)  # the line between rows

    def test_a_new_season_starts_the_card_afresh(self) -> None:  # Review Focus 1
        card = self.open(39, 2025)
        card.locator("#fd-fixtures-pick").select_option("3")
        self.pick(39, 2024)
        expect(card.locator("#fd-fixtures-pick")).to_have_value("14")
        expect(card.locator("#fd-fixtures-live")).to_have_text("")
        self.stub(39, 2025, lambda payload: payload.update(fixtures=None))
        expect(card).to_be_hidden()
        self.assertNoBrowserErrors()

    def test_everything_works_by_keyboard(self) -> None:
        card = self.open(40, 2025)
        prev, pick, next_, jump = (card.locator(f"#fd-fixtures-{name}") for name in ("prev", "pick", "next", "jump"))
        self.page.locator(".fd-table-card button:visible").last.focus()
        for control in (prev, pick, next_, jump, card.locator("#fd-fixtures-list button").first):
            self.page.keyboard.press("Tab")
            expect(control).to_be_focused()
        next_.focus()
        self.page.keyboard.press("Enter")
        expect(pick).to_have_value("9")
        expect(next_).to_be_focused()
        pick.focus()
        self.page.keyboard.press("ArrowDown")
        expect(pick).to_have_value("10")
        expect(card.locator("#fd-fixtures-live")).to_have_text("Matchweek 10")
        expect(pick).to_be_focused()
        self.assertNoBrowserErrors()


class TopTilesTests(StoryTestCase):
    """The row of tiles at the top of the page, which must agree with the card below them."""

    def tile(self, label: str) -> Locator:
        tiles = self.page.locator("#fd-kpis > li")
        return tiles.filter(has=self.page.locator(".fd-kpi-label", has_text=re.compile(f"^{label}$")))

    def jumped(self) -> None:
        """The card's title is on screen, clear of the sticky header."""
        title = self.page.locator("#fd-fixtures-title")
        expect(title).to_be_in_viewport()
        header = self.page.locator("#site-header").bounding_box()
        heading = title.bounding_box()
        assert header is not None and heading is not None
        self.assertGreaterEqual(heading["y"], header["y"] + header["height"])

    def test_the_first_tile_jumps_to_the_card(self) -> None:
        for width in (1280, 390):
            with self.subTest(width=width):
                self.open(39, 2025, width=width)
                # Not matchweek 12, which had a game early.
                self.page.locator("#fd-kpis").get_by_role("link", name="Matchweek 7").click()
                self.jumped()
        self.assertNoBrowserErrors()

    def test_the_whole_first_tile_is_there_to_press(self) -> None:
        self.open(39, 2025, width=390)
        tile = self.page.locator("#fd-kpis > li").first
        box = tile.bounding_box()
        assert box is not None
        self.assertGreaterEqual(box["height"], 44)
        tile.click(position={"x": box["width"] - 8, "y": box["height"] - 8})
        self.jumped()
        self.assertNoBrowserErrors()

    def test_the_first_tile_works_by_keyboard(self) -> None:
        card = self.open(39, 2025)
        link = self.page.locator("#fd-kpis").get_by_role("link")
        self.page.locator("#fd-tab-overview").focus()
        self.page.keyboard.press("Tab")
        expect(link).to_be_focused()
        self.assertNotEqual(link.evaluate("e => getComputedStyle(e).outlineStyle"), "none")
        self.page.keyboard.press("Enter")
        self.jumped()
        self.page.keyboard.press("Tab")
        expect(card.locator("#fd-fixtures-prev")).to_be_focused()
        self.assertNoBrowserErrors()

    def test_no_tile_contradicts_the_card(self) -> None:
        """39/2025 has a suspended game: no tile says "Live now" or "In play at the last update", and "Next up" names
        matchweek 5's rearranged game, which is the next to kick off, not matchweek 3's game that never got a result."""
        self.open(39, 2025)
        expect(self.tile("Latest").locator(".fd-kpi-value")).to_have_text("Matchweek 7")
        expect(self.tile("Live now")).to_have_count(0)
        expect(self.tile("In play at the last update")).to_have_count(0)
        expect(self.tile("Next up").locator(".fd-kpi-note")).to_contain_text("ARS v EVE")
        expect(self.page.locator("#fd-kpis > li")).to_have_count(5)
        self.assertNoBrowserErrors()

    def test_a_game_in_play_is_said_to_be_as_of_the_last_update(self) -> None:
        def second_half(payload: dict[str, Any]) -> None:
            next(m for m in payload["matches"] if m["status"] == "SUSP")["status"] = "2H"

        self.stub(39, 2025, second_half)
        expect(self.tile("In play at the last update").locator(".fd-kpi-value")).to_have_text("1 game")
        expect(self.tile("Next up")).to_have_count(0)
        self.assertNoBrowserErrors()

    def test_a_season_is_complete_only_once_its_play_offs_are(self) -> None:
        self.open(40, 2024)
        expect(self.tile("Season complete").get_by_role("link", name="Full time")).to_be_visible()
        for state, status, date in (
            ("upcoming", "NS", "2025-12-30T15:00:00+00:00"),
            ("upcoming", "NS", "2025-05-24T15:00:00+00:00"),  # no result yet
            ("live", "2H", "2025-12-27T15:00:00+00:00"),
        ):
            with self.subTest(state=state, date=date):

                def final(payload: dict[str, Any], state: str = state, status: str = status, date: str = date) -> None:
                    payload["fixtures"]["playoffs"][-1].update(state=state, status=status, date=date)

                self.pick(39, 2024)
                self.page.unroute_all()
                self.stub(40, 2024, final)
                expect(self.tile("League games complete").locator(".fd-kpi-value")).to_have_text("Full time")
                expect(self.tile("Season complete")).to_have_count(0)
        self.assertNoBrowserErrors()

    def test_a_postponed_game_is_never_next_up_while_another_is_to_come(self) -> None:
        def overdue(payload: dict[str, Any]) -> None:
            next(m for m in payload["matches"] if m["status"] == "PST")["date"] = "2025-11-01T15:00:00+00:00"

        self.stub(39, 2025, overdue)
        expect(self.tile("Next up").locator(".fd-kpi-note")).to_contain_text("ARS v EVE")
        self.assertNoBrowserErrors()

    def test_before_any_result_the_first_tile_says_what_it_did(self) -> None:
        self.stub(39, 2025, lambda payload: payload["fixtures"].update(results=None))
        expect(self.tile("Latest").get_by_role("link", name="Matchweek 12")).to_be_visible()
        self.assertNoBrowserErrors()

    def test_without_a_card_the_tiles_read_as_they_did(self) -> None:
        def no_card(payload: dict[str, Any]) -> None:
            payload["fixtures"] = None
            next(m for m in payload["matches"] if m["status"] == "SUSP")["status"] = "2H"

        self.stub(39, 2025, no_card)
        expect(self.tile("Latest").locator(".fd-kpi-value")).to_have_text("Matchweek 12")
        expect(self.tile("Live now")).to_have_count(1)
        expect(self.page.locator("#fd-kpis a")).to_have_count(0)
        self.assertNoBrowserErrors()

    def test_a_card_that_breaks_later_takes_the_link_with_it(self) -> None:
        card = self.stub(78, 2023, lambda payload: payload["fixtures"].update(clubs=[]))  # who is club 35?
        link = self.page.locator("#fd-kpis").get_by_role("link")
        expect(link).to_have_text("Full time")
        card.locator("#fd-fixtures-pick").select_option("playoffs")
        expect(card).to_be_hidden()
        expect(link).to_have_count(0)
        expect(self.tile("Season complete").locator(".fd-kpi-value")).to_have_text("Full time")
        self.assertEqual(len(self.errors), 1, self.errors)
