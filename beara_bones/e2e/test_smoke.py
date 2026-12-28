"""Browser smoke tests: the pages load cleanly and the interactive pieces work.

Runs real Chromium (Playwright) against Django's live test server. Every test also
fails on any browser console error or uncaught page error, which catches broken
scripts and Content Security Policy violations.

    make test-e2e            # or: E2E=1 uv run pytest beara_bones/e2e
    uv run playwright install chromium   # once, to get the browser

Skipped unless E2E=1, so `make test` and the main CI job don't need a browser.
"""

import io
import itertools
import json
import math
import os
import tempfile
import time
import unittest
import zipfile
from datetime import timedelta
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, urlsplit

from django.contrib.auth import get_user_model
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import override_settings, tag
from playwright.sync_api import Route, expect

E2E_ENABLED = os.environ.get("E2E", "").strip().lower() in {"1", "true", "yes"}

# The hand-made league-seasons (tests/fixtures/marts) and the JSON the site serves for each (golden/).
MARTS_FIXTURES = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "marts"
# A full 20-team, 380-game season with half-time scores: every table view, streak and record.
GOLDEN_LEAGUE, GOLDEN_SEASON = 980, 2024

# Keep the app off the network and off real object storage while the browser drives it.
_NO_OBJECT_STORE = dict.fromkeys(("S3_ENDPOINT", "S3_ACCESS_KEY", "S3_SECRET_KEY"), "")


def _after_a_pause(route: Route) -> None:
    """Let a request through 0.3 s late."""
    time.sleep(0.3)
    route.continue_()


