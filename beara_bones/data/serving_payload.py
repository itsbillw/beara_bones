"""The football page's JSON, built from the serving marts (data/serving_models.py).

The football page, its JSON endpoints and the landing page's teaser read these. Every builder reads
one serving table per SQL statement (ADR-0008). League names and season labels are Django
configuration (League, Season), so they are joined here, not in the marts.

Reads and publishes
===================

A publish swaps every serving table at once, but a builder reads several tables, one statement each,
so a publish can land between two of them (a team or fixture from one publish missing from the next).
Each builder therefore notes the latest publish (``serving.publish_log``) before and after it reads,
and reads again if it changed or the rows didn't fit together; a build that never settles gives the
empty result, uncached. Before the first publish (a new database) there are no serving tables: every
builder returns its empty result without touching them.

Payload layout
==============

``season_payload(league, season)`` has every key the season payload had when the page worked the facts out for
itself, with the same values, as the golden files pin, plus those facts. Repeated rows are
arrays, not objects, to keep the embedded payload small; a "team" is a team key (``teams[].id``), an "m"
is an index into ``matches``.

- ``league``, ``season``, ``teams``, ``zones``, ``total_rounds``, ``h2h_url``, ``elo_url``: as today.
  ``teams`` come from dim_team_season: [{id, name, short, crest}] in its ``team_order`` (today's
  order: name by code points, exact ties in first-appearance order).
- ``matches``: as today ([{id, date, round, home, away, hg, ag, hth, hta, state, status, venue}] in
  date, fixture_id order), each with ``k``: the matchweek that first counts it (null unless played,
  dated and on the page).
- ``snapshots``: one per matchweek k (index = k, 0 = Start):
  ``[label, short, round, cutoff, count]``; short is null for Start, cutoff is an ISO 8601 UTC
  instant with milliseconds, count is how many games the table has counted by then.
- ``table``: the overall table at the last k (what the page opens on), rows in position order:
  ``[team, p, w, d, l, gf, ga, pts, [m, ...]]``; the last list is the team's form, its last five
  counted games, oldest first. Empty with no matchweeks. pts has any points deductions taken off.
- ``series``: the race chart, one row per team in ``teams`` order: ``[team, [pos], [pts], [gd]]``,
  each list indexed by k; pos is null at k = 0 (Start), as the page has it.
- ``team_stats``: one row per team, in ``teams`` order, columns TEAM_STATS_COLUMNS:
  ``[team, played, ppg, home_ppg, away_ppg, form_ppg, clean_sheets, failed_to_score, gf, ga,
  best_win_run, best_unbeaten_run, streak_kind, streak_n, last_result]``. streak_kind is one of
  won_run, unbeaten, lost_run, winless, last_result (streak_n null), or null with no games played;
  the words are the page's.
- ``records``: in display order, ``[record, m, team, value]``; a match record (biggest_win, goal_fest)
  has m and a null team, a team record the reverse.
- ``game_state``: ``{"teams": [...], "league": [...] | null}``; team rows in ``teams`` order with
  columns GAME_STATE_TEAM_COLUMNS, the league row with GAME_STATE_LEAGUE_COLUMNS.
- ``fixtures``: what the "Fixtures and results" card needs beyond ``matches``. Null, and the page shows
  no card, for a season without matchweeks, until a publish has brought the card's tables, and when
  building it fails. Otherwise:

  - ``open``: the matchweek number the card opens on, or "playoffs".
  - ``results``: the matchweek played most recently, or null.
  - ``finished``: the league games are over. ``promotes``: there is a league above this one.
  - ``rearranged``: the rearranged games, as "m".
  - ``moves``: null while not known, else {up, down, playoffs}: teams in ``table`` order; playoffs
    lists the moved teams that played in the play-offs.
  - ``note``: a sentence for the play-offs page, or null.
  - ``playoffs``: the play-off games, which are never in ``matches``, in date, fixture_id order:
    [{id, date, name, leg, home, away, hg, ag, hth, hta, state, status, venue}]; leg is 1, 2 or null.
  - ``clubs``: [{id, name, short, crest}] for the clubs in ``playoffs`` that aren't in ``teams``.

- ``table_facts``: what the league table says besides its rows. The points in ``table``, ``series`` and the
  overall view of ``season_tables`` already have deductions taken off; the other views don't. Null, and the
  page shows nothing new, for a season without matchweeks, until a publish has brought the facts' tables, and
  when building it fails. Without a card, ``waiting`` is false and no letter is P or R. Clubs that aren't in
  ``teams`` are left out. Otherwise:

  - ``final``: the league games are over (dim_season_table's ``is_over``). The card's ``finished`` passes over a
    postponed game, and this doesn't.
  - ``letters``: {team id as a string: letters}: C (champion), then P (promoted) or R (relegated). Empty
    until ``final``; P and R are the card's ``moves``.
  - ``waiting``: final, and only next season's fixtures are missing to say who went up and down.
  - ``deductions``: [[team, k, points, reason]] in date order; points are below zero when given back, and
    count from snapshot k.
  - ``notes``: sentences for under the table: the season's note, then the league's note on level clubs.

``season_tables(league, season)`` returns ``{"overall": ..., "home": ..., "away": ..., "form": ...,
"ht": ...}``: each view's table at every k (index = k), each table laid out as ``table`` (rows in
position order, form as indexes into the payload's matches). The page fetches it once, after its
first render; only the last k's overall table and the series are embedded, to keep the payload
within twice today's gzipped size (ADR-0013).

``head_to_head(a, b)`` returns exactly today's JSON, and so does ``elo_history(league)`` with one key more:

- ``shared``: null, or what the league shares with the other one on its rating scale (ADR-0029). Null for a
  league on a scale of its own, until a publish has brought dim_season_table, and when working it out fails.
  Otherwise:

  - ``leagues``: the names of the two, the top one first. ``other``: the one that isn't this league.
  - ``since``: the label of the top league's first rated season.
  - ``movers``: the clubs with ratings in both, by id. ``club_url``: where to ask for the joined line of one.

``club_elo(league, team)`` is that line, the same from either league, or None for a club without one:

- ``name``, and ``seasons``: [{year, label, start, end}] for every season of either league, from the earlier
  start to the later end.
- ``series``: [[day, season year, rating]] through both leagues, in the order played.
- ``lower``: the club's seasons in the lower league: ``{name, years, text}``, the text as a list in words.

``teaser(league, season, n)`` gives the top n rows of the overall table at the last matchweek, as the landing
page's teaser reads them.

Everything is cached under "football:serving:<version>:<release>" keys, so a new release never serves what
the old code saved; invalidate_football_dashboard_cache (run after every publish) drops them.
"""

