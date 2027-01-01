"""Tests of the About me page: its address, who may see it, and the switch on both About pages."""

import re
from collections.abc import Callable
from io import StringIO
from typing import Any
from unittest.mock import patch
from urllib.parse import quote

import psycopg
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission, User
from django.core.cache import cache
from django.core.management import call_command
from django.db import connection
from django.db.utils import OperationalError, ProgrammingError
from django.test import Client, TestCase, override_settings

from home import error_alerts
from home.models import AboutMe

PREVIEW = "Only you can see this page. Visitors can't until you tick 'Show this page to visitors'."
BREAK = "This page is taking a short break. Please try again in a few minutes"


def failing(error: Callable[[], Exception]) -> Any:
    """Any query at all fails with what ``error`` returns."""

    def refuse(execute: Any, sql: str, params: Any, many: bool, context: Any) -> Any:
        raise error()

    return connection.execute_wrapper(refuse)


def database_stopped() -> Any:
    def error() -> Exception:
        stopped = OperationalError("stopped")
        stopped.__cause__ = psycopg.OperationalError("stopped")  # the cause is what error_alerts looks at
        return stopped

    return failing(error)


def staff(name: str, *, may_view: bool) -> User:
    user = get_user_model().objects.create_user(name, is_staff=True)
    if may_view:
        user.user_permissions.add(Permission.objects.get(content_type__app_label="home", codename="view_aboutme"))
    return user


def _without_nonces(text: str) -> str:
    text = re.sub(r"'nonce-[^']+'", "'nonce-N'", text)
    text = re.sub(r'nonce="[^"]+"', 'nonce="N"', text)
    return re.sub(r'(name="csrfmiddlewaretoken" value=")[^"]+', r"\1N", text)


def plain(response: Any) -> str:
    """The body without what differs every time, and without its own address."""
    path = response.wsgi_request.path
    body = _without_nonces(response.content.decode())
    return body.replace(path, "PAGE").replace(quote(path, safe=""), "PAGE")


