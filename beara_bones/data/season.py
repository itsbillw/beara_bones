"""Season data for the football page: one compact JSON payload per league × season.

The browser does the season maths (tables at any matchweek, form, streaks, the race chart)
from this payload, so scrubbing and animating need no round trips. The server keeps only
what it must: defaults, the standings for the landing-page teaser, and head-to-head across
every stored season.
"""

from __future__ import annotations

import re
import zlib
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any

from django.conf import settings
from django.core.cache import cache
from django.db.models import Q
from django.urls import reverse

from football.seasons import season_label

from .cache_utils import football_dashboard_cache_version
from .models import Fixture, League, Season

# API-Football status codes (https://www.api-football.com/documentation-v3#tag/Fixtures).
FINISHED = frozenset({"FT", "AET", "PEN", "AWD", "WO"})
LIVE = frozenset({"1H", "HT", "2H", "ET", "BT", "P", "SUSP", "INT", "LIVE"})
CANCELLED = frozenset({"CANC", "ABD"})

_ROUND_NUMBER = re.compile(r"(\d+)\s*$")

# Table zones by league: (first position, last position, label, kind). Kinds style the
# table stripes. Rules change between seasons, so these are the usual shape, not gospel.
ZONES: dict[int, list[tuple[int, int, str, str]]] = {
    39: [(1, 4, "Champions League", "ucl"), (5, 5, "Europa League", "uel"), (18, 20, "Relegation", "rel")],
    140: [(1, 4, "Champions League", "ucl"), (5, 5, "Europa League", "uel"), (18, 20, "Relegation", "rel")],
    135: [(1, 4, "Champions League", "ucl"), (5, 5, "Europa League", "uel"), (18, 20, "Relegation", "rel")],
    78: [
        (1, 4, "Champions League", "ucl"),
        (5, 5, "Europa League", "uel"),
        (16, 16, "Relegation play-off", "playoff"),
        (17, 18, "Relegation", "rel"),
    ],
    61: [
        (1, 3, "Champions League", "ucl"),
        (4, 4, "Champions League qualifying", "ucl"),
        (16, 16, "Relegation play-off", "playoff"),
        (17, 18, "Relegation", "rel"),
    ],
}


def default_zones(team_count: int) -> list[tuple[int, int, str, str]]:
    if team_count < 8:
        return []
    return [(1, 4, "Top four", "ucl"), (team_count - 2, team_count, "Relegation", "rel")]


def round_number(league_round: str) -> int | None:
    """'Regular Season - 12' -> 12. Cup rounds without a number -> None."""
    match = _ROUND_NUMBER.search(league_round or "")
    return int(match.group(1)) if match else None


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


def match_state(status: str, goals_home: int | None, goals_away: int | None) -> str:
    """'played', 'live', 'cancelled' or 'upcoming'."""
    if status in LIVE:
        return "live"
    if status in CANCELLED:
        return "cancelled"
    if goals_home is not None and goals_away is not None and (status in FINISHED or not status):
        return "played"
    return "upcoming"


def _crest_url(team_id: int) -> str:
    return str(reverse("data:crest", args=[team_id]))


def league_season_defaults() -> tuple[int | None, int | None]:
    """First league by order, and its most recent season that has fixtures."""
    league = League.objects.order_by("order", "id").first()
    if league is None:
        season = Season.objects.order_by("-api_year").first()
        return None, season.api_year if season else None
    latest = (
        Fixture.objects.filter(league_id=league.id).order_by("-league_season").values_list("league_season", flat=True)
    ).first()
    if latest is not None:
        return league.id, latest
    season = Season.objects.order_by("-api_year").first()
    return league.id, season.api_year if season else None


def _cache_key(*parts: Any) -> str:
    return ":".join(["football", "season", str(football_dashboard_cache_version()), *map(str, parts)])


def season_payload(league_id: int | None, season: int | None) -> dict[str, Any]:
    """Regular-season teams and matches for one league × season, plus labels and table zones. Cached."""
    if league_id is None or season is None:
        return _empty_payload(league_id, season)
    key = _cache_key(league_id, season)
    cached = cache.get(key)
    if cached is not None:
        return dict(cached)

    fixtures = Fixture.objects.filter(league_id=league_id, league_season=season)
    # Playoff rounds (a final, promotion play-offs) aren't part of the league table, so
    # the page shows regular-season fixtures only. A competition with no regular season
    # at all (a cup) keeps everything rather than showing nothing.
    regular = fixtures.filter(stage=Fixture.Stage.REGULAR)
    if regular.exists():
        fixtures = regular
    rows = list(
        fixtures.order_by("date", "fixture_id").values(
            "fixture_id",
            "date",
            "status_short",
            "league_name",
            "league_round",
            "venue_name",
            "home_team_id",
            "home_team_name",
            "away_team_id",
            "away_team_name",
            "goals_home",
            "goals_away",
            "halftime_home",
            "halftime_away",
        ),
    )
    if not rows:
        return _empty_payload(league_id, season)

    teams: dict[int, dict[str, Any]] = {}
    matches = []
    for row in rows:
        home = _team(teams, row["home_team_id"], row["home_team_name"])
        away = _team(teams, row["away_team_id"], row["away_team_name"])
        state = match_state(row["status_short"], row["goals_home"], row["goals_away"])
        has_ht = state == "played" and row["halftime_home"] is not None and row["halftime_away"] is not None
        matches.append(
            {
                "id": row["fixture_id"],
                "date": row["date"].isoformat() if row["date"] else None,
                "round": round_number(row["league_round"]),
                "home": home,
                "away": away,
                "hg": row["goals_home"] if state in ("played", "live") else None,
                "ag": row["goals_away"] if state in ("played", "live") else None,
                # Half-time score of a finished game; None when the API had none.
                "hth": row["halftime_home"] if has_ht else None,
                "hta": row["halftime_away"] if has_ht else None,
                "state": state,
                "status": row["status_short"],
                "venue": row["venue_name"],
            },
        )

    league = League.objects.filter(id=league_id).first()
    season_obj = Season.objects.filter(api_year=season).first()
    zones = ZONES.get(league_id) or default_zones(len(teams))
    rounds = [m["round"] for m in matches if m["round"] is not None]
    payload = {
        "league": {"id": league_id, "name": league.name if league else rows[0]["league_name"]},
        "season": {"year": season, "label": season_obj.display if season_obj else season_label(season)},
        "teams": sorted(teams.values(), key=lambda t: t["name"]),
        "matches": matches,
        "zones": [{"from": a, "to": b, "label": label, "kind": kind} for a, b, label, kind in zones],
        "total_rounds": max(rounds) if rounds else None,
        "h2h_url": reverse("data:h2h_api"),
        "elo_url": reverse("data:elo_api"),
    }
    cache.set(key, payload, timeout=getattr(settings, "FOOTBALL_DASHBOARD_CACHE_TIMEOUT", 600))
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
    }