import json
import logging
import re
from collections.abc import Callable, Iterable
from typing import Any

from beara_bones.release import release_id
from django.conf import settings
from django.core.cache import cache
from django.db import connection
from django.db.models import Max, Min, Q
from django.urls import reverse
from home.error_alerts import page_failed

from football.seasons import CALENDAR, SPLIT, season_label

from .cache_utils import football_dashboard_cache_version
from .models import League, Season, season_label_for
from .serving_models import (
    Fixture,
    ServingEloRating,
    ServingEloSeason,
    ServingFixtureLabel,
    ServingGameState,
    ServingHeadToHead,
    ServingLeagueSeason,
    ServingMatchweek,
    ServingPointsDeduction,
    ServingSeasonFixtures,
    ServingSeasonRecord,
    ServingSeasonTable,
    ServingStanding,
    ServingTeam,
    ServingTeamMove,
    ServingTeamSeason,
    ServingTeamSeasonStats,
)

logger = logging.getLogger(__name__)

READ_ATTEMPTS = 3

TEAM_STATS_COLUMNS = (
    "team",
    "played",
    "ppg",
    "home_ppg",
    "away_ppg",
    "form_ppg",
    "clean_sheets",
    "failed_to_score",
    "gf",
    "ga",
    "best_win_run",
    "best_unbeaten_run",
    "streak_kind",
    "streak_n",
    "last_result",
)
GAME_STATE_TEAM_COLUMNS = (
    "team",
    "games",
    "lead_w",
    "lead_d",
    "lead_l",
    "lead_n",
    "level_w",
    "level_d",
    "level_l",
    "level_n",
    "behind_w",
    "behind_d",
    "behind_l",
    "behind_n",
    "points_won_from_behind",
    "points_dropped_from_lead",
    "goals_for_1",
    "goals_for_2",
    "goals_against_1",
    "goals_against_2",
)
GAME_STATE_LEAGUE_COLUMNS = (
    "games",
    "leader_won",
    "leader_drew",
    "leader_lost",
    "level_at_ht",
    "first_half_goals",
    "second_half_goals",
)
TABLE_VIEWS = ("overall", "home", "away", "form", "ht")
_TABLE_COLUMNS = ("team_key", "p", "w", "d", "l", "gf", "ga", "pts", "form")
_MATCH_COLUMNS = (
    "fixture_id",
    "date",
    "round_number",
    "home_key",
    "away_key",
    "shown_hg",
    "shown_ag",
    "shown_hth",
    "shown_hta",
    "state",
    "status_short",
    "venue_name",
    "league_name",
    "k",
)


def published_version() -> int | None:
    """The latest publish's id, or None before the first publish (no serving tables yet)."""
    with connection.cursor() as cursor:
        # A plain catalog query, not to_regclass: inside a long transaction to_regclass can keep a stale
        # "no such schema" answer from before the first publish.
        cursor.execute(
            "SELECT EXISTS (SELECT 1 FROM pg_catalog.pg_class c"
            " JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace"
            " WHERE n.nspname = 'serving' AND c.relname = 'publish_log')"
        )
        if not cursor.fetchone()[0]:
            return None
        cursor.execute("SELECT max(id) FROM serving.publish_log")
        version: int | None = cursor.fetchone()[0]
        return version


