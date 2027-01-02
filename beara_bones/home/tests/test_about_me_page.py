"""Tests of the About me page: its address, who may see it, the switch on both About pages, and what the page says."""

import re
from collections.abc import Callable
from datetime import date
from io import StringIO
from pathlib import Path
from typing import Any
from unittest.mock import patch
from urllib.parse import quote

import psycopg
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission, User
from django.core.cache import cache
from django.core.management import call_command
from django.db import connection, models
from django.db.utils import OperationalError, ProgrammingError
from django.test import Client, TestCase, override_settings
from django.test.utils import CaptureQueriesContext

from home import error_alerts
from home.models import AboutMe, Course, Interest, Job, RightNowLine, WorkCard

PREVIEW = "Only you can see this page. Visitors can't until you tick 'Show this page to visitors'."
BREAK = "This page is taking a short break. Please try again in a few minutes"

# Each list of the page: its section's id and its heading.
LISTS: dict[type[models.Model], tuple[str, str]] = {
    RightNowLine: ("right-now", "Right now"),
    WorkCard: ("how-i-work", "How I work"),
    Job: ("experience", "Experience"),
    Course: ("education", "Education"),
    Interest: ("away-from-work", "Away from work"),
}
SECTIONS: dict[type[models.Model], str] = {AboutMe: "opening", **{model: where[0] for model, where in LISTS.items()}}


def boxes(model: type[models.Model]) -> list[models.Field[Any, Any]]:
    """Every box of ``model`` that takes words of any kind, so neither a link's address nor a choice."""
    return [
        field
        for field in model._meta.fields
        if isinstance(field, models.CharField | models.TextField)
        and field.editable
        and not field.choices
        and field.name != "link_address"
    ]


def fill(words: Callable[[models.Field[Any, Any]], str], *, rows: int = 1) -> None:
    """A page that is shown, with ``rows`` rows in every list and ``words`` in every box."""
    AboutMe.objects.all().delete()
    me = AboutMe(shown=True, right_now_updated=date(2027, 1, 31))
    others: dict[type[models.Model], dict[str, Any]] = {
        WorkCard: {"link_address": "/data"},
        Job: {"from_year": 2018, "to_year": 2022},
        Course: {"from_year": 2012, "to_year": 2015},
        Interest: {"icon": Interest.Icon.CODE},
    }
    lists = [model(about_me=me, **others.get(model, {})) for model in LISTS for _ in range(rows)]
    for entry in (me, *lists):
        for field in boxes(type(entry)):
            setattr(entry, field.name, words(field))
        entry.full_clean()
        entry.save()


def section(html: str, section_id: str) -> str:
    """The section with this id. Empty if the page hasn't got it."""
    found = re.search(rf'<section\b[^>]*\bid="{section_id}".*?</section>', html, re.DOTALL)
    return found[0] if found else ""


def failing(error: Callable[[], Exception], *, table: str = "") -> Any:
    """Any query at all, or any that names ``table``, fails with what ``error`` returns."""

    def refuse(execute: Any, sql: str, params: Any, many: bool, context: Any) -> Any:
        if table in sql:
            raise error()
        return execute(sql, params, many, context)

    return connection.execute_wrapper(refuse)


def database_stopped(*, table: str = "") -> Any:
    def error() -> Exception:
        stopped = OperationalError("stopped")
        stopped.__cause__ = psycopg.OperationalError("stopped")  # the cause is what error_alerts looks at
        return stopped

    return failing(error, table=table)


