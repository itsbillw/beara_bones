"""What the picture of a link to the football page shows, with nothing about how it looks.

data/preview_picture.py draws it. No new football facts (ADR-0006): the published figures are only picked,
sorted, subtracted and, for goals per game, divided, as the page's own chart does.
"""

import colorsys
import zlib
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from .headlines import fixtures_page, goals_per_game, latest_ratings, number, ordinal, short_day
from .share_link import ShareLink, place_of

NAMED_LINES = 3  # in the race
MOST_LEVEL = 3  # if more clubs than this are level for the best attack, or the best defence, none is named for it
ROWS = 5
GAMES = 6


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


@dataclass(frozen=True)
class Game:
    home: Club
    middle: str  # the score, or why there is none, or the day
    away: Club


@dataclass(frozen=True)
class Games:
    games: tuple[Game, ...]
    more: int  # how many games there are besides these


@dataclass(frozen=True)
class BestClub:
    """A club with a name beside its dot, and what it is best at."""

    name: str
    scored: float
    conceded: float
    attack: bool = False
    defence: bool = False  # or both


@dataclass(frozen=True)
class Dots:
    """Goals per game, scored then conceded: a dot for each club, and the ones that have a name."""

    dots: tuple[tuple[float, float], ...]
    named: tuple[BestClub, ...]


@dataclass(frozen=True)
class Bars:
    bars: tuple[tuple[Club, int, float], ...]  # the club, its rating, and its share of the full width


Facts = Lines | Table | Games | Dots | Bars | None


def club_colour(name: str) -> tuple[int, int, int]:
    """The colour of a club's badge when it has no crest: always the same one for the same name."""
    red, green, blue = colorsys.hls_to_rgb(zlib.crc32(name.encode()) % 360 / 360, 0.42, 0.55)
    return round(red * 255), round(green * 255), round(blue * 255)


def _clubs(payload: dict[str, Any]) -> dict[int, Club]:
    outside = payload["fixtures"]["clubs"] if payload["fixtures"] else []  # in the play-offs, from another league
    return {
        team["id"]: Club(team["name"], team["short"][:3], club_colour(team["name"]))
        for team in (*payload["teams"], *outside)
    }


def _end(payload: dict[str, Any], k: int) -> str:
    """The word at the end of an axis that stops at the matchweek in place k."""
    snapshots, facts = payload["snapshots"], payload["table_facts"]
    if k < len(snapshots) - 1:
        return str(snapshots[k][0])
    # Not the matchweek's own number: a game brought forward makes that one of weeks to come.
    return "End" if facts and facts["final"] else "Now"


def _race(link: ShareLink, payload: dict[str, Any], k: int) -> Lines:
    clubs = _clubs(payload)
    by_place = link.by == "position"
    # Rows are [team, places, points, differences], each list with a value for every matchweek.
    rows = sorted(payload["series"], key=lambda row: row[1][k])
    named = rows[-NAMED_LINES:] if link.clubs == "bottom" else rows[:NAMED_LINES]
    series = []
    for row in rows:
        team, values = row[0], tuple((row[1] if by_place else row[2])[: k + 1])
        if row in named:
            label = ordinal(values[k]) if by_place else number(values[k])
            series.append(Series(values, clubs[team].name, label))
        else:
            series.append(Series(values))
    return Lines(tuple(series), len(rows) if by_place else 0, "Start", _end(payload, k))


def needs_tables(link: ShareLink, payload: dict[str, Any]) -> bool:
    """Whether the picture needs season_tables: for a view of the table or an earlier matchweek."""
    latest = len(payload["snapshots"]) - 1
    if link.show != "table" or latest < 1:  # before the first game there is no table
        return False
    return link.table is not None or (place_of(link, payload) or latest) < latest


def from_one_publish(payload: dict[str, Any], tables: dict[str, Any]) -> bool:
    """Whether season_payload and season_tables hold the same figures.

    They are stored apart, so just after a publish one can be older. The headline goes by the first and the rows
    by the second, and the two must not contradict each other.
    """
    overall = tables["overall"]
    if len(overall) != len(payload["snapshots"]) or overall[-1] != payload["table"]:
        return False
    return all(
        # Nobody has a place at the start.
        {row[0]: (place if k else None, row[7]) for place, row in enumerate(rows, start=1)}
        == {team: (places[k], points[k]) for team, places, points, _differences in payload["series"]}
        for k, rows in enumerate(overall)
    )