def _read[T](build: Callable[[], T], empty: T, what: str) -> tuple[T, bool]:
    """build() over one publish's tables: (result, True); (empty, True) before the first publish.

    A publish between two of build's statements shows as a new publish id afterwards (rows that don't fit
    together, a KeyError, count only then; otherwise the KeyError is a bug and propagates); either way it
    reads again. (empty, False) if it never settles.
    """
    for _ in range(READ_ATTEMPTS):
        version = published_version()
        if version is None:
            return empty, True
        try:
            result = build()
        except KeyError:
            if published_version() == version:  # no publish landed: a real bug, not a straddled read
                raise
            continue
        if published_version() == version:
            return result, True
    logger.warning("Serving tables kept changing while reading %s; served it empty", what)
    return empty, False


def short_name(name: str) -> str:
    """Three-letter code for tight spaces: 'Manchester City' -> 'MCI', 'Arsenal' -> 'ARS'."""
    words = [w for w in re.split(r"[^\w]+", name) if w and w.lower() not in {"fc", "afc", "cf", "the", "de"}]
    if not words:
        return name[:3].upper()
    if len(words) == 1:
        return words[0][:3].upper()
    if len(words[0]) <= 3 and len(words) > 1:  # "Man City", "AC Milan"
        return (words[0][0] + words[1][:2]).upper()
    return (words[0][:1] + words[1][:2]).upper()


def _cache_key(*parts: Any) -> str:
    version = str(football_dashboard_cache_version())
    return ":".join(["football", "serving", version, release_id(), *map(str, parts)])


def _cache_set(key: str, value: Any) -> None:
    cache.set(key, value, timeout=getattr(settings, "FOOTBALL_DASHBOARD_CACHE_TIMEOUT", 600))


def _crest_url(team_id: int) -> str:
    return str(reverse("data:crest", args=[team_id]))


def _season(league_id: int, season: int) -> dict[str, int]:
    return {"league": league_id, "season": season}


def _page_matches(league_id: int, season: int) -> list[dict[str, Any]]:
    """The fixtures the page shows (regular season, or everything for a cup), in date, fixture_id order."""
    return list(
        Fixture.objects.filter(**_season(league_id, season), in_page=True)
        .order_by("date", "fixture_id")
        .values(*_MATCH_COLUMNS)
    )


# --- Season payload -------------------------------------------------------------------


def season_payload(league_id: int | None, season: int | None) -> dict[str, Any]:
    """Today's season payload plus snapshots, the overall tables, team stats, records and game state. Cached."""
    if league_id is None or season is None:
        return _empty_payload(league_id, season)
    key = _cache_key("season", league_id, season)
    cached = cache.get(key)
    if cached is not None:
        return dict(cached)
    payload, settled = _read(
        lambda: _season_payload(league_id, season), _empty_payload(league_id, season), f"{league_id}/{season}"
    )
    if settled:
        _cache_set(key, payload)
    return payload


def _season_payload(league_id: int, season: int) -> dict[str, Any]:
    rows = _page_matches(league_id, season)
    if not rows:
        return _empty_payload(league_id, season)
    index = {row["fixture_id"]: i for i, row in enumerate(rows)}
    matches = [
        {
            "id": row["fixture_id"],
            "date": row["date"].isoformat() if row["date"] else None,
            "round": row["round_number"],
            "home": row["home_key"],
            "away": row["away_key"],
            "hg": row["shown_hg"],
            "ag": row["shown_ag"],
            "hth": row["shown_hth"],
            "hta": row["shown_hta"],
            "state": row["state"],
            # The page has always seen a missing status or venue as "".
            "status": row["status_short"] or "",
            "venue": row["venue_name"] or "",
            "k": row["k"],
        }
        for row in rows
    ]
    teams = [
        {
            "id": team,
            "name": name,
            "short": short,
            "crest": _crest_url(team) if team > 0 else None,
        }
        for team, name, short in ServingTeamSeason.objects.filter(**_season(league_id, season))
        .order_by("team_order")
        .values_list("team_key", "name", "short_name")
    ]
    team_ids = [int(t["id"]) for t in teams]
    order = {team: i for i, team in enumerate(team_ids)}
    shape = ServingLeagueSeason.objects.filter(**_season(league_id, season)).values("total_rounds", "zones").first()
    league = League.objects.filter(id=league_id).first()
    season_obj = Season.objects.filter(api_year=season).first()
    if league is not None and league.calendar == CALENDAR:
        label = league.season_label(season)
    else:  # August–May: the Season's own label, as typed in Admin
        label = season_obj.display if season_obj else season_label(season)
    payload = {
        "league": {"id": league_id, "name": league.name if league else rows[0]["league_name"] or ""},
        "season": {"year": season, "label": label},
        "teams": teams,
        "matches": matches,
        "zones": json.loads(shape["zones"]) if shape and shape["zones"] else [],
        "total_rounds": shape["total_rounds"] if shape else None,
        "h2h_url": reverse("data:h2h_api"),
        "elo_url": reverse("data:elo_api"),
        "snapshots": _snapshots(league_id, season),
        **_table_and_series(league_id, season, index, team_ids),
        "team_stats": _team_stats(league_id, season, order),
        "records": _records(league_id, season, index),
        "game_state": _game_state(league_id, season, order),
    }
    payload["fixtures"] = _fixtures_card(league_id, season, index, teams, payload["table"])
    payload["table_facts"] = _table_facts(league_id, season, payload["fixtures"], team_ids)
    return payload


