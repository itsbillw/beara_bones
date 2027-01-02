"""Tests of the About me form: who may use it, what it shows, what it refuses, and that it loses and leaks nothing."""

import hashlib
import logging
import re
import threading
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import date
from html import escape
from html.parser import HTMLParser
from io import StringIO
from pathlib import Path
from typing import Any
from unittest.mock import patch

from django.contrib import admin
from django.contrib.admin.models import LogEntry
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission, User
from django.core.management import call_command
from django.db import connection, models
from django.test import Client, TestCase, TransactionTestCase
from django.test.html import Element, parse_html
from django.urls import reverse
from django.utils import timezone

from home.admin import AboutMeAdmin
from home.models import AboutMe, Course, Interest, Job, RightNowLine, WorkCard

LIST = reverse("admin:home_aboutme_changelist")
ADD = reverse("admin:home_aboutme_add")
CHANGE = reverse("admin:home_aboutme_change", args=[1])
DELETE = reverse("admin:home_aboutme_delete", args=[1])

SHOWN = "Saved. Visitors can see this now."
HIDDEN = "Saved. Only you can see this."
SHOW_NEEDS = "Fill this in before you show the page, or untick 'Show this page to visitors'."
NEEDS_FROM = "Fill in the year it began."
FOUR_DIGITS = "Use all four digits of the year, such as 2022."
YEAR_ONLY = "Use only the year, such as 2018."
WHOLE_NUMBER = "Use a whole number, 0 or higher."
NOT_SAVED = "Nothing was saved."
NOT_SAVED_BUT_PUBLIC = "Nothing was saved. Visitors still see the page as it was."
LINK = "Start with / for a page on this site, or with https:// for another site."
STALE = (
    "This was saved after you opened it here, perhaps in another window or before you pressed Back. "
    "Copy anything new, then open the form again."
)
GONE = "This was deleted after you opened it here. Copy anything you need, then open the form again."
# What stands under three of the headings.
ADVICE = {
    "right_now": "Up to 5 lines.",
    "cards": "Up to 3 cards. A card says most with a link to a real decision, "
    "such as why the notes library was removed.",
    "interests": "Up to 6 interests.",
}

MODELS: tuple[type[models.Model], ...] = (AboutMe, RightNowLine, WorkCard, Job, Course, Interest)
# Each list's name in the form, and its boxes for words.
LISTS = {
    "right_now": ("label", "text"),
    "cards": ("title", "text", "link_words"),
    "jobs": ("role", "place", "what_you_did", "results", "skills"),
    "courses": ("title", "place"),
    "interests": ("title", "text"),
}
FIRST_BOXES = ("right_now-0-text", "cards-0-title", "jobs-0-role", "courses-0-title", "interests-0-title")
# Every box for a number, and what it says to anything else.
NUMBERS = {
    **dict.fromkeys(("jobs-0-from_year", "jobs-0-to_year", "courses-0-from_year", "courses-0-to_year"), YEAR_ONLY),
    **dict.fromkeys(("right_now-0-position", "cards-0-position", "interests-0-position"), WHOLE_NUMBER),
}
OPENING = ("name", "role", "bold_line", "bold_line_in_colour", "intro", "tag_1", "tag_2", "tag_3")

Sent = dict[str, str]


class _Boxes(HTMLParser):
    """Every box of a page with its value, as a browser would send it."""

    def __init__(self) -> None:
        super().__init__()
        self.values: Sent = {}
        self._open = ""  # the textarea or select being read

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        given = dict(attrs)
        name = given.get("name") or ""
        if tag == "input" and name and given.get("type") not in ("submit", "button"):
            if given.get("type") != "checkbox" or "checked" in given:
                self.values[name] = given.get("value") or ("on" if given.get("type") == "checkbox" else "")
        elif tag in ("textarea", "select"):
            self._open = name
            self.values[name] = ""
        elif tag == "option" and "selected" in given:
            self.values[self._open] = given.get("value") or ""

    def handle_endtag(self, tag: str) -> None:
        if tag == "textarea":
            # A browser drops the line break that Django puts first, and sends every other one as two characters.
            self.values[self._open] = self.values[self._open].removeprefix("\n").replace("\n", "\r\n")
        if tag in ("textarea", "select"):
            self._open = ""

    def handle_data(self, data: str) -> None:
        if self._open and self.lasttag == "textarea":
            self.values[self._open] += data


def boxes(response: Any) -> Sent:
    html = response.content.decode().replace("\r\n", "\n")  # as a browser reads it
    form = _Boxes()
    form.feed(html[html.index('id="aboutme_form"') : html.index("</form>", html.index('id="aboutme_form"'))])
    return {name: value for name, value in form.values.items() if "__prefix__" not in name}


def _under(element: Element, hidden: bool = False) -> Iterator[tuple[Element, bool]]:
    """Every element below this one, and whether a closed fold hides it."""
    closed = element.name == "details" and "open" not in dict(element.attributes)
    for child in element.children:
        if isinstance(child, Element):
            hides = hidden or (closed and child.name != "summary")
            yield child, hides
            yield from _under(child, hides)


def text_of(element: Element) -> str:
    parts = (child if isinstance(child, str) else text_of(child) for child in element.children)
    return " ".join(" ".join(parts).split())


class Page:
    """The form as it stands before anything is pressed."""

    def __init__(self, response: Any) -> None:
        self._all = list(_under(parse_html(response.content.decode())))

    def find(self, **wanted: str) -> Element:
        """The one element with these attributes."""
        found = [element for element, _ in self._all if wanted.items() <= dict(element.attributes).items()]
        assert len(found) == 1, f"{len(found)} elements with {wanted}"
        return found[0]

    def titles(self, name: str) -> list[str]:
        """What each entry of a list is called, and last the one that "Add another" copies."""
        return [text_of(each) for each, _ in _under(self.find(id=f"{name}-group")) if each.name == "h3"]

    def open_jobs(self) -> list[str]:
        """The titles of the jobs whose own fold is open."""
        group = self.find(id="jobs-group")
        folds = [each for each, _ in _under(group) if {("class", "entry"), ("open", None)} <= set(each.attributes)]
        return [text_of(part) for fold in folds for part, _ in _under(fold) if part.name == "summary"]

    def in_sight(self, *names: str) -> list[str]:
        """Those of these boxes that no closed fold hides."""
        shown = [dict(element.attributes).get("name") for element, hidden in self._all if not hidden]
        return [name for name in names if name in shown]


