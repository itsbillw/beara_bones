"""Browser smoke tests: the pages load cleanly and the interactive pieces work.

Runs real Chromium (Playwright) against Django's live test server. Every test also
fails on any browser console error or uncaught page error, which catches broken
scripts and Content Security Policy violations.

    make test-e2e            # or: E2E=1 python manage.py test e2e
    uv run playwright install chromium   # once, to get the browser

Skipped unless E2E=1, so `make test` and the main CI job don't need a browser.
"""

import os
import tempfile
import unittest
from datetime import timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import override_settings, tag
from playwright.sync_api import expect

E2E_ENABLED = os.environ.get("E2E", "").strip().lower() in {"1", "true", "yes"}

# Keep the app off the network and off real object storage while the browser drives it.
_NO_OBJECT_STORE = {
    key: ""
    for key in (
        "S3_ENDPOINT",
        "S3_ACCESS_KEY",
        "S3_SECRET_KEY",
        "MINIO_ENDPOINT",
        "MINIO_ACCESS_KEY",
        "MINIO_SECRET_KEY",
    )
}


@tag("e2e")
@unittest.skipUnless(E2E_ENABLED, "browser tests: set E2E=1 (see make test-e2e)")
@override_settings(UPTIME_KUMA_URL="", TASK_WORKER=False)
class BrowserSmokeTests(StaticLiveServerTestCase):
    """One browser for the class; a fresh page (and error log) per test."""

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

    # --- Public pages -----------------------------------------------------------

    def test_public_pages_load_without_errors(self) -> None:
        for path in ("/", "/about", "/data", "/learning/login/"):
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
            nav.get_by_role("link", name="Learning").wait_for()
            overflow = page.evaluate("document.documentElement.scrollWidth > window.innerWidth")
            self.assertFalse(overflow, "page scrolls sideways at 375px")
        finally:
            context.close()
        self.assertNoBrowserErrors()

    def test_learning_requires_sign_in(self) -> None:
        self.page.goto(self.url("/learning/"))
        self.assertIn("/learning/login/", self.page.url)
        self.assertNoBrowserErrors()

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
        Season.objects.get_or_create(api_year=2025, defaults={"display": "2025/26", "order": 0})
        if getattr(type(self), "_published", False):
            return
        self._publish_season()
        type(self)._published = True

    def _publish_season(self) -> None:
        import shutil
        from pathlib import Path

        from data.publishing import serving_conninfo
        from django.utils import timezone

        from football.testing import api_page, publish_pages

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
            fid = sum(len(rows) for rows in by_season.values()) + 1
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
        pages = {(39, year): api_page(39, year, rows) for year, rows in by_season.items()}
        publish_pages(tmp, pages, serving_conninfo(), run_id="e2e")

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

    def test_season_facts_drive_the_table_team_and_records(self) -> None:
        """season_facts.js loads before season.js, and the views built from it render."""
        self._seed_season()
        self.page.goto(self.url("/data?league=39&season=2025&view=team&team=1"))
        expect(self.page.locator("#fd-table tbody tr")).to_have_count(16)
        expect(self.page.locator("#fd-records li")).to_have_count(10)
        expect(self.page.locator("#fd-team-body .fd-streak")).to_have_count(1)
        self.assertEqual(self.page.evaluate("typeof window.SeasonFacts.tableAt"), "function")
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
