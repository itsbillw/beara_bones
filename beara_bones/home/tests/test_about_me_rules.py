"""The About me page's tables and their rules: years, pasted lists, links and the order of entries."""

import re
from datetime import date
from pathlib import Path

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase

import home
from home.about_me_rules import check_link, check_year, split_lines, years_text
from home.models import AboutMe, Course, Interest, Job, RightNowLine, WorkCard


class YearsTests(SimpleTestCase):
    def test_years_read_as_the_design_says(self):
        for (start, end), text in {
            (2022, None): "2022 to now",
            (2018, 2022): "2018 to 2022",
            (None, 2019): "2019",
            (2019, 2019): "2019",
            (None, None): "",
        }.items():
            with self.subTest(text):
                self.assertEqual(years_text(start, end), text)

    def test_mistyped_years_are_refused(self):
        for year in (0, 22, 1949, 20222):
            with (
                self.subTest(year),
                self.assertRaisesMessage(ValidationError, "Use all four digits of the year, such as 2022."),
            ):
                check_year(year)
        check_year(1950)
        check_year(date.today().year)

    def test_a_year_to_come_is_allowed_up_to_ten_ahead(self):
        check_year(date.today().year + 10)
        self.assertRaises(ValidationError, check_year, date.today().year + 11)


class PastedListTests(SimpleTestCase):
    def test_bullets_and_empty_lines_go(self):
        pasted = "• Cut errors by a third\r\n\r\n•\tLed a team\n* Wrote it up\n  \n– Spoke about it\n-5% costs"
        self.assertEqual(
            split_lines(pasted), ["Cut errors by a third", "Led a team", "Wrote it up", "Spoke about it", "-5% costs"]
        )

    def test_a_bullet_with_nothing_after_it_is_an_empty_line(self):
        self.assertEqual(split_lines("• \n•\n - \t\n*\n–\nLed a team"), ["Led a team"])

    def test_any_space_after_a_bullet_counts(self):
        pasted = "•\u00a0Led a team\n-\u2003Wrote it up\n*\u202fSpoke about it\n-5% costs"
        self.assertEqual(split_lines(pasted), ["Led a team", "Wrote it up", "Spoke about it", "-5% costs"])


class LinkTests(SimpleTestCase):
    def test_links_to_this_site_and_https_are_accepted(self):
        for link in ("/data/how-it-works", "/data?league=39#table", "https://example.com/a"):
            with self.subTest(link):
                check_link(link)

    def test_anything_else_is_refused(self):
        for link in (
            "javascript:alert(1)",
            "http://example.com",
            "//example.com",
            "/\\example.com",
            "data",
            "https://",
            "/a b",
            "/\texample.com",
            "https://example.com\\@example.org",
            " https://example.com",
            "ftp://example.com",
        ):
            with (
                self.subTest(link),
                self.assertRaisesMessage(
                    ValidationError, "Start with / for a page on this site, or with https:// for another site."
                ),
            ):
                check_link(link)