def new_row(name: str, number: int, **values: Any) -> Sent:
    """What the browser adds for a new entry, the ``number``th of its list, counted from 0."""
    row = {f"{name}-{number}-{box}": str(value) for box, value in values.items()}
    return {f"{name}-TOTAL_FORMS": str(number + 1), f"{name}-{number}-id": "", f"{name}-{number}-about_me": "1", **row}


def a_new_job(number: int = 3, **values: Any) -> Sent:
    return new_row("jobs", number, **{"role": "A new job", "from_year": 2024, "to_year": "", **values})


def words_everywhere(word: str, sent: Sent) -> Sent:
    """``word`` in every box for words that ``sent`` has."""
    names = [*OPENING, *(name for name in sent if re.fullmatch(r"\w+-\d+-\w+", name))]
    kinds = {box for of_list in LISTS.values() for box in of_list}
    return {name: word for name in names if name in OPENING or name.rsplit("-", 1)[1] in kinds}


def everything_saved() -> dict[str, list[dict[str, Any]]]:
    return {model.__name__: list(model._default_manager.order_by("pk").values()) for model in MODELS}


def staff(name: str, *rights: str) -> User:
    user = get_user_model().objects.create_user(name, is_staff=True)
    user.user_permissions.set(Permission.objects.filter(content_type__app_label="home", codename__in=rights))
    assert user.user_permissions.count() == len(rights)
    return user


