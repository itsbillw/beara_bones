"""A link to the football page in words: its title, its headline, its date and what its picture shows.

No new football facts (ADR-0006): the published figures are only sorted, subtracted and, for the best attack,
divided into goals per game, as the page's own chart does. ADR-0032 says why no more than that.
"""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from django.utils import timezone

from .share_link import CARDS, CLUB_CHARTS, ShareLink, place_of

# Never strftime: the names would come in the machine's language.
_MONTHS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)
_WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
_COUNTS = ("Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten")
_TABLE_VIEWS = {
    "home": "home games",
    "away": "away games",
    "form": "last six games",
    "ht": "if games ended at half time",
}
_TABLE_ALT = "The top of the league table"
_CLUB_ALT = "A chart of the club's place through the season"


@dataclass(frozen=True)
class Words:
    title: str
    headline: str
    when: str
    description: str
    alt: str
    label: str  # the small line at the top of the picture


def _day(day: date) -> str:
    return f"{day.day} {_MONTHS[day.month - 1]} {day.year}"


def _day_of(kick_off: str) -> date:
    """The day of a kick-off in the site's time zone."""
    return timezone.localtime(datetime.fromisoformat(kick_off)).date()


def short_day(kick_off: str) -> str:
    """ "Sat 3 Jan": the day without a time, because the site can't know the reader's time zone."""
    day = _day_of(kick_off)
    return f"{_WEEKDAYS[day.weekday()]} {day.day} {_MONTHS[day.month - 1][:3]}"


def number(value: int) -> str:
    return f"\u2212{-value}" if value < 0 else str(value)  # a real minus sign, as on the page


def _points(value: int) -> str:
    return f"{number(value)} point{'' if abs(value) == 1 else 's'}"


def ordinal(place: int) -> str:
    suffix = "th" if 10 <= place % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(place % 10, "th")
    return f"{place}{suffix}"


def _who(names: list[str]) -> str:
    """One club or two by name; more are counted."""
    if len(names) < 3:
        return " and ".join(names)
    count = _COUNTS[len(names) - 3] if len(names) <= 10 else str(len(names))
    return f"{count} clubs"


def _names(payload: dict[str, Any]) -> dict[int, str]:
    return {team["id"]: team["name"] for team in payload["teams"]}


def _standings(payload: dict[str, Any], k: int) -> list[tuple[str, int]]:
    """Each club's name and points after k matchweeks, in the table's order."""
    names = _names(payload)
    rows = sorted(payload["series"], key=lambda row: row[1][k])
    return [(names[team], points[k]) for team, _places, points, _differences in rows]


def _race_headline(link: ShareLink, payload: dict[str, Any], earlier: int | None) -> str:
    """The headline of the race and the overall table. The first rule that fits wins."""
    standings = _standings(payload, earlier or len(payload["snapshots"]) - 1)
    bottom = link.clubs == "bottom"
    edge = standings[-1 if bottom else 0][1]
    level = [name for name, points in standings if points == edge]
    tied = len(level) > 1
    facts = payload["table_facts"]
    final = bool(facts and facts["final"])

    if bottom:
        if earlier:
            verb = "were level at the bottom, on" if tied else "were bottom, with"
        elif final:
            verb = "finished level at the bottom, on" if tied else "finished bottom, with"
        else:
            verb = "are level at the bottom, on" if tied else "are bottom, with"
        return f"{_who(level)} {verb} {_points(edge)}"

    if earlier:
        if tied:
            return f"{_who(level)} were level on {_points(edge)}"
        return f"{level[0]} led by {_points(edge - standings[1][1])}"
    champion = next((team for team, letters in (facts["letters"] if facts else {}).items() if "C" in letters), None)
    if champion is not None:
        return f"{_names(payload)[int(champion)]} won the league"
    if final:
        verb = "finished level on" if tied else "finished top, with"
        return f"{_who(level)} {verb} {_points(edge)}"
    if tied:
        return f"{_who(level)} are level on {_points(edge)}"
    if facts is None:  # the site can't tell whether the season is over
        return f"{level[0]} are top, with {_points(edge)}"
    return f"{level[0]} lead by {_points(edge - standings[1][1])}"


def _date_range(days: list[date]) -> str:
    """ "29 to 30 December"; no year, because each date comes once in a season."""
    first, last = min(days), max(days)
    end = f"{last.day} {_MONTHS[last.month - 1]}"
    if first == last:
        return end
    if (first.year, first.month) == (last.year, last.month):
        return f"{first.day} to {end}"
    return f"{first.day} {_MONTHS[first.month - 1]} to {end}"


def _dates(games: list[dict[str, Any]], rearranged: set[int]) -> list[date]:
    """The days that date these games, as dating() in fixtures_model.js: a game that moved or was called off says
    little about when its matchweek is on, unless they all did. `rearranged` holds game ids."""
    kept = [
        game
        for game in games
        if game["id"] not in rearranged and game["status"] != "PST" and game["state"] != "cancelled"
    ]
    return [_day_of(game["date"]) for game in kept or games if game["date"]]


def fixtures_page(link: ShareLink, payload: dict[str, Any]) -> tuple[str, list[dict[str, Any]]]:
    """The name and the games of the fixtures' page that the link opens, in the payload's order."""
    card = payload["fixtures"]
    page = link.week if link.week is not None else card["open"]
    if page == "playoffs":
        return "Play-offs", card["playoffs"]
    return f"Matchweek {page}", [match for match in payload["matches"] if match["round"] == page]


def _fixtures_headline(link: ShareLink, payload: dict[str, Any]) -> str:
    title, games = fixtures_page(link, payload)
    days = _dates(games, {payload["matches"][i]["id"] for i in payload["fixtures"]["rearranged"]})
    return f"{title}: {_date_range(days)}" if days else title


