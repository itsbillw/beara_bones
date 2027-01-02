"""
Data app views: the football page, its JSON endpoints, crest images and the pipeline controls.
"""

import logging
from dataclasses import replace
from typing import Any
from xml.etree.ElementTree import ParseError  # nosec B405 - only the error's name; nothing is parsed here

from django.conf import settings
from django.core.cache import caches
from django.http import Http404, HttpRequest, HttpResponse, HttpResponseNotFound, JsonResponse
from django.template.response import TemplateResponse
from django.urls import reverse
from django.utils.html import escape
from django.views.decorators.http import require_GET, require_http_methods, require_safe
from home.context_processors import OG_IMAGE
from home.error_alerts import page_failed
from home.file_store import badge_store
from home.throttle import client_ip
from minio.error import MinioException
from urllib3.exceptions import HTTPError

from football.crests import CREST_KEY_TEMPLATE, CREST_SIZES, get_sized_crest
from football.object_store import (
    ObjectStoreNotConfigured,
    StoreTrouble,
    football_bucket,
    get_bytes_object,
    is_missing,
)

from . import how_it_works as pipeline_figures
from . import previews
from .headlines import words_for
from .http_cache import cached_api
from .lineage_layout import project_layout
from .models import Fixture, League, Season, current_seasons_label
from .pipeline_service import enqueue_pipeline_refresh
from .pipeline_status import get_pipeline_status
from .preview_facts import club_colour, facts_for, from_one_publish, needs_tables
from .preview_picture import draw
from .serving_models import ServingTeam
from .serving_payload import (
    club_elo,
    elo_history,
    head_to_head,
    known_season,
    latest_season,
    league_season_defaults,
    published_version,
    season_payload,
    season_tables,
    short_name,
)
from .share_link import ShareLink, names_the_page, page_state, plain_number, read_link

logger = logging.getLogger(__name__)

CREST_CACHE_SECONDS = 60 * 60 * 24
# How long a browser or an app keeps what it got in place of a badge or a link's picture that couldn't be had.
TROUBLE_CACHE_SECONDS = 60
# The page names a link's picture with the latest update's number, and that picture stays right. Any other number,
# or none, gets the current picture too, which the next update changes.
PREVIEW_CACHE_SECONDS = 60 * 60 * 24
OTHER_PREVIEW_CACHE_SECONDS = 60 * 5
# The words of a link that say what its picture is of. If one doesn't fit the season, there is no such picture.
PREVIEW_WORDS = {"view", "team", "show", "week"}


def _int_param(request: HttpRequest, name: str, default: int | None) -> int | None:
    try:
        return int(request.GET[name])
    except KeyError, TypeError, ValueError:
        return default


def _league_season(request: HttpRequest) -> tuple[int | None, int | None]:
    """The league and season to show, read as in a link, so that the page and its tags agree."""
    default_league, default_season = league_season_defaults()
    league_id, season = (plain_number(request.GET.get(word)) for word in ("league", "season"))
    if league_id is None:
        league_id = default_league
    if season is None and league_id == default_league:
        season = default_season
    if season is None and league_id is not None:
        season = latest_season(league_id) or default_season
    return league_id, season


def _kpi_count(season_data: dict[str, Any]) -> int:
    """How many key figures the page's script will draw (static/data/js/season/kpis.js)."""
    matches = season_data["matches"]
    leader = any(m["state"] == "played" and m["date"] for m in matches)
    # A suspended or interrupted game is not one being played.
    next_up = any(
        (m["state"] == "live" and m.get("status") not in ("SUSP", "INT")) or (m["state"] == "upcoming" and m["date"])
        for m in matches
    )
    return 3 + leader + next_up


def _opening_games(season_data: dict[str, Any]) -> int:
    """How many games the fixtures card opens on (static/data/js/season/fixtures.js); 0 without the card."""
    card = season_data.get("fixtures")
    if card is None:
        return 0
    if card["open"] == "playoffs":
        return len(card["playoffs"])
    return sum(m["round"] == card["open"] for m in season_data["matches"])


def _word_tags(link: ShareLink, payload: dict[str, Any], version: int | None, request: HttpRequest) -> dict[str, Any]:
    """The link's words, and the address of its picture. The page never draws the picture."""
    updated = pipeline_figures.updated_on(link.league, link.season)
    if updated is None:  # only if the publish has just gone
        return {}
    ratings = elo_history(link.league) if link.show == "ratings" else None
    words = words_for(link, payload, updated, ratings)
    # Always the latest update's number, also in a link that names an older one: apps keep the picture that they
    # got from an address.
    picture = f"{reverse('data:preview')}?{replace(link, v=version).query()}"
    return {"words": words, "og_image_url": request.build_absolute_uri(picture), "og_image_alt": words.alt}