def staff(name: str, *, may_view: bool, rights: tuple[str, ...] = ()) -> User:
    user = get_user_model().objects.create_user(name, is_staff=True)
    for codename in (*rights, *(["view_aboutme"] if may_view else [])):
        user.user_permissions.add(Permission.objects.get(content_type__app_label="home", codename=codename))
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
            # Django opens the form to somebody with this right alone, so "View saved page" must work for them.
            (staff("changer", may_view=False, rights=("change_aboutme",)), 200),
            (staff("adder", may_view=False, rights=("add_aboutme",)), 404),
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
                    self.assertRegex(html, r'<a href="/about"[^>]*><svg [^>]*>.*?#cpu"></use></svg> About the site</a>')
                    self.assertRegex(
                        html, r'<a href="/about/me"[^>]*><svg [^>]*>.*?#person-circle"></use></svg> About me</a>'
                    )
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

    def test_a_database_that_stops_halfway_gives_the_short_break_page_too(self) -> None:
        AboutMe.objects.update(shown=True)
        for model in LISTS:
            table = model._meta.db_table
            with (
                self.subTest(table=table),
                database_stopped(table=f'"{table}"'),
                self.assertLogs("home.views", level="ERROR"),
            ):
                self.assertContains(self.client.get("/about/me"), BREAK, status_code=503)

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