def _empty_payload(league_id: int | None, season: int | None) -> dict[str, Any]:
    return {
        "league": {"id": league_id, "name": ""},
        "season": {"year": season, "label": season_label_for(league_id, season) if season else ""},
        "teams": [],
        "matches": [],
        "zones": [],
        "total_rounds": None,
        "h2h_url": reverse("data:h2h_api"),
        "elo_url": reverse("data:elo_api"),
        "snapshots": [],
        "table": [],
        "series": [],
        "team_stats": [],
        "records": [],
        "game_state": {"teams": [], "league": None},
        "fixtures": None,
        "table_facts": None,
    }


def _snapshots(league_id: int, season: int) -> list[list[Any]]:
    return [
        [label, short, round_, cutoff.isoformat(timespec="milliseconds") if cutoff else None, games]
        for label, short, round_, cutoff, games in ServingMatchweek.objects.filter(**_season(league_id, season))
        .order_by("k")
        .values_list("label", "short", "round", "cutoff", "games")
    ]


def _table_and_series(league_id: int, season: int, index: dict[int, int], team_order: list[int]) -> dict[str, Any]:
    """The overall table at the last k, and each team's position, points and goal difference at every k."""
    by_k = _tables(league_id, season, ("overall",), index)["overall"]
    series: dict[int, list[list[Any]]] = {team: [[], [], []] for team in team_order}
    for k, rows in enumerate(by_k):
        for pos, (team, _p, _w, _d, _l, gf, ga, pts, _form) in enumerate(rows, start=1):
            pos_list, pts_list, gd_list = series[team]
            pos_list.append(pos if k else None)
            pts_list.append(pts)
            gd_list.append(gf - ga)
    return {
        "table": by_k[-1] if by_k else [],
        "series": [[team, *series[team]] for team in team_order] if by_k else [],
    }


def _tables(league_id: int, season: int, views: Iterable[str], index: dict[int, int]) -> dict[str, list[list[Any]]]:
    """Each view's table at every k: rows [team, p, w, d, l, gf, ga, pts, [m, ...]] in position order."""
    views = tuple(views)
    tables: dict[str, list[list[Any]]] = {view: [] for view in views}
    found = (
        ServingStanding.objects.filter(**_season(league_id, season), view__in=views)
        .order_by("view", "k", "pos")
        .values_list("view", "k", *_TABLE_COLUMNS)
    )
    for view, k, *row in found:
        by_k = tables[view]
        while len(by_k) <= k:
            by_k.append([])
        form = [index[fixture_id] for fixture_id in json.loads(row[-1] or "[]")]
        by_k[k].append([*row[:-1], form])
    return tables


def _team_stats(league_id: int, season: int, order: dict[int, int]) -> list[list[Any]]:
    rows = ServingTeamSeasonStats.objects.filter(**_season(league_id, season)).values_list(
        "team_key", *TEAM_STATS_COLUMNS[1:]
    )
    return sorted((list(row) for row in rows), key=lambda row: order[row[0]])


def _records(league_id: int, season: int, index: dict[int, int]) -> list[list[Any]]:
    return [
        [record, index[fixture_id] if fixture_id is not None else None, team, value]
        for record, fixture_id, team, value in ServingSeasonRecord.objects.filter(**_season(league_id, season))
        .order_by("ordinal")
        .values_list("record", "fixture_id", "team_key", "value")
    ]


def _game_state(league_id: int, season: int, order: dict[int, int]) -> dict[str, Any]:
    rows = ServingGameState.objects.filter(**_season(league_id, season)).values(
        "team_key", *GAME_STATE_TEAM_COLUMNS[1:], *GAME_STATE_LEAGUE_COLUMNS[1:]
    )
    teams, league = [], None
    for row in rows:
        if row["team_key"] is None:
            league = [row[c] for c in GAME_STATE_LEAGUE_COLUMNS]
        else:
            teams.append([row["team_key"], *(row[c] for c in GAME_STATE_TEAM_COLUMNS[1:])])
    teams.sort(key=lambda row: order[row[0]])
    return {"teams": teams, "league": league}


# --- Facts that came after the first marts ----------------------------------------------