class FormTests(TestCase):
    def setUp(self) -> None:
        call_command("seed_demo_about_me", "--force", stdout=StringIO())
        self.client.force_login(get_user_model().objects.create_superuser("owner"))

    def form_as_opened(self, path: str = CHANGE) -> Sent:
        response = self.client.get(path)
        self.assertEqual(response.status_code, 200)
        return boxes(response)

    def post_as(self, opened: Sent, *, path: str = CHANGE, **changes: Any) -> Any:
        """Send ``opened`` with some boxes changed. None leaves a box out, as a browser does when it's unticked."""
        sent = {**opened, **changes, "_save": "Save"}
        self.sent = {name: str(value) for name, value in sent.items() if value is not None}
        return self.client.post(path, self.sent)

    def post(self, *, path: str = CHANGE, **changes: Any) -> Any:
        return self.post_as(self.form_as_opened(path), path=path, **changes)

    def assert_saved(self, response: Any, message: str = SHOWN) -> None:
        self.assertRedirects(response, CHANGE, fetch_redirect_response=False)
        self.assertContains(self.client.get(CHANGE), f'<li class="success">{message}</li>', html=True)

    def assert_refused(self, response: Any, message: str, before: dict[str, Any], *, box: str = "") -> None:
        """Nothing was saved, the page says why, and every box still holds what was sent."""
        self.assertEqual(response.status_code, 200)
        where = rf'id="id_{box}_error"[^>]*>' if box else ""
        self.assertRegex(response.content.decode(), rf"{where}\s*<li>{re.escape(escape(message))}</li>")
        self.assert_kept(response)
        self.assertEqual(everything_saved(), before)

    def said(self, response: Any) -> list[str]:
        """What stands at the top of the page, where "Saved" stands after a save."""
        return [text_of(each) for each, _ in _under(parse_html(response.content.decode()))
                if each.name == "li" and dict(each.attributes).get("class") in ("success", "error")]  # fmt: skip

    def assert_kept(self, response: Any, *, but: str = "") -> None:
        """Every box still holds what was sent, save the one named."""
        still = boxes(response)
        for name in self.sent.keys() - {"_save", "csrfmiddlewaretoken", but}:
            if not name.endswith("-about_me"):  # Django's own, and the same for every entry
                self.assertEqual(still.get(name), self.sent[name], name)

    # Who gets in, and where the addresses lead

    def test_there_is_one_entry_and_the_menu_leads_to_it(self) -> None:
        AboutMe.objects.all().delete()
        self.assertContains(self.client.get(reverse("admin:index")), f'<a href="{LIST}">About me</a>')
        self.assertRedirects(self.client.get(LIST), ADD)
        self.assert_saved(self.post(path=ADD, name="Robin Sample"), HIDDEN)
        self.assertEqual(AboutMe.objects.count(), 1)
        self.assertRedirects(self.client.get(LIST), CHANGE)
        self.assertRedirects(self.client.get(ADD), CHANGE)
        for method in ("get", "post"):
            self.assertEqual(getattr(self.client, method)(DELETE, {"post": "yes"}).status_code, 403)
        self.assertEqual(AboutMe.objects.count(), 1)

    def test_only_somebody_with_the_right_gets_in(self) -> None:
        opened = self.form_as_opened()
        self.client.force_login(staff("helper"))
        for with_entry in (True, False):
            if not with_entry:
                AboutMe.objects.all().delete()
            before = everything_saved()
            for path in (LIST, ADD, CHANGE):
                with self.subTest(path=path, with_entry=with_entry):
                    self.assertEqual(self.client.get(path).status_code, 403)
                    self.assertEqual(self.post_as(opened, path=path, intro="Theirs").status_code, 403)
                    self.assertEqual(everything_saved(), before)

    def test_somebody_who_may_only_look_can_open_the_form_but_not_send_it(self) -> None:
        opened = self.form_as_opened()
        self.post_as(opened, intro="Newer")
        again, before = self.sent, everything_saved()
        self.client.force_login(staff("reader", "view_aboutme"))
        for path in (LIST, ADD):
            self.assertRedirects(self.client.get(path), CHANGE)
        self.assertNotContains(self.client.get(CHANGE), 'name="_save"')
        for path in (ADD, CHANGE):
            for sent in (opened, again):  # also a second press of a Save that isn't theirs
                with self.subTest(path=path, again=sent is again):
                    self.assertEqual(self.client.post(path, sent).status_code, 403)
        self.assertEqual(everything_saved(), before)

    def test_the_right_to_add_alone_opens_nothing(self) -> None:
        AboutMe.objects.all().delete()
        opened = self.form_as_opened(ADD)
        self.client.force_login(staff("adder", "add_aboutme"))
        for with_entry in (False, True):
            if with_entry:
                AboutMe.objects.create(name="Robin Sample")
            before = everything_saved()
            for path in (ADD, CHANGE):
                with self.subTest(path=path, with_entry=with_entry):
                    self.assertEqual(self.client.get(path).status_code, 403)
                    sent = self.post_as(opened, path=path, shown="on", name="Theirs", bold_line="Theirs")
                    self.assertEqual(sent.status_code, 403)
                    self.assertEqual(everything_saved(), before)

    def test_somebody_who_may_change_jobs_but_not_add_them_can_save(self) -> None:
        self.client.force_login(staff("editor", "change_aboutme", "change_job"))
        self.assert_saved(self.post(**{"jobs-0-role": "Changed"}))
        self.assertEqual(Job.objects.filter(role="Changed").count(), 1)

    # What the form looks like

    def test_only_the_tick_box_is_kept_from_the_browsers_memory(self) -> None:
        """After Back, a browser may put an older tick into a fresh form. It still gives typed words back."""
        page = Page(self.client.get(CHANGE))
        self.assertEqual(dict(page.find(id="id_shown").attributes).get("autocomplete"), "off")
        for box in ("id_name", "id_intro", "id_jobs-0-role", "id_jobs-0-what_you_did", "id_still_true"):
            with self.subTest(box=box):
                self.assertNotIn("autocomplete", dict(page.find(id=box).attributes))

    def test_the_boxes_are_in_order_with_plain_labels(self) -> None:
        html = self.client.get(CHANGE).content.decode()
        labels = [label.strip(" :") for label in re.findall(r"<label[^>]*>([^<]*)</label>", html)]
        opening = [
            "Show this page to visitors", "Name", "Role", "Bold line", "Bold line, second part in colour", "Intro",
            "Tag 1", "Tag 2", "Tag 3",
        ]  # fmt: skip
        start = labels.index(opening[0])
        self.assertEqual(labels[start : start + len(opening)], opening)
        rows = {
            "right_now": ["Position", "Label", "Text"],
            "cards": ["Position", "Title", "Text", "Link words", "Link address"],
            "jobs": ["Role", "Place", "From", "To", "What you did", "Results", "Skills"],
            "courses": ["Course", "Place", "From", "To"],
            "interests": ["Position", "Icon", "Title", "Text"],
        }
        for name, expected in rows.items():
            with self.subTest(list=name):
                found = re.findall(rf'<label[^>]* for="id_{name}-0-(?!DELETE)[^"]*"[^>]*>([^<]*)</label>', html)
                self.assertEqual([label.strip(" :") for label in found], expected)
        sections = re.findall(r'class="inline-heading">\s*(.*?)\s*</h2>', html)
        self.assertEqual(sections, ["Right now", "How I work", "Experience", "Education", "Interests"])
        for thing in ("line", "card", "job", "course", "interest"):
            self.assertIn(escape(f'"addText": "Add another {thing}"'), html)

    def test_the_form_gives_its_advice(self) -> None:
        response = self.client.get(CHANGE)
        for advice in (
            "Everything here is public once the page is shown. Leave out phone numbers, home addresses and anything "
            "about other people. You can describe an employer instead of naming it: a transport company.",
            "While this is ticked, every save is public at once.",
            "You can describe it: a transport company. Up to 80 letters.",
            "One per line. Up to 1000 letters.",
            "One per line. Up to 300 letters.",
            "Leave To empty for now.",
            "Leave To empty for now. For only the year you finished, fill in To alone.",
        ):
            with self.subTest(advice=advice):
                self.assertContains(response, advice)
        for name in ("right_now", "cards", "interests"):
            with self.subTest(position_in=name):
                self.assertEqual(
                    text_of(Page(response).find(id=f"id_{name}-0-position_helptext")), "Lower numbers come first."
                )

    def test_the_reminder_stands_once_above_everything_else(self) -> None:
        for path in (CHANGE, ADD):
            with self.subTest(path=path):
                html = self.client.get(path).content.decode()
                self.assertEqual(html.count("Everything here is public once the page is shown."), 1)
                form = html[html.index('id="aboutme_form"') :]
                self.assertLess(form.index("Everything here is public"), form.index('name="_save"'))
            AboutMe.objects.all().delete()

    def test_the_form_warns_before_typing_is_lost(self) -> None:
        """e2e/test_about_me.py takes the way that this describes."""
        warning = (
            "Writing for a while? Keep a copy in your notes. If a sign-in page appears when you press Save, don't sign "
            "in there. Open a new tab, sign in, then come back and press Back. Then make sure that 'Show this page to "
            "visitors' is as you want it, and add any new job or line again."
        )
        for path in (CHANGE, ADD):
            with self.subTest(path=path):
                form = Page(self.client.get(path)).find(id="aboutme_form")
                first = [text_of(each) for each, _ in _under(form) if each.name == "p"][:2]
                self.assertTrue(first[0].startswith("Everything here is public once the page is shown."), first)
                self.assertEqual(first[1], warning)
            AboutMe.objects.all().delete()

    def test_each_limit_stands_once_under_its_heading(self) -> None:
        headings = {"right_now": "Right now", "cards": "How I work", "interests": "Interests"}
        too_many: Sent = {}
        for name, room in (("right_now", 5), ("cards", 3), ("interests", 6)):
            for number in range(3, room + 1):
                too_many |= new_row(name, number, position=9, title="One more", label="One more", text="One more")
        filled, refused = self.client.get(CHANGE), self.post(**too_many)
        AboutMe.objects.all().delete()
        for state, response in (("filled", filled), ("refused", refused), ("empty", self.client.get(ADD))):
            for name, advice in ADVICE.items():
                with self.subTest(state=state, list=name):
                    self.assertContains(response, advice, count=1)
                    section = text_of(Page(response).find(id=f"{name}-group"))
                    limit = advice.split()[2]
                    message = f"There is room for {limit}. Delete one, then save again. " if state == "refused" else ""
                    self.assertTrue(section.startswith(f"{headings[name]} {message}{advice}"), section)

    def test_still_true_today_closes_right_now(self) -> None:
        response = self.client.get(CHANGE)
        self.assertContains(response, 'name="still_true"', count=1)
        group = Page(response).find(id="right_now-group")
        names = [dict(element.attributes).get("name") for element, _ in _under(group)]
        self.assertEqual([name for name in names if name][-1], "still_true")
        self.assertTrue(text_of(group).endswith("Still true today Moves the 'Updated' date without changing a line."))
        # Somebody who may only look sees the lines, and no box that they can't tick.
        self.client.force_login(staff("reader", "view_aboutme", "view_rightnowline"))
        response = self.client.get(CHANGE)
        self.assertEqual(Page(response).titles("right_now"), ["Working on", "Learning", "Building"])
        self.assertNotContains(response, "Still true")

    def test_view_saved_page_opens_in_a_new_tab(self) -> None:
        link = Page(self.client.get(CHANGE)).find(href="/about/me")
        self.assertEqual(text_of(link), "View saved page")
        self.assertLessEqual({"target": "_blank", "rel": "noopener"}.items(), dict(link.attributes).items())
        AboutMe.objects.all().delete()
        self.assertNotContains(self.client.get(ADD), "View saved page")

    def test_jobs_fold_under_a_title(self) -> None:
        response = self.client.get(CHANGE)
        page = Page(response)
        self.assertEqual(
            page.titles("jobs"),
            [
                "Senior product manager, 2022 to now",
                "Data product manager, 2018 to 2022",
                "Data analyst, 2015 to 2018",
                "New job",
            ],
        )
        self.assertNotContains(response, "Job 1")
        summaries = [text_of(each) for each, _ in _under(page.find(id="jobs-group")) if each.name == "summary"]
        self.assertEqual(summaries, ["Experience", *page.titles("jobs")])
        self.assertEqual(page.open_jobs(), ["New job"])

    def test_every_other_entry_has_a_title_too(self) -> None:
        page = Page(self.client.get(CHANGE))
        for name, first, new in (
            ("right_now", "Working on", "New line"),
            ("cards", "Start with the question", "New card"),
            ("courses", "Certificate in user research", "New course"),
            ("interests", "Football", "New interest"),
        ):
            with self.subTest(list=name):
                titles = [title.removesuffix(" Delete") for title in page.titles(name)]
                self.assertEqual((titles[0], titles[-1]), (first, new))

    def test_everything_is_folded_at_first(self) -> None:
        page = Page(self.client.get(CHANGE))
        self.assertEqual(page.in_sight("shown", "name", "intro", *FIRST_BOXES), ["shown", "name", "intro"])

    def test_a_section_with_a_mistake_is_open(self) -> None:
        mistake: dict[str, Any] = {"jobs-1-from_year": 2022, "jobs-1-to_year": 2018}
        page = Page(self.post(**mistake, **a_new_job()))
        self.assertEqual(page.open_jobs(), ["Data product manager, 2022 to 2018", "A new job, 2024 to now", "New job"])
        self.assertEqual(page.in_sight(*FIRST_BOXES, "jobs-1-role", "jobs-3-role"), ["jobs-1-role", "jobs-3-role"])
        # A message of the section's own, where no card has a mistake.
        page = Page(self.post(**new_row("cards", 3, position=4, title="A fourth")))
        self.assertEqual(page.in_sight(*FIRST_BOXES), ["cards-0-title"])

    def test_what_is_not_saved_yet_is_in_sight_after_a_refusal(self) -> None:
        WorkCard.objects.get(title="Say what doesn't work").delete()  # room for another
        older = self.form_as_opened()
        self.assert_saved(self.post(intro="Newer"))
        new_card = new_row("cards", 2, position=3, title="A new card")
        senior, data, analyst = Page(self.client.get(CHANGE)).titles("jobs")[:3]
        analyst_now = "Data analyst, 2015 to now"  # its year in To is taken out
        for what, changes, sections, jobs in (
            ("nothing of the lists", {"intro": "Typed"}, [], []),
            ("a changed job and a new card", {"jobs-1-place": "Typed", **new_card}, ["cards-0-title"], [data]),
            ("a job to delete", {"jobs-2-DELETE": "on"}, [], [analyst]),
            ("two jobs", {"jobs-0-skills": "", "jobs-2-to_year": ""}, ["jobs-0-role"], [senior, analyst_now]),
            ("a changed line", {"right_now-2-text": "Typed"}, ["right_now-0-text", "still_true"], []),
            ("only the tick in Right now", {"still_true": "on"}, ["right_now-0-text", "still_true"], []),
        ):  # fmt: skip
            with self.subTest(what=what):
                response = self.post_as(older, **changes)
                self.assertContains(response, STALE)
                page = Page(response)
                self.assertEqual(page.in_sight(*FIRST_BOXES, "still_true"), sections)
                self.assertEqual(page.open_jobs(), [*jobs, "New job"])
                # The row that "Add another" copies is there whenever the section is open.
                self.assertEqual(page.in_sight("jobs-__prefix__-role"), ["jobs-__prefix__-role"] if jobs else [])

    def test_a_refused_first_save_shows_what_was_typed(self) -> None:
        AboutMe.objects.all().delete()
        typed = a_new_job(0) | new_row("courses", 0, title="A new course", from_year="", to_year="")
        typed |= {"jobs-0-about_me": "", "courses-0-about_me": ""}  # there is no entry yet to belong to
        response = self.post(path=ADD, shown="on", bold_line="A line", **typed)
        self.assertContains(response, escape(SHOW_NEEDS))
        in_sight = Page(response).in_sight(*FIRST_BOXES, "still_true")
        self.assertEqual(in_sight, ["jobs-0-role", "courses-0-title"])

    def test_jobs_that_somebody_may_not_change_open_only_for_what_they_did(self) -> None:
        new, tick = a_new_job(), {"jobs-1-DELETE": "on"}
        for rights, changes, expected in (
            (("view_job",), {}, []),
            (("view_job", "add_job"), {}, ["New job"]),
            (("view_job", "add_job"), new, ["A new job", "New job"]),
            (("view_job", "delete_job"), {}, []),
            (("view_job", "delete_job"), tick, ["Data product manager"]),
        ):
            with self.subTest(rights=rights, changes=list(changes)):
                self.client.force_login(staff("-".join((*rights, *changes)), "change_aboutme", *rights))
                response = self.post(name="", **changes)
                self.assertContains(response, escape(SHOW_NEEDS))
                page = Page(response)
                self.assertEqual([title.split(",")[0] for title in page.open_jobs()], expected)
                self.assertEqual(page.in_sight("jobs-0-id"), ["jobs-0-id"] if changes else [])  # the section

    def test_titles_say_what_was_typed(self) -> None:
        older = self.form_as_opened()
        self.assert_saved(self.post(**{"jobs-0-DELETE": "on"}))
        emptied = {"jobs-0-role": "", "jobs-0-from_year": ""}
        refused = self.post_as(older, **emptied, **{"jobs-1-role": "Typed"}, **a_new_job(role="<b>New</b>"))
        self.assertEqual(
            Page(refused).titles("jobs"),
            ["Job", "Typed, 2018 to 2022", "Data analyst, 2015 to 2018", "<b>New</b>, 2024 to now", "New job"],
        )

    def test_a_mistake_in_a_hidden_box_is_said_in_words(self) -> None:
        """A job that went without the form: with a restored backup, say."""
        opened = self.form_as_opened()
        Job.objects.get(role="Data product manager").delete()
        before = everything_saved()
        response = self.post_as(opened, **{"jobs-1-place": "Typed"})
        self.assert_refused(response, GONE, before, box="jobs-1-id")
        self.assertContains(response, GONE, count=1)
        entry = text_of(Page(response).find(id="jobs-1"))
        self.assertTrue(entry.startswith(f"Data product manager, 2018 to 2022 {GONE}"), entry)
        self.assertEqual(Page(response).in_sight("jobs-0-role", "jobs-1-role"), ["jobs-1-role"])

    def test_the_list_template_still_matches_django_s(self) -> None:
        """list_inline.html is a changed copy of Django's template, so a change there doesn't reach it."""
        original = Path(admin.__file__).parent / "templates" / "admin" / "edit_inline" / "stacked.html"
        self.assertEqual(
            hashlib.sha256(original.read_bytes()).hexdigest(),
            "ab80d40a24dfae5572a4c57a4ebbe4378ce5d500dee7b97e553bd870eeb29754",  # pragma: allowlist secret
            "Django changed its stacked.html. Compare it with the one in the version that list_inline.html names, "
            "carry over what matters, and put the new version there and the new fingerprint here.",
        )

    def test_there_is_a_save_at_the_top_and_the_bottom_and_no_other_button(self) -> None:
        html = self.client.get(CHANGE).content.decode()
        self.assertEqual(re.findall(r'<input type="submit"[^>]* name="(\w+)"', html), ["_save", "_save"])
        self.assertNotIn("deletelink", html)

    def test_every_hidden_box_is_sent(self) -> None:
        opened = self.form_as_opened()
        for name in LISTS:
            counters = (f"{name}-{counter}_FORMS" for counter in ("TOTAL", "INITIAL", "MIN_NUM", "MAX_NUM"))
            self.assertLessEqual({"opened_at", *counters, f"{name}-0-id", f"{name}-0-about_me"}, opened.keys())

    def test_boxes_never_cut_a_paste(self) -> None:
        response = self.client.get(CHANGE)
        self.assertNotContains(response, "maxlength=")
        self.assertContains(response, "Up to 600 letters.")

    def test_jobs_stand_in_the_page_s_order(self) -> None:
        self.assert_saved(self.post(**a_new_job(role="Newest", from_year=2025)))
        opened = self.form_as_opened()
        roles = [opened[f"jobs-{number}-role"] for number in range(4)]
        self.assertEqual(roles, ["Newest", "Senior product manager", "Data product manager", "Data analyst"])

    # Saving

    def test_each_save_stays_on_the_form_and_says_who_can_see_it(self) -> None:
        for shown, message in (("on", SHOWN), (None, HIDDEN)):
            with self.subTest(shown=shown):
                AboutMe.objects.all().delete()
                added = self.post(path=ADD, shown=shown, name="Robin Sample", bold_line="A line")
                self.assert_saved(added, message)
                self.assert_saved(self.post(role="Changed"), message)
                # An old button's name changes nothing.
                self.assert_saved(self.post(role="Again", _addanother="1", _continue="1"), message)

    def test_what_is_typed_reaches_the_page(self) -> None:
        self.assert_saved(
            self.post(
                intro="First part\r\n\r\nSecond part",
                **{"jobs-0-results": "• One result\r\n• Two result", "jobs-0-skills": "One skill\r\nTwo skill"},
                **new_row("courses", 2, title="A new course", from_year="", to_year=2001),
            )
        )
        page = self.client.get("/about/me").content.decode()
        self.assertRegex(page, r"<p>First part</p>\s*<p>Second part</p>")
        for what in ("result", "skill"):
            self.assertRegex(page, rf"<ul[^>]*>\s*<li>One {what}</li>\s*<li>Two {what}</li>\s*</ul>")
        self.assertIn("A new course", page)

    def test_every_box_is_saved(self) -> None:
        AboutMe.objects.all().delete()
        rows: dict[str, dict[str, Any]] = {
            "right_now": {"position": 7},
            "cards": {"position": 7, "link_address": "/data"},
            "jobs": {"from_year": 2001, "to_year": 2002},
            "courses": {"from_year": 2001, "to_year": 2002},
            "interests": {"position": 7, "icon": "code"},
        }
        sent: Sent = {box: f"[{box}]" for box in OPENING}
        for name, others in rows.items():
            words = {box: f"[{name} {box}]" for box in LISTS[name]}
            sent |= new_row(name, 0, **others, **words) | {f"{name}-0-about_me": ""}
        self.assert_saved(self.post(path=ADD, **sent), HIDDEN)
        again = self.form_as_opened()
        for box, value in sent.items():
            if not box.endswith(("-id", "-about_me")):
                with self.subTest(box=box):
                    self.assertEqual(again[box], value)

    def test_what_the_form_refuses(self) -> None:
        new = a_new_job(role="New", from_year="", to_year=2021)
        fourth = new_row("cards", 3, position=4, title="A fourth")
        cases: tuple[tuple[dict[str, Any], str, str], ...] = (
            ({"shown": "on", "name": ""}, "name", SHOW_NEEDS),
            ({"shown": "on", "bold_line": "  "}, "bold_line", SHOW_NEEDS),
            ({"jobs-0-from_year": 2022, "jobs-0-to_year": 2021}, "jobs-0-to_year", "This is before the year in From."),
            ({"jobs-0-from_year": ""}, "jobs-0-from_year", NEEDS_FROM),
            (new, "jobs-3-from_year", NEEDS_FROM),
            (fourth, "", "There is room for 3. Delete one, then save again."),
            ({"intro": "x" * 612}, "intro", "This is 612 letters. Shorten it to 600 or fewer."),
            ({"name": "x" * 61}, "name", "This is 61 letters. Shorten it to 60 or fewer."),
            ({"cards-0-link_address": "javascript:alert(1)"}, "cards-0-link_address", LINK),
            ({"cards-0-link_address": "http://example.com"}, "cards-0-link_address", LINK),
            ({"courses-0-to_year": 20222}, "courses-0-to_year", FOUR_DIGITS),
            ({"jobs-0-from_year": 18}, "jobs-0-from_year", FOUR_DIGITS),
            ({"cards-0-position": -1}, "cards-0-position", WHOLE_NUMBER),
        )
        before = everything_saved()
        for changes, box, message in cases:
            with self.subTest(changes=list(changes), message=message):
                self.assert_refused(self.post(**changes), message, before, box=box)

    def test_a_box_for_a_number_refuses_words_and_keeps_them(self) -> None:
        """A box of the kind that takes only numbers drops the words without saying so, and an empty To means now."""
        before = everything_saved()
        for box, message in NUMBERS.items():
            for typed in ("June 2018", "first", "20.18"):
                with self.subTest(box=box, typed=typed):
                    response = self.post(**{box: typed})
                    self.assert_refused(response, message, before, box=box)
                    attributes = dict(Page(response).find(id=f"id_{box}").attributes)
                    kind = [attributes.get(name) for name in ("type", "inputmode", "value")]
                    self.assertEqual(kind, ["text", "numeric", typed])

    def test_spaces_around_a_number_do_no_harm(self) -> None:
        opened = self.form_as_opened()
        boxes_with_one = [box.replace("-0-", "-1-") for box in NUMBERS]  # the second job and course have both years
        numbers = {box: opened[box] for box in boxes_with_one}
        self.assertNotIn("", numbers.values())
        self.assert_saved(self.post_as(opened, **{box: f" {number} " for box, number in numbers.items()}))
        again = self.form_as_opened()
        self.assertEqual({box: again[box] for box in boxes_with_one}, numbers)
        self.assert_saved(self.post(**{"jobs-2-to_year": "  "}))
        self.assertIsNone(Job.objects.get(role="Data analyst").to_year)

    def test_an_empty_box_says_what_to_do(self) -> None:
        before = everything_saved()
        for name, thing, needed in (
            ("right_now", "line", ("position", "label", "text")),
            ("cards", "card", ("position", "title")),
            ("jobs", "job", ("role",)),
            ("courses", "course", ("title",)),
            ("interests", "interest", ("position", "title")),
        ):
            for box in needed:
                with self.subTest(list=name, box=box):
                    response = self.post(**{f"{name}-0-{box}": ""})
                    message = f"Fill this in, or remove this {thing}."
                    self.assert_refused(response, message, before, box=f"{name}-0-{box}")
                    self.assertNotContains(response, "This field is required.")

    def test_a_refused_save_says_what_visitors_see(self) -> None:
        """As the database has it, whatever the form that was sent says."""
        older = self.form_as_opened()
        mistake = {"jobs-0-role": ""}
        for what, shown_now, opened, changes, expected in (
            ("a mistake", True, None, mistake, NOT_SAVED_BUT_PUBLIC),
            ("a mistake, and just unticked", True, None, {"shown": None, **mistake}, NOT_SAVED_BUT_PUBLIC),
            ("a mistake while hidden", False, None, mistake, NOT_SAVED),
            ("a mistake while hidden, and just ticked", False, None, {"shown": "on", **mistake}, NOT_SAVED),
            ("an older copy", True, older, {}, NOT_SAVED_BUT_PUBLIC),
            ("an older copy, unticked", True, older, {"shown": None}, NOT_SAVED_BUT_PUBLIC),
            ("an older copy, ticked, of a page hidden since", False, older, {}, NOT_SAVED),
        ):
            with self.subTest(what=what):
                AboutMe.objects.update(shown=shown_now, saved_at=timezone.now())
                response = self.post_as(opened or self.form_as_opened(), **changes)
                self.assertEqual(self.said(response), [expected])
                self.assertEqual(self.said(self.client.get(CHANGE)), [])  # only once
        AboutMe.objects.update(shown=True, name="")  # ticked, but without a name it isn't public
        self.assertEqual(self.said(self.post(**mistake)), [NOT_SAVED])
        AboutMe.objects.all().delete()
        self.assertEqual(self.said(self.post_as(older)), [NOT_SAVED])

    def test_what_the_database_would_refuse_never_reaches_it(self) -> None:
        before = everything_saved()
        for changes in (
            {"intro": "Null \x00 character"},
            {"jobs-0-from_year": 99999999999},
            {"cards-0-position": 99999},
            {"cards-0-position": -1},
            {"interests-0-icon": "rocket"},
        ):
            with self.subTest(changes=list(changes)):
                response = self.post(**changes)
                self.assertEqual(response.status_code, 200)
                # An icon is picked from a list, not typed, and the list can't show one that it doesn't have.
                self.assert_kept(response, but="interests-0-icon" if "interests-0-icon" in changes else "")
                self.assertEqual(everything_saved(), before)

    def test_a_deleted_card_makes_room_for_another(self) -> None:
        fourth = new_row("cards", 3, position=4, title="A fourth")
        self.assert_saved(self.post(**fourth, **{"cards-0-DELETE": "on"}))
        self.assertEqual(WorkCard.objects.count(), 3)

    def test_a_course_may_have_only_the_year_it_ended(self) -> None:
        self.assert_saved(self.post(**new_row("courses", 2, title="Evening class", from_year="", to_year=2020)))
        self.assertEqual(Course.objects.get(title="Evening class").years, "2020")

    def test_a_line_break_counts_as_one_letter(self) -> None:
        self.assert_saved(self.post(intro="x" * 298 + "\r\n\r\n" + "y" * 300))
        self.assertEqual(AboutMe.objects.get().intro, "x" * 298 + "\n\n" + "y" * 300)

    def test_updated_moves_only_with_right_now(self) -> None:
        january, march = date(2027, 1, 1), date(2027, 3, 1)
        line = new_row("right_now", 3, position=4, label="Reading", text="A long book")
        for what, changes, expected in (
            ("nothing changed", {}, january),
            ("a new intro", {"intro": "New"}, january),
            ("a new job", a_new_job(), january),
            ("a line changed", {"right_now-0-text": "Something else"}, march),
            ("a line added", line, march),
            ("a line removed", {"right_now-0-DELETE": "on"}, march),
            ("still true", {"still_true": "on"}, march),
        ):
            with self.subTest(what=what), patch("django.utils.timezone.localdate", return_value=march):
                call_command("seed_demo_about_me", "--force", stdout=StringIO())
                AboutMe.objects.update(right_now_updated=january)
                self.assert_saved(self.post(**changes))
                self.assertEqual(AboutMe.objects.get().right_now_updated, expected)
                self.assertNotIn("still_true", self.form_as_opened())  # never ticked by itself

    # Nothing is lost, and nothing old wins

    def test_an_older_copy_of_the_form_is_refused(self) -> None:
        older = self.form_as_opened()
        self.assert_saved(self.post(intro="Newer"))
        before = everything_saved()
        response = self.post_as(older, intro="Older", **a_new_job())
        self.assert_refused(response, STALE, before)
        self.assertContains(response, "Older")
        self.assertEqual(AboutMe.objects.get().intro, "Newer")
        self.assertEqual(Job.objects.count(), 3)
        # Save again on the page that refused: still the older copy.
        self.assert_refused(self.post_as(boxes(response)), STALE, before)

    def test_an_older_copy_keeps_a_job_that_was_deleted_elsewhere(self) -> None:
        older = self.form_as_opened()
        self.assert_saved(self.post(**{"jobs-0-DELETE": "on"}))
        self.assertEqual(Job.objects.count(), 2)
        self.assert_refused(self.post_as(older, **{"jobs-2-role": "Changed"}), STALE, everything_saved())

    def test_an_empty_form_sent_after_another_was_saved_keeps_its_text(self) -> None:
        AboutMe.objects.all().delete()
        empty = self.form_as_opened(ADD)
        self.assert_saved(self.post_as(empty, path=ADD, name="First", intro="First"), HIDDEN)
        before = everything_saved()
        response = self.post_as(empty, path=ADD, name="Second", **a_new_job(0))
        self.assert_refused(response, STALE, before)
        self.assertEqual(AboutMe.objects.get().name, "First")

    def test_a_form_sent_after_the_entry_is_gone_keeps_its_text(self) -> None:
        # A backup from before the first save was restored, say.
        opened = self.form_as_opened()
        AboutMe.objects.all().delete()
        response = self.post_as(opened, intro="Typed", **{"courses-1-place": "Typed"}, **a_new_job())
        self.assert_refused(response, STALE, everything_saved())
        self.assertContains(response, GONE, count=3 + 3 + 3 + 2 + 3)  # one for each entry that was saved
        self.assertNotContains(response, "parent instance")
        # None of it is saved any more, so all of it is in sight.
        self.assertEqual(Page(response).in_sight(*FIRST_BOXES, "jobs-3-role"), [*FIRST_BOXES, "jobs-3-role"])

    def test_a_second_entry_is_refused_before_the_database_sees_it(self) -> None:
        opened = self.form_as_opened()
        before = everything_saved()
        self.assert_refused(self.post_as(opened, path=ADD, intro="Typed"), STALE, before)
        # A button that the form doesn't have, but that Django would act on.
        self.assertContains(self.post_as(opened, intro="Typed", _saveasnew="1"), STALE)
        self.assertEqual(everything_saved(), before)

    def test_a_second_press_saves_nothing_and_says_saved(self) -> None:
        opened = self.form_as_opened()
        self.assert_saved(self.post_as(opened, **a_new_job()))
        before = everything_saved()
        self.assert_saved(self.client.post(CHANGE, self.sent))
        self.assertEqual(everything_saved(), before)
        self.assertEqual(LogEntry.objects.count(), 1)

    def test_each_saved_state_has_a_form_of_its_own(self) -> None:
        """So that a browser's Back can't put older text into it (e2e/test_about_me.py shows that it doesn't)."""
        AboutMe.objects.all().delete()
        pages = [self.client.get(ADD)]
        for intro in ("One", "Two"):
            self.post_as(boxes(pages[-1]), path=pages[-1].request["PATH_INFO"], intro=intro)
            pages.append(self.client.get(CHANGE))
        refused = self.post_as(boxes(pages[1]), intro="Older")
        found = [re.search(r'<form (?:action="([^"]*)" )?method="post" id="aboutme_form"', page.content.decode())
                 for page in (*pages, refused)]  # fmt: skip
        new, one, two, older = (form[1] if form else "no form" for form in found)
        self.assertIsNone(new)
        self.assertRegex(one or "", r"^#\S+$")
        self.assertRegex(two or "", r"^#\S+$")
        self.assertNotEqual(one, two)
        self.assertEqual(older, one)

    # Nothing typed is kept anywhere else

    def test_the_history_holds_nothing_typed(self) -> None:
        job = a_new_job()
        self.assert_saved(self.post(**(job | words_everywhere("Zebra", job))))
        number = Job.objects.get(role="Zebra").pk
        opened = self.form_as_opened()
        row = next(name for name, value in opened.items() if value == str(number) and name.startswith("jobs-"))
        place = row.removesuffix("-id")
        self.assert_saved(self.post(**words_everywhere("Zebra two", opened)))
        self.assert_saved(self.post(**{f"{place}-DELETE": "on"}))
        self.assertFalse(Job.objects.filter(pk=number).exists())
        entries = LogEntry.objects.all()
        self.assertEqual(len(entries), 3)
        history = "\n".join(
            part for entry in entries for part in (entry.object_repr, entry.change_message, entry.get_change_message())
        )
        readable = "\n".join(entry.get_change_message() for entry in entries)
        self.assertEqual(readable.count(f"Job {number}"), 3, readable)
        self.assertNotIn("Zebra", history)
        self.assertNotIn("None", history)

    def test_saving_writes_nothing_typed_to_the_log(self) -> None:
        lines: list[str] = []

        class Keep(logging.Handler):
            def emit(self, record: logging.LogRecord) -> None:
                lines.append(self.format(record))

        handler = Keep()
        for logger in (logging.getLogger(), logging.getLogger("django")):  # django's doesn't pass its messages up
            self.addCleanup(logger.setLevel, logger.level)
            self.addCleanup(logger.removeHandler, handler)
            logger.setLevel(logging.DEBUG)
            logger.addHandler(handler)
        logging.getLogger("django.request").debug("heard")
        logging.getLogger("home").debug("heard")
        self.assertEqual(lines, ["heard", "heard"])

        job = a_new_job()
        opened = self.form_as_opened()
        self.assert_saved(self.post_as(opened, **(job | words_everywhere("Zebra", opened | job))))
        refused = self.post_as(opened, **words_everywhere("Zebra" * 300, opened))
        self.assertContains(refused, "Zebra")
        self.assertNotIn("Zebra", "\n".join(lines))