def _table(link: ShareLink, payload: dict[str, Any], k: int, tables: dict[str, Any] | None) -> Table:
    clubs = _clubs(payload)
    if not needs_tables(link, payload):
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


def _middle(game: dict[str, Any]) -> str:
    """What stands between the two clubs: the same cases as the page's card, which has a time, "P" and a dash."""
    if game["status"] == "PST":
        return "Postponed"
    if game["state"] == "cancelled":
        return "Abandoned" if game["status"] == "ABD" else "Cancelled"
    if game["hg"] is not None and game["ag"] is not None:
        return f"{game['hg']}\u2013{game['ag']}"
    if game["date"] is None or game["status"] == "TBD":
        return "TBC"
    return short_day(game["date"])


def _fixtures(link: ShareLink, payload: dict[str, Any]) -> Games:
    clubs, (_title, games) = _clubs(payload), fixtures_page(link, payload)
    # Undated last; the sort keeps games at the same time in the payload's order, as the page does.
    games = sorted(games, key=lambda game: (not game["date"], game["date"] and datetime.fromisoformat(game["date"])))
    return Games(
        tuple(Game(clubs[game["home"]], _middle(game), clubs[game["away"]]) for game in games[:GAMES]),
        more=max(0, len(games) - GAMES),
    )


def _attack_defence(payload: dict[str, Any]) -> Dots:
    clubs, rates = _clubs(payload), goals_per_game(payload)
    most, fewest = max(scored for _, scored, _ in rates), min(conceded for _, _, conceded in rates)
    named: list[tuple[int, float, float]] = []
    for best in ([row for row in rates if row[1] == most], [row for row in rates if row[2] == fewest]):
        if len(best) <= MOST_LEVEL:
            named += [row for row in best if row not in named]
    return Dots(
        tuple((scored, conceded) for _, scored, conceded in rates),
        tuple(
            BestClub(clubs[team].name, scored, conceded, attack=scored == most, defence=conceded == fewest)
            for team, scored, conceded in named
        ),
    )


def _ratings(payload: dict[str, Any], ratings: dict[str, Any] | None) -> Bars | None:
    """None for a season without ratings."""
    clubs = _clubs(payload)
    latest = sorted(latest_ratings(payload, ratings), key=lambda row: -row[1])
    if not latest:
        return None
    highest, lowest = latest[0][1], latest[-1][1]
    return Bars(
        tuple(
            # As on the page: the league's lowest has a short bar and not none.
            (clubs[team], rating, 0.15 + 0.85 * (rating - lowest) / (highest - lowest) if highest > lowest else 1.0)
            for team, rating in latest[:ROWS]
        )
    )


def _club(link: ShareLink, payload: dict[str, Any], k: int) -> Lines:
    places = next(row[1] for row in payload["series"] if row[0] == link.team)
    won, drawn, lost = next(row[2:5] for row in payload["table"] if row[0] == link.team)
    line = Series(tuple(places), _clubs(payload)[link.team or 0].name, ordinal(places[k]))
    note = f"Won {won}, drawn {drawn}, lost {lost}"
    return Lines((line,), len(payload["series"]), "Start", _end(payload, k), note)


def facts_for(
    link: ShareLink,
    payload: dict[str, Any],
    *,
    tables: dict[str, Any] | None = None,
    ratings: dict[str, Any] | None = None,
) -> Facts:
    """What the picture of a link that read_link made from `payload` shows.

    None before the first game, when only the fixtures have something to show.

    `tables` is what season_tables gives, for a view of the table or an earlier matchweek, and `ratings` what
    elo_history gives, for the ratings.
    """
    if link.show == "fixtures":
        return _fixtures(link, payload)
    if len(payload["snapshots"]) < 2:
        return None
    k = place_of(link, payload) or len(payload["snapshots"]) - 1
    if link.team is not None:
        return _club(link, payload, k)  # also for its three charts
    if link.show in (None, "race"):
        return _race(link, payload, k)
    if link.show == "attack-defence":
        return _attack_defence(payload)
    if link.show == "ratings" and (bars := _ratings(payload, ratings)):
        return bars
    return _table(link, payload, k, tables)  # also for the cards without a picture of their own