def _is_published(table: str) -> bool:
    """Whether the latest publish brought `table`. Tables that arrive in one swap need only one name asked.

    Looking for the tables themselves would not do: after a revert and a second merge they are still there,
    with facts older than the games.
    """
    with connection.cursor() as cursor:
        cursor.execute("SELECT rows ? %s FROM serving.publish_log ORDER BY id DESC LIMIT 1", [table])
        found = cursor.fetchone()
    return bool(found and found[0])


# --- Fixtures card ----------------------------------------------------------------------


def _fixtures_card(
    league_id: int, season: int, index: dict[int, int], teams: list[dict[str, Any]], table: list[list[Any]]
) -> dict[str, Any] | None:
    """The payload's ``fixtures``. A fault hides the card, never the page, and the owner is told.

    No transaction.atomic(): it would hold each table's lock until the last was read (ADR-0008).
    """
    try:
        if not _is_published("dim_season_fixtures"):
            return None
        return _build_fixtures_card(league_id, season, index, teams, table)
    except Exception:
        logger.exception("Could not build the fixtures card for %s/%s", league_id, season)
        page_failed()
        return None


def _build_fixtures_card(
    league_id: int, season: int, index: dict[int, int], teams: list[dict[str, Any]], table: list[list[Any]]
) -> dict[str, Any] | None:
    which = _season(league_id, season)
    facts = ServingSeasonFixtures.objects.filter(**which).values().first()
    if facts is None:  # no matchweeks: a cup
        return None
    labels = {
        fixture_id: (is_rearranged, leg)
        for fixture_id, is_rearranged, leg in ServingFixtureLabel.objects.filter(**which).values_list(
            "fixture_id", "is_rearranged", "leg"
        )
    }
    playoffs = _playoff_games(league_id, season, labels)
    moves = None
    if facts["moves_known"]:
        found = {
            team: (direction, in_playoffs)
            for team, direction, in_playoffs in ServingTeamMove.objects.filter(**which).values_list(
                "team_key", "direction", "in_playoffs"
            )
        }
        ranked = [row[0] for row in table if row[0] in found]
        moves = {
            "up": [team for team in ranked if found[team][0] == "up"],
            "down": [team for team in ranked if found[team][0] == "down"],
            "playoffs": [team for team in ranked if found[team][1]],
        }
    outside = {game[side] for game in playoffs for side in ("home", "away")} - {team["id"] for team in teams}
    clubs = [
        {"id": team, "name": name, "short": short, "crest": _crest_url(team) if team > 0 else None}
        for team, name, short in ServingTeam.objects.filter(team_key__in=outside)
        .order_by("team_key")
        .values_list("team_key", "name", "short_name")
    ]
    return {
        "open": "playoffs" if facts["opens_playoffs"] else facts["open_round"],
        "results": facts["results_round"],
        "finished": facts["is_finished"],
        "promotes": facts["has_league_above"],
        "rearranged": sorted(index[f] for f, (moved, _leg) in labels.items() if moved and f in index),
        "moves": moves,
        "note": facts["playoffs_note"],
        "playoffs": playoffs,
        "clubs": clubs,
    }


def _playoff_games(league_id: int, season: int, labels: dict[int, tuple[bool, int | None]]) -> list[dict[str, Any]]:
    rows = (
        Fixture.objects.filter(**_season(league_id, season), stage=Fixture.Stage.PLAYOFF, in_page=False)
        .order_by("date", "fixture_id")
        .values(*_MATCH_COLUMNS, "league_round")
    )
    return [
        {
            "id": row["fixture_id"],
            "date": row["date"].isoformat() if row["date"] else None,
            "name": row["league_round"] or "",
            "leg": labels.get(row["fixture_id"], (False, None))[1],
            "home": row["home_key"],
            "away": row["away_key"],
            "hg": row["shown_hg"],
            "ag": row["shown_ag"],
            "hth": row["shown_hth"],
            "hta": row["shown_hta"],
            "state": row["state"],
            "status": row["status_short"] or "",
            "venue": row["venue_name"] or "",
        }
        for row in rows
        # A side with neither id nor name has no key: nothing to show, and dbt leaves such a game out too.
        if row["home_key"] is not None and row["away_key"] is not None
    ]


# --- Table facts ------------------------------------------------------------------------


def _table_facts(
    league_id: int, season: int, card: dict[str, Any] | None, team_ids: list[int]
) -> dict[str, Any] | None:
    """The payload's ``table_facts``. A fault hides them, never the page, and the owner is told.

    No transaction.atomic(), as for the card (ADR-0008).
    """
    try:
        if not _is_published("dim_season_table"):
            return None
        return _build_table_facts(league_id, season, card, team_ids)
    except Exception:
        logger.exception("Could not build the table's facts for %s/%s", league_id, season)
        page_failed()
        return None