def link_tags(payload: dict[str, Any], request: HttpRequest) -> dict[str, Any]:
    """The page's tags for the link that was opened: its canonical address, noindex, its words, its picture's
    address, and what the scripts open. Also the latest update's number, which the Share menu puts in its links.

    A fault leaves today's tags (home/context_processors.py), never a broken page, and the owner is told. A fault
    in the words leaves the rest of the link as it is, so that it still opens on its card.
    """
    update: dict[str, Any] = {}
    try:
        version = published_version()
        update = {"update": version}
        found = read_link(request.GET, payload, version)
        if found is None:
            return update
        link, _ = found
        address = request.build_absolute_uri(request.path)
        if names_the_page(request.GET, link):
            address = f"{address}?{link.query()}"
        tags = update | {
            "canonical_url": address,
            "noindex": link.names_a_part(),
            "link_state": page_state(link, payload),
        }
    except Exception:
        logger.exception("Could not read what a link to the football page shows")
        page_failed(request)
        return update
    try:
        return tags | _word_tags(link, payload, version, request)
    except Exception:
        logger.exception("Could not write the words of a link to the football page")
        page_failed(request)
        return tags


def how_it_works(request: HttpRequest) -> HttpResponse:
    """GET /data/how-it-works: the pipeline's steps, lineage, latest runs and publishes. Public (ADR-0016)."""
    latest = pipeline_figures.latest_runs()
    runs = [run for run in latest if run["current"]]
    publishes = pipeline_figures.publishes()
    return TemplateResponse(
        request,
        "data/how_it_works.html",
        {
            "steps": pipeline_figures.steps(runs, publishes),
            "runs": runs,
            "older_runs": [run for run in latest if not run["current"]],
            "record": pipeline_figures.gate_record(),
            "record_days": pipeline_figures.RECORD_DAYS,
            "freshness": pipeline_figures.freshness(publishes),
            "publishes": publishes,
            "lineage": project_layout(),
        },
    )


def data_page(request: HttpRequest) -> HttpResponse:
    """Football page: season race, live table, team spotlight, results grid and records."""
    league_id, season = _league_season(request)
    leagues = list(League.objects.all())
    season_data = season_payload(league_id, season)
    return TemplateResponse(
        request,
        "data/data.html",
        {
            "leagues": leagues,
            # The season dropdown labels in the selected league's calendar; the page script relabels on a change.
            "league_calendar": next((league.calendar for league in leagues if league.id == league_id), "split"),
            "seasons": Season.objects.all(),
            "current_season": current_seasons_label() if request.user.is_staff else None,
            "league_id": league_id,
            "season": season,
            "selected_team": plain_number(request.GET.get("team")),  # read as in a link, so the two agree
            "view": "team" if request.GET.get("view") == "team" else "overview",
            "season_data": season_data,
            # The page keeps this many empty boxes and rows until its script draws them, so that nothing jumps.
            "kpi_boxes": range(_kpi_count(season_data)),
            "fixture_rows": range(_opening_games(season_data)),
            "pipeline_status": get_pipeline_status() if request.user.is_staff else None,
            **link_tags(season_data, request),
        },
    )


def _draw_preview(link: ShareLink, payload: dict[str, Any]) -> bytes:
    """Gathers the other figures that the link's picture needs, and draws it."""
    updated = pipeline_figures.updated_on(link.league, link.season)
    if updated is None:
        raise ValueError("The publish has gone, so nothing says what day the figures are from")
    # Both get the same ratings, or the headline could name another club than the picture.
    ratings = elo_history(link.league) if link.show == "ratings" else None
    tables = season_tables(link.league, link.season) if needs_tables(link, payload) else None
    if tables is not None and not from_one_publish(payload, tables):
        raise ValueError("The season and its tables are from different publishes")
    return draw(words_for(link, payload, updated, ratings), facts_for(link, payload, tables=tables, ratings=ratings))