class TwoPressesTests(TransactionTestCase):
    """What happens at the same moment: each request has a database connection of its own."""

    def setUp(self) -> None:
        self.owner = get_user_model().objects.create_superuser("owner")

    def signed_in(self) -> Client:
        client = Client()
        client.force_login(self.owner)
        return client

    def press_twice(self, path: str, sent: Sent) -> list[Any]:
        together = threading.Barrier(2)

        def press(client: Client) -> Any:
            try:
                together.wait(timeout=10)
                return client.post(path, sent, follow=True)
            finally:
                connection.close()

        with ThreadPoolExecutor(2) as pool:
            return list(pool.map(press, [self.signed_in(), self.signed_in()]))

    def test_two_presses_of_one_save_add_one_job(self) -> None:
        for first_ever in (True, False):
            for attempt in range(5):  # chance decides which comes first
                with self.subTest(first_ever=first_ever, attempt=attempt):
                    AboutMe.objects.all().delete()
                    if not first_ever:
                        AboutMe.objects.create(name="Robin Sample")
                    path = ADD if first_ever else CHANGE
                    sent = boxes(self.signed_in().get(path)) | a_new_job(0) | {"jobs-0-about_me": "", "_save": "Save"}
                    for answer in self.press_twice(path, sent):
                        self.assertContains(answer, HIDDEN)
                    self.assertEqual(AboutMe.objects.count(), 1)
                    self.assertEqual(Job.objects.count(), 1)

    def test_a_save_under_way_cannot_undo_hiding_the_page(self) -> None:
        """The guide hides the page with a command, which knows nothing of the form's lock."""
        AboutMe.objects.create(shown=True, name="Robin Sample", bold_line="A line")
        client = self.signed_in()
        sent = boxes(client.get(CHANGE)) | {"intro": "New", "_save": "Save"}

        def hide() -> int:
            try:
                return AboutMe.objects.update(shown=False, saved_at=timezone.now(), saved_form="")
            finally:
                connection.close()

        save = AboutMeAdmin.save_model
        with ThreadPoolExecutor(1) as pool:

            def hide_meanwhile(*args: Any) -> None:
                self.hiding = pool.submit(hide)
                wait([self.hiding], timeout=0.5)
                save(*args)

            with patch.object(AboutMeAdmin, "save_model", autospec=True, side_effect=hide_meanwhile):
                self.assertEqual(client.post(CHANGE, sent).status_code, 302)
            self.assertEqual(self.hiding.result(timeout=10), 1)
        self.assertFalse(AboutMe.objects.get().shown)