def _build_table_facts(
    league_id: int, season: int, card: dict[str, Any] | None, team_ids: list[int]
) -> dict[str, Any] | None:
    which = _season(league_id, season)
    facts = ServingSeasonTable.objects.filter(**which).values("is_over", "champion", "table_note", "ties_note").first()
    if facts is None:  # no matchweeks: a cup
        return None
    known = set(team_ids)
    deductions = [
        [team, k, points, reason]
        for team, k, points, reason in ServingPointsDeduction.objects.filter(**which)
        .order_by("seq")
        .values_list("team_key", "k", "points", "reason")
        if team in known
    ]
    final = facts["is_over"]
    moves = card["moves"] if card and final else None
    letters: dict[str, str] = {}
    if final and facts["champion"] in known:
        letters[str(facts["champion"])] = "C"
    if moves:
        for letter, line in (("P", "up"), ("R", "down")):
            for team in moves[line]:  # the card takes these from the table, so they are all in ``teams``
                letters[str(team)] = letters.get(str(team), "") + letter
    return {
        "final": final,
        "letters": letters,
        # A season over only because the next one is loaded may never be finished for the card: it waits for nothing.
        "waiting": bool(final and card and card["finished"] and moves is None),
        "deductions": deductions,
        "notes": [note for note in (facts["table_note"], facts["ties_note"]) if note],
    }


def season_tables(league_id: int | None, season: int | None) -> dict[str, list[list[Any]]]:
    """Every view's table at every k (overall, home, away, form, ht), laid out as the payload's ``table``. Cached."""
    if league_id is None or season is None:
        return {view: [] for view in TABLE_VIEWS}
    key = _cache_key("tables", league_id, season)
    cached = cache.get(key)
    if cached is not None:
        return dict(cached)

    def build() -> dict[str, list[list[Any]]]:
        fixture_ids = (
            Fixture.objects.filter(**_season(league_id, season), in_page=True)
            .order_by("date", "fixture_id")
            .values_list("fixture_id", flat=True)
        )
        index = {fixture_id: i for i, fixture_id in enumerate(fixture_ids)}
        return _tables(league_id, season, TABLE_VIEWS, index)

    empty: dict[str, list[list[Any]]] = {view: [] for view in TABLE_VIEWS}
    tables, settled = _read(build, empty, f"tables {league_id}/{season}")
    if settled:
        _cache_set(key, tables)
    return tables


# --- Defaults ---------------------------------------------------------------------------


def known_season(league: int, season: int) -> bool:
    """Whether the league and season have fixtures. Ask it before season_payload where anybody can make up the
    numbers: that one stores an empty season for each. Only after a publish: before the first there is no table."""
    return ServingLeagueSeason.objects.filter(**_season(league, season)).exists()


def latest_season(league_id: int) -> int | None:
    """The league's most recent season with fixtures (dim_league_season), or None."""
    if published_version() is None:
        return None
    year: int | None = (
        ServingLeagueSeason.objects.filter(league=league_id)
        .order_by("-season")
        .values_list("season", flat=True)
        .first()
    )
    return year


def league_season_defaults() -> tuple[int | None, int | None]:
    """First league by order that has fixtures, and its most recent season with any.

    Without one, the first league and the newest Season.
    """
    leagues = list(League.objects.order_by("order", "id").values_list("id", flat=True))
    for league in leagues:
        if season := latest_season(league):
            return league, season
    newest = Season.objects.order_by("-api_year").values_list("api_year", flat=True).first()
    return (leagues[0] if leagues else None), newest


# --- Teaser ---------------------------------------------------------------------------


def teaser(league_id: int | None, season: int | None, n: int) -> list[dict[str, Any]]:
    """The top n of the overall table at the last matchweek, with the fields the teaser template reads."""
    payload = season_payload(league_id, season)
    if not payload["table"]:
        return []
    teams = {t["id"]: t for t in payload["teams"]}
    rows = []
    for team, p, w, d, l, gf, ga, pts, form in payload["table"][:n]:  # noqa: E741
        rows.append(
            {
                "team_id": team,
                "team": teams[team]["name"],
                "crest": teams[team]["crest"],
                "played": p,
                "won": w,
                "drawn": d,
                "lost": l,
                "goals_for": gf,
                "goals_against": ga,
                "goal_difference": gf - ga,
                "points": pts,
                "form": "".join(_result(payload["matches"][m], team) for m in form),
            }
        )
    return rows


def _result(match: dict[str, Any], team: int) -> str:
    scored, conceded = (match["hg"], match["ag"]) if match["home"] == team else (match["ag"], match["hg"])
    return "W" if scored > conceded else "D" if scored == conceded else "L"


# --- Head to head ---------------------------------------------------------------------


def head_to_head(team_a: int, team_b: int) -> dict[str, Any]:
    """Every played meeting between two API team ids (any league, season or stage), newest first. Cached."""
    key = _cache_key("h2h", *sorted((team_a, team_b)))
    cached = cache.get(key)
    if cached is not None:
        result = dict(cached)
        return result if result["team_a"] == team_a else _flip(result)
    low, high = sorted((team_a, team_b))
    result, settled = _read(lambda: _head_to_head(low, high), _empty_head_to_head(low, high), f"h2h {low}-{high}")
    if settled:
        _cache_set(key, result)
    return result if team_a == low else _flip(result)