def _preview_answer(request: HttpRequest) -> HttpResponse:
    missing = HttpResponseNotFound("There is no such picture.", content_type="text/plain")
    league, season = (plain_number(request.GET.get(word)) for word in ("league", "season"))
    if league is None or season is None:
        return missing
    kind = "unknown"  # until the link is read
    try:
        # The number comes first: if a publish lands now, the new picture is only kept for a shorter time.
        version = published_version()
        stamp = previews.stamp(version)
        if version is None or not known_season(league, season):
            return missing
        payload = season_payload(league, season)
        found = read_link(request.GET, payload, version)
        if found is None:
            return missing
        link, misfits = found
        if PREVIEW_WORDS.intersection(misfits):
            return missing
        kind = previews.kind_of(link)
        picture = previews.preview(link, stamp, client_ip(request), lambda: _draw_preview(link, payload))
    except Exception:
        logger.exception("Link preview: could not make the picture for league %s, season %s", league, season)
        previews.log_stand_in(kind, "failed")
        page_failed(request)
        picture = None
    if picture is None:
        stand_in = (settings.BASE_DIR / "home" / "static" / OG_IMAGE).read_bytes()
        response = HttpResponse(stand_in, content_type="image/png")
        seconds = TROUBLE_CACHE_SECONDS
    else:
        response = HttpResponse(picture, content_type="image/jpeg")
        seconds = PREVIEW_CACHE_SECONDS if link.v == version else OTHER_PREVIEW_CACHE_SECONDS
    response["Cache-Control"] = f"public, max-age={seconds}"
    return response


@require_safe
def link_preview(request: HttpRequest) -> HttpResponse:
    """GET /data/preview.jpg?<the link's own words>: the picture that apps show with a link to the football page.

    The site's own picture stands in while that one can't be had (data/previews.py), and when drawing it fails. 404
    for a league, season, matchweek, club or card that doesn't exist: nothing is drawn or kept for those.
    """
    response = _preview_answer(request)
    # Browsers then refuse to show it on another site: no charts are embedded elsewhere. Apps fetch it themselves.
    response["Cross-Origin-Resource-Policy"] = "same-origin"
    return response


@require_GET
@cached_api
def season_api(request: HttpRequest) -> HttpResponse:
    """GET /data/api/season?league=&season= : teams and matches for one season."""
    league_id, season = _league_season(request)
    return JsonResponse(season_payload(league_id, season))


@require_GET
@cached_api
def season_tables_api(request: HttpRequest) -> HttpResponse:
    """GET /data/api/season/tables?league=&season= : the five table views at every matchweek (the page
    prefetches them after its first render). Without a season, the league's latest."""
    league_id = _int_param(request, "league", None)
    if league_id is None:
        return JsonResponse({"error": "Pass a league id as league."}, status=400)
    season = _int_param(request, "season", None) or latest_season(league_id)
    return JsonResponse(season_tables(league_id, season))


@require_GET
@cached_api
def h2h_api(request: HttpRequest) -> HttpResponse:
    """GET /data/api/h2h?a=&b= : every stored meeting between two teams."""
    team_a = _int_param(request, "a", None)
    team_b = _int_param(request, "b", None)
    if team_a is None or team_b is None or team_a == team_b:
        return JsonResponse({"error": "Pass two different team ids as a and b."}, status=400)
    return JsonResponse(head_to_head(team_a, team_b))


@require_GET
@cached_api
def elo_api(request: HttpRequest) -> HttpResponse:
    """GET /data/api/elo?league= : every team's Elo rating across the league's stored seasons."""
    league_id = _int_param(request, "league", None)
    if league_id is None:
        return JsonResponse({"error": "Pass a league id as league."}, status=400)
    return JsonResponse(elo_history(league_id))


@require_GET
@cached_api
def elo_club_api(request: HttpRequest) -> HttpResponse:
    """GET /data/api/elo/club?league=&team= : one club's Elo rating through both leagues on the league's scale."""
    league_id = _int_param(request, "league", None)
    team_id = _int_param(request, "team", None)
    if league_id is None or team_id is None:
        return JsonResponse({"error": "Pass a league id as league and a team id as team."}, status=400)
    club = club_elo(league_id, team_id)
    if club is None:
        return JsonResponse({"error": "This team has no ratings in two leagues that share a scale."}, status=404)
    return JsonResponse(club)


def _known_team(team_id: int) -> bool:
    """Whether the team is in serving.dim_team: crests are served only for teams the site shows."""
    return published_version() is not None and ServingTeam.objects.filter(team_id=team_id).exists()


def _team_name(team_id: int) -> str:
    """The team's first home name, else its first away name, in Fixture's ordering; "?" if unknown."""
    if published_version() is None:
        return "?"
    return (
        Fixture.objects.filter(home_team_id=team_id).values_list("home_team_name", flat=True).first()
        or Fixture.objects.filter(away_team_id=team_id).values_list("away_team_name", flat=True).first()
        or "?"
    )


def _team_code(team_id: int, name: str) -> str:
    """The team's published code, as the page shows it; made from `name` for a team without a row."""
    code = None
    if published_version() is not None:
        code = ServingTeam.objects.filter(team_key=team_id).values_list("short_name", flat=True).first()
    return code or short_name(name)


