"""Browser tests of the two About pages, and of the form behind /about/me. The pages fit any screen, and work with a
keyboard alone or without JavaScript.

make test-e2e            # or: E2E=1 uv run pytest beara_bones/e2e/test_about_me.py
"""

import re
from io import StringIO
from typing import Any

from django.contrib.auth.models import User
from django.contrib.sessions.models import Session
from django.core.management import call_command
from django.db import models
from django.utils.crypto import get_random_string
from home.models import AboutMe, Course, Job
from home.tests.test_about_me_page import fill
from playwright.sync_api import Locator, Route, expect

from .test_accessibility import AxeTestCase

# The text in <main> that leaves the screen. The page's width can't show it: .landing cuts off what is too wide,
# so the page never scrolls sideways.
RUNS_OFF = """() => {
  const found = [];
  const walk = document.createTreeWalker(document.querySelector("main"), NodeFilter.SHOW_TEXT);
  while (walk.nextNode()) {
    const range = document.createRange();
    range.selectNodeContents(walk.currentNode);
    const off = [...range.getClientRects()].some(
      (box) => box.width > 1 && (box.left < -1 || box.right > innerWidth + 1),
    );
    if (off && walk.currentNode.data.trim()) found.push(walk.currentNode.data.trim().slice(0, 40));
  }
  return found;
}"""

# The sections slide up as they come into view. True once the heading is where it was at the look before.
LIES_STILL = """() => {
  const top = document.querySelector("#experience h2").getBoundingClientRect().top;
  const still = top === window.lastTop;
  window.lastTop = top;
  return still;
}"""

# What can be pushed sideways on the form: the page itself, or a part of it. A one-line box may be.
SCROLLS_SIDEWAYS = """() => [document.documentElement, ...document.querySelectorAll("main *")]
  .filter((element) => !element.matches("input, textarea") && element.scrollWidth > element.clientWidth + 1)
  .filter((element) => element.matches("html") || /auto|scroll/.test(getComputedStyle(element).overflowX))
  .map((element) => `${element.tagName} ${element.id}`)"""

# Each list's heading on the form, what one entry is called, and something for every box of it.
LISTS: dict[str, tuple[str, str, dict[str, str]]] = {
    "right_now": ("Right now", "line", {"position": "1", "label": "Reading", "text": "A book about maps"}),
    "cards": (
        "How I work",
        "card",
        {
            "position": "1",
            "title": "Ask first",
            "text": "I ask before I build.",
            "link_words": "See how",
            "link_address": "/data",
        },
    ),
    "jobs": (
        "Experience",
        "job",
        {
            "role": "Product manager",
            "place": "A transport company",
            "from_year": "2019",
            "to_year": "2023",
            "what_you_did": "I looked after the timetable.",
            "results": "Fewer late buses",
            "skills": "Listening",
        },
    ),
    "courses": (
        "Education",
        "course",
        {"title": "BSc Geography", "place": "A university", "from_year": "2012", "to_year": "2015"},
    ),
    "interests": (
        "Interests",
        "interest",
        {"position": "1", "icon": "books", "title": "Maps", "text": "Old ones above all."},
    ),
}
NOT_IN_WORDS = ("position", "icon", "link_address", "from_year", "to_year")  # on the page as something else


def longest(field: models.Field[Any, Any]) -> str:
    """As much as the box takes, starting with one word of 60 letters, or as many as fit."""
    most = field.max_length
    assert most, f"{field} has no limit"
    return f"{'W' * min(60, most)} {'and so on ' * most}"[:most].strip()