class WhoSeesItTests(TestCase):
    def setUp(self) -> None:
        call_command("seed_demo_about_me", "--force", stdout=StringIO())
        AboutMe.objects.update(shown=False)

    def assert_no_trace(self, client: Client) -> None:
        about = client.get("/about")
        self.assertEqual(about.status_code, 200)
        self.assertNotContains(about, "view-switch")
        self.assertNotContains(about, "about/me")
        self.assertNotContains(client.get("/sitemap.xml"), "about/me")

    def assert_answers_as_a_missing_page(self, client: Client) -> None:
        for method in ("get", "head", "options", "post", "put", "patch", "delete", "trace"):
            with self.subTest(method=method):
                hidden, missing = (getattr(client, method)(path) for path in ("/about/me", "/about/xx"))
                self.assertEqual((hidden.status_code, missing.status_code), (404, 404))
                self.assertEqual(
                    {name: _without_nonces(value) for name, value in hidden.headers.items()},
                    {name: _without_nonces(value) for name, value in missing.headers.items()},
                )
                self.assertEqual(sorted(hidden.cookies), sorted(missing.cookies))
                self.assertEqual(plain(hidden), plain(missing))

    def test_without_an_entry_nobody_finds_a_page(self) -> None:
        AboutMe.objects.all().delete()
        for user in (None, get_user_model().objects.create_superuser("owner")):
            with self.subTest(user=user):
                if user:
                    self.client.force_login(user)
                self.assertEqual(self.client.get("/about/me").status_code, 404)
                self.assert_no_trace(self.client)

    def test_a_hidden_page_answers_as_an_address_that_does_not_exist(self) -> None:
        self.assert_answers_as_a_missing_page(Client(enforce_csrf_checks=True))

    def test_a_hidden_page_is_missing_to_accounts_without_the_right(self) -> None:
        ordinary = get_user_model().objects.create_user("reader")
        for user in (ordinary, staff("helper", may_view=False)):
            with self.subTest(user=user.username):
                visitor = Client(enforce_csrf_checks=True)
                visitor.force_login(user)
                self.assert_answers_as_a_missing_page(visitor)
                self.assert_no_trace(visitor)

    def test_while_hidden_visitors_see_no_trace(self) -> None:
        self.assert_no_trace(self.client)

    def test_ticked_without_a_name_or_a_bold_line_it_stays_hidden(self) -> None:
        for box in ("name", "bold_line"):
            with self.subTest(box=box):
                AboutMe.objects.update(shown=True, **{"name": "Robin Sample", "bold_line": "A line", box: ""})
                self.assertEqual(self.client.get("/about/me").status_code, 404)
                self.assert_no_trace(self.client)

    def test_only_staff_with_the_right_can_preview(self) -> None:
        inactive = staff("gone", may_view=True)
        inactive.is_active = False
        inactive.save()
        not_staff = staff("viewer", may_view=True)
        not_staff.is_staff = False
        not_staff.save()
        for user, status in (
            (get_user_model().objects.create_user("reader"), 404),
            (staff("helper", may_view=False), 404),
            (inactive, 404),
            (not_staff, 404),
            (staff("editor", may_view=True), 200),
            (get_user_model().objects.create_superuser("owner"), 200),
        ):
            with self.subTest(user=user.username):
                self.client.force_login(user)
                me, about = self.client.get("/about/me"), self.client.get("/about")
                self.assertEqual(me.status_code, status)
                if status == 200:
                    self.assertContains(me, PREVIEW)
                    self.assertIn("no-store", me["Cache-Control"])
                    self.assertContains(about, "view-switch")
                else:
                    self.assertNotContains(me, PREVIEW, status_code=404)
                    self.assertNotIn("no-store", me.get("Cache-Control", ""))
                    self.assertNotContains(about, "view-switch")

    def test_a_half_written_entry_can_be_previewed(self) -> None:
        AboutMe.objects.update(name="", bold_line="")
        self.client.force_login(staff("editor", may_view=True))
        me = self.client.get("/about/me")
        self.assertContains(me, "<title>About me</title>", html=True)
        self.assertContains(me, PREVIEW)
        self.assertNotRegex(me.content.decode(), r"<h1[^>]*>\s*</h1>")

    def test_shown_everybody_gets_both_halves(self) -> None:
        AboutMe.objects.update(shown=True)
        for user in (None, get_user_model().objects.create_superuser("owner")):
            if user:
                self.client.force_login(user)
            for path in ("/about", "/about/me"):
                with self.subTest(path=path, user=user):
                    response = self.client.get(path)
                    html = response.content.decode()
                    self.assertContains(response, '<nav class="view-switch" aria-label="About">')
                    self.assertRegex(html, r'<a href="/about"[^>]*>About the site</a>')
                    self.assertRegex(html, r'<a href="/about/me"[^>]*>About me</a>')
                    self.assertEqual(html.count('aria-current="true"'), 1)
                    self.assertRegex(html, rf'<a href="{path}"\s+aria-current="true"')
                    self.assertEqual(html.count('aria-current="page"'), 1)
                    self.assertRegex(html, r'href="/about"\s+aria-current="page"')
                    self.assertNotContains(response, PREVIEW)
        self.assertContains(self.client.get("/about/me"), "Robin Sample")
        self.assertContains(self.client.get("/sitemap.xml"), "<loc>http://testserver/about/me</loc>")

    def test_a_stopped_database_takes_down_only_the_page_itself(self) -> None:
        AboutMe.objects.update(shown=True)
        with database_stopped(), self.assertLogs("home", level="ERROR") as logs:
            about, sitemap, me = (self.client.get(p) for p in ("/about", "/sitemap.xml", "/about/me"))
        self.assertEqual([r.status_code for r in (about, sitemap, me)], [200, 200, 503])
        self.assertNotContains(about, "view-switch")
        self.assertContains(sitemap, "/about</loc>")
        self.assertNotContains(sitemap, "about/me")
        self.assertContains(me, BREAK, status_code=503)
        self.assertContains(me, 'href="/about"', status_code=503)
        self.assertEqual(me["Retry-After"], "300")
        for name in ("home.views", "home.site_files"):
            self.assertTrue(any(f"ERROR:{name}:Could not" in line for line in logs.output), logs.output)

    def test_the_short_break_page_asks_the_database_nothing_for_somebody_signed_in(self) -> None:
        self.client.force_login(get_user_model().objects.create_superuser("owner"))
        with database_stopped(), self.assertLogs("home.views", level="ERROR"):
            self.assertContains(self.client.get("/about/me"), BREAK, status_code=503)

    @override_settings(ERROR_ALERTS=True)
    def test_the_owner_hears_of_a_real_fault_but_not_of_a_stopped_database(self) -> None:
        AboutMe.objects.update(shown=True)
        patcher = patch("home.error_alerts.notify", return_value=True)
        notify = patcher.start()
        self.addCleanup(patcher.stop)
        faults = (
            (database_stopped, 0),
            (lambda: failing(lambda: ProgrammingError("no such column")), 1),
        )
        for fault, messages in faults:
            for path, status in (("/about", 200), ("/sitemap.xml", 200), ("/about/me", 503)):
                with self.subTest(path=path, messages=messages):
                    cache.clear()
                    error_alerts._recent.clear()
                    notify.reset_mock()
                    with fault(), self.assertLogs("home", level="ERROR"):
                        self.assertEqual(self.client.get(path).status_code, status)
                    error_alerts.wait()
                    self.assertEqual(notify.call_count, messages)
                    if messages:
                        self.assertNotIn("no such column", notify.call_args.args[0])