_H2H_COUNTS = ("played", "a_wins", "b_wins", "draws", "a_goals", "b_goals")


def _empty_head_to_head(low: int, high: int) -> dict[str, Any]:
    return {"team_a": low, "team_b": high, **dict.fromkeys(_H2H_COUNTS, 0), "meetings": []}


def _head_to_head(team_a: int, team_b: int) -> dict[str, Any]:
    """The record from the lower id's side (team_a < team_b)."""
    found = (
        Fixture.objects.filter(
            Q(home_team_id=team_a, away_team_id=team_b) | Q(home_team_id=team_b, away_team_id=team_a),
            state="played",
        )
        .order_by("-date", "-fixture_id")
        .values(
            "date",
            "league",
            "league_season",
            "league_name",
            "home_team_id",
            "home_team_name",
            "away_team_id",
            "away_team_name",
            "goals_home",
            "goals_away",
        )
    )
    calendars = dict(League.objects.values_list("id", "calendar"))
    meetings = []
    for f in found:
        a_goals, b_goals = (
            (f["goals_home"], f["goals_away"]) if f["home_team_id"] == team_a else (f["goals_away"], f["goals_home"])
        )
        meetings.append(
            {
                "date": f["date"].isoformat() if f["date"] else None,
                "season": season_label(f["league_season"], calendars.get(f["league"], SPLIT)),
                "competition": f["league_name"] or "",
                "home": f["home_team_name"] or "",
                "away": f["away_team_name"] or "",
                "home_id": f["home_team_id"],
                "away_id": f["away_team_id"],
                "hg": f["goals_home"],
                "ag": f["goals_away"],
                "winner": "a" if a_goals > b_goals else "b" if b_goals > a_goals else "draw",
            }
        )
    # The summary row is stored lower id first, as this record is built.
    summary = ServingHeadToHead.objects.filter(team_a=team_a, team_b=team_b).values(*_H2H_COUNTS).first()
    return {
        "team_a": team_a,
        "team_b": team_b,
        **{c: (summary or {}).get(c) or 0 for c in _H2H_COUNTS},
        "meetings": meetings,
    }


def _flip_meetings(meetings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{**m, "winner": {"a": "b", "b": "a"}.get(m["winner"], "draw")} for m in meetings]


def _flip(result: dict[str, Any]) -> dict[str, Any]:
    """The same record from the other team's side."""
    flipped = dict(result)
    flipped.update(
        team_a=result["team_b"],
        team_b=result["team_a"],
        a_wins=result["b_wins"],
        b_wins=result["a_wins"],
        a_goals=result["b_goals"],
        b_goals=result["a_goals"],
        meetings=_flip_meetings(result["meetings"]),
    )
    return flipped


# --- Elo ------------------------------------------------------------------------------


def elo_history(league_id: int) -> dict[str, Any]:
    """Every team's rating after each game of every stored season of the league (golden elo_*.json). Cached.

    Returns {"league", "seasons": [{year, label, start, end}], "teams": {id: {name, series}}, "shared"}, with
    days since 1970-01-01 and each series point [day, season year, rating]. Teams are in the order
    they first appear: by their first season, then team key.
    """
    key = _cache_key("elo", league_id)
    cached = cache.get(key)
    if cached is not None:
        return dict(cached)
    empty: dict[str, Any] = {"league": league_id, "seasons": [], "teams": {}, "shared": None}
    result, settled = _read(lambda: _elo_history(league_id), empty, f"elo {league_id}")
    if settled:
        _cache_set(key, result)
    return result


def _elo_history(league_id: int) -> dict[str, Any]:
    label = _season_labels(league_id)
    seasons = [
        {"year": year, "label": label(year), "start": start, "end": end}
        for year, start, end in ServingEloSeason.objects.filter(league=league_id)
        .order_by("season")
        .values_list("season", "start_day", "end_day")
    ]
    names: dict[int, str] = {}
    series: dict[int, list[list[int]]] = {}
    for team, name, day, year, rating in (
        ServingEloRating.objects.filter(league=league_id)
        .order_by("team_key", "seq")
        .values_list("team_key", "name", "day", "season", "rating")
    ):
        names[team] = name
        series.setdefault(team, []).append([day, year, rating])
    ordered = sorted(series, key=lambda team: (series[team][0][1], team))
    return {
        "league": league_id,
        "seasons": seasons,
        "teams": {str(team): {"name": names[team], "series": series[team]} for team in ordered},
        "shared": _shared_ratings(league_id),
    }


def _season_labels(league_id: int) -> Callable[[int], str]:
    """What the league calls a season, given its year: the Season's own label, or the year in the league's calendar."""
    calendar = League.objects.filter(id=league_id).values_list("calendar", flat=True).first() or SPLIT
    labels = dict(Season.objects.values_list("api_year", "display")) if calendar == SPLIT else {}
    return lambda year: labels.get(year) or season_label(year, calendar)