class AboutMePageTests(AxeTestCase):
    def setUp(self) -> None:
        super().setUp()
        call_command("seed_demo_about_me", "--force", stdout=StringIO())

    def runs_off(self) -> list[str]:
        found: list[str] = self.page.evaluate(RUNS_OFF)
        return found

    def tab_to(self, target: Locator) -> None:
        for _ in range(60):
            self.page.keyboard.press("Tab")
            if target.evaluate("element => element === document.activeElement"):
                return
        self.fail(f"Tab never reaches {target}")

    def _fits_and_passes(self, path: str, width: int) -> None:
        self.page.set_viewport_size({"width": width, "height": 900})
        self.visit(path)
        expect(self.page.locator(".view-switch")).to_be_visible()
        # The check goes first. Measuring the text inside a closed job leaves colour changes there that it waits for.
        self.check(f"{path} at {width}")
        self.assertEqual(self.runs_off(), [])

    # One test for each page and width, as the check is slow and tests can run side by side.
    def test_about_fits_and_passes_the_accessibility_check_at_1280(self) -> None:
        self._fits_and_passes("/about", 1280)

    def test_about_fits_and_passes_the_accessibility_check_at_390(self) -> None:
        self._fits_and_passes("/about", 390)

    def test_about_fits_and_passes_the_accessibility_check_at_320(self) -> None:
        self._fits_and_passes("/about", 320)

    def test_about_me_fits_and_passes_the_accessibility_check_at_1280(self) -> None:
        self._fits_and_passes("/about/me", 1280)

    def test_about_me_fits_and_passes_the_accessibility_check_at_390(self) -> None:
        self._fits_and_passes("/about/me", 390)

    def test_about_me_fits_and_passes_the_accessibility_check_at_320(self) -> None:
        self._fits_and_passes("/about/me", 320)

    def test_the_longest_text_fits_a_small_phone(self) -> None:
        fill(longest, rows=3)
        self.page.set_viewport_size({"width": 320, "height": 900})
        self.visit("/about/me")
        self.page.evaluate("() => document.querySelectorAll('details').forEach(job => { job.open = true; })")
        expect(self.page.locator(".job-results")).to_have_count(3)
        for results in self.page.locator(".job-results").all():
            expect(results).to_be_visible()
        self.assertEqual(self.runs_off(), [])

    def test_a_long_word_in_a_title_is_not_broken_on_the_smallest_phones(self) -> None:
        Job.objects.filter(role="Senior product manager").update(role="Telecommunications manager")
        Course.objects.filter(title="BSc Geography").update(title="Telecommunications studies")
        self.page.set_viewport_size({"width": 320, "height": 900})
        self.visit("/about/me")
        names = self.page.locator(".stack-name", has_text="Telecommunications")
        expect(names).to_have_count(2)
        for name in names.all():
            lines = name.evaluate(
                """element => {
                  const range = document.createRange();
                  range.setStart(element.firstChild, 0);
                  range.setEnd(element.firstChild, "Telecommunications".length);
                  return range.getClientRects().length;
                }"""
            )
            self.assertEqual(lines, 1, name.inner_text())

    def test_with_a_keyboard_alone(self) -> None:
        self.visit("/about")
        self.tab_to(self.page.get_by_role("link", name="About me", exact=True))
        self.page.keyboard.press("Enter")
        self.page.wait_for_url("**/about/me")
        jobs = self.page.locator("#experience details")
        self.assertEqual([job.get_attribute("open") for job in jobs.all()], ["", None, None])
        self.tab_to(jobs.nth(1).locator("summary"))
        self.page.keyboard.press("Enter")
        expect(jobs.nth(1).locator(".stack-body")).to_be_visible()
        self.assertEqual([job.get_attribute("open") for job in jobs.all()], ["", "", None])
        self.assertNoBrowserErrors()

    def test_see_my_experience_stops_where_the_heading_shows(self) -> None:
        context = self.browser.new_context(viewport={"width": 390, "height": 800})  # with motion, unlike the others
        self.addCleanup(context.close)
        page = self._new_page(context)
        page.goto(self.url("/about/me"))
        page.get_by_role("link", name="See my experience").click()
        page.wait_for_url("**#experience")
        page.wait_for_function(LIES_STILL, polling=200)
        heading = page.locator("#experience h2").bounding_box()
        header = page.locator("#site-header").bounding_box()
        assert heading and header
        self.assertGreaterEqual(heading["y"], header["height"])
        self.assertLess(heading["y"] + heading["height"], 800)  # in the window, not still far down the page

    def test_the_switch_is_easy_to_hit_and_shows_the_focus(self) -> None:
        self.page.set_viewport_size({"width": 320, "height": 900})
        self.visit("/about/me")
        for half in self.page.locator(".view-switch a").all():
            box = half.bounding_box()
            assert box
            self.assertGreaterEqual(min(box["width"], box["height"]), 44)
            self.tab_to(half)
            self.assertNotEqual(half.evaluate("element => getComputedStyle(element).outlineStyle"), "none")

    def test_without_javascript(self) -> None:
        context = self._new_context(viewport={"width": 1280, "height": 900}, java_script_enabled=False)
        self.addCleanup(context.close)
        page = context.new_page()
        page.set_default_timeout(5000)

        def coloured(selector: str) -> str:
            background: str = page.locator(selector).first.evaluate("e => getComputedStyle(e).backgroundImage")
            return background

        page.goto(self.url("/about"))
        for selector in (".about-title-pop", ".number-value"):
            self.assertNotEqual(coloured(selector), "none", selector)
        page.get_by_role("link", name="About me", exact=True).click()
        page.wait_for_url("**/about/me")
        self.assertNotEqual(coloured(".about-title-pop"), "none")
        for section_id in ("opening", "right-now", "how-i-work", "experience", "education", "away-from-work"):
            section = page.locator(f"#{section_id}")
            section.scroll_into_view_if_needed()
            expect(section).to_be_visible()
            expect(section).to_have_css("opacity", "1")
        second = page.locator("#experience details").nth(1)
        expect(second.locator(".stack-body")).not_to_be_visible()
        second.locator("summary").click()
        expect(second.locator(".stack-body")).to_be_visible()

    def test_both_pages_print_whole(self) -> None:
        """Nobody scrolls on paper, so nothing may wait for that. Nor is there a background to colour words with."""
        context = self.browser.new_context(viewport={"width": 1280, "height": 900})  # with motion, unlike the others
        self.addCleanup(context.close)
        page = self._new_page(context)
        page.emulate_media(media="print")
        for path in ("/about/me", "/about"):
            page.goto(self.url(path))
            sections = page.locator(".reveal")
            self.assertGreater(sections.count(), 4)
            faded = sections.evaluate_all(
                """all => all.filter((each) => getComputedStyle(each).opacity !== "1")
                  .map((each) => each.getAttribute("aria-labelledby"))"""
            )
            self.assertEqual(faded, [], path)
            see_through = page.locator("main *").evaluate_all(
                """all => all.filter((each) => getComputedStyle(each).color === "rgba(0, 0, 0, 0)")
                  .map((each) => each.textContent.trim())"""
            )
            self.assertEqual(see_through, [], path)

    def test_without_javascript_the_glows_stay_soft_on_a_dark_device(self) -> None:
        context = self._new_context(color_scheme="dark", java_script_enabled=False)
        self.addCleanup(context.close)
        page = context.new_page()
        for path in ("/about", "/about/me"):
            page.goto(self.url(path))
            opacity = page.locator(".blob--one").evaluate("e => Number(getComputedStyle(e).opacity)")
            self.assertLessEqual(opacity, 0.28, path)


