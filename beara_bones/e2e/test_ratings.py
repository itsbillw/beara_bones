"""Browser tests of the ratings: the Elo card's caption, and a club's line through both English leagues, over
the made-up story.

E2E=1 uv run pytest beara_bones/e2e/test_ratings.py
"""

import re
from typing import Any

from playwright.sync_api import Locator, Request, Route, expect

from .test_table import TableTestCase

ARSENAL, LEEDS, BURNLEY, BAYERN = 1, 11, 12, 31  # Leeds and Burnley came up in 2025; the others never moved

LEAGUE_RATINGS = re.compile(r"/data/api/elo\?")
CLUB_LINE = re.compile(r"/data/api/elo/club\?")

WAITING_CAPTION = "Team strength from every stored result."
OTHER_CAPTION = (
    "Team strength from every result in this league since {}, weighted by margin and opponent. "
    "1500 is average; change is over this season."
)
START = "1500: where Premier League clubs started in 2024/25"
LOADING = "{} seasons are loading"
FAILED = "{} seasons couldn't be loaded just now"


def line(ratings: dict[int, tuple[int, ...]], lower: list[int]) -> dict[str, Any]:
    """An answer for one club: its ratings by season, played ten days apart, in seasons 300 days long."""
    first, last = min(ratings), max(ratings)
    start = {year: 15000 + 365 * (year - first) for year in range(first, last + 1)}
    return {
        "name": "Leeds",
        "seasons": [{"year": y, "label": f"{y}/{(y + 1) % 100}", "start": d, "end": d + 300} for y, d in start.items()],
        "series": [[start[y] + 10 * n, y, rating] for y, found in ratings.items() for n, rating in enumerate(found)],
        "lower": {"name": "Championship", "years": lower, "text": "some seasons"},
    }


