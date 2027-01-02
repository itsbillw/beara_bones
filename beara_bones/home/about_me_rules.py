"""The About me page's rules for years, pasted lists and links.

The models and their migration import this, so it imports no models.
"""

import re
import unicodedata
from datetime import date

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator

FIRST_YEAR = 1950
YEARS_AHEAD = 10  # a course may end in the future

# A bullet pasted from Word or a phone. Only with white space after it (Word may use a non-breaking space), or
# nothing at all, so that "-5% costs" stays whole.
_BULLET = re.compile(r"^[•\-*–](?:\s+|$)")

_BAD_LINK = "Start with / for a page on this site, or with https:// for another site."


def years_text(from_year: int | None, to_year: int | None) -> str:
    if from_year is None:
        return "" if to_year is None else str(to_year)
    if to_year is None:
        return f"{from_year} to now"
    return str(from_year) if from_year == to_year else f"{from_year} to {to_year}"


def split_lines(text: str) -> list[str]:
    """One entry for each line that says something, without its bullet."""
    lines = (_BULLET.sub("", line.strip()).strip() for line in text.splitlines())
    return [line for line in lines if line]


def check_year(value: int) -> None:
    if not FIRST_YEAR <= value <= date.today().year + YEARS_AHEAD:
        raise ValidationError("Use all four digits of the year, such as 2022.")


def check_link(value: str) -> None:
    # A browser drops tabs and line ends, and reads "\" as "/". Either can turn a path into another site.
    if any(char == "\\" or char.isspace() or unicodedata.category(char).startswith("C") for char in value):
        raise ValidationError(_BAD_LINK)
    if value.startswith("//"):  # another site, whatever it looks like
        raise ValidationError(_BAD_LINK)
    if value.startswith("/"):
        return
    try:
        URLValidator(schemes=["https"])(value)
    except ValidationError:
        raise ValidationError(_BAD_LINK) from None