def team_key(team_id: int | None, name: str) -> int:
    """The team's id, or a stable negative id from its name when the API gave none."""
    return team_id if team_id is not None else -(zlib.crc32(name.encode()) % 10**8) - 1


def _team(teams: dict[int, dict[str, Any]], team_id: int | None, name: str) -> int:
    """Register a team and return its id (see team_key)."""
    team_id = team_key(team_id, name)
    if team_id not in teams:
        teams[team_id] = {
            "id": team_id,
            "name": name,
            "short": short_name(name),
            "crest": _crest_url(team_id) if team_id > 0 else None,
        }
    return team_id


# --- Standings (server side, for the landing-page teaser) -----------------------------


@dataclass
class TableRow:
    team_id: int
    team: str
    crest: str | None
    played: int = 0
    won: int = 0
    drawn: int = 0
    lost: int = 0
    goals_for: int = 0
    goals_against: int = 0
    results: list[str] = field(default_factory=list)

    @property
    def points(self) -> int:
        return self.won * 3 + self.drawn

    @property
    def goal_difference(self) -> int:
        return self.goals_for - self.goals_against

    @property
    def form(self) -> str:
        return "".join(self.results[-5:])

    def add(self, scored: int, conceded: int) -> None:
        self.played += 1
        self.goals_for += scored
        self.goals_against += conceded
        if scored > conceded:
            self.won += 1
            self.results.append("W")
        elif scored == conceded:
            self.drawn += 1
            self.results.append("D")
        else:
            self.lost += 1
            self.results.append("L")


def standings(payload: dict[str, Any]) -> list[TableRow]:
    """League table from a season payload: points, then goal difference, then goals scored."""
    names = {t["id"]: t for t in payload["teams"]}
    rows = {tid: TableRow(tid, t["name"], t["crest"]) for tid, t in names.items()}
    for m in payload["matches"]:
        if m["state"] != "played":
            continue
        rows[m["home"]].add(m["hg"], m["ag"])
        rows[m["away"]].add(m["ag"], m["hg"])
    return sorted(rows.values(), key=lambda r: (-r.points, -r.goal_difference, -r.goals_for, r.team))


# --- Head to head across every stored season -----------------------------------------


def head_to_head(team_a: int, team_b: int) -> dict[str, Any]:
    """Every stored meeting between two teams (any league, any season), newest first."""
    key = _cache_key("h2h", *sorted((team_a, team_b)))
    cached = cache.get(key)
    if cached is not None:
        result = dict(cached)
        return result if result["team_a"] == team_a else _flip(result)

    qs = Fixture.objects.filter(
        Q(home_team_id=team_a, away_team_id=team_b) | Q(home_team_id=team_b, away_team_id=team_a),
    ).order_by("-date")
    meetings = []
    summary: dict[str, int] = defaultdict(int)
    for f in qs:
        state = match_state(f.status_short, f.goals_home, f.goals_away)
        if state != "played":
            continue
        a_home = f.home_team_id == team_a
        a_goals, b_goals = (f.goals_home, f.goals_away) if a_home else (f.goals_away, f.goals_home)
        winner = "a" if a_goals > b_goals else "b" if b_goals > a_goals else "draw"
        summary[winner] += 1
        summary["a_goals"] += a_goals
        summary["b_goals"] += b_goals
        meetings.append(
            {
                "date": f.date.isoformat() if f.date else None,
                "season": season_label(f.league_season),
                "competition": f.league_name,
                "home": f.home_team_name,
                "away": f.away_team_name,
                "home_id": f.home_team_id,
                "away_id": f.away_team_id,
                "hg": f.goals_home,
                "ag": f.goals_away,
                "winner": winner,
            },
        )
    result = {
        "team_a": team_a,
        "team_b": team_b,
        "played": len(meetings),
        "a_wins": summary["a"],
        "b_wins": summary["b"],
        "draws": summary["draw"],
        "a_goals": summary["a_goals"],
        "b_goals": summary["b_goals"],
        "meetings": meetings,
    }
    cache.set(key, result, timeout=getattr(settings, "FOOTBALL_DASHBOARD_CACHE_TIMEOUT", 600))
    return result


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
        meetings=[{**m, "winner": {"a": "b", "b": "a"}.get(m["winner"], "draw")} for m in result["meetings"]],
    )
    return flipped