def _monogram_svg(team_id: int) -> bytes:
    """A round badge with the team's initials, for teams without a stored crest."""
    name = _team_name(team_id)
    r, g, b = club_colour(name)
    initials = escape(_team_code(team_id, name)[:3])
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
        f'<circle cx="32" cy="32" r="30" fill="rgb({r},{g},{b})"/>'
        '<circle cx="32" cy="32" r="26" fill="none" stroke="#fff" stroke-opacity=".35" stroke-width="2"/>'
        '<text x="32" y="38.5" text-anchor="middle" font-family="system-ui,sans-serif" font-size="18" '
        f'font-weight="700" fill="#fff">{initials}</text></svg>'
    ).encode()


def _stored_crest(team_id: int, px: int) -> tuple[str, bytes]:
    """A small WebP copy of the crest, or the original PNG if it can't be resized."""
    bucket = football_bucket()
    with badge_store() as client:
        try:
            return "image/webp", get_sized_crest(client, bucket, team_id, px)
        except HTTPError, MinioException, ParseError:
            raise  # the store's answer, or the lack of one: the gate's business, so don't ask again
        except Exception as e:
            logger.debug("No sized crest for team %s, trying the original: %s", team_id, type(e).__name__)
        return "image/png", get_bytes_object(client, bucket, CREST_KEY_TEMPLATE.format(team_id=team_id))


def _load_crest(team_id: int, px: int) -> tuple[tuple[str, bytes], int | None]:
    """The badge as (content type, bytes), and how long the server keeps it: None is for good, 0 not at all."""
    try:
        return _stored_crest(team_id, px), None
    except StoreTrouble:
        keep = 0  # the gate has logged it
    except ObjectStoreNotConfigured:
        keep = CREST_CACHE_SECONDS
    except Exception as e:
        if is_missing(e):
            keep = CREST_CACHE_SECONDS
        else:  # our own mistake, but a badge never becomes an error page
            logger.exception("Could not load the crest of team %s", team_id)
            keep = 0
    return ("image/svg+xml", _monogram_svg(team_id)), keep


@require_GET
def crest_serve(request: HttpRequest, team_id: int) -> HttpResponse:
    """GET /data/crest/<team_id>/[?s=lg] : a sized crest, or a generated monogram; 404 for an unknown team.

    Crests are shown at 20-36 px almost everywhere, so the default is a 64 px copy;
    ``?s=lg`` asks for the larger one used by the 84 px team spotlight.
    """
    size = "lg" if request.GET.get("s") == "lg" else "sm"
    key = f"football:crest:{team_id}:{size}"
    crest_cache = caches["crests"]
    cached = crest_cache.get(key)
    browser_seconds = CREST_CACHE_SECONDS
    if cached is None:
        if not _known_team(team_id):
            raise Http404("No such team.")
        cached, keep = _load_crest(team_id, CREST_SIZES[size])
        if keep == 0:
            browser_seconds = TROUBLE_CACHE_SECONDS
        else:
            crest_cache.set(key, cached, timeout=keep)
    content_type, body = cached
    response = HttpResponse(body, content_type=content_type)
    response["Cache-Control"] = f"public, max-age={browser_seconds}"
    return response


@require_http_methods(["POST"])
def data_refresh(request: HttpRequest) -> HttpResponse:
    """POST /data/refresh: start pipeline (staff only). Returns 403 for non-staff."""
    if not request.user.is_authenticated or not request.user.is_staff:
        return JsonResponse({"error": "Forbidden"}, status=403)

    result = enqueue_pipeline_refresh(source="api_refresh")
    status_code = 409 if result["status"] == "already_running" else 202
    return JsonResponse(result, status=status_code)


def _staff_only_json(request: HttpRequest) -> HttpResponse | None:
    if not request.user.is_authenticated or not request.user.is_staff:
        return JsonResponse({"error": "Forbidden"}, status=403)
    return None


@require_http_methods(["GET"])
def pipeline_status(request: HttpRequest) -> HttpResponse:
    """GET /data/pipeline/status: pipeline run progress (staff only)."""
    denied = _staff_only_json(request)
    if denied is not None:
        return denied
    return JsonResponse(get_pipeline_status())


@require_http_methods(["GET"])
def pipeline_activity(request: HttpRequest) -> HttpResponse:
    """GET /data/pipeline/activity: HTMX partial for pipeline activity panel."""
    denied = _staff_only_json(request)
    if denied is not None:
        return denied
    return TemplateResponse(
        request,
        "data/_pipeline_activity.html",
        {"status": get_pipeline_status()},
    )
