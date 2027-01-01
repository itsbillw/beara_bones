"""The made-up person on the About me page, and where the command that loads them refuses."""

from unittest import mock

from django.core.exceptions import ValidationError
from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from home.models import AboutMe, Course, Interest, Job, RightNowLine, WorkCard

LISTS = ("right_now", "cards", "jobs", "courses", "interests")


def seed(*args: str) -> None:
    call_command("seed_demo_about_me", *args, verbosity=0)


class DemoPersonTests(TestCase):  # tests run with DEBUG off, as the live site does
    def test_it_refuses_where_debug_is_off(self):
        with self.assertRaisesMessage(CommandError, "DEBUG is off"):
            seed()
        self.assertFalse(AboutMe.objects.exists())

    @override_settings(DEBUG=True)
    def test_it_needs_no_force_where_debug_is_on(self):
        seed()
        self.assertEqual(AboutMe.objects.get().name, "Robin Sample")

    def test_even_forced_it_never_writes_over_anybody_else(self):
        for words in ({"name": "Somebody Else"}, {"name": "", "intro": "Half written"}):
            with self.subTest(words):
                AboutMe.objects.all().delete()
                AboutMe.objects.create(**words)
                with self.assertRaisesMessage(CommandError, "holds somebody else's text"):
                    seed("--force")
                self.assertEqual(AboutMe.objects.values("name", "intro").get(), {"name": "", "intro": "", **words})
                self.assertFalse(Job.objects.exists())

    @override_settings(DEBUG=True)
    def test_without_force_it_never_writes_over_anybody_else(self):
        AboutMe.objects.create(name="Somebody Else")
        with self.assertRaisesMessage(CommandError, "holds somebody else's text"):
            seed()
        self.assertEqual(AboutMe.objects.values("name", "intro").get(), {"name": "Somebody Else", "intro": ""})
        self.assertFalse(Job.objects.exists())

    def test_running_it_twice_leaves_one_robin(self):
        for _ in range(2):
            seed("--force")
        me = AboutMe.objects.get()
        self.assertEqual((me.name, me.shown), ("Robin Sample", True))
        self.assertEqual([getattr(me, n).count() for n in LISTS], [3, 3, 3, 2, 3])
        # Nothing is left over from the first run.
        self.assertEqual(
            [model.objects.count() for model in (RightNowLine, WorkCard, Job, Course, Interest)], [3, 3, 3, 2, 3]
        )

    def test_robin_has_what_the_page_needs_to_show_every_part(self):
        seed("--force")
        me = AboutMe.objects.get()
        self.assertEqual((me.tag_1, me.tag_2, me.tag_3), ("Product", "Data", "Open source"))
        self.assertEqual(me.right_now_updated, timezone.localdate())
        self.assertEqual(
            [card.link_address for card in me.cards.all()],
            ["/data", "/data/how-it-works", "https://github.com/itsbillw/beara_bones/blob/main/docs/PROJECT_MAP.md"],
        )
        first_job = me.jobs.all()[0]
        self.assertEqual(first_job.years, "2022 to now")
        self.assertEqual((len(first_job.result_lines), len(first_job.skill_lines)), (2, 2))
        self.assertEqual([interest.icon for interest in me.interests.all()], ["football", "servers", "books"])

    def test_a_row_the_form_would_refuse_leaves_the_old_robin_whole(self):
        seed("--force")
        AboutMe.objects.update(intro="As it was")
        with (
            mock.patch.object(Interest, "full_clean", side_effect=ValidationError("refused")),
            self.assertRaises(ValidationError),
        ):
            seed("--force")
        me = AboutMe.objects.get()
        self.assertEqual(me.intro, "As it was")
        self.assertEqual([getattr(me, n).count() for n in LISTS], [3, 3, 3, 2, 3])
