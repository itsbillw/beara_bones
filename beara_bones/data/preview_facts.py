"""What the picture of a link to the football page shows, with nothing about how it looks.

data/preview_picture.py draws it. No new football facts (ADR-0006): the published figures are only picked,
sorted and subtracted.
"""

import colorsys
import zlib
from dataclasses import dataclass
from typing import Any

from .headlines import number, ordinal
from .share_link import ShareLink, place_of

NAMED = 3  # the lines of the race that have a name
ROWS = 5


@dataclass(frozen=True)
class Club:
    name: str
    code: str
    colour: tuple[int, int, int]


@dataclass(frozen=True)
class Series:
    """A line, with a value for the start and for each matchweek; None where there is no place yet."""

    values: tuple[int | None, ...]
    name: str = ""  # without one it is a grey line among the others
    label: str = ""


@dataclass(frozen=True)
class Lines:
    series: tuple[Series, ...]
    places: int  # how many clubs there are, if the values are places; 0 if they are points
    start: str  # the words at the two ends of the axis
    end: str
    note: str = ""  # a second line under the headline


@dataclass(frozen=True)
class Row:
    place: int
    club: Club
    played: int
    difference: int
    points: int


@dataclass(frozen=True)
class Table:
    rows: tuple[Row, ...]


Facts = Lines | Table | None


def club_colour(name: str) -> tuple[int, int, int]:
    """The colour of a club's badge when it has no crest: always the same one for the same name."""
    red, green, blue = colorsys.hls_to_rgb(zlib.crc32(name.encode()) % 360 / 360, 0.42, 0.55)
    return round(red * 255), round(green * 255), round(blue * 255)


def _clubs(payload: dict[str, Any]) -> dict[int, Club]:
    return {team["id"]: Club(team["name"], team["short"][:3], club_colour(team["name"])) for team in payload["teams"]}


def _race(link: ShareLink, payload: dict[str, Any], k: int) -> Lines:
    clubs, snapshots, facts = _clubs(payload), payload["snapshots"], payload["table_facts"]
    by_place = link.by == "position"
    # Rows are [team, places, points, differences], each list with a value for every matchweek.
    rows = sorted(payload["series"], key=lambda row: row[1][k])
    named = rows[-NAMED:] if link.clubs == "bottom" else rows[:NAMED]
    series = []
    for row in rows:
        team, values = row[0], tuple((row[1] if by_place else row[2])[: k + 1])
        if row in named:
            label = ordinal(values[k]) if by_place else number(values[k])
            series.append(Series(values, clubs[team].name, label))
        else:
            series.append(Series(values))
    if k < len(snapshots) - 1:
        end = snapshots[k][0]
    else:
        # Not the matchweek's own number: a game brought forward makes that one of weeks to come.
        end = "End" if facts and facts["final"] else "Now"
    return Lines(tuple(series), len(rows) if by_place else 0, "Start", end)


def _table(link: ShareLink, payload: dict[str, Any], k: int, tables: dict[str, Any] | None) -> Table:
    clubs = _clubs(payload)
    if link.table is None and k == len(payload["snapshots"]) - 1:
        rows = payload["table"]
    elif tables is None:
        raise ValueError("a view of the table, or an earlier matchweek, needs season_tables()")
    else:
        rows = tables[link.table or "overall"][k]
    # Rows are [team, played, won, drawn, lost, scored, conceded, points, form].
    return Table(
        tuple(
            Row(place, clubs[row[0]], played=row[1], difference=row[5] - row[6], points=row[7])
            for place, row in enumerate(rows[:ROWS], start=1)
        )
    )


def facts_for(
    link: ShareLink,
    payload: dict[str, Any],
    *,
    tables: dict[str, Any] | None = None,
    ratings: dict[str, Any] | None = None,
) -> Facts:
    """What the picture of a link that read_link made from `payload` shows; None before the first game.

    `tables` is what season_tables gives, for a view of the table or an earlier matchweek, and `ratings` what
    elo_history gives, for the ratings.
    """
    if len(payload["snapshots"]) < 2:
        return None
    k = place_of(link, payload) or len(payload["snapshots"]) - 1
    if link.team is not None or link.show in ("fixtures", "attack-defence", "ratings"):
        raise NotImplementedError(f"no picture for {link.query()}")
    if link.show in (None, "race"):
        return _race(link, payload, k)
    return _table(link, payload, k, tables)  # also for the cards without a picture of their own
