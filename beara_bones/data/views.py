"""
Data app views: the football page, its JSON endpoints, crest images and the pipeline controls.
"""

from __future__ import annotations

import colorsys
import zlib

from django.core.cache import cache
from django.http import HttpResponse, JsonResponse
from django.template.response import TemplateResponse
from django.utils.html import escape
from django.views.decorators.http import require_GET, require_http_methods

from football.crests import CREST_KEY_TEMPLATE
from football.ingest import get_client
from football.object_store import football_bucket

from .models import Fixture, League, Season
from .pipeline_service import enqueue_pipeline_refresh
from .pipeline_status import get_pipeline_status
from .season import head_to_head, league_season_defaults, season_payload, short_name

CREST_CACHE_SECONDS = 60 * 60 * 24


def _int_param(request, name: str, default: int | None) -> int | None:
    try:
        return int(request.GET[name])
    except (KeyError, TypeError, ValueError):
        return default


def _league_season(request) -> tuple[int | None, int | None]:
    default_league, default_season = league_season_defaults()
    league_id = _int_param(request, "league", default_league)
    season = _int_param(request, "season", default_season if league_id == default_league else None)
    if season is None and league_id is not None:
        season = (
            Fixture.objects.filter(league_id=league_id)
            .order_by("-league_season")
            .values_list("league_season", flat=True)
            .first()
        ) or default_season
    return league_id, season


def data_page(request):
    """Football page: season race, live table, team spotlight, results grid and records."""
    league_id, season = _league_season(request)
    return TemplateResponse(
        request,
        "data/data.html",
        {
            "leagues": League.objects.all(),
            "seasons": Season.objects.all(),
            "league_id": league_id,
            "season": season,
            "selected_team": _int_param(request, "team", None),
            "season_data": season_payload(league_id, season),
            "pipeline_status": get_pipeline_status() if request.user.is_staff else None,
        },
    )


@require_GET
def season_api(request):
    """GET /data/api/season?league=&season= : teams and matches for one season."""
    league_id, season = _league_season(request)
    return JsonResponse(season_payload(league_id, season))


@require_GET
def h2h_api(request):
    """GET /data/api/h2h?a=&b= : every stored meeting between two teams."""
    team_a = _int_param(request, "a", None)
    team_b = _int_param(request, "b", None)
    if team_a is None or team_b is None or team_a == team_b:
        return JsonResponse({"error": "Pass two different team ids as a and b."}, status=400)
    return JsonResponse(head_to_head(team_a, team_b))


def _monogram_svg(team_id: int) -> bytes:
    """A round badge with the team's initials, for teams without a stored crest."""
    name = (
        Fixture.objects.filter(home_team_id=team_id).values_list("home_team_name", flat=True).first()
        or Fixture.objects.filter(away_team_id=team_id).values_list("away_team_name", flat=True).first()
        or "?"
    )
    hue = zlib.crc32(name.encode()) % 360 / 360
    r, g, b = (round(c * 255) for c in colorsys.hls_to_rgb(hue, 0.42, 0.55))
    initials = escape(short_name(name)[:3])
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
        f'<circle cx="32" cy="32" r="30" fill="rgb({r},{g},{b})"/>'
        '<circle cx="32" cy="32" r="26" fill="none" stroke="#fff" stroke-opacity=".35" stroke-width="2"/>'
        '<text x="32" y="38.5" text-anchor="middle" font-family="system-ui,sans-serif" font-size="18" '
        f'font-weight="700" fill="#fff">{initials}</text></svg>'
    ).encode()


@require_GET
def crest_serve(request, team_id: int):
    """GET /data/crest/<team_id>/ : the stored crest, or a generated monogram."""
    key = f"football:crest:{team_id}"
    cached = cache.get(key)
    if cached is None:
        bucket = football_bucket()
        try:
            resp = get_client().get_object(bucket, CREST_KEY_TEMPLATE.format(team_id=team_id))
            cached = ("image/png", resp.read())
            resp.close()
        except Exception:
            cached = ("image/svg+xml", _monogram_svg(team_id))
        cache.set(key, cached, timeout=CREST_CACHE_SECONDS)
    content_type, body = cached
    response = HttpResponse(body, content_type=content_type)
    response["Cache-Control"] = f"public, max-age={CREST_CACHE_SECONDS}"
    return response


@require_http_methods(["POST"])
def data_refresh(request):
    """POST /data/refresh: start pipeline (staff only). Returns 403 for non-staff."""
    if not request.user.is_authenticated or not request.user.is_staff:
        return JsonResponse({"error": "Forbidden"}, status=403)

    result = enqueue_pipeline_refresh(source="api_refresh")
    status_code = 409 if result["status"] == "already_running" else 202
    return JsonResponse(result, status=status_code)


def _staff_only_json(request):
    if not request.user.is_authenticated or not request.user.is_staff:
        return JsonResponse({"error": "Forbidden"}, status=403)
    return None


@require_http_methods(["GET"])
def pipeline_status(request):
    """GET /data/pipeline/status: pipeline run progress (staff only)."""
    denied = _staff_only_json(request)
    if denied is not None:
        return denied
    return JsonResponse(get_pipeline_status())


@require_http_methods(["GET"])
def pipeline_activity(request):
    """GET /data/pipeline/activity: HTMX partial for pipeline activity panel."""
    denied = _staff_only_json(request)
    if denied is not None:
        return denied
    return TemplateResponse(
        request,
        "data/_pipeline_activity.html",
        {"status": get_pipeline_status()},
    )