@tag("e2e")
@unittest.skipUnless(E2E_ENABLED, "browser tests: set E2E=1 (see make test-e2e)")
@override_settings(UPTIME_KUMA_URL="", TASK_WORKER=False)
class BrowserTestCase(StaticLiveServerTestCase):
    """One browser for the class; a fresh page (and error log) per test; the seeded football season."""

    @classmethod
    def setUpClass(cls) -> None:
        # Playwright's sync API runs an event loop in this thread; Django's ORM would
        # otherwise refuse the test's own setup queries.
        os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "true"
        super().setUpClass()
        from playwright.sync_api import sync_playwright

        cls._media = tempfile.TemporaryDirectory()
        cls._media_override = override_settings(MEDIA_ROOT=cls._media.name)
        cls._media_override.enable()
        cls._env = mock.patch.dict(os.environ, _NO_OBJECT_STORE)
        cls._env.start()
        cls._playwright = sync_playwright().start()
        cls.browser = cls._playwright.chromium.launch()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.browser.close()
        cls._playwright.stop()
        cls._env.stop()
        cls._media_override.disable()
        cls._media.cleanup()
        super().tearDownClass()

    def setUp(self) -> None:
        self.context = self._new_context(viewport={"width": 1280, "height": 900})
        self.errors: list[str] = []
        self.page = self._new_page(self.context)

    def tearDown(self) -> None:
        self.context.close()

    def _new_context(self, **options):
        # Reduced motion turns off the cross-page view transitions (see base_style.css).
        # While one runs, every click lands on <html>; Playwright's retries then scroll
        # the page, which can move an anchored menu out from under the next click.
        return self.browser.new_context(reduced_motion="reduce", **options)

    def _new_page(self, context):
        page = context.new_page()
        page.set_default_timeout(5000)
        page.on("console", lambda msg: msg.type == "error" and self.errors.append(msg.text))
        page.on("pageerror", lambda exc: self.errors.append(f"page error: {exc}"))
        return page

    def assertNoBrowserErrors(self) -> None:
        self.assertEqual(self.errors, [], "browser console errors")

    def url(self, path: str) -> str:
        return f"{self.live_server_url}{path}"

    def sign_in(self):
        """Log a user in through Django's test client and hand the session to the browser."""
        user = get_user_model().objects.create_user("e2e", password=None)
        self.client.force_login(user)
        self.context.add_cookies(
            [{"name": "sessionid", "value": self.client.cookies["sessionid"].value, "url": self.live_server_url}]
        )
        return user

    # --- Data page -------------------------------------------------------------

    # Real-length names: the longest decide whether the league table fits a phone.
    TEAM_NAMES = (
        "Arsenal",
        "Manchester City",
        "Brighton & Hove Albion",
        "Liverpool",
        "Brentford",
        "Hull City",
        "Leeds United",
        "Chelsea",
        "Aston Villa",
        "Newcastle United",
        "Bournemouth",
        "Tottenham Hotspur",
        "Wolverhampton Wanderers",
        "Nottingham Forest",
        "Crystal Palace",
        "Manchester United",
    )

    def _seed_season(self) -> None:
        """16 teams, 24 of 30 rounds played, and 8 earlier meetings of team 1 and its next opponent.

        The fixtures go through the warehouse and are published into serving.*, as the pipeline does;
        once per class (the serving tables outlive each test's flush), the League and Season rows each time.
        """
        from data.models import League, Season
        from django.core.cache import cache

        cache.clear()
        League.objects.get_or_create(id=39, defaults={"name": "Premier League", "order": 0})
        League.objects.get_or_create(id=GOLDEN_LEAGUE, defaults={"name": "Synthetic League", "order": 1})
        Season.objects.get_or_create(api_year=2025, defaults={"display": "2025/26", "order": 0})
        Season.objects.get_or_create(api_year=GOLDEN_SEASON, defaults={"display": "2024/25", "order": 1})
        if getattr(type(self), "_published", False):
            return
        self._publish_season()
        type(self)._published = True

    def _publish_season(self) -> None:
        import shutil

        from data.publishing import serving_conninfo
        from django.utils import timezone

        from football.testing import FIXED_LISTS, api_page, publish_pages

        teams = list(range(1, 17))
        rounds = []
        for r in range(len(teams) - 1):
            pairs = [(teams[i], teams[-1 - i]) for i in range(len(teams) // 2)]
            rounds.append(pairs if r % 2 == 0 else [(b, a) for a, b in pairs])
            teams = [teams[0], teams[-1], *teams[1:-1]]
        rounds += [[(b, a) for a, b in pairs] for pairs in rounds]
        now = timezone.now()
        played = 24
        by_season: dict[int, list[dict]] = {}

        def fixture(season, round_no, when, home, away, score):
            # Clear of the hand-made league-seasons' fixture ids.
            fid = 100_000 + sum(len(rows) for rows in by_season.values()) + 1
            by_season.setdefault(season, []).append(
                {
                    "fixture_id": fid,
                    "date": when,
                    "status_short": "FT" if score else "NS",
                    "league_name": "Premier League",
                    "league_round": f"Regular Season - {round_no}",
                    "home_team_id": home,
                    "home_team_name": self.TEAM_NAMES[home - 1],
                    "away_team_id": away,
                    "away_team_name": self.TEAM_NAMES[away - 1],
                    "goals_home": score[0] if score else None,
                    "goals_away": score[1] if score else None,
                }
            )

        for r, pairs in enumerate(rounds, start=1):
            when = now + timedelta(weeks=r - played - 1)
            for home, away in pairs:
                score = ((home + r) % 4, (away * 2 + r) % 3) if r <= played else None
                fixture(2025, r, when, home, away, score)
        rival = next(b if a == 1 else a for a, b in rounds[played] if 1 in (a, b))
        for year in range(2017, 2025):
            when = now.replace(year=year) - timedelta(days=60)
            fixture(year, 1, when, 1, rival, (year % 3, 1))
        tmp = Path(tempfile.mkdtemp())
        type(self).addClassCleanup(shutil.rmtree, tmp, ignore_errors=True)
        pages: dict[tuple[int, int], dict] = {(39, year): api_page(39, year, rows) for year, rows in by_season.items()}
        # The hand-made league-seasons with golden files, except the one this seed replaces.
        for path in sorted(MARTS_FIXTURES.glob("*.json")):
            page = json.loads(path.read_text())
            pages.setdefault((int(page["parameters"]["league"]), int(page["parameters"]["season"])), page)
        publish_pages(tmp, pages, serving_conninfo(), run_id="e2e", lists=FIXED_LISTS)


@tag("e2e")
@unittest.skipUnless(E2E_ENABLED, "browser tests: set E2E=1 (see make test-e2e)")
@override_settings(UPTIME_KUMA_URL="", TASK_WORKER=False)
class BrowserSmokeTests(BrowserTestCase):
    """The pages load cleanly and the interactive pieces work."""

    # --- Public pages -----------------------------------------------------------

    def test_football_page_does_not_jump_while_it_loads(self) -> None:
        """What the script draws must fit the space the page kept for it, on a phone and a desktop."""
        self._seed_season()
        # A part-played season, a finished one (which has one key figure fewer) and one with no games.
        seasons = ((39, 2025), (GOLDEN_LEAGUE, GOLDEN_SEASON), (39, 1999))
        for (league, season), (width, height) in itertools.product(seasons, ((390, 844), (1280, 900))):
            with self.subTest(league=league, season=season, width=width):
                page = self._new_page(self._new_context(viewport={"width": width, "height": height}))
                self.addCleanup(page.context.close)
                # Hold the script back until the page has been painted without it, as on a slow connection.
                page.route("**/season/main*.js", _after_a_pause)
                page.add_init_script(
                    "window.shift = 0; new PerformanceObserver(list => {"
                    " for (const entry of list.getEntries()) window.shift += entry.value;"
                    "}).observe({type: 'layout-shift', buffered: true});"
                )
                page.goto(self.url(f"/data?league={league}&season={season}"), wait_until="networkidle")
                page.wait_for_timeout(200)
                self.assertLess(page.evaluate("window.shift"), 0.05)  # over 0.1 is poor, says Google

    def test_public_pages_load_without_errors(self) -> None:
        for path in ("/", "/about", "/data", "/data/how-it-works", "/learning/login/"):
            with self.subTest(path=path):
                response = self.page.goto(self.url(path))
                self.assertEqual(response.status, 200)
                self.page.wait_for_load_state("networkidle")
        self.assertNoBrowserErrors()

    def test_theme_toggle_switches_and_persists(self) -> None:
        page = self.page
        page.goto(self.url("/"))
        page.get_by_role("button", name="Dark mode").click()
        self.assertEqual(page.locator("html").get_attribute("data-theme"), "dark")
        page.reload()
        self.assertEqual(page.locator("html").get_attribute("data-theme"), "dark")
        page.get_by_role("button", name="Light mode").click()
        self.assertEqual(page.locator("html").get_attribute("data-theme"), "light")
        self.assertNoBrowserErrors()

    def test_services_menu_opens_and_closes(self) -> None:
        page = self.page
        page.goto(self.url("/about"))
        menu = page.locator("#services-menu")
        page.get_by_role("button", name="Services").click()
        menu.get_by_role("link", name="Jellyfin").wait_for()
        self.assertTrue(menu.is_visible())
        page.keyboard.press("Escape")
        menu.wait_for(state="hidden")
        self.assertNoBrowserErrors()

    def test_mobile_navbar_toggles_without_horizontal_overflow(self) -> None:
        context = self._new_context(viewport={"width": 375, "height": 812}, is_mobile=True)
        page = self._new_page(context)
        try:
            page.goto(self.url("/"))
            nav = page.locator("#navbarNav")
            self.assertFalse(nav.is_visible())
            page.get_by_role("button", name="Toggle navigation").click()
            nav.get_by_role("link", name="Data").wait_for()
            overflow = page.evaluate("document.documentElement.scrollWidth > window.innerWidth")
            self.assertFalse(overflow, "page scrolls sideways at 375px")
        finally:
            context.close()
        self.assertNoBrowserErrors()

    def test_the_owner_signs_in_from_a_football_page_and_out_again(self) -> None:
        self._seed_season()
        password = "s3cret-pass"  # pragma: allowlist secret  # nosec B105
        get_user_model().objects.create_user("owner", password=password, is_staff=True)
        address = self.url("/data?league=39&season=2025")
        page = self.page
        page.goto(address)
        page.get_by_role("link", name="Owner sign-in").click()
        page.get_by_label("Username").fill("owner")
        page.get_by_label("Password").fill(password)
        page.get_by_role("button", name="Log in").click()
        expect(page).to_have_url(address)
        expect(page.get_by_role("button", name="Refresh pipeline")).to_be_visible()
        page.get_by_role("button", name="account menu").click()
        page.get_by_role("button", name="Sign out").click()
        expect(page).to_have_url(self.url("/"))
        expect(page.get_by_role("link", name="Owner sign-in")).to_be_visible()
        self.assertNoBrowserErrors()

    def _change_season_on_screen(self) -> str:
        """Pick another season with the page's own control; the path and query the address bar then shows."""
        self._seed_season()
        self.page.goto(self.url("/data?league=39&season=2025"))
        with self.page.expect_response(lambda r: "/data/api/season?" in r.url):
            self.page.select_option("#fd-season", "2024")
        expect(self.page).to_have_url(self.url("/data?league=39&season=2024"))
        return "/data?league=39&season=2024"

    def test_signing_in_returns_to_the_season_on_screen(self) -> None:
        password = "s3cret-pass"  # pragma: allowlist secret  # nosec B105
        get_user_model().objects.create_user("owner", password=password, is_staff=True)
        chosen = self._change_season_on_screen()
        page = self.page
        page.get_by_role("link", name="Owner sign-in").click()
        page.get_by_label("Username").fill("owner")
        page.get_by_label("Password").fill(password)
        page.get_by_role("button", name="Log in").click()
        expect(page).to_have_url(self.url(chosen))
        self.assertNoBrowserErrors()

    def test_the_sign_in_link_follows_the_address_however_it_is_used(self) -> None:
        chosen = self._change_season_on_screen()
        link = self.page.get_by_role("link", name="Owner sign-in")

        def next_of(address: str | None) -> list[str]:
            return parse_qs(urlsplit(address or "").query)["next"]

        with self.subTest("open in a new tab, from the right-click menu"):
            link.click(button="right")
            self.assertEqual(next_of(link.get_attribute("href")), [chosen])
        with self.subTest("middle click"):
            self.page.goto(self.url("/data?league=39&season=2025"))
            self.page.evaluate("path => history.replaceState(null, '', path)", chosen)
            with self.context.expect_page() as opened:
                link.click(button="middle")
            opened.value.wait_for_load_state()
            self.assertEqual(next_of(opened.value.url), [chosen])
        with self.subTest("keyboard"):
            self.page.goto(self.url("/data?league=39&season=2025"))
            self.page.evaluate("path => history.replaceState(null, '', path)", chosen)
            link.focus()
            self.assertEqual(next_of(link.get_attribute("href")), [chosen])
            self.page.keyboard.press("Enter")
            self.page.wait_for_url("**/admin/login/**")
            self.assertEqual(next_of(self.page.url), [chosen])
        self.assertNoBrowserErrors()

    def test_the_homepage_cards_leave_no_gap(self) -> None:
        for width in (1280, 390, 320):
            with self.subTest(width=width):
                context = self._new_context(viewport={"width": width, "height": 900})
                self.addCleanup(context.close)
                page = self._new_page(context)
                page.goto(self.url("/"))
                # The teaser changes the football card's height when it arrives.
                expect(page.locator(".leaders--skeleton")).to_have_count(0)
                # All in one go, in layout pixels, which the hover and reveal effects don't move.
                grid, football, about, secret = page.evaluate(
                    """() => [".bento", ".bento-card--football", ".bento-card--about", ".bento-card--secret"]
                        .map((selector) => document.querySelector(selector))
                        .map((el) => ({x: el.offsetLeft, y: el.offsetTop, w: el.offsetWidth, h: el.offsetHeight}))"""
                )
                self.assertEqual(page.locator(".bento > *").count(), 3)
                self.assertEqual(football["w"], grid["w"])
                row_gap = about["y"] - (football["y"] + football["h"])
                if width == 1280:
                    self.assertEqual((about["w"], about["h"], about["y"]), (secret["w"], secret["h"], secret["y"]))
                    self.assertEqual(about["x"], football["x"])
                    self.assertEqual(secret["x"] + secret["w"], football["x"] + football["w"])
                    self.assertAlmostEqual(secret["x"] - (about["x"] + about["w"]), row_gap, delta=1)
                else:
                    self.assertEqual((about["w"], secret["w"]), (grid["w"], grid["w"]))
                    self.assertAlmostEqual(secret["y"] - (about["y"] + about["h"]), row_gap, delta=1)
                self.assertFalse(
                    page.evaluate("document.documentElement.scrollWidth > window.innerWidth"), "scrolls sideways"
                )
        self.assertNoBrowserErrors()

    def test_learning_requires_sign_in(self) -> None:
        self.page.goto(self.url("/learning/"))
        self.assertIn("/learning/login/", self.page.url)
        self.assertNoBrowserErrors()

    def _results_layout(self, width: int) -> dict[str, float]:
        context = self._new_context(viewport={"width": width, "height": 900})
        self.addCleanup(context.close)
        page = self._new_page(context)
        page.goto(self.url("/data?league=39&season=2025&view=team&team=1"))
        expect(page.locator("#fd-h2h-body .fd-h2h-fixture")).to_have_count(8)
        box: dict[str, float] = page.evaluate(
            """() => {
                const [left, right] = document.querySelectorAll("#fd-team-body .fd-team-col");
                const list = left.lastElementChild;
                return {
                    rows: list.querySelectorAll("li").length,
                    listBottom: list.getBoundingClientRect().bottom,
                    leftBottom: left.getBoundingClientRect().bottom,
                    rightBottom: right.getBoundingClientRect().bottom,
                    height: list.clientHeight,
                    scrollHeight: list.scrollHeight,
                };
            }"""
        )
        return box

    # --- The season drawn from the marts (data/serving_payload.py) ---------------

    def _golden_page(self, *, view: str = "", team: int | None = None, hold_tables: bool = False):
        """The golden league-season's page, after the table prefetch has landed (or held, unanswered)."""
        self._seed_season()
        query = f"/data?league={GOLDEN_LEAGUE}&season={GOLDEN_SEASON}"
        query += f"&view={view}" if view else ""
        query += f"&team={team}" if team else ""
        held: list = []
        if hold_tables:
            self.page.route("**/data/api/season/tables?*", held.append)
            self.page.goto(self.url(query))
            expect(self.page.locator("#fd-table tbody tr")).to_have_count(20)
            return held
        with self.page.expect_response(lambda r: "/data/api/season/tables" in r.url):
            self.page.goto(self.url(query))
        return held

    def _table_rows(self) -> list[tuple[int, int, str]]:
        """The league table as shown: (team, points, form letters) per row, top to bottom."""
        rows: list[tuple[int, int, str]] = [
            tuple(row)
            for row in self.page.evaluate(
                """() => [...document.querySelectorAll("#fd-table tbody tr")].map((tr) => [
                    Number(tr.dataset.team),
                    Number(tr.querySelector(".fd-col-pts strong").textContent),
                    [...tr.querySelectorAll(".fd-col-form .fd-pill")].map((p) => p.textContent).join(""),
                ])"""
            )
        ]
        return rows

    def _expected_rows(self, view: str, k: int) -> list[tuple[int, int, str]]:
        """The golden table: form letters from the full-time score, or the half-time score in the ht view."""
        golden = _golden_season()
        matches = golden["season_payload"]["matches"]

        def letter(m: dict, team: int) -> str:
            hg, ag = (m["hth"], m["hta"]) if view == "ht" else (m["hg"], m["ag"])
            mine, theirs = (hg, ag) if m["home"] == team else (ag, hg)
            return "W" if mine > theirs else "D" if mine == theirs else "L"

        return [
            (team, pts, "".join(letter(matches[i], team) for i in form))
            for team, _p, _w, _d, _l, _gf, _ga, pts, form in golden["season_tables"][view][k]
        ]

    def test_every_table_view_shows_its_rows_after_the_prefetch(self) -> None:
        self._golden_page()
        last = len(_golden_season()["season_payload"]["snapshots"]) - 1
        self.assertEqual(self._table_rows(), self._expected_rows("overall", last))
        for view in ("home", "away", "form", "ht", "overall"):
            with self.subTest(view=view):
                self.page.locator(f"[data-table-view={view}]").click()
                expect(self.page.locator(f"[data-table-view={view}]")).to_have_attribute("aria-pressed", "true")
                self.assertEqual(self._table_rows(), self._expected_rows(view, last))
        self.assertNoBrowserErrors()

    def test_the_scrubber_steps_through_every_matchweek(self) -> None:
        self._golden_page()
        snapshots = _golden_season()["season_payload"]["snapshots"]
        scrub = self.page.locator("#fd-scrub")
        scrub.focus()
        for k in range(len(snapshots) - 1, -1, -1):
            with self.subTest(k=k):
                if k < len(snapshots) - 1:
                    self.page.keyboard.press("ArrowLeft")
                self.assertEqual(scrub.input_value(), str(k))
                label = "Kick-off" if k == 0 else snapshots[k][0] + (" · latest" if k == len(snapshots) - 1 else "")
                expect(self.page.locator("#fd-mw")).to_have_text(label)
                self.assertEqual(self._table_rows(), self._expected_rows("overall", k))
        self.assertNoBrowserErrors()

    def test_a_view_opened_before_the_prefetch_lands_draws_when_it_does(self) -> None:
        held = self._golden_page(hold_tables=True)
        self.assertEqual(len(held), 1, "the page asks for the tables once, right after its first render")
        last = len(_golden_season()["season_payload"]["snapshots"]) - 1
        self.page.locator("[data-table-view=home]").click()
        self.page.locator("#fd-scrub").focus()
        self.page.keyboard.press("ArrowLeft")
        # Until the tables land, the table keeps what it shows.
        self.assertEqual(self._table_rows(), self._expected_rows("overall", last))
        held[0].continue_()
        expect(self.page.locator("#fd-table tbody tr").first).to_have_attribute(
            "data-team", str(self._expected_rows("home", last - 1)[0][0])
        )
        self.assertEqual(self._table_rows(), self._expected_rows("home", last - 1))
        self.assertEqual(len(held), 1)
        self.assertNoBrowserErrors()

    def test_a_season_switch_in_another_view_fetches_its_tables_once(self) -> None:
        self._golden_page()
        asked: list[str] = []

        def note(request) -> None:
            if "/data/api/season/tables" in request.url:
                asked.append(request.url)

        self.page.on("request", note)
        self.page.locator("[data-table-view=home]").click()
        with self.page.expect_response(lambda r: "/data/api/season/tables" in r.url):
            self.page.select_option("#fd-league", "39")  # Premier League 2024: one meeting of teams 1 and 7
        expect(self.page.locator("#fd-league-name")).to_have_text("Premier League")
        expect(self.page.locator("#fd-table tbody tr")).to_have_count(2)
        expect(self.page.locator("[data-table-view=home]")).to_have_attribute("aria-pressed", "true")
        self.page.wait_for_timeout(300)  # time for a second request, if one were coming
        self.assertEqual(len(asked), 1, asked)
        self.assertIn("league=39&season=2024", asked[0])
        self.assertNoBrowserErrors()

    def test_season_labels_follow_the_selected_league_calendar(self) -> None:
        from data.models import League

        self._seed_season()
        League.objects.filter(id=GOLDEN_LEAGUE).update(calendar=League.Calendar.CALENDAR)
        self._golden_page()
        option = self.page.locator(f"#fd-season option[value='{GOLDEN_SEASON}']")
        expect(option).to_have_text(str(GOLDEN_SEASON))
        expect(self.page.locator("#fd-season-label")).to_have_text(str(GOLDEN_SEASON))
        with self.page.expect_response(lambda r: "/data/api/season?" in r.url):
            self.page.select_option("#fd-league", "39")
        expect(option).to_have_text("2024/25")
        expect(self.page.locator("#fd-season-label")).to_have_text("2024/25")
        self.assertNoBrowserErrors()

    def test_tables_that_cannot_load_leave_the_overall_table_and_say_so(self) -> None:
        self._seed_season()
        self.page.route("**/data/api/season/tables?*", lambda route: route.fulfill(status=503, body=""))
        self.page.goto(self.url(f"/data?league={GOLDEN_LEAGUE}&season={GOLDEN_SEASON}"))
        last = len(_golden_season()["season_payload"]["snapshots"]) - 1
        expected = self._expected_rows("overall", last)
        expect(self.page.locator("#fd-table tbody tr")).to_have_count(20)
        self.page.locator("[data-table-view=home]").click()
        expect(self.page.locator(".toast")).to_contain_text("Couldn't load the earlier tables")
        expect(self.page.locator("[data-table-view=overall]")).to_have_attribute("aria-pressed", "true")
        self.assertEqual(self._table_rows(), expected)
        expect(self.page.locator("#fd-mw")).to_contain_text("latest")
        # The browser reports the failed responses itself; the page adds no error of its own.
        self.assertEqual([e for e in self.errors if "503" not in e], [], "browser console errors")

    def test_records_show_the_golden_values(self) -> None:
        self._golden_page()
        payload = _golden_season()["season_payload"]
        teams = {t["id"]: t for t in payload["teams"]}
        shown = self.page.evaluate(
            """() => [...document.querySelectorAll("#fd-records li")].map((li) => ({
                label: li.querySelector(".fd-record-label").textContent,
                teams: [...li.querySelectorAll(".fd-team-link")].map((b) => b.textContent),
                score: li.querySelector(".fd-record-score")?.textContent ?? null,
                value: li.querySelector(".fd-record-value").textContent,
            }))"""
        )
        expected = []
        for record, m, team, value in payload["records"]:
            label, note = RECORD_WORDS[record](value)
            if m is None:
                expected.append({"label": label, "teams": [teams[team]["name"]], "score": None, "value": note})
            else:
                match = payload["matches"][m]
                expected.append(
                    {
                        "label": label,
                        "teams": [teams[match["home"]]["short"], teams[match["away"]]["short"]],
                        "score": f"{match['hg']}–{match['ag']}",
                        "value": note,
                    }
                )
        # A match record's value also carries the date after its note.
        for row in shown:
            if row["score"] is not None:
                row["value"] = row["value"].rsplit(" · ", 1)[0] if " · " in row["value"] else None
        self.assertEqual(shown, expected)
        self.assertNoBrowserErrors()

    def test_streak_labels_show_the_golden_values(self) -> None:
        payload = _golden_season()["season_payload"]
        # One team for each kind of streak in the season.
        by_kind: dict[str, list] = {}
        for row in payload["team_stats"]:
            by_kind.setdefault(row[12], row)
        self.assertEqual(sorted(by_kind), ["last_result", "lost_run", "unbeaten", "winless", "won_run"])
        self._golden_page(view="team", team=payload["teams"][0]["id"])
        for kind, row in sorted(by_kind.items()):
            with self.subTest(kind=kind):
                self.page.select_option("#fd-team-select", str(row[0]))
                tone, text = STREAK_WORDS[kind](row[13], row[14])
                streak = self.page.locator("#fd-team-body .fd-streak")
                expect(streak).to_have_text(text)
                expect(streak).to_have_class(f"fd-streak fd-streak--{tone}")
        self.assertNoBrowserErrors()

    def test_the_game_state_panels_show_the_golden_values(self) -> None:
        payload = _golden_season()["season_payload"]
        state = payload["game_state"]
        team_row = state["teams"][0]
        self._golden_page(view="team", team=team_row[0])
        games, won, drew, lost, _level, first, second = state["league"]
        comebacks = sum(row[10] for row in state["teams"])  # behind_w
        values = self.page.locator("#fd-gamestate .fd-gs-value").all_text_contents()
        self.assertEqual(
            values, [_pct(won, won + drew + lost), str(comebacks), _pct(second, first + second)], "league panel"
        )
        notes = self.page.locator("#fd-team-body .fd-gs-row-note").all_text_contents()
        expected = []
        for start in (2, 6, 10):  # lead, level, behind: W, D, L, n
            w, d, l, n = team_row[start : start + 4]  # noqa: E741
            expected.append(f"{w}W {d}D {l}L" if n else "Never")
        self.assertEqual(notes, expected, "team panel")
        for1, for2, against1, against2 = team_row[16:20]
        expect(self.page.locator("#fd-team-body .fd-gs-halves")).to_have_text(
            f"Scored {for1} before the break, {for2} after" + f"Conceded {against1} before the break, {against2} after"
        )
        self.assertNoBrowserErrors()

    def test_the_seeded_season_draws_its_table_team_and_records(self) -> None:
        """The page draws from the payload alone: no season-facts script is loaded."""
        self._seed_season()
        self.page.goto(self.url("/data?league=39&season=2025&view=team&team=1"))
        expect(self.page.locator("#fd-table tbody tr")).to_have_count(16)
        expect(self.page.locator("#fd-records li")).to_have_count(10)
        expect(self.page.locator("#fd-team-body .fd-streak")).to_have_count(1)
        self.assertEqual(self.page.evaluate("typeof window.SeasonFacts"), "undefined")
        self.assertNoBrowserErrors()

    def test_every_hand_made_league_season_loads_without_errors(self) -> None:
        """Each fixture league-season with a golden file (tests/fixtures/marts) draws its page cleanly."""
        self._seed_season()
        for path in sorted((MARTS_FIXTURES / "golden").glob("season_*.json")):
            _, league, year = path.stem.split("_")
            with self.subTest(league=league, season=year):
                response = self.page.goto(self.url(f"/data?league={league}&season={year}"))
                self.assertEqual(response.status, 200)
                self.page.wait_for_load_state("networkidle")
                self.assertNoBrowserErrors()

    def test_a_season_with_no_games_played_draws_its_start_table(self) -> None:
        """Every July: all fixtures NS (all_upcoming.json, league 981). The Start table lists every team
        on 0 points with no form, and the page picks a first team from it."""
        self._seed_season()
        teams = json.loads((MARTS_FIXTURES / "golden" / "season_981_2025.json").read_text())["season_payload"]["teams"]
        with self.page.expect_response(lambda r: "/data/api/season/tables" in r.url):
            self.page.goto(self.url("/data?league=981&season=2025"))
        expect(self.page.locator("#fd-table tbody tr")).to_have_count(len(teams))
        self.assertEqual(sorted(self._table_rows()), sorted((t["id"], 0, "") for t in teams))
        self.assertEqual(self.page.locator("#fd-scrub").input_value(), "0")
        self.page.locator("[data-table-view=home]").click()
        expect(self.page.locator("#fd-table tbody tr")).to_have_count(len(teams))
        self.assertNoBrowserErrors()

    def test_team_results_fill_the_column_beside_the_fixtures(self) -> None:
        self._seed_season()
        box = self._results_layout(1280)
        self.assertEqual(box["rows"], 24)
        # Down to the bottom of the head-to-head panel beside it: no blank space below.
        self.assertAlmostEqual(box["listBottom"], box["rightBottom"], delta=1)
        self.assertGreater(box["height"], 290)
        # Still scrolls when there are more results than room.
        self.assertGreater(box["scrollHeight"], box["height"])
        self.assertNoBrowserErrors()

    def test_team_results_keep_a_short_scroll_box_in_one_column(self) -> None:
        self._seed_season()
        box = self._results_layout(800)
        self.assertLessEqual(box["height"], 290)
        self.assertGreater(box["scrollHeight"], box["height"])
        self.assertNoBrowserErrors()

    def test_a_line_joins_each_name_in_the_season_race_to_its_marker(self) -> None:
        """Early in a season the names need more room than the lines, so a name can't be beside its own."""
        self._seed_season()
        for width in (1280, 390):
            with self.subTest(width=width):
                context = self._new_context(viewport={"width": width, "height": 900})
                self.addCleanup(context.close)
                page = self._new_page(context)
                page.goto(self.url("/data?league=39&season=2025"))
                expect(page.locator(".fd-race-end")).to_have_count(16)
                page.locator("#fd-scrub").fill("1")
                ends = page.evaluate(
                    """() => [...document.querySelectorAll(".fd-race-end")].map((end) => {
                        const name = end.querySelector("text"), lead = end.querySelector(".fd-race-lead");
                        const [, startY, endX, endY] = lead.getAttribute("d").match(/-?[\\d.]+/g).map(Number);
                        return {marker: end.transform.baseVal[0].matrix.f, name: Number(name.getAttribute("y")),
                                starts: startY, ends: endY, gap: Number(name.getAttribute("x")) - endX};
                    })"""
                )
                for end in ends:
                    self.assertAlmostEqual(end["starts"], 0, places=1)
                    self.assertAlmostEqual(end["ends"], end["name"] - 4, places=1)
                    self.assertTrue(0 < end["gap"] < 6, end)
                by_name = sorted(ends, key=lambda end: end["marker"] + end["name"])
                markers = [end["marker"] for end in by_name]
                self.assertEqual(markers, sorted(markers))  # so the lines never cross
        self.assertNoBrowserErrors()

    def test_season_race_axis_ends_at_the_last_matchweek_played(self) -> None:
        self._seed_season()
        for width in (1280, 412):
            with self.subTest(width=width):
                context = self._new_context(viewport={"width": width, "height": 900})
                self.addCleanup(context.close)
                page = self._new_page(context)
                page.goto(self.url("/data?league=39&season=2025"))
                expect(page.locator(".fd-race-end")).to_have_count(16)
                axis = page.evaluate(
                    """() => {
                        const ticks = [...document.querySelectorAll(".fd-race-grid text[text-anchor=middle]")];
                        const last = ticks[ticks.length - 1];
                        const end = document.querySelector(".fd-race-end").transform.baseVal[0].matrix.e;
                        const title = document.querySelector(".fd-race-grid .fd-axis-title").getBBox();
                        return {
                            last: Number(last.textContent),
                            lastX: Number(last.getAttribute("x")),
                            endX: end,
                            gap: ticks[0].getBBox().x - (title.x + title.width),
                        };
                    }"""
                )
                # 24 of 30 rounds played: the axis stops at 24, where the lines end.
                self.assertEqual(axis["last"], 24)
                self.assertAlmostEqual(axis["endX"], axis["lastX"], delta=1)
                self.assertGreater(axis["gap"], 0, "the first matchweek label overlaps the axis title")
        self.assertNoBrowserErrors()

    def test_league_table_fits_a_phone_without_overlap(self) -> None:
        self._seed_season()
        for width in (360, 390, 412):
            with self.subTest(width=width):
                context = self._new_context(viewport={"width": width, "height": 800})
                self.addCleanup(context.close)
                page = self._new_page(context)
                page.goto(self.url("/data?league=39&season=2025"))
                table = page.locator("#fd-table")
                expect(table.locator("tbody tr")).to_have_count(16)
                expect(page.locator(".fd-proj-table tbody tr")).to_have_count(16)
                fit = page.evaluate(
                    """() => {
                        const shown = (e) => {
                            const style = getComputedStyle(e);
                            return style.display !== "none" && style.position !== "absolute";
                        };
                        // The crest and name in each team cell, and every heading, stay inside their cell.
                        const cells = document.querySelectorAll(
                            "#fd-table tbody .fd-col-team, .fd-proj-table tbody .fd-col-team",
                        );
                        const spills = [...cells]
                            .filter((cell) => {
                                const edge = cell.getBoundingClientRect().right + 0.5;
                                return [...cell.querySelectorAll(".fd-team-link > *")]
                                    .filter(shown)
                                    .some((part) => part.getBoundingClientRect().right > edge);
                            })
                            .map((cell) => cell.textContent);
                        const headers = [...document.querySelectorAll("#fd-table thead th, .fd-proj-table thead th")]
                            .filter((th) => shown(th) && th.scrollWidth > th.clientWidth + 1)
                            .map((th) => th.textContent.trim());
                        const wrap = document.getElementById("fd-table").parentElement;
                        return { spills, headers, scrollWidth: wrap.scrollWidth, clientWidth: wrap.clientWidth };
                    }"""
                )
                self.assertEqual(fit["spills"], [], "team names spill into the next column")
                self.assertEqual(fit["headers"], [], "column headings run into the next column")
                # The league table fits; the projection table, with more columns, scrolls.
                self.assertLessEqual(fit["scrollWidth"], fit["clientWidth"], "the league table scrolls sideways")
                # Screen readers still get the full name.
                expect(table.get_by_role("button", name="Wolverhampton Wanderers", exact=True)).to_have_count(1)
        self.assertNoBrowserErrors()

    # --- Learning vault (signed in) --------------------------------------------

    def _create_folder(self, name: str) -> None:
        page = self.page
        page.goto(self.url("/learning/"))
        page.locator("[popovertarget=add-menu]").click()
        page.get_by_role("button", name="New folder").click()
        # Opening a dialog focuses its first field, so typing goes straight in.
        expect(page.locator("#newFolderModal input[name=name]")).to_be_focused()
        page.keyboard.type(name)
        page.keyboard.press("Enter")
        page.get_by_role("link", name=name).first.wait_for()

    def _create_note(self, title: str, body: str) -> None:
        page = self.page
        page.locator("[popovertarget=add-menu]").click()
        page.get_by_role("button", name="New note").click()
        expect(page.locator("#note-title")).to_be_focused()
        page.keyboard.type(title)
        page.keyboard.press("Enter")
        page.wait_for_url("**/edit/")
        page.locator("#note-editor").fill(body)
        page.get_by_role("button", name="Save").click()
        page.wait_for_url(lambda url: not url.endswith("/edit/"))

    def test_vault_dialogs_menus_and_shortcuts(self) -> None:
        self.sign_in()
        page = self.page
        self._create_folder("Smoke folder")
        page.get_by_role("link", name="Smoke folder").first.click()

        # Escape closes a dialog without submitting it.
        page.locator("[popovertarget=add-menu]").click()
        page.get_by_role("button", name="New note").click()
        dialog = page.locator("#newNoteModal")
        dialog.wait_for()
        page.keyboard.press("Escape")
        dialog.wait_for(state="hidden")

        # "?" opens the keyboard shortcuts dialog.
        page.locator("body").click(position={"x": 5, "y": 300})
        page.keyboard.press("?")
        page.locator("#shortcutsModal").wait_for()
        page.keyboard.press("Escape")
        page.locator("#shortcutsModal").wait_for(state="hidden")
        self.assertNoBrowserErrors()

    def test_note_wikilinks_metadata_and_delete_confirm(self) -> None:
        self.sign_in()
        page = self.page
        self._create_folder("Reading list")
        page.get_by_role("link", name="Reading list").first.click()
        self._create_note("Target", "# Target\n\nThe linked note's preview text.")
        page.get_by_role("link", name="Reading list").first.click()
        self._create_note("Source", "# Source\n\nSee [[Target]] for details.")

        # Hovering a wikilink shows its preview card.
        page.locator("a.wikilink", has_text="Target").hover()
        preview = page.locator(".wikilink-preview")
        preview.wait_for()
        self.assertIn("preview text", preview.inner_text())

        # The metadata dialog saves over HTMX and closes itself on success.
        page.get_by_role("button", name="Metadata").click()
        meta = page.locator("#metaModal")
        meta.wait_for()
        meta.locator("[name=topic]").fill("Testing")
        with page.expect_response(lambda r: "/meta/" in r.url and r.request.method == "POST") as saved:
            meta.locator("button[type=submit]").click()
        self.assertTrue(saved.value.ok)
        meta.wait_for(state="hidden")

        # Delete asks first; dismissing keeps the note.
        source_url = page.url
        asked: list[str] = []

        def dismiss(dialog) -> None:
            asked.append(dialog.message)
            dialog.dismiss()

        page.once("dialog", dismiss)
        page.locator("form[action$='/delete/'] button[type=submit]").click()
        page.wait_for_timeout(300)
        self.assertEqual(asked, ["Delete this document?"])
        self.assertEqual(page.url, source_url)
        self.assertNoBrowserErrors()

    def test_a_refused_zip_import_shows_the_name_of_the_file_as_text(self) -> None:
        from learning.models import LearningDirectory

        folder = LearningDirectory.objects.create(owner=self.sign_in(), name="Imports", slug="imports")
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, "w") as zf:
            zf.writestr("<b>one<b>\x01two.md", "# One")
        page = self.page
        page.goto(self.url(f"/learning/d/{folder.id}/"))
        page.locator("[popovertarget=add-menu]").click()
        page.get_by_role("button", name="Import zip").click()
        page.locator("#import-zip-input").set_input_files(
            {"name": "notes.zip", "mimeType": "application/zip", "buffer": archive.getvalue()}
        )
        page.locator("#import-zip-submit").click()
        # Both the message that pops up and the line in the list of uploads.
        for place in (".toast-body", ".learning-upload-item-status"):
            expect(page.locator(place)).to_contain_text('The file "<b>one<b>?two.md" in the zip was refused')
            expect(page.locator(f"{place} b")).to_have_count(0)
        # The browser reports the refusal itself; the page adds no error of its own.
        self.assertEqual([e for e in self.errors if "400" not in e], [], "browser console errors")

    # --- PDF viewer (pdf.js) ------------------------------------------------------

    def _pdf_halves(self, expected: dict[str, str]) -> None:
        """Wait for the PDF canvas to show the expected colour in its left and right halves."""
        sample = """() => {
            const canvas = document.querySelector("#pdf-viewer canvas");
            if (!canvas || !canvas.width) return null;
            const ctx = canvas.getContext("2d");
            const name = ([r, g, b]) =>
                r > 200 && g < 80 && b < 80 ? "red"
                : r < 80 && g > 120 && b < 80 ? "green"
                : r < 80 && g < 80 && b > 200 ? "blue"
                : r > 230 && g > 230 && b > 230 ? "white"
                : `rgb(${r}, ${g}, ${b})`;
            const at = (x) => name(ctx.getImageData(Math.floor(x), Math.floor(canvas.height / 2), 1, 1).data);
            return { left: at(canvas.width / 4), right: at((canvas.width * 3) / 4) };
        }"""
        halves = None
        for _ in range(50):
            halves = self.page.evaluate(sample)
            if halves == expected:
                break
            self.page.wait_for_timeout(100)
        self.assertEqual(halves, expected)

    def test_pdf_viewer_draws_pages_and_decodes_jpeg2000_images(self) -> None:
        from io import BytesIO
        from uuid import uuid4

        from learning.models import LearningDirectory, LearningDocument
        from learning.storage import save_file

        user = self.sign_in()
        folder = LearningDirectory.objects.create(owner=user, name="PDFs")
        doc_id = uuid4()
        pdf = _smoke_pdf()
        LearningDocument.objects.create(
            id=doc_id,
            owner=user,
            directory=folder,
            title="Smoke PDF",
            original_filename="smoke.pdf",
            content_type=LearningDocument.ContentType.PDF,
            storage_key=save_file(user.id, str(folder.id), str(doc_id), "smoke.pdf", BytesIO(pdf)),
            size_bytes=len(pdf),
        )

        page = self.page
        page.goto(self.url(f"/learning/doc/{doc_id}/"))
        expect(page.locator("#pdf-page-count")).to_have_text("/ 2")
        # Page 1: a vector rectangle, and a JPEG 2000 image that needs pdf.js's OpenJPEG decoder.
        self._pdf_halves({"left": "red", "right": "green"})
        page.locator("#pdf-next").click()
        expect(page.locator("#pdf-page-input")).to_have_value("2")
        self._pdf_halves({"left": "blue", "right": "blue"})
        self.assertNoBrowserErrors()


def _golden_season() -> dict:
    """The golden league-season's season payload and season tables, as the site serves them."""
    golden: dict = json.loads((MARTS_FIXTURES / "golden" / f"season_{GOLDEN_LEAGUE}_{GOLDEN_SEASON}.json").read_text())
    return golden


def _pct(part: int, whole: int) -> str:
    """The page's percentage: Math.round(part / whole * 100), halves rounded up."""
    return f"{math.floor(part / whole * 100 + 0.5)}%" if whole else "–"


def _num(value: float) -> str:
    """A whole number as JavaScript prints it (7.0 is "7")."""
    return str(int(value)) if float(value).is_integer() else str(value)


# Each record's label and value as the page words them.
RECORD_WORDS = {
    "biggest_win": lambda v: ("Biggest win", None),
    "goal_fest": lambda v: ("Goal-fest", f"{_num(v)} goals"),
    "longest_winning_run": lambda v: ("Longest winning run", f"{_num(v)} wins"),
    "longest_unbeaten_run": lambda v: ("Longest unbeaten run", f"{_num(v)} games"),
    "form_team": lambda v: ("Form team", f"{v:.2f} pts a game, last six"),
    "most_goals": lambda v: ("Most goals", f"{_num(v)} scored"),
    "meanest_defence": lambda v: ("Meanest defence", f"{_num(v)} conceded"),
    "most_clean_sheets": lambda v: ("Most clean sheets", f"{_num(v)} shut-outs"),
    "fortress": lambda v: ("Fortress", f"{v:.2f} pts a game at home"),
    "best_travellers": lambda v: ("Best travellers", f"{v:.2f} pts a game away"),
}

# Each streak kind's badge (tone, words), from its length and the last result.
STREAK_WORDS = {
    "won_run": lambda n, last: ("w", f"Won {n} in a row"),
    "unbeaten": lambda n, last: ("w", f"Unbeaten in {n}"),
    "lost_run": lambda n, last: ("l", f"Lost {n} in a row"),
    "winless": lambda n, last: ("l", f"Winless in {n}"),
    "last_result": lambda n, last: (
        last.lower(),
        {"W": "Won last time out", "D": "Drew last time out", "L": "Lost last time out"}[last],
    ),
}


def _smoke_pdf() -> bytes:
    """A 2-page PDF: a red rectangle beside a green JPEG 2000 image, then a blue page."""
    from io import BytesIO

    from PIL import Image

    jpx = BytesIO()
    Image.new("RGB", (16, 16), (0, 160, 0)).save(jpx, "JPEG2000", irreversible=False)
    page = b"/Type /Page /Parent 2 0 R /MediaBox [0 0 200 100]"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R 4 0 R] /Count 2 >>",
        b"<< " + page + b" /Resources << /XObject << /Im1 5 0 R >> >> /Contents 6 0 R >>",
        b"<< " + page + b" /Contents 7 0 R >>",
        _pdf_stream(b"/Type /XObject /Subtype /Image /Width 16 /Height 16 /Filter /JPXDecode", jpx.getvalue()),
        _pdf_stream(b"", b"1 0 0 rg 0 0 100 100 re f q 100 0 0 100 100 0 cm /Im1 Do Q"),
        _pdf_stream(b"", b"0 0 1 rg 0 0 200 100 re f"),
    ]
    out = bytearray(b"%PDF-1.7\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (number, body)
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, xref)
    return bytes(out)


def _pdf_stream(entries: bytes, data: bytes) -> bytes:
    return b"<< %s /Length %d >>\nstream\n%s\nendstream" % (entries, len(data), data)
