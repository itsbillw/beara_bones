"""Browser smoke tests: the pages load cleanly and the interactive pieces work.

Runs real Chromium (Playwright) against Django's live test server. Every test also
fails on any browser console error or uncaught page error, which catches broken
scripts and Content Security Policy violations.

    make test-e2e            # or: E2E=1 python manage.py test e2e
    uv run playwright install chromium   # once, to get the browser

Skipped unless E2E=1, so `make test` and the main CI job don't need a browser.
"""

from __future__ import annotations

import os
import tempfile
import unittest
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

    def sign_in(self) -> None:
        """Log a user in through Django's test client and hand the session to the browser."""
        user = get_user_model().objects.create_user("e2e", password=None)
        self.client.force_login(user)
        self.context.add_cookies(
            [{"name": "sessionid", "value": self.client.cookies["sessionid"].value, "url": self.live_server_url}]
        )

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
