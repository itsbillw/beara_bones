"""Browser tests of the two About pages, and of the form behind /about/me. The pages fit any screen, and work with a
keyboard alone or without JavaScript.

make test-e2e            # or: E2E=1 uv run pytest beara_bones/e2e/test_about_me.py
"""

from io import StringIO
from typing import Any

from django.core.management import call_command
from django.db import models
from home.models import AboutMe, Course, Job
from home.tests.test_about_me_page import fill
from playwright.sync_api import Locator, expect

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