def _starts_headline(payload: dict[str, Any]) -> str:
    days = _dates(payload["matches"], set())
    return f"Starts on {_day(min(days))}" if days else "Not started yet"


def goals_per_game(payload: dict[str, Any]) -> list[tuple[int, float, float]]:
    """Each club that has played, in the table's order: its id, goals scored and goals conceded.

    Per game, so that a game in hand costs nothing.
    """
    # Rows are [team, played, won, drawn, lost, scored, conceded, ...].
    return [(row[0], row[5] / row[1], row[6] / row[1]) for row in payload["table"] if row[1]]


def _attack_headline(payload: dict[str, Any], final: bool) -> str:
    names, rates = _names(payload), goals_per_game(payload)
    best = max(scored for _, scored, _ in rates)
    level = [names[team] for team, scored, _ in rates if scored == best]
    return f"{_who(level)} {'had' if final else 'have'} the best attack"


def latest_ratings(payload: dict[str, Any], ratings: dict[str, Any] | None) -> list[tuple[int, int]]:
    """Each club's id and its last rating of the season, for the clubs that have one."""
    year = payload["season"]["year"]
    latest = []
    for team in payload["teams"]:
        series = ((ratings or {}).get("teams", {}).get(str(team["id"])) or {}).get("series", [])
        of_season = [rating for _day, season, rating in series if season == year]
        if of_season:
            latest.append((team["id"], round(of_season[-1])))
    return latest


def _ratings_headline(payload: dict[str, Any], ratings: dict[str, Any] | None, final: bool) -> str | None:
    """None for a season without ratings."""
    names, latest = _names(payload), latest_ratings(payload, ratings)
    if not latest:
        return None
    highest = max(rating for _, rating in latest)
    level = [names[team] for team, rating in latest if rating == highest]
    return f"{_who(level)} {'were' if final else 'are'} rated highest, on {highest}"


def _club_headline(link: ShareLink, payload: dict[str, Any], final: bool) -> str:
    place, points = next((i, row[7]) for i, row in enumerate(payload["table"], start=1) if row[0] == link.team)
    name = _names(payload)[link.team or 0]
    if final:
        return f"{name} finished {ordinal(place)}, with {_points(points)}"
    return f"{name}: {ordinal(place)} with {_points(points)}"


def _title(link: ShareLink, payload: dict[str, Any]) -> str:
    if link.team is not None:
        what = _names(payload)[link.team]
        if link.show:
            what = f"{what}, {CLUB_CHARTS[link.show]}"
    else:
        what = CARDS[link.show] if link.show else "Football data"
    return f"{what}: {payload['league']['name']} {payload['season']['label']}"


def words_for(link: ShareLink, payload: dict[str, Any], updated: date, ratings: dict[str, Any] | None = None) -> Words:
    """The words for a link that read_link made from `payload`; `updated` is the day the league was last fetched.

    `ratings` is what elo_history(league) returns; only show=ratings needs it.
    """
    as_of = f"As of {_day(updated)}"
    snapshots, facts = payload["snapshots"], payload["table_facts"]
    final = bool(facts and facts["final"])
    started = len(snapshots) > 1
    # A matchweek before the latest one counted; the latest named by its number is no different from none.
    place = place_of(link, payload) if link.show in ("race", "table") else None
    earlier = place if place is not None and place < len(snapshots) - 1 else None
    over = "Final table" if final else as_of

    picture, part, alt = "table", "League table", _TABLE_ALT  # what projection, records and the others borrow
    when = over
    if link.team is not None:
        picture, part, alt = "club", "League position", _CLUB_ALT
    elif link.show == "fixtures":
        picture, part, alt, when = "fixtures", CARDS["fixtures"], "A list of games", as_of
    elif link.show == "attack-defence":
        picture, part, alt = "attack", CARDS["attack-defence"], "A chart of goals scored and conceded per game"
        when = "At the end of the season" if final else as_of
    elif link.show in (None, "race"):
        what = "place" if link.by == "position" else "points"
        picture, part, alt = "race", "The season race", f"A chart of every club's {what}"

    if picture == "fixtures":
        headline = _fixtures_headline(link, payload)
    elif not started:
        headline, when = _starts_headline(payload), as_of
    elif picture == "club":
        headline = _club_headline(link, payload, final)
    elif picture == "attack":
        headline = _attack_headline(payload, final)
    elif link.show == "ratings" and (rated := _ratings_headline(payload, ratings, final)):
        headline, part, alt = rated, CARDS["ratings"], "The five highest Elo ratings"
        when = "At the end of the season" if final else as_of
    elif link.table:
        headline = f"League table: {_TABLE_VIEWS[link.table]}"
        when = "At the end of the season" if final else as_of  # only the overall table is final
    else:
        headline = _race_headline(link, payload, earlier)

    if earlier:
        label, round_ = snapshots[earlier][0], snapshots[earlier][2]
        card = payload["fixtures"]
        # Never "after" a matchweek that is still being played, even when a later one has had a game.
        playing = card is not None and not card["finished"] and card["open"] == round_
        when = f"{label}, {as_of[0].lower()}{as_of[1:]}" if playing else f"After {label.lower()}"

    description = f"{headline}. {when}."
    season = f"{payload['league']['name']} {payload['season']['label']}"
    return Words(
        title=_title(link, payload),
        headline=headline,
        when=when,
        description=description,
        # Before the first game there is no chart to describe.
        alt=description if not started and picture != "fixtures" else f"{alt}: {description}",
        label=f"{season} \u00b7 {part}",
    )
