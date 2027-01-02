"""What a link to one part of the football page says: the words in its address.

The words are read here and nowhere else, so the page's tags, its preview picture and its scripts agree. Only
`view` and `team` are read elsewhere too: by data/views.py for the tab and club that the page opens on, and by the
scripts when they show a season or the visitor goes back, as the server isn't asked for the page again. A word that
doesn't fit the season is left out, and the page opens as if it weren't there. The words are permanent: links that
people have sent must go on working.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlencode

CARDS = {
    "race": "The season race",
    "table": "League table",
    "fixtures": "Fixtures and results",
    "projection": "Projected finish",
    "game-state": "Game state",
    "ratings": "Elo ratings",
    "attack-defence": "Attack vs defence",
    "records": "Season records",
    "grid": "Results grid",
}
# The charts on the Team tab.
CLUB_CHARTS = {"finish": "Projected finish", "position": "League position", "rating": "Elo rating"}
LINK_WORDS = ("show", "week", "by", "clubs", "table", "against", "v")

_TABLE_VIEWS = ("home", "away", "form", "ht")
_CLUB_GROUPS = ("top", "bottom")
# int() would also take "1_0", spaces and other alphabets' digits; the length keeps a huge number from costing time.
_NUMBER = re.compile(r"-?[0-9]{1,18}")


@dataclass(frozen=True)
class ShareLink:
    """A link with only what fits its season. `team` is set only when the Team tab is open on a club."""

    league: int
    season: int
    team: int | None = None
    show: str | None = None
    week: int | str | None = None  # "playoffs" for that page of the fixtures
    by: str | None = None
    clubs: str | None = None
    table: str | None = None
    against: int | None = None
    v: int | None = None

    def query(self) -> str:
        """The canonical query: always in the same order, so that one thing has one address."""
        words: list[tuple[str, int | str | None]] = [("league", self.league), ("season", self.season)]
        if self.team is not None:
            words += [("view", "team"), ("team", self.team)]
        words += [(word, getattr(self, word)) for word in LINK_WORDS]
        return urlencode([(word, value) for word, value in words if value is not None])

    def names_a_part(self) -> bool:
        """Whether the link goes further than a season or a club."""
        return any(getattr(self, word) is not None for word in LINK_WORDS)


def plain_number(word: str | None) -> int | None:
    """The number that a word of an address says, or None."""
    return int(word) if word is not None and _NUMBER.fullmatch(word) else None


def _one_of(word: str | None, allowed: tuple[str, ...]) -> str | None:
    return word if word in allowed else None


def _week(word: str | None, show: str | None, payload: dict[str, Any]) -> int | str | None:
    """The matchweek the card can be set to; None if the season or the card has no such week."""
    number = plain_number(word)
    if show in ("race", "table"):
        # The first snapshot is the start of the season, which isn't a matchweek.
        return number if any(snapshot[2] == number for snapshot in payload["snapshots"][1:]) else None
    if show == "fixtures":
        if word == "playoffs":
            return "playoffs" if payload["fixtures"]["playoffs"] else None
        return number if number is not None and any(m["round"] == number for m in payload["matches"]) else None
    return None


def read_link(
    address: Mapping[str, str], payload: dict[str, Any], version: int | None
) -> tuple[ShareLink, list[str]] | None:
    """The link in `address`, and the words of the address that don't fit the season.

    `payload` is the season's (data/serving_payload.py) and `version` the latest publish's number.
    None for a season with no games, which has nothing to link to.
    """
    if not payload["matches"]:
        return None
    clubs_in_season = {team["id"] for team in payload["teams"]}
    team = plain_number(address.get("team")) if address.get("view") == "team" else None
    if team not in clubs_in_season:
        team = None
    show = _one_of(address.get("show"), tuple(CLUB_CHARTS if team is not None else CARDS))
    if show == "fixtures" and payload["fixtures"] is None:
        show = None

    table = _one_of(address.get("table"), _TABLE_VIEWS) if show == "table" else None
    if table == "ht" and not any(m["state"] == "played" and m["hth"] is not None for m in payload["matches"]):
        table = None

    # The opponent under "Head to head" belongs to the link to the club as a whole.
    against = plain_number(address.get("against")) if team is not None and show is None else None
    if against not in clubs_in_season or against == team:
        against = None

    v = plain_number(address.get("v"))
    if v is None or version is None or not 0 < v <= version:
        v = None

    link = ShareLink(
        league=payload["league"]["id"],
        season=payload["season"]["year"],
        team=team,
        show=show,
        week=_week(address.get("week"), show, payload),
        by="position" if show == "race" and address.get("by") == "position" else None,
        clubs=_one_of(address.get("clubs"), _CLUB_GROUPS) if show == "race" else None,
        table=table,
        against=against,
        v=v,
    )
    used = {word: getattr(link, word) for word in ("team", *LINK_WORDS)}
    used["view"] = link.team  # "view=team" counts only with its club
    return link, [word for word in ("view", "team", *LINK_WORDS) if word in address and used[word] is None]


def names_the_page(address: Mapping[str, str], link: ShareLink) -> bool:
    """Whether any word of `address` fitted. If none did, the address is no more than the bare page's."""
    return (
        link.team is not None
        or link.names_a_part()
        or plain_number(address.get("league")) == link.league
        or plain_number(address.get("season")) == link.season
    )


def place_of(link: ShareLink, payload: dict[str, Any]) -> int | None:
    """The place in payload["snapshots"] of the link's matchweek; it differs from the number after a postponed one."""
    return next((k for k, snapshot in enumerate(payload["snapshots"]) if k and snapshot[2] == link.week), None)


def page_state(link: ShareLink, payload: dict[str, Any]) -> dict[str, Any] | None:
    """What the page's scripts set up on opening the link; None for a link to no card and no club."""
    show = link.show or ("club" if link.team is not None else None)
    if show is None:
        return None
    return {
        "show": show,
        # The fixtures' matchweek turns only their own pages, never the race or the table.
        "k": place_of(link, payload) if show in ("race", "table") else None,
        "page": link.week if show == "fixtures" else None,
        "by": link.by,
        "clubs": link.clubs,
        "table": link.table,
        "against": link.against,
    }
