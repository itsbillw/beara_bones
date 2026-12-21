"""
Home app views: landing, about, and static pages.

All routes are defined in home/urls.py. Use {% url 'home:index' %} etc. in templates.
The landing page loads its live bits (service status, football leaders) with HTMX after
first paint; those views render named partials of home/index.html.
"""

from data.serving_payload import league_season_defaults, season_payload, teaser
from django.conf import settings
from django.http import HttpRequest, HttpResponse
from django.template.response import TemplateResponse
from django.views.decorators.http import require_GET

from .services import SELF_HOSTED_SERVICES
from .status import MonitorStatus, get_monitor_statuses, status_for, status_for_service
from .vitals import get_vitals

FOOTBALL_TEASER_ROWS = 3


def index(request: HttpRequest) -> HttpResponse:
    """Landing page: hero, bento cards, self-hosted services."""
    return TemplateResponse(request, "home/index.html")


def _uptime_pct(status: MonitorStatus | None) -> float | None:
    return round(status.uptime_24h * 100, 1) if status and status.uptime_24h is not None else None


@require_GET
def service_status(request: HttpRequest) -> HttpResponse:
    """Live status dots (HTMX out-of-band swaps) from Uptime Kuma."""
    statuses = get_monitor_statuses()
    services = [(service, status_for_service(service.name, service.url, statuses)) for service in SELF_HOSTED_SERVICES]
    site = status_for(settings.UPTIME_KUMA_SITE_MONITOR, statuses)
    site_uptime_pct = _uptime_pct(site)
    return TemplateResponse(
        request,
        "home/index.html#service-status",
        {"service_statuses": services, "site_status": site, "site_uptime_pct": site_uptime_pct},
    )


@require_GET
def site_pulse(request: HttpRequest) -> HttpResponse:
    """Footer status pill: are the site and its services up? Empty when Uptime Kuma is unavailable."""
    statuses = get_monitor_statuses()
    site = status_for(settings.UPTIME_KUMA_SITE_MONITOR, statuses)
    known = [status_for_service(service.name, service.url, statuses) for service in SELF_HOSTED_SERVICES]
    checked = [status for status in [site, *known] if status is not None]
    pulse = None
    if checked:
        base = settings.UPTIME_KUMA_URL.rstrip("/")
        pulse = {
            "down": sum(1 for status in checked if not status.up),
            "total": len(checked),
            "uptime_pct": _uptime_pct(site),
            "url": f"{base}/status/{settings.UPTIME_KUMA_STATUS_SLUG}",
        }
    return TemplateResponse(request, "home/_site_pulse.html", {"pulse": pulse})


@require_GET
def football_teaser(request: HttpRequest) -> HttpResponse:
    """Top of the table for the default league, for the landing page card."""
    league_id, season = league_season_defaults()
    payload = season_payload(league_id, season)
    return TemplateResponse(
        request,
        "home/index.html#football-teaser",
        {
            "leaders": teaser(league_id, season, FOOTBALL_TEASER_ROWS),
            "league_name": payload["league"]["name"],
            "season_label": payload["season"]["label"],
        },
    )


def about_me(request: HttpRequest) -> HttpResponse:
    """About page: site and itsbillw background."""
    enabled = bool(settings.NETDATA_URL)
    context = {"vitals_enabled": enabled, "vitals": get_vitals() if enabled else None}
    return TemplateResponse(request, "home/about.html", context)


@require_GET
def pi_vitals(request: HttpRequest) -> HttpResponse:
    """About page tiles: live CPU, temperature, memory, uptime, disk and network from Netdata."""
    return TemplateResponse(request, "home/_pi_vitals.html", {"vitals": get_vitals()})


def poetry(request: HttpRequest) -> HttpResponse:
    """If— by Rudyard Kipling (static poem page)."""
    return TemplateResponse(request, "home/if-.html")
