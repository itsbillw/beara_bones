"""Home app models: the text of the About me page (ADR-0031).

One `AboutMe` entry, and its lines, cards, jobs, courses and interests. No `__str__` returns what was typed:
the admin's history keeps those names, and would keep words that were since taken off the page.
"""

from typing import Any

from django.core.exceptions import ValidationError
from django.core.validators import MaxLengthValidator
from django.db import models
from django.db.models import Case, F, When
from django.db.models.functions import Coalesce

from home.about_me_rules import check_link, check_year, split_lines, years_text

# One order for jobs and courses, so that the page and the form can't differ: no years at all last, then
# what is still going on, then the latest to end, then the latest to start.
NEWEST_FIRST = (
    Case(When(from_year=None, to_year=None, then=2), When(to_year=None, then=0), default=1),
    F("to_year").desc(nulls_last=True),
    Coalesce("from_year", "to_year").desc(),
    "pk",
)


def _line(most: int, *, needed: bool = False) -> models.CharField[str, str]:
    return models.CharField(max_length=most, blank=not needed)


def _several_lines(most: int) -> models.TextField[str, str]:
    # Django doesn't check a TextField's max_length on its own.
    return models.TextField(max_length=most, blank=True, validators=[MaxLengthValidator(most)])


class AboutMe(models.Model):
    """The one entry. Its key is always 1, which keeps it to one."""

    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    shown = models.BooleanField(default=False)

    name = _line(60)
    role = _line(80)
    bold_line = _line(80)
    bold_line_in_colour = _line(60)
    intro = _several_lines(600)
    tag_1 = _line(20)
    tag_2 = _line(20)
    tag_3 = _line(20)

    right_now_updated = models.DateField(null=True, blank=True, editable=False)
    saved_at = models.DateTimeField(auto_now=True)
    saved_form = models.CharField(max_length=64, blank=True, editable=False)

    class Meta:
        verbose_name = "About me"
        verbose_name_plural = "About me"

    def __str__(self) -> str:
        return "About me"


def _about_me(related_name: str) -> models.ForeignKey[AboutMe, AboutMe]:
    return models.ForeignKey(AboutMe, on_delete=models.CASCADE, related_name=related_name)


class Entry(models.Model):
    """What the five lists share. Each declares its own `about_me` link, for its related name."""

    _deleted_number: int | None = None

    class Meta:
        abstract = True

    def __str__(self) -> str:
        return f"{str(self._meta.verbose_name).capitalize()} {self.pk or self._deleted_number}"

    def delete(self, *args: Any, **kwargs: Any) -> tuple[int, dict[str, int]]:
        # Django empties the key, and the admin's history asks for the name afterwards.
        self._deleted_number = self.pk
        return super().delete(*args, **kwargs)

    @property
    def heading(self) -> str:
        """The title of this entry on the form."""
        raise NotImplementedError


class PlacedEntry(Entry):
    """An entry of a list that the owner orders by number."""

    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        abstract = True
        ordering = ["position", "pk"]


class DatedEntry(Entry):
    """An entry that sorts itself by its years. Each declares its own, as only a job needs From."""

    from_year: models.IntegerField[Any, Any]
    to_year: models.IntegerField[Any, Any]

    class Meta:
        abstract = True
        ordering = NEWEST_FIRST

    @property
    def years(self) -> str:
        return years_text(self.from_year, self.to_year)

    def clean(self) -> None:
        # Either may be empty here: a missing From is reported by its own box.
        if self.from_year is not None and self.to_year is not None and self.to_year < self.from_year:
            raise ValidationError({"to_year": "This is before the year in From."})


class RightNowLine(PlacedEntry):
    about_me = _about_me("right_now")
    label = _line(30, needed=True)
    text = _line(160, needed=True)

    @property
    def heading(self) -> str:
        return self.label


class WorkCard(PlacedEntry):
    about_me = _about_me("cards")
    title = _line(50, needed=True)
    text = _several_lines(300)
    link_words = _line(40)
    link_address = models.CharField(max_length=200, blank=True, validators=[check_link])

    @property
    def heading(self) -> str:
        return self.title

    def clean(self) -> None:
        if self.link_address and not self.link_words:
            raise ValidationError({"link_words": "Say what the link leads to, or empty the address."})
        if self.link_words and not self.link_address:
            raise ValidationError({"link_address": "Add the address, or empty the link words."})


class Job(DatedEntry):
    about_me = _about_me("jobs")
    role = _line(80, needed=True)
    place = _line(80)
    from_year = models.IntegerField(validators=[check_year])
    to_year = models.IntegerField(null=True, blank=True, validators=[check_year])
    what_you_did = _several_lines(800)
    results = _several_lines(1000)
    skills = _several_lines(300)

    @property
    def heading(self) -> str:
        return ", ".join(part for part in (self.role, self.years) if part)

    @property
    def result_lines(self) -> list[str]:
        return split_lines(self.results)

    @property
    def skill_lines(self) -> list[str]:
        return split_lines(self.skills)

    @property
    def has_more(self) -> bool:
        # Only what would show: a job mustn't open onto nothing.
        return bool(self.what_you_did.strip() or self.result_lines or self.skill_lines)


class Course(DatedEntry):
    about_me = _about_me("courses")
    title = _line(100, needed=True)
    place = _line(80)
    from_year = models.IntegerField(null=True, blank=True, validators=[check_year])
    to_year = models.IntegerField(null=True, blank=True, validators=[check_year])

    @property
    def heading(self) -> str:
        return self.title


class Interest(PlacedEntry):
    class Icon(models.TextChoices):
        FOOTBALL = "football", "Football"
        BOOKS = "books", "Books"
        SERVERS = "servers", "Home servers"
        CODE = "code", "Code"

    about_me = _about_me("interests")
    icon = models.CharField(max_length=10, choices=Icon, blank=True)
    title = _line(40, needed=True)
    text = _several_lines(200)

    @property
    def heading(self) -> str:
        return self.title
