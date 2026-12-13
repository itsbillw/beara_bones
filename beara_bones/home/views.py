"""
Home app views: landing, about, and static pages.

All routes are defined in home/urls.py. Use {% url 'home:index' %} etc. in templates.
The landing page loads its live bits (service status, football leaders) with HTMX after
first paint; those views render named partials of home/index.html.
"""

from data.dashboard_service import build_dashboard_payload, league_season_defaults
from data.models import League, Season
from django.conf import settings
from django.template.response import TemplateResponse
from django.views.decorators.http import require_GET

from .services import SELF_HOSTED_SERVICES
from .status import get_monitor_statuses, status_for

FOOTBALL_TEASER_ROWS = 3


def index(request):
    """Landing page: hero, bento cards, self-hosted services."""
    return TemplateResponse(request, "home/index.html")


@require_GET
def service_status(request):
    """Live status dots (HTMX out-of-band swaps) from Uptime Kuma."""
    statuses = get_monitor_statuses()
    services = [(service, status_for(service.name, statuses)) for service in SELF_HOSTED_SERVICES]
    site = status_for(settings.UPTIME_KUMA_SITE_MONITOR, statuses)
    site_uptime_pct = round(site.uptime_24h * 100, 1) if site and site.uptime_24h is not None else None
    return TemplateResponse(
        request,
        "home/index.html#service-status",
        {"service_statuses": services, "site_status": site, "site_uptime_pct": site_uptime_pct},
    )


@require_GET
def football_teaser(request):
    """Top of the table for the default league, for the landing page card."""
    league_id, season = league_season_defaults()
    payload = build_dashboard_payload(league_id=league_id, season=season, request=request)
    league = League.objects.filter(id=league_id).first() if league_id else None
    season_obj = Season.objects.filter(api_year=season).first() if season else None
    return TemplateResponse(
        request,
        "home/index.html#football-teaser",
        {
            "leaders": payload["standings"][:FOOTBALL_TEASER_ROWS],
            "league": league,
            "season": season_obj,
        },
    )


def about_me(request):
    """About page: site and itsbillw background."""
    return TemplateResponse(request, "home/about.html")


def poetry(request):
    """If— by Rudyard Kipling (static poem page)."""
    return TemplateResponse(request, "home/if-.html")
