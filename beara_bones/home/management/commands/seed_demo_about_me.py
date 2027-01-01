"""Fill the About me page with a made-up person, for local development and the checks.

    uv run python beara_bones/manage.py seed_demo_about_me

Robin Sample's page is shown, with something in every list. Running it again replaces Robin with a
fresh Robin.

It refuses unless settings.DEBUG is on or --force is given, as the page would show Robin to everybody.
Forced or not, it refuses if the entry holds anybody else, so it can't write over the owner's text.
"""

from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import models, transaction
from django.utils import timezone

from home.models import AboutMe, Course, Interest, Job, RightNowLine, WorkCard

DEMO_NAME = "Robin Sample"

ABOUT_ME = {
    "name": DEMO_NAME,
    "role": "product manager",
    "bold_line": "I turn messy data into",
    "bold_line_in_colour": "things people can use.",
    "intro": (
        "I've spent eleven years working out what people need from data, then building it with the teams "
        "around me. I care most about the part where somebody who isn't an expert gets an answer on their own."
    ),
    "tag_1": "Product",
    "tag_2": "Data",
    "tag_3": "Open source",
}

RIGHT_NOW = [
    ("Working on", "Live arrival times that bus passengers believe, at Harbour Transit"),
    ("Learning", "How to test a forecast before anybody relies on it"),
    ("Building", "This site, in the evenings"),
]

# (title, text, link words, link address)
CARDS = [
    (
        "Start with the question",
        "Before a dashboard, I ask what somebody will do differently once they've seen it.",
        "See it on the football page",
        "/data",
    ),
    (
        "Show the working",
        "People trust a number more when they can see where it came from.",
        "How the data gets here",
        "/data/how-it-works",
    ),
    (
        "Say what doesn't work",
        "I keep a public list of what's weak or unfinished, worst first.",
        "Read the project map",
        "https://github.com/itsbillw/beara_bones/blob/main/docs/PROJECT_MAP.md",
    ),
]

JOBS: list[dict[str, Any]] = [
    {
        "role": "Senior product manager",
        "place": "Harbour Transit",
        "from_year": 2022,
        "what_you_did": "I look after the information passengers see: arrival times, delays and planned works.",
        "results": (
            "Replaced four separate arrival feeds with one\nCut wrong arrival times by a third in the first year"
        ),
        "skills": "Forecasting\nUser research",
    },
    {
        "role": "Data product manager",
        "place": "Fernleaf Energy",
        "from_year": 2018,
        "to_year": 2022,
        "what_you_did": "I built the first tools that let customers compare their energy use with similar homes.",
    },
    {
        "role": "Data analyst",
        "place": "Oakmoor Libraries",
        "from_year": 2015,
        "to_year": 2018,
        "what_you_did": "I worked out which branches were busy when, and the opening hours changed to match.",
    },
]

COURSES: list[dict[str, Any]] = [
    {"title": "Certificate in user research", "place": "Open Workshop", "to_year": 2019},
    {"title": "BSc Geography", "place": "University of Port Ellery", "from_year": 2012, "to_year": 2015},
]

# (icon, title, text)
INTERESTS = [
    (
        Interest.Icon.FOOTBALL,
        "Football",
        "Lower-league away days, and arguing about expected goals on the train home.",
    ),
    (Interest.Icon.SERVERS, "Home servers", "Small computers doing jobs that somebody else's cloud used to do."),
    (Interest.Icon.BOOKS, "Reading", "Mostly history, and always two books at once."),
]


def _add(row: models.Model) -> None:
    # What the form would refuse, the demo can't hold.
    row.full_clean()
    row.save(force_insert=True)


class Command(BaseCommand):
    help = "Fill the About me page with a made-up person, for local development."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "--force",
            action="store_true",
            help="Fill it even with DEBUG off (the page then shows the made-up person to everybody)",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        if not (settings.DEBUG or options["force"]):
            raise CommandError(
                "seed_demo_about_me is for local development: DEBUG is off, so this looks like production. "
                "The page would show a made-up person to everybody; pass --force to fill it anyway."
            )
        with transaction.atomic():
            self._seed()
        self.stdout.write(self.style.SUCCESS(f"The About me page now shows {DEMO_NAME}, who is made up."))

    def _seed(self) -> None:
        # Locked, so that a save in the admin can't land between the check and the delete.
        old = AboutMe.objects.select_for_update().first()
        if old is not None:
            if old.name != DEMO_NAME:
                raise CommandError("The About me entry holds somebody else's text, so nothing was changed.")
            old.delete()  # its lists go with it

        me = AboutMe(shown=True, right_now_updated=timezone.localdate(), **ABOUT_ME)
        _add(me)
        for position, (label, text) in enumerate(RIGHT_NOW, start=1):
            _add(RightNowLine(about_me=me, position=position, label=label, text=text))
        for position, (title, text, link_words, link_address) in enumerate(CARDS, start=1):
            _add(
                WorkCard(
                    about_me=me,
                    position=position,
                    title=title,
                    text=text,
                    link_words=link_words,
                    link_address=link_address,
                )
            )
        for job in JOBS:
            _add(Job(about_me=me, **job))
        for course in COURSES:
            _add(Course(about_me=me, **course))
        for position, (icon, title, text) in enumerate(INTERESTS, start=1):
            _add(Interest(about_me=me, position=position, icon=icon, title=title, text=text))