class TableTests(TestCase):
    def test_the_database_change_only_creates_tables(self):  # criterion 18, asked as the undo guide asks it
        text = (Path(home.__file__).parent / "migrations/0003_about_me.py").read_text()
        self.assertEqual(
            set(re.findall(r"migrations\.[A-Z]\w+", text)), {"migrations.Migration", "migrations.CreateModel"}
        )
        self.assertFalse(AboutMe.objects.exists())

    def test_a_name_never_holds_what_was_typed(self):
        me = AboutMe.objects.create(name="Typed")
        job = Job.objects.create(about_me=me, role="Typed", from_year=2020)
        number = job.pk
        self.assertEqual((str(me), str(job)), ("About me", f"Job {number}"))
        job.delete()  # Django empties the key: a trial wrote "Job None"
        self.assertEqual(str(job), f"Job {number}")

    def test_no_kind_of_entry_is_named_by_what_is_in_it(self):
        me = AboutMe.objects.create()
        for entry in (
            RightNowLine(about_me=me, label="Typed", text="Typed"),
            WorkCard(about_me=me, title="Typed"),
            Course(about_me=me, title="Typed"),
            Interest(about_me=me, title="Typed"),
        ):
            with self.subTest(type(entry).__name__):
                entry.save()
                name = str(entry)
                self.assertNotIn("Typed", name)
                self.assertTrue(name.endswith(f" {entry.pk}"), name)

    def test_the_form_titles_each_entry(self):
        job = Job(role="Senior product manager", from_year=2022)
        self.assertEqual(job.heading, "Senior product manager, 2022 to now")
        self.assertEqual(RightNowLine(label="Learning").heading, "Learning")
        for entry in (WorkCard(title="T"), Course(title="T"), Interest(title="T")):
            with self.subTest(type(entry).__name__):
                self.assertEqual(entry.heading, "T")

    def test_a_half_filled_job_is_titled_by_what_is_there(self):
        # After a refused save the form shows jobs with parts still empty.
        self.assertEqual(Job(from_year=2022).heading, "2022 to now")
        self.assertEqual(Job(role="Senior product manager").heading, "Senior product manager")
        self.assertEqual(Job().heading, "")

    def test_a_job_gives_its_years_and_lists(self):
        job = Job(from_year=2018, to_year=2022, results="• One\r\n• Two", skills="SQL\n\nResearch")
        self.assertEqual(job.years, "2018 to 2022")
        self.assertEqual(job.result_lines, ["One", "Two"])
        self.assertEqual(job.skill_lines, ["SQL", "Research"])
        self.assertEqual(Course(to_year=2019).years, "2019")

    def test_a_job_has_more_when_any_of_its_three_texts_is_filled_in(self):
        self.assertFalse(Job().has_more)
        for box in ("what_you_did", "results", "skills"):
            with self.subTest(box):
                self.assertTrue(Job(**{box: "x"}).has_more)

    def test_a_job_has_no_more_when_its_texts_would_show_nothing(self):
        for box, text in (("what_you_did", " \r\n\u00a0"), ("results", "• \n\n-"), ("skills", "*\t\n  ")):
            with self.subTest(box):
                self.assertFalse(Job(**{box: text}).has_more)

    def test_what_goes_on_comes_first_and_no_years_comes_last(self):
        me = AboutMe.objects.create()
        want = [(2024, None), (2022, None), (2020, 2022), (2018, 2022), (None, 2019), (None, None)]
        for start, end in reversed(want):
            Course.objects.create(about_me=me, title="C", from_year=start, to_year=end)
        self.assertEqual(list(me.courses.values_list("from_year", "to_year")), want)

    def test_jobs_are_in_the_same_order(self):
        me = AboutMe.objects.create()
        want = [(2024, None), (2022, None), (2020, 2022), (2018, 2022), (2010, 2019)]
        for start, end in reversed(want):
            Job.objects.create(about_me=me, role="R", from_year=start, to_year=end)
        self.assertEqual(list(me.jobs.values_list("from_year", "to_year")), want)

    def test_the_other_lists_follow_their_position_then_the_order_they_were_added(self):
        me = AboutMe.objects.create()
        for entries, model, extra in (
            (me.right_now, RightNowLine, {"text": "x"}),
            (me.cards, WorkCard, {}),
            (me.interests, Interest, {}),
        ):
            with self.subTest(model.__name__):
                box = "label" if model is RightNowLine else "title"
                for position, words in ((2, "last"), (1, "first"), (1, "second")):
                    model.objects.create(about_me=me, position=position, **{box: words}, **extra)
                self.assertEqual([entry.heading for entry in entries.all()], ["first", "second", "last"])

    def test_a_new_entry_is_hidden_and_only_the_tick_can_be_edited_of_the_rest(self):
        me = AboutMe.objects.create()
        self.assertEqual((me.pk, me.shown, me.right_now_updated, me.saved_form), (1, False, None, ""))
        editable = {field.name for field in AboutMe._meta.fields if field.editable}
        self.assertIn("shown", editable)
        self.assertEqual(editable & {"id", "right_now_updated", "saved_at", "saved_form"}, set())

    def test_long_boxes_are_limited_on_the_record_too(self):
        me = AboutMe(intro="x" * 601)
        self.assertRaises(ValidationError, me.full_clean)

    def test_every_long_box_has_the_limit_it_says(self):
        for model, box, most in (
            (AboutMe, "intro", 600),
            (WorkCard, "text", 300),
            (Job, "what_you_did", 800),
            (Job, "results", 1000),
            (Job, "skills", 300),
            (Interest, "text", 200),
        ):
            with self.subTest(f"{model.__name__}.{box}"):
                field = model._meta.get_field(box)
                field.clean("x" * most, None)
                self.assertRaises(ValidationError, field.clean, "x" * (most + 1), None)

    def test_rules_across_two_boxes(self):
        me = AboutMe.objects.create()
        for entry, box, message in (
            (Job(about_me=me, role="R", from_year=2020, to_year=2019), "to_year", "This is before the year in From."),
            (Job(about_me=me, role="R", to_year=2019), "from_year", "This field cannot be null."),
            (Course(about_me=me, title="C", from_year=2020), None, None),
            (Course(about_me=me, title="C", to_year=2019), None, None),
            (
                WorkCard(about_me=me, title="T", link_address="/data"),
                "link_words",
                "Say what the link leads to, or empty the address.",
            ),
            (
                WorkCard(about_me=me, title="T", link_words="See"),
                "link_address",
                "Add the address, or empty the link words.",
            ),
        ):
            with self.subTest(entry=type(entry).__name__, box=box):
                if box is None:
                    entry.full_clean()
                    continue
                with self.assertRaises(ValidationError) as caught:
                    entry.full_clean()
                self.assertEqual(caught.exception.message_dict, {box: [message]})
