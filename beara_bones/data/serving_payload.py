"""The football page's JSON, built from the serving marts (data/serving_models.py) instead of Fixture.

Not wired into the site yet (D1): D2 switches the views over and deletes data/season.py's builders.
Every builder reads one serving table per SQL statement (ruling R7). League names and season labels
are Django configuration (League, Season), so they are joined here, not in the marts.

Payload layout
==============

``season_payload(league, season)`` has every key today's ``data.season.season_payload`` has, with the
same values, plus the facts season.js used to compute. Repeated rows are arrays, not objects, to keep
the embedded payload small; a "team" is a team key (``teams[].id``), an "m" is an index into
``matches``.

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
  counted games, oldest first. Empty with no matchweeks.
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

``season_tables(league, season)`` returns ``{"overall": ..., "home": ..., "away": ..., "form": ...,
"ht": ...}``: each view's table at every k (index = k), each table laid out as ``table`` (rows in
position order, form as indexes into the payload's matches). The page fetches it once, after its
first render; only the last k's overall table and the series are embedded, to keep the payload
within twice today's gzipped size (Project D, ruling R10).

``head_to_head(a, b)`` and ``elo_history(league)`` return exactly today's JSON. ``teaser(league,
season, n)`` gives the top n rows of the overall table at the last matchweek, as the landing page's
teaser reads them.

Everything is cached under its own "football:serving:<version>" keys, so it never collides with
today's builders; invalidate_football_dashboard_cache drops both.
"""

import json
from collections.abc import Iterable
from typing import Any

from django.conf import settings
from django.core.cache import cache
from django.db.models import Q
from django.urls import reverse

from football.seasons import season_label

from .cache_utils import football_dashboard_cache_version
from .models import League, Season
from .serving_models import (
    ServingEloRating,
    ServingEloSeason,
    ServingGameState,
    ServingHeadToHead,
    ServingLeagueSeason,
    ServingMatch,
    ServingMatchweek,
    ServingSeasonRecord,
    ServingStanding,
    ServingTeamSeason,
    ServingTeamSeasonStats,
)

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


def _cache_key(*parts: Any) -> str:
    return ":".join(["football", "serving", str(football_dashboard_cache_version()), *map(str, parts)])


def _cache_set(key: str, value: Any) -> None:
    cache.set(key, value, timeout=getattr(settings, "FOOTBALL_DASHBOARD_CACHE_TIMEOUT", 600))


def _crest_url(team_id: int) -> str:
    return str(reverse("data:crest", args=[team_id]))


def _season(league_id: int, season: int) -> dict[str, int]:
    return {"league": league_id, "season": season}


def _page_matches(league_id: int, season: int) -> list[dict[str, Any]]:
    """The fixtures the page shows (regular season, or everything for a cup), in date, fixture_id order."""
    return list(
        ServingMatch.objects.filter(**_season(league_id, season), in_page=True)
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
            # data_fixture stores a missing status or venue as ""; the page has always seen "".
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
    order = {t["id"]: i for i, t in enumerate(teams)}
    shape = ServingLeagueSeason.objects.filter(**_season(league_id, season)).values("total_rounds", "zones").first()
    league = League.objects.filter(id=league_id).first()
    season_obj = Season.objects.filter(api_year=season).first()
    payload = {
        "league": {"id": league_id, "name": league.name if league else rows[0]["league_name"] or ""},
        "season": {"year": season, "label": season_obj.display if season_obj else season_label(season)},
        "teams": teams,
        "matches": matches,
        "zones": json.loads(shape["zones"]) if shape and shape["zones"] else [],
        "total_rounds": shape["total_rounds"] if shape else None,
        "h2h_url": reverse("data:h2h_api"),
        "elo_url": reverse("data:elo_api"),
        "snapshots": _snapshots(league_id, season),
        **_table_and_series(league_id, season, index, [t["id"] for t in teams]),
        "team_stats": _team_stats(league_id, season, order),
        "records": _records(league_id, season, index),
        "game_state": _game_state(league_id, season, order),
    }
    _cache_set(key, payload)
    return payload


def _empty_payload(league_id: int | None, season: int | None) -> dict[str, Any]:
    return {
        "league": {"id": league_id, "name": ""},
        "season": {"year": season, "label": season_label(season) if season else ""},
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


def season_tables(league_id: int | None, season: int | None) -> dict[str, list[list[Any]]]:
    """Every view's table at every k (overall, home, away, form, ht), laid out as the payload's ``table``. Cached."""
    if league_id is None or season is None:
        return {view: [] for view in TABLE_VIEWS}
    key = _cache_key("tables", league_id, season)
    cached = cache.get(key)
    if cached is not None:
        return dict(cached)
    fixture_ids = (
        ServingMatch.objects.filter(**_season(league_id, season), in_page=True)
        .order_by("date", "fixture_id")
        .values_list("fixture_id", flat=True)
    )
    index = {fixture_id: i for i, fixture_id in enumerate(fixture_ids)}
    tables = _tables(league_id, season, TABLE_VIEWS, index)
    _cache_set(key, tables)
    return tables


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

    found = (
        ServingMatch.objects.filter(
            Q(home_team_id=team_a, away_team_id=team_b) | Q(home_team_id=team_b, away_team_id=team_a),
            state="played",
        )
        .order_by("-date", "-fixture_id")
        .values(
            "date",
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
    meetings = []
    for f in found:
        a_goals, b_goals = (
            (f["goals_home"], f["goals_away"]) if f["home_team_id"] == team_a else (f["goals_away"], f["goals_home"])
        )
        meetings.append(
            {
                "date": f["date"].isoformat() if f["date"] else None,
                "season": season_label(f["league_season"]),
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
    # The summary row is stored lower id first; build the record from that side, then turn it round.
    low, high = sorted((team_a, team_b))
    summary = ServingHeadToHead.objects.filter(team_a=low, team_b=high).values().first() or {}
    result = {
        "team_a": low,
        "team_b": high,
        **{c: summary.get(c) or 0 for c in ("played", "a_wins", "b_wins", "draws", "a_goals", "b_goals")},
        "meetings": meetings if team_a == low else _flip_meetings(meetings),
    }
    _cache_set(key, result)
    return result if team_a == low else _flip(result)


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
    """Every team's rating after each game of every stored season of the league, as data.elo gives it. Cached.

    Returns {"league", "seasons": [{year, label, start, end}], "teams": {id: {name, series}}}, with
    days since 1970-01-01 and each series point [day, season year, rating]. Teams are in the order
    they first appear: by their first season, then team key.
    """
    key = _cache_key("elo", league_id)
    cached = cache.get(key)
    if cached is not None:
        return dict(cached)

    labels = dict(Season.objects.values_list("api_year", "display"))
    seasons = [
        {"year": year, "label": labels.get(year) or season_label(year), "start": start, "end": end}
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
    result = {
        "league": league_id,
        "seasons": seasons,
        "teams": {str(team): {"name": names[team], "series": series[team]} for team in ordered},
    }
    _cache_set(key, result)
    return result