# --- One rating scale for two leagues (ADR-0029) ----------------------------------------


def _shared_ratings(league_id: int) -> dict[str, Any] | None:
    """The ratings' ``shared``. A fault hides it, never the league's own ratings, and the owner is told.

    No transaction.atomic(), as for the card (ADR-0008).
    """
    try:
        return _build_shared_ratings(league_id)
    except Exception:
        logger.exception("Could not work out what the ratings of league %s share", league_id)
        page_failed()
        return None


def _build_shared_ratings(league_id: int) -> dict[str, Any] | None:
    pair = _leagues_on_one_scale(league_id)
    if pair is None:
        return None
    top, lower = pair
    names = _league_names(pair)
    since = ServingEloSeason.objects.filter(league=top).order_by("season").values_list("season", flat=True)[0]
    clubs: dict[int, set[int]] = {top: set(), lower: set()}
    # seq starts at 0 in each league, so this is one row for each league a club has ratings in.
    for league, team in ServingEloRating.objects.filter(league__in=pair, seq=0).values_list("league", "team_key"):
        clubs[league].add(team)
    return {
        "leagues": [names[top], names[lower]],
        "other": names[lower if league_id == top else top],
        "since": _season_labels(top)(since),
        "movers": sorted(clubs[top] & clubs[lower]),
        "club_url": reverse("data:elo_club_api"),
    }


def _leagues_on_one_scale(league_id: int) -> tuple[int, int] | None:
    """The league and the one it shares a rating scale with, the top one first; None if it shares none.

    Any season of a league may say so: one that hasn't kicked off has no scale yet.
    """
    if not _is_published("dim_season_table"):
        return None
    scales = dict(
        ServingSeasonTable.objects.filter(rating_scale__isnull=False).values_list("league", "rating_scale").distinct()
    )
    top = scales.get(league_id)
    if top is None:
        return None
    # A third league on the scale is an error here: the page has words for two.
    (lower,) = (league for league, scale in scales.items() if scale == top and league != top)
    return top, lower


def _league_names(leagues: Iterable[int]) -> dict[int, str]:
    """The leagues' names from the admin; the supplier's, as in the season payload, for one that isn't there."""
    found = dict(
        ServingLeagueSeason.objects.filter(league__in=leagues).order_by("season").values_list("league", "league_name")
    )
    return found | dict(League.objects.filter(id__in=leagues).values_list("id", "name"))


def club_elo(league_id: int, team_id: int) -> dict[str, Any] | None:
    """One club's rating through both leagues on the scale of `league_id`. Cached.

    None, never cached, for a league that shares no scale and for a club without ratings in both leagues.
    """
    key = _cache_key("elo-club", league_id, team_id)
    cached = cache.get(key)
    if cached is not None:
        return dict(cached)
    result, _ = _read(lambda: _club_elo(league_id, team_id), None, f"elo {league_id}, club {team_id}")
    if result is not None:
        _cache_set(key, result)
    return result


def _club_elo(league_id: int, team_id: int) -> dict[str, Any] | None:
    pair = _leagues_on_one_scale(league_id)
    if pair is None:
        return None
    top, lower = pair
    points = list(
        ServingEloRating.objects.filter(league__in=pair, team_key=team_id)
        .order_by("season", "seq")  # seq starts at 0 in each league, so it orders the games of one season only
        .values_list("league", "name", "day", "season", "rating")
    )
    if {league for league, *_ in points} != {top, lower}:
        return None
    label = _season_labels(top)
    seasons = [
        {"year": year, "label": label(year), "start": start, "end": end}
        for year, start, end in ServingEloSeason.objects.filter(league__in=pair)
        .values("season")
        .annotate(start=Min("start_day"), end=Max("end_day"))
        .order_by("season")
        .values_list("season", "start", "end")
    ]
    lower_years = sorted({year for league, _name, _day, year, _rating in points if league == lower})
    return {
        "name": points[-1][1],  # as the latest league has it
        "seasons": seasons,
        "series": [[day, year, rating] for _league, _name, day, year, rating in points],
        "lower": {
            "name": _league_names(pair)[lower],
            "years": lower_years,
            "text": _season_words({year: label(year) for year in lower_years}),
        },
    }


def _season_words(seasons: dict[int, str]) -> str:
    """Seasons, {year: label} in order, as a list in words: "2011/12 to 2019/20, 2023/24 and 2024/25"."""
    runs: list[list[int]] = []
    for year in seasons:
        if runs and year == runs[-1][-1] + 1:
            runs[-1].append(year)
        else:
            runs.append([year])
    words: list[str] = []
    for run in runs:
        if len(run) > 2:
            words.append(f"{seasons[run[0]]} to {seasons[run[-1]]}")
        else:
            words += [seasons[year] for year in run]
    return f"{', '.join(words[:-1])} and {words[-1]}" if len(words) > 1 else words[0]