class RatingsTestCase(TableTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.asked: list[str] = []  # each club line asked for, as "league/team"
        self.page.on("request", self._note)

    def _note(self, request: Request) -> None:
        if found := re.search(r"/data/api/elo/club\?league=(\d+)&team=(\d+)$", request.url):
            self.asked.append("/".join(found.groups()))

    @property
    def chart(self) -> Locator:
        return self.page.locator("#fd-team-elo")

    @property
    def seasons(self) -> Locator:
        """The sentence about the other league's seasons."""
        return self.page.locator("#fd-elo-seasons")

    @property
    def words(self) -> Locator:
        """Every sentence under the chart."""
        return self.page.locator("#fd-team-elo p, #fd-elo-seasons:not(:empty)")

    def has_key(self) -> bool:
        """Whether a square in the mark's colour comes before the sentence about seasons."""
        return bool(self.seasons.evaluate('e => getComputedStyle(e, "::before").content !== "none"'))

    def open_team(self, league: int, season: int, team: int, width: int = 1280) -> None:
        """Load the page on a club's Team tab, as from a shared link."""
        self._seed_season()
        self.page.set_viewport_size({"width": width, "height": 900})
        self.page.goto(self.url(f"/data?league={league}&season={season}&view=team&team={team}"))
        expect(self.page.locator("#fd.is-ready")).to_be_attached()

    def hold(self, address: re.Pattern[str]) -> list[Route]:
        """Hold back the answers from an address. Returns them as they are asked for."""
        held: list[Route] = []
        self.page.route(address, held.append)
        return held

    def answer_with(self, **answer: Any) -> None:
        """Give every request for a club's line this answer; with none, the connection fails."""
        self.page.route(CLUB_LINE, lambda route: route.fulfill(**answer) if answer else route.abort())

    def assert_joined(self, club: str = "Leeds", lower: str = "2024/25") -> None:
        """The chart is the club's one line, through its season in each league."""
        expect(self.words).to_have_text([START, f"Championship seasons shown: {lower}."])
        self.assertTrue(self.has_key())
        expect(self.chart.locator(".fd-elo-chart")).to_have_accessible_name(f"{club} Elo rating by date")
        expect(self.chart.locator(".fd-elo-line")).to_have_count(1)
        expect(self.chart.locator(".fd-elo-lower")).to_have_count(1)

    def assert_one_league(self, *words: str) -> None:
        """The chart is the club's line in this league only, with these words under it."""
        expect(self.words).to_have_text(list(words))
        self.assertFalse(self.has_key())
        expect(self.chart.locator(".fd-elo-line")).to_have_count(1)
        expect(self.chart.locator(".fd-elo-lower")).to_have_count(0)


class CaptionTests(RatingsTestCase):
    def test_the_caption_gives_the_league_s_own_average(self) -> None:
        self.open(40, 2025)
        expect(self.page.locator("#fd-elo .fd-elo-value")).to_have_count(10)
        ends = [int(text) for text in self.page.locator("#fd-elo .fd-elo-value").all_inner_texts()]
        average = int(self.page.locator("#fd-elo-sub").inner_text().split("is on ")[1].split(".")[0])
        self.assertAlmostEqual(average, sum(ends) / len(ends), delta=0.5)
        expect(self.page.locator("#fd-elo-sub")).to_have_text(
            "Team strength from every stored result in the Premier League and Championship, on one scale. "
            f"The average club in this league is on {average}. Change is over this season."
        )
        self.assertNoBrowserErrors()

    def test_until_the_ratings_arrive_the_caption_gives_no_average(self) -> None:
        caption = self.page.locator("#fd-elo-sub")
        self._seed_season()
        # As the server sends it, before any script has run.
        self.page.route("**/season/main*.js", lambda route: route.abort())
        self.page.goto(self.url("/data?league=39&season=2025"))
        expect(caption).to_have_text(WAITING_CAPTION)
        self.page.unroute("**/season/main*.js")
        self.errors.clear()  # the script held back above
        held = self.hold(LEAGUE_RATINGS)
        for league, season in ((39, 2025), (78, 2024)):
            with self.subTest(league=league):
                self.open(league, season)
                expect(self.page.locator("#fd-elo")).to_have_text("Loading ratings…")
                expect(caption).to_have_text(WAITING_CAPTION)
        self.assertNoBrowserErrors()
        held[-1].fulfill(status=500)
        expect(self.page.locator("#fd-elo")).to_have_text("Couldn't load the ratings just now.")
        expect(caption).to_have_text(WAITING_CAPTION)

    def test_a_league_s_season_without_ratings_has_no_average(self) -> None:
        def none_yet(route: Route) -> None:
            ratings = route.fetch().json()
            for team in ratings["teams"].values():
                team["series"] = [point for point in team["series"] if point[1] != 2025]
            route.fulfill(json=ratings)

        self.page.route(LEAGUE_RATINGS, none_yet)
        self.open(39, 2025)
        expect(self.page.locator("#fd-elo")).to_have_text("No ratings for this season yet.")
        expect(self.page.locator("#fd-elo-sub")).to_have_text(WAITING_CAPTION)
        self.assertNoBrowserErrors()


class ClubLineTests(RatingsTestCase):
    def test_a_club_that_moved_has_one_line(self) -> None:
        for league, season in ((39, 2025), (40, 2024)):
            with self.subTest(league=league):
                self.open(league, season)
                self.show_team(LEEDS)
                self.assert_joined()
                expect(self.chart.locator(".fd-axis-label", has_text="/")).to_have_text(["2024/25", "2025/26"])
        self.assertNoBrowserErrors()

    def test_the_mark_covers_the_seasons_in_the_lower_league(self) -> None:
        """2019 to 2023: down for two seasons, out of both leagues for one, down again, then up."""
        answer = line(
            {2019: (1300, 1310), 2020: (1320, 1330), 2022: (1290, 1300), 2023: (1400, 1500)}, lower=[2019, 2020, 2022]
        )
        self.answer_with(json=answer)
        self.open_team(39, 2025, LEEDS)
        expect(self.chart.locator(".fd-elo-lower")).to_have_count(3)
        expect(self.chart.locator(".fd-elo-line")).to_have_count(2)  # a season in neither league is a gap
        marks = self.chart.locator(".fd-elo-lower").evaluate_all(
            "marks => marks.map(m => [m.x.baseVal.value, m.x.baseVal.value + m.width.baseVal.value])"
        )
        starts = [
            40,
            *self.chart.locator(".fd-elo-divider").evaluate_all("lines => lines.map(l => l.x1.baseVal.value)"),
        ]
        # The 40 pixels are the drawing's left edge. Two seasons in a row have no stripe between them.
        for mark, first, end in ((0, 0, 1), (1, 1, None), (2, 3, None)):
            self.assertAlmostEqual(marks[mark][0], starts[first], places=1)
            if end is None:
                self.assertLess(marks[mark][1], starts[first + 1])
            else:
                self.assertAlmostEqual(marks[mark][1], starts[end], places=1)
        self.assertNoBrowserErrors()

    def test_the_line_at_1500_is_drawn_whatever_the_ratings(self) -> None:
        for low, high in ((1180, 1600), (1100, 1290), (1230, 1700), (1510, 1800)):
            with self.subTest(low=low, high=high):
                answer = line({2024: (low, high), 2025: (high, low)}, [2024])
                self.answer_with(json=answer)
                self.open_team(39, 2025, LEEDS)
                expect(self.seasons).to_contain_text("Championship seasons shown")
                expect(self.chart.locator(".fd-elo-chart .fd-elo-avg")).to_have_count(1)
                expect(self.chart.get_by_text("1500", exact=True)).to_have_count(1)
        self.assertNoBrowserErrors()

    def test_the_line_loads_only_when_the_team_tab_opens(self) -> None:
        self.open(39, 2025)
        expect(self.page.locator("#fd-elo .fd-elo-value")).to_have_count(8)
        self.page.locator("#fd-table").get_by_role("button", name="Leeds").click()
        self.assert_joined()
        self.assertEqual(self.asked, ["39/11"])
        self.page.locator("#fd-tab-overview").click()
        self.page.locator("#fd-tab-team").click()
        self.assert_joined()
        self.assertEqual(self.asked, ["39/11"])
        self.assertNoBrowserErrors()

    def test_nothing_is_asked_for_on_the_overview(self) -> None:
        self.open(39, 2025)
        expect(self.page.locator("#fd-elo .fd-elo-value")).to_have_count(8)
        self.pick(40, 2024)
        expect(self.page.locator("#fd-elo .fd-elo-value")).to_have_count(10)
        self.page.wait_for_load_state("networkidle")
        self.assertEqual(self.asked, [])
        self.assertNoBrowserErrors()

    def test_the_line_loads_however_the_tab_was_reached(self) -> None:
        with self.subTest("a shared link"):
            self.open_team(39, 2025, LEEDS)
            self.assert_joined()
        with self.subTest("a reload"):
            self.page.reload()
            self.assert_joined()
        with self.subTest("another season with the tab open"):
            # A club that isn't in the season picked gives way to the leader: Leicester, who went down, then Leeds.
            self.pick(40, 2025)
            self.assert_joined("Leicester", "2025/26")
            self.pick(40, 2024)
            self.assert_joined()
        with self.subTest("the league's ratings arrive after the tab opens"):
            held = self.hold(LEAGUE_RATINGS)
            self.open(39, 2025)
            self.show_team(LEEDS)
            expect(self.chart).to_have_text("Loading ratings…")
            held[0].continue_()
            self.assert_joined()
        self.assertNoBrowserErrors()

    def test_today_s_chart_shows_while_it_loads(self) -> None:
        held = self.hold(CLUB_LINE)
        for league, season, other in ((39, 2025, "Championship"), (40, 2024, "Premier League")):
            with self.subTest(league=league):
                self.open_team(league, season, LEEDS)
                self.assert_one_league(START, LOADING.format(other))
                self.chart.locator(".fd-elo-chart").hover()
                expect(self.page.locator(".fd-tip")).to_be_visible()
                held.pop().continue_()
                self.assert_joined()
                # The chart under the pointer is gone, so what it said goes too.
                expect(self.page.locator(".fd-tip")).to_be_hidden()
        self.assertNoBrowserErrors()

    def test_the_key_is_the_mark_s_colour_with_an_outline(self) -> None:
        self.open_team(39, 2025, LEEDS)
        self.assert_joined()
        for theme in ("light", "dark"):
            with self.subTest(theme=theme):
                self.page.evaluate("theme => { document.documentElement.dataset.theme = theme; }", theme)
                self.page.wait_for_function("() => !document.getAnimations().some(a => a instanceof CSSTransition)")
                key = self.seasons.evaluate(
                    """e => {
                        const s = getComputedStyle(e, "::before");
                        return [s.backgroundColor, s.borderTopStyle, s.borderTopColor, s.width === s.height];
                    }"""
                )
                mark = self.chart.locator(".fd-elo-lower").evaluate("e => getComputedStyle(e).fill")
                # The outline is as strong as the words, whose contrast the accessibility test measures.
                words = self.seasons.evaluate("e => getComputedStyle(e).color")
                self.assertEqual(key, [mark, "solid", words, True])
        # Drawn by the stylesheet with no words of its own, so it is never read out.
        self.assertEqual(self.seasons.evaluate('e => getComputedStyle(e, "::before").content'), '""')
        self.assertNoBrowserErrors()

    def test_the_end_of_loading_is_said_aloud(self) -> None:
        """A screen reader says what changes in the sentence, so it changes only when there is news."""
        shown, loading = "Championship seasons shown: 2024/25.", LOADING.format("Championship")
        held = self.hold(CLUB_LINE)
        self.open_team(39, 2025, LEEDS)
        self.assert_one_league(START, loading)
        expect(self.seasons).to_have_attribute("aria-live", "polite")
        self.seasons.evaluate(
            """e => {
                window.said = [];
                new MutationObserver(() => window.said.push(e.textContent))
                    .observe(e, { childList: true, characterData: true, subtree: true });
            }"""
        )

        def said() -> list[str]:
            new: list[str] = self.page.evaluate("window.said.splice(0)")
            return new

        held.pop().continue_()
        self.assert_joined()
        self.assertEqual(said(), [shown])
        self.page.locator("#fd-tab-overview").click()
        self.page.locator("#fd-tab-team").click()
        self.assert_joined()
        self.assertEqual(said(), [], "the same sentence again")
        self.show_team(BURNLEY)
        self.assert_one_league(START, loading)
        held.pop().fulfill(status=500)
        self.assert_one_league(START, FAILED.format("Championship"))
        self.assertEqual(said(), [loading, FAILED.format("Championship")])
        self.show_team(ARSENAL)
        self.assert_one_league(START)
        self.assertEqual(said(), [""])  # emptied, which says nothing
        self.show_team(1 + ARSENAL)
        self.assert_one_league(START)
        self.assertEqual(said(), [])

    def test_a_line_that_cannot_load_says_so(self) -> None:
        sound = line({2024: (1300, 1310), 2025: (1400, 1410)}, [2024])
        answers: dict[str, dict[str, Any]] = {
            "a fault on the server": {"status": 500},
            "no such line": {"status": 404, "json": {"error": "no"}},
            "no connection": {},
            "not JSON": {"body": "<html>", "content_type": "application/json"},
            "nothing": {"body": "null", "content_type": "application/json"},
            "an empty object": {"json": {}},
            "no seasons": {"json": sound | {"seasons": []}},
            "no ratings": {"json": sound | {"series": []}},
            "ratings of the wrong shape": {"json": sound | {"series": [7, None]}},
            "nothing about the lower league": {"json": sound | {"lower": None}},
        }
        for why, answer in answers.items():
            with self.subTest(why):
                self.answer_with(**answer)
                self.asked.clear()
                self.errors.clear()
                self.open_team(39, 2025, LEEDS)
                self.assert_one_league(START, FAILED.format("Championship"))
                self.page.wait_for_load_state("networkidle")
                self.assertEqual(self.asked, ["39/11"])  # it doesn't keep asking
                reported = [text for text in self.errors if "club's rating" in text]
                self.assertEqual(len(reported), 1, self.errors)
                self.assertFalse([text for text in self.errors if "page error" in text], self.errors)
                expect(self.page.locator("#fd-elo .fd-elo-value")).to_have_count(8)  # the rest of the page drew
        self.answer_with(status=500)
        self.open_team(40, 2024, LEEDS)
        self.assert_one_league(START, FAILED.format("Premier League"))

    def test_opening_the_tab_again_tries_again(self) -> None:
        self.page.route(CLUB_LINE, lambda route: route.fulfill(status=500), times=1)
        self.open_team(39, 2025, LEEDS)
        self.assert_one_league(START, FAILED.format("Championship"))
        self.page.locator("#fd-tab-overview").click()
        self.page.locator("#fd-tab-team").click()
        self.assert_joined()
        self.assertEqual(self.asked, ["39/11", "39/11"])

    def test_a_slow_line_never_shows_under_another_club(self) -> None:
        """Review Focus 2."""
        held = self.hold(CLUB_LINE)
        self.open_team(39, 2025, LEEDS)
        self.assert_one_league(START, LOADING.format("Championship"))
        self.show_team(BURNLEY)
        expect(self.chart.locator(".fd-elo-chart")).to_have_accessible_name("Burnley Elo rating by date")
        self.assertEqual(self.asked, ["39/11", "39/12"])
        with self.page.expect_response(CLUB_LINE):
            held[0].continue_()
        self.page.wait_for_timeout(200)  # time for it to be drawn, if it were going to be
        expect(self.chart.locator(".fd-elo-chart")).to_have_accessible_name("Burnley Elo rating by date")
        self.assert_one_league(START, LOADING.format("Championship"))
        held[1].continue_()
        self.assert_joined("Burnley")
        self.show_team(LEEDS)  # what came late was kept
        self.assert_joined()
        self.assertEqual(len(self.asked), 2)
        self.assertNoBrowserErrors()

    def test_a_slow_line_never_shows_after_changing_league(self) -> None:
        held = self.hold(CLUB_LINE)
        self.open_team(39, 2025, LEEDS)
        self.assert_one_league(START, LOADING.format("Championship"))
        ratings = self.hold(LEAGUE_RATINGS)
        self.pick(40, 2024)
        # Nor does the league just left: its own ratings aren't this league's.
        expect(self.chart).to_have_text("Loading ratings…")
        expect(self.seasons).to_be_empty()
        with self.page.expect_response(CLUB_LINE):
            held[0].continue_()
        self.page.wait_for_timeout(200)
        expect(self.chart).to_have_text("Loading ratings…")
        self.assertEqual(self.asked, ["39/11"])
        ratings[0].continue_()
        self.assert_one_league(START, LOADING.format("Premier League"))
        self.assertEqual(self.asked, ["39/11", "40/11"])
        self.assertNoBrowserErrors()

    def test_the_back_button_asks_only_for_the_club_it_shows(self) -> None:
        with self.subTest("back to the Team tab"):
            self.open_team(39, 2025, BURNLEY)
            self.assert_joined("Burnley")
            self.page.locator("#fd-tab-overview").click()
            # A club that isn't in the season picked gives way to the leader: Leicester, then Leeds.
            self.pick(40, 2025)
            self.pick(40, 2024)
            self.page.go_back()
            self.assert_joined("Burnley")
            self.assertEqual(self.asked, ["39/12", "40/12"])
        with self.subTest("back to the Overview"):
            self.open(39, 2025)
            self.page.locator("#fd-table").get_by_role("button", name="Burnley").click()
            self.pick(40, 2025)
            self.pick(40, 2024)
            self.assert_joined("Leeds")
            self.asked.clear()
            self.page.go_back()
            expect(self.page.locator("#fd-tab-team-name")).to_have_text("Burnley")
            self.page.wait_for_load_state("networkidle")
            self.assertEqual(self.asked, [])  # its chart isn't on show
        self.assertNoBrowserErrors()

    def test_a_club_from_one_league_asks_for_nothing(self) -> None:
        self.open_team(39, 2025, ARSENAL)
        self.assert_one_league(START)
        self.page.wait_for_load_state("networkidle")
        self.assertEqual(self.asked, [])
        self.assertNoBrowserErrors()

    def test_other_leagues_and_old_data_are_as_before(self) -> None:
        def before_the_release(route: Route) -> None:
            route.fulfill(json=route.fetch().json() | {"shared": None})

        for league, season, team, since in ((78, 2024, BAYERN, "2023/24"), (39, 2025, LEEDS, "2024/25")):
            with self.subTest(league=league):
                if league == 39:
                    self.page.route(LEAGUE_RATINGS, before_the_release)
                self.open_team(league, season, team)
                self.assert_one_league()
                expect(self.chart.locator(".fd-elo-avg")).to_have_count(1)
                expect(self.page.locator("#fd-elo-sub")).to_have_text(OTHER_CAPTION.format(since))
        self.page.wait_for_load_state("networkidle")
        self.assertEqual(self.asked, [])
        self.assertNoBrowserErrors()

    def test_a_shared_scale_of_the_wrong_shape_leaves_the_whole_page(self) -> None:
        def spoil(route: Route) -> None:
            route.fulfill(json=route.fetch().json() | {"shared": {"leagues": 7}})

        self.page.route(LEAGUE_RATINGS, spoil)
        self.open_team(39, 2025, LEEDS)
        self.assert_one_league()
        expect(self.page.locator("#fd-elo-sub")).to_have_text(OTHER_CAPTION.format("2024/25"))
        self.assertEqual(len(self.errors), 1, self.errors)

    def test_words_from_outside_are_only_ever_text(self) -> None:
        evil = '<img src=x onerror="window.hacked=1">'

        def poison(route: Route) -> None:
            ratings = route.fetch().json()
            ratings["shared"] |= {"leagues": [evil, evil], "since": evil}
            route.fulfill(json=ratings)

        answer = line({2024: (1300, 1310), 2025: (1400, 1410)}, [2024])
        answer["name"] = answer["lower"]["name"] = answer["lower"]["text"] = evil
        self.page.route(LEAGUE_RATINGS, poison)
        self.answer_with(json=answer)
        self.open_team(39, 2025, LEEDS)
        expect(self.words).to_have_text(
            [f"1500: where {evil} clubs started in {evil}", f"{evil} seasons shown: {evil}."]
        )
        expect(self.page.locator("#fd-elo-sub")).to_contain_text(f"in the {evil} and {evil}, on one scale")
        expect(self.page.locator('img[src="x"]')).to_have_count(0)
        self.assertTrue(self.page.evaluate("window.hacked === undefined"))
        self.assertNoBrowserErrors()

    def test_the_words_fit_every_screen(self) -> None:
        """They are on the page, not in the drawing, so they are as big on a phone as on a computer."""
        for width in (1280, 390, 360, 320):
            with self.subTest(width=width):
                self.open_team(39, 2025, LEEDS, width=width)
                self.assert_joined()
                for text in self.words.all():
                    self.assertGreaterEqual(float(text.evaluate("e => parseFloat(getComputedStyle(e).fontSize)")), 13)
                self.assertFalse(self.page.evaluate("document.documentElement.scrollWidth > window.innerWidth"))
        self.assertNoBrowserErrors()