class AboutMeFormTests(AxeTestCase):
    """What only a browser can show of the form in the admin."""

    FORM = "/admin/home/aboutme/1/change/"

    def setUp(self) -> None:
        super().setUp()
        call_command("seed_demo_about_me", "--force", stdout=StringIO())
        owner = self.sign_in()
        owner.is_staff = owner.is_superuser = True
        owner.save()
        self.visit(self.FORM)

    def save(self) -> None:
        self.page.locator("input[name=_save]").first.click()
        expect(self.page.locator(".messagelist .success")).to_be_visible()

    def test_back_never_puts_older_text_into_a_newer_form(self) -> None:
        """Back fetches the form anew. A browser then fills in what was typed there, which may be older by now."""
        intro, shown = self.page.locator("#id_intro"), self.page.locator("#id_shown")
        intro.fill("Older")
        self.save()
        intro.fill("Newer")
        shown.uncheck()
        self.save()
        for _ in range(2):
            self.page.go_back(wait_until="networkidle")
            expect(intro).to_have_value("Newer")
            expect(shown).not_to_be_checked()
        self.save()
        me = AboutMe.objects.get()
        self.assertEqual((me.intro, me.shown), ("Newer", False))

    def test_back_keeps_what_was_not_saved_yet(self) -> None:
        intro = self.page.locator("#id_intro")
        intro.fill("Typed")
        self.visit("/about")
        self.page.go_back(wait_until="networkidle")
        expect(intro).to_have_value("Typed")
        self.save()
        self.assertEqual(AboutMe.objects.get().intro, "Typed")

    def test_back_leaves_the_tick_off_without_the_address_after_the_hash(self) -> None:
        """No standard promises that the address tells forms apart, so the box refuses an older tick by itself."""

        def without_hash(route: Route) -> None:
            if route.request.method != "GET":
                route.continue_()
                return
            response = route.fetch()
            route.fulfill(response=response, body=re.sub(r'action="#[^"]*"', 'action=""', response.text()))

        self.page.route(f"**{self.FORM}", without_hash)
        self.visit(self.FORM)
        form, shown = self.page.locator("#aboutme_form"), self.page.locator("#id_shown")
        expect(form).to_have_attribute("action", "")
        shown.uncheck()
        shown.check()  # the owner's own tick, which is what a browser remembers
        self.visit("/about")
        AboutMe.objects.update(shown=False)  # hidden elsewhere
        self.page.go_back(wait_until="networkidle")
        expect(form).to_have_attribute("action", "")
        expect(shown).not_to_be_checked()

    def type_over(self, box: Locator, words: str) -> None:
        """As a person does: key by key, so that the browser can drop what the box doesn't take."""
        box.click()
        self.page.keyboard.press("ControlOrMeta+a")
        self.page.keyboard.press("Backspace")
        self.page.keyboard.type(words)

    def test_an_end_date_with_a_month_is_refused_and_kept(self) -> None:
        self.page.set_viewport_size({"width": 390, "height": 800})
        for summary in ("Experience", "Data analyst, 2015 to 2018"):
            self.page.locator("summary", has_text=summary).click()
        ended = self.page.locator("#id_jobs-2-to_year")
        self.type_over(ended, "June 2018")
        self.page.locator("input[name=_save]").first.click()
        said = self.page.locator(".messagelist")
        expect(said).to_have_text("Nothing was saved. Visitors still see the page as it was.")
        expect(self.page.locator("#id_jobs-2-to_year_error")).to_have_text("Use only the year, such as 2018.")
        expect(ended).to_be_visible()
        expect(ended).to_have_value("June 2018")
        self.assertTrue(ended.evaluate("box => box.scrollWidth <= box.clientWidth"), "the box cuts it off")
        self.visit("/about/me")
        expect(self.page.locator("#experience .stack-years").nth(2)).to_have_text("2015 to 2018")
        self.assertNoBrowserErrors()

    def test_a_position_in_words_is_refused_and_kept(self) -> None:
        self.page.locator("summary", has_text="Interests").click()
        position = self.page.locator("#id_interests-0-position")
        self.type_over(position, "first")
        self.page.locator("input[name=_save]").first.click()
        expect(self.page.locator("#id_interests-0-position_error")).to_have_text("Use a whole number, 0 or higher.")
        expect(position).to_have_value("first")

    def test_signing_in_in_another_tab_and_back_brings_the_text_back(self) -> None:
        """The way that the form itself describes, for when the sign-in has run out."""
        password = get_random_string(20)
        owner = User.objects.get(username="e2e")
        owner.set_password(password)
        owner.save()
        self.client.force_login(owner)
        session = self.client.cookies["sessionid"].value
        self.context.add_cookies([{"name": "sessionid", "value": session, "url": self.live_server_url}])
        self.visit(self.FORM)
        intro, place = self.page.locator("#id_intro"), self.page.locator("#id_jobs-1-place")
        shown = self.page.locator("#id_shown")
        intro.fill("Typed")
        shown.uncheck()
        for summary in ("Experience", "Data product manager"):
            self.page.locator("summary", has_text=summary).click()
        place.fill("Typed too")
        Session.objects.all().delete()
        self.page.locator("input[name=_save]").first.click()
        expect(self.page.locator("#id_password")).to_be_visible()

        tab = self._new_page(self.context)
        tab.goto(self.url("/admin/"))
        tab.locator("#id_username").fill("e2e")
        tab.locator("#id_password").fill(password)
        tab.locator("input[type=submit]").click()
        expect(tab.get_by_role("link", name="About me")).to_be_visible()

        self.page.go_back(wait_until="networkidle")
        expect(intro).to_have_value("Typed")
        expect(place).to_have_value("Typed too")
        expect(shown).to_be_checked()  # as saved, so the form says to look at it
        self.save()
        self.assertEqual(AboutMe.objects.get().intro, "Typed")
        self.assertEqual(Job.objects.get(role="Data product manager").place, "Typed too")

    def start_on_a_phone(self) -> None:
        AboutMe.objects.all().delete()
        self.page.set_viewport_size({"width": 390, "height": 800})
        self.visit("/admin/home/aboutme/")

    def add(self, name: str) -> None:
        _, thing, _ = LISTS[name]
        self.page.get_by_role("button", name=f"Add another {thing}").click()

    def assert_all_in_reach(self) -> None:
        """Nothing scrolls sideways, and every box and button in sight shows whole and can be pressed."""
        self.assertEqual(self.page.evaluate(SCROLLS_SIDEWAYS), [])
        reachable = self.page.locator("main :is(input, textarea, select, summary, a, button):visible").all()
        self.assertGreater(len(reachable), 10)
        for each in reachable:
            # Not where the browser would stop scrolling, which can leave a pixel of the lower edge outside.
            each.evaluate("element => element.scrollIntoView({ block: 'center' })")
            each.click(trial=True)  # fails if something lies on top
            expect(each).to_be_in_viewport(ratio=0.99)  # and if an edge is cut off

    def test_the_whole_form_can_be_filled_in_on_a_phone(self) -> None:
        self.start_on_a_phone()
        opening = {
            "name": "Robin Sample",
            "role": "product manager",
            "bold_line": "I turn messy data into",
            "bold_line_in_colour": "things people can use.",
            "intro": "I like plain words.",
            "tag_1": "Product",
            "tag_2": "Data",
            "tag_3": "Open source",
        }
        for box, words in opening.items():
            self.page.locator(f"#id_{box}").fill(words)
        self.assert_all_in_reach()
        for name, (heading, _, entry) in LISTS.items():
            self.page.locator("summary", has_text=heading).click()
            self.add(name)
            for box, words in entry.items():
                target = self.page.locator(f"#id_{name}-0-{box}")
                if box == "icon":
                    target.select_option(words)
                else:
                    target.fill(words)
            if name == "jobs":
                self.add(name)
                self.page.locator("#id_jobs-1-role").fill("Typed by mistake")
                self.page.locator("#jobs-1").get_by_role("button", name="Remove").click()
                expect(self.page.locator("#id_jobs-1-role")).to_have_count(0)
            self.assert_all_in_reach()
        self.save()
        expect(self.page.locator(".messagelist")).to_have_text("Saved. Only you can see this.")
        self.page.locator("summary", has_text="Experience").click()
        self.page.locator("summary", has_text="Product manager, 2019 to 2023").click()
        self.assert_all_in_reach()

        self.page.locator("#id_intro").fill("Not saved yet")
        with self.context.expect_page() as opened:
            self.page.get_by_role("link", name="View saved page").click()
        saved = opened.value
        saved.wait_for_url("**/about/me")
        entries = [entry for _, _, entry in LISTS.values()]
        typed = [words for entry in entries for box, words in entry.items() if box not in NOT_IN_WORDS]
        for words in (*opening.values(), *typed, "2019 to 2023", "2012 to 2015"):
            with self.subTest(words=words):
                expect(saved.locator("main").get_by_text(words).first).to_be_visible()
        expect(saved.get_by_role("link", name="See how")).to_have_attribute("href", "/data")
        expect(saved.get_by_text("Typed by mistake")).to_have_count(0)
        expect(self.page.locator("#id_intro")).to_have_value("Not saved yet")
        self.assertNoBrowserErrors()

    def test_adding_an_entry_leaves_the_other_titles_alone(self) -> None:
        """Django's script counts the entries anew, and takes any "#7" it finds for its own number."""
        Job.objects.filter(role="Data analyst").update(role="Analyst, team #7")
        self.visit(self.FORM)
        self.page.locator("summary", has_text="Experience").click()
        self.add("jobs")
        expect(self.page.locator("#jobs-2 h3")).to_have_text("Analyst, team #7, 2015 to 2018")

    def test_the_form_passes_the_accessibility_check(self) -> None:
        self.page.set_viewport_size({"width": 390, "height": 800})
        for summary in ("How I work", "Experience", "Senior product manager"):
            self.page.locator("summary", has_text=summary).click()
        expect(self.page.locator("#id_jobs-0-role")).to_be_visible()
        self.check("the About me form at 390")

    def test_a_double_click_on_save(self) -> None:
        """An extra: the browser may send one request only. test_about_me_form.py sends two at the same moment."""
        self.start_on_a_phone()
        self.page.locator("summary", has_text="Experience").click()
        self.add("jobs")
        self.page.locator("#id_jobs-0-role").fill("Product manager")
        self.page.locator("#id_jobs-0-from_year").fill("2019")
        self.page.locator("input[name=_save]").first.dblclick()
        expect(self.page.locator(".messagelist")).to_have_text("Saved. Only you can see this.")
        expect(self.page.locator("#jobs-0 h3")).to_have_text("Product manager, 2019 to now")
        self.assertEqual(Job.objects.count(), 1)
        self.assertNoBrowserErrors()