class PageTests(TestCase):
    """What a visitor reads on the page."""

    def setUp(self) -> None:
        call_command("seed_demo_about_me", "--force", stdout=StringIO())

    def page(self) -> str:
        response = self.client.get("/about/me")
        self.assertEqual(response.status_code, 200)
        return response.content.decode()

    @override_settings(CONTACT_EMAIL="hello@example.com")
    def test_every_box_is_in_its_place(self) -> None:
        fill(lambda field: f"[{field.model.__name__} {field.name}]")
        Job.objects.update(results="• First result\r\n\r\n-\tSecond result", skills="* One skill\nOther skill")
        html = self.page()
        for model, section_id in SECTIONS.items():
            for field in boxes(model):
                if field.name not in ("results", "skills"):
                    with self.subTest(model=model.__name__, field=field.name):
                        self.assertIn(f"[{model.__name__} {field.name}]", section(html, section_id))
        jobs = section(html, "experience")
        for line in ("First result", "Second result", "One skill", "Other skill"):
            self.assertIn(f"<li>{line}</li>", jobs)
        self.assertIn("2018 to 2022", jobs)
        self.assertIn("2012 to 2015", section(html, "education"))
        self.assertRegex(section(html, "how-i-work"), r'<a [^>]*href="/data"[^>]*>\s*\[WorkCard link_words\]')
        opening = section(html, "opening")
        self.assertRegex(opening, r'<a [^>]*href="#experience"[^>]*>\s*See my experience')
        self.assertRegex(opening, r'<a [^>]*href="mailto:hello@example.com"[^>]*>.*Say hi')

    def test_only_a_link_to_another_site_opens_in_a_new_tab(self) -> None:
        links = re.findall(r'<a class="theme-link" href="([^"]+)"([^>]*)>', section(self.page(), "how-i-work"))
        self.assertEqual([href.startswith("https://") for href, _ in links], [False, False, True])
        self.assertEqual([rest.strip() for _, rest in links], ["", "", 'target="_blank" rel="noopener"'])

    def test_each_icon_shows_its_own_picture(self) -> None:
        Interest.objects.all().delete()
        pictures = {"football": "trophy", "books": "book-half", "servers": "hdd-stack-fill", "code": "cpu", "": None}
        self.assertEqual({*pictures} - {""}, {*Interest.Icon.values})
        for icon in pictures:
            Interest.objects.create(about_me_id=1, icon=icon, title=f"With {icon or 'none'}")
        titles = re.findall(r"<h3[^>]*>(.*?)</h3>", section(self.page(), "away-from-work"), re.DOTALL)
        self.assertEqual(len(titles), len(pictures))
        for (icon, picture), title in zip(pictures.items(), titles, strict=True):
            with self.subTest(icon=icon):
                self.assertIn(f"With {icon or 'none'}", title)
                self.assertEqual(re.findall(r'#([\w-]+)"', title), [picture] if picture else [])

    def test_an_empty_section_leaves_nothing(self) -> None:
        for model, (section_id, heading) in LISTS.items():
            with self.subTest(section=section_id):
                self.assertRegex(section(self.page(), section_id), rf"<h2[^>]*>\s*{heading}\s*</h2>")
                model._default_manager.all().delete()
                html = self.page()
                self.assertNotIn(f'"{section_id}', html)
                self.assertNotRegex(html, rf">\s*{heading}\s*<")
        html = self.page()
        self.assertNotIn("See my experience", html)
        self.assertNotIn("Updated", html)

    def test_a_name_and_a_bold_line_are_enough(self) -> None:
        AboutMe.objects.all().delete()
        AboutMe.objects.create(shown=True, name="Robin Sample", bold_line="I turn messy data into tools")
        html = self.page()
        self.assertIn("<title>Robin Sample</title>", html)
        main = html[html.index("<main") : html.index("</main>")]
        self.assertEqual(re.findall(r"<section\b[^>]*", main), re.findall(r'<section\b[^>]*id="opening"[^>]*', main))
        opening = section(html, "opening")
        self.assertIn("I turn messy data into tools", opening)
        self.assertRegex(opening, r">\s*Robin Sample\s*<")
        self.assertNotRegex(opening, r"<(p|ul|ol|li|dl|div|span|h\d)\b[^>]*>\s*</\1>")
        for tag in ("<ul", "about-lede", "about-title-pop", "pi-tag"):
            self.assertNotIn(tag, opening)

    def test_a_row_shows_only_what_was_filled_in(self) -> None:
        for model in LISTS:
            model._default_manager.all().delete()
        WorkCard.objects.create(about_me_id=1, title="Only a title")
        Job.objects.create(about_me_id=1, role="Only results", from_year=2020, results="One")
        Course.objects.create(about_me_id=1, title="Only a course")
        Interest.objects.create(about_me_id=1, title="Only an interest")
        html = self.page()
        for section_id in ("how-i-work", "experience", "education", "away-from-work"):
            with self.subTest(section=section_id):
                self.assertNotRegex(section(html, section_id), r"<(p|ul|li|div|span|a)\b[^>]*>\s*</\1>")
        self.assertIn('aria-label="Results"', html)
        self.assertNotIn('aria-label="Skills"', html)
        self.assertNotIn("<a ", section(html, "how-i-work"))

    def test_say_hi_needs_a_contact_address(self) -> None:
        for address in ("hello@example.com", ""):
            with self.subTest(address=address), override_settings(CONTACT_EMAIL=address):
                html = self.page()
                opening = section(html, "opening")
                self.assertEqual("Say hi" in opening, bool(address))
                self.assertEqual("mailto:" in opening, bool(address))
                self.assertIn("See my experience", opening)
                self.assertTrue(all(section(html, where[0]) for where in LISTS.values()))

    def test_order_and_years(self) -> None:
        Job.objects.all().delete()
        for role, start, end in (("C", 2018, 2022), ("A", 2022, None), ("B", 2024, None)):
            Job.objects.create(about_me_id=1, role=role, from_year=start, to_year=end)
        Course.objects.all().delete()
        for title, since, until in (("No years", None, None), ("Finished", None, 2019), ("Studying", 2025, None)):
            Course.objects.create(about_me_id=1, title=title, from_year=since, to_year=until)
        html = self.page()

        def rows(section_id: str) -> list[tuple[str, str]]:
            found = []
            for row in section(html, section_id).split('<span class="stack-name">')[1:]:
                years = re.search(r'<span class="stack-years">(.*?)</span>', row)
                found.append((row.split("<")[0], years[1] if years else ""))
            return found

        self.assertEqual(rows("experience"), [("B", "2024 to now"), ("A", "2022 to now"), ("C", "2018 to 2022")])
        self.assertEqual(rows("education"), [("Studying", "2025 to now"), ("Finished", "2019"), ("No years", "")])

    def test_the_first_job_is_open_and_a_bare_one_has_no_arrow(self) -> None:
        Job.objects.create(about_me_id=1, role="Paper round", from_year=2005, to_year=2006)
        jobs = section(self.page(), "experience")
        opened = re.findall(r"<details\b[^>]*\bopen>.*?</details>", jobs, re.DOTALL)
        self.assertEqual(len(opened), 1)
        self.assertIn("Senior product manager", opened[0])
        every = re.findall(r"<details\b[^>]*>.*?</details>", jobs, re.DOTALL)
        self.assertEqual(len(every), 3)
        self.assertNotRegex(jobs, r"<details\b[^>]*\bname=")  # which would close one as another opens
        bare = jobs.split("</details>")[-1]
        self.assertIn("Paper round", bare)
        self.assertIn("2005 to 2006", bare)
        self.assertNotIn("chevron", bare)
        self.assertEqual(jobs.count("#chevron-down"), 3)

    def test_typed_code_is_text(self) -> None:
        typed, shown = "<b>{{7}}</b>", "&lt;b&gt;{{7}}&lt;/b&gt;"
        fill(lambda field: typed)
        AboutMe.objects.update(intro=f"{typed} <script>alert(1)</script>")
        response = self.client.get("/about/me")
        self.assertNotContains(response, "<b>{{7}}")
        self.assertNotContains(response, "<script>alert(1)")
        html = response.content.decode()
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", section(html, "opening"))
        for model, section_id in SECTIONS.items():
            with self.subTest(section=section_id):
                self.assertGreaterEqual(section(html, section_id).count(shown), len(boxes(model)))

    def test_an_empty_line_starts_a_paragraph(self) -> None:
        AboutMe.objects.update(intro="One\r\n\r\nTwo")
        self.assertRegex(section(self.page(), "opening"), r"<p>One</p>\s*<p>Two</p>")

    def test_updated_says_month_and_year(self) -> None:
        AboutMe.objects.update(right_now_updated=date(2027, 1, 31))
        self.assertIn("Updated January 2027", section(self.page(), "right-now"))

    def test_title_and_description(self) -> None:
        def description() -> str:
            found = re.search(r'<meta\s+name="description"\s+content="([^"]*)"', self.page())
            assert found, "no description"
            return found[1]

        self.assertIn("<title>Robin Sample, product manager</title>", self.page())
        AboutMe.objects.update(intro="A short intro,\r\n\r\nin two parts.")
        self.assertEqual(description(), "A short intro, in two parts.")
        words = "word " * 30 + "well-known words that go on"  # the 155th letter is inside "well-known"
        AboutMe.objects.update(intro=words)
        self.assertEqual(description(), ("word " * 30).strip() + "…")
        AboutMe.objects.update(intro="")
        self.assertEqual(description(), "I turn messy data into things people can use.")

    def test_a_shared_link_shows_the_portrait(self) -> None:
        general = "itsbillw: a Django playground on a Raspberry Pi"
        for path, image, alt in (
            ("/about/me", "og-me.png", "Cartoon portrait of Robin Sample"),
            ("/", "og-card.png", general),
            ("/about", "og-card.png", general),
            ("/data/how-it-works", "og-card.png", general),
        ):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertContains(
                    response, f'<meta property="og:image" content="http://testserver/static/home/images/{image}" />'
                )
                self.assertContains(response, f'<meta property="og:image:alt" content="{alt}" />')
        picture = Path(__file__).resolve().parents[1] / "static" / "home" / "images" / "og-me.png"
        size = picture.read_bytes()[16:24]
        self.assertEqual((int.from_bytes(size[:4]), int.from_bytes(size[4:])), (1200, 630))

    def test_each_read_is_of_one_table_and_the_template_makes_none(self) -> None:
        with CaptureQueriesContext(connection) as queries:
            self.page()
        self.assertEqual(len(queries), 1 + len(LISTS))
        for query in queries:
            self.assertNotIn(" JOIN ", query["sql"])
