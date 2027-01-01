"""
Home app views: landing, about, and static pages.

All routes are defined in home/urls.py. Use {% url 'home:index' %} etc. in templates.
The landing page loads its live bits (service status, football leaders) with HTMX after
first paint; those views render named partials of home/index.html.
"""

import logging
from textwrap import shorten
from typing import Any

from beara_bones.release import release_id
from data.serving_payload import league_season_defaults, season_payload, teaser
from django.conf import settings
from django.contrib.auth.models import AnonymousUser
from django.db import Error, connection
from django.http import Http404, HttpRequest, HttpResponse, JsonResponse
from django.template.response import TemplateResponse
from django.templatetags.static import static
from django.utils.cache import add_never_cache_headers
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET

from .about_me_access import can_see, entry_for, is_public
from .error_alerts import page_failed
from .models import AboutMe, Course, Interest, Job, RightNowLine, WorkCard
from .services import SELF_HOSTED_SERVICES
from .status import MonitorStatus, get_monitor_statuses, status_for, status_for_service
from .vitals import get_vitals

logger = logging.getLogger(__name__)

FOOTBALL_TEASER_ROWS = 3

ABOUT_ME_IMAGE = "home/images/og-me.png"
DESCRIPTION_LETTERS = 155  # about as much as a search result shows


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


def about_site(request: HttpRequest) -> HttpResponse:
    """/about: the page about the site, with the switch to /about/me for whoever may see that."""
    try:
        switch = can_see(request.user)
    except Error:
        logger.exception("Could not look up the About me page, so /about has no switch")
        page_failed(request)
        switch = False
    enabled = bool(settings.NETDATA_URL)
    context = {"switch": switch, "vitals_enabled": enabled, "vitals": get_vitals() if enabled else None}
    return TemplateResponse(request, "home/about.html", context)


def _about_me_lists(me: AboutMe) -> dict[str, list[Any]]:
    """The page's five lists, read now: a template that read them would do it where nothing catches an error."""
    return {
        "right_now": list(RightNowLine.objects.filter(about_me=me)),
        "cards": list(WorkCard.objects.filter(about_me=me)),
        "jobs": list(Job.objects.filter(about_me=me)),
        "courses": list(Course.objects.filter(about_me=me)),
        "interests": list(Interest.objects.filter(about_me=me)),
    }


def _about_me_description(me: AboutMe) -> str:
    """For search results and link previews: the start of the intro, or the bold line if there is none."""
    if me.intro:
        return shorten(me.intro, DESCRIPTION_LETTERS, placeholder="…", break_on_hyphens=False)
    return f"{me.bold_line} {me.bold_line_in_colour}".strip()


# A hidden page must answer a sent form as a missing address does: 404, not 403. So there is no CSRF check and
# no require_GET. The view changes nothing.
@csrf_exempt
def about_me(request: HttpRequest) -> HttpResponse:
    """/about/me: the page about the owner (ADR-0031), for whoever may see it."""
    try:
        me = entry_for(request.user)
        lists = _about_me_lists(me) if me else {}
    except Error:
        logger.exception("Could not read the About me entry, so /about/me says it is taking a short break")
        page_failed(request)
        # Rendered for nobody: otherwise the header would ask the database who is signed in.
        response = TemplateResponse(request, "home/about_me_break.html", {"user": AnonymousUser()}, status=503)
        response["Retry-After"] = "300"
        return response
    if me is None:
        raise Http404
    preview = not is_public(me)
    context = {
        "me": me,
        **lists,
        "preview": preview,
        "description": _about_me_description(me),
        "og_image_url": request.build_absolute_uri(static(ABOUT_ME_IMAGE)),
        "og_image_alt": f"Cartoon portrait of {me.name}" if me.name else "Cartoon portrait",
    }
    response = TemplateResponse(request, "home/about_me.html", context)
    if preview:
        add_never_cache_headers(response)  # so that Back on a shared computer doesn't bring it up again
    return response


@require_GET
def pi_vitals(request: HttpRequest) -> HttpResponse:
    """About page tiles: live CPU, temperature, memory, uptime, disk and network from Netdata."""
    return TemplateResponse(request, "home/_pi_vitals.html", {"vitals": get_vitals()})


def poetry(request: HttpRequest) -> HttpResponse:
    """If— by Rudyard Kipling (static poem page)."""
    return TemplateResponse(request, "home/if-.html")


@require_GET
@never_cache
def healthz(request: HttpRequest) -> JsonResponse:
    """GET /healthz: the running commit, and whether the database answers. For monitors and self-deploys."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        database = "ok"
    except Error:
        logger.exception("/healthz can't reach the database")
        database = "error"
    healthy = database == "ok"
    return JsonResponse(
        {"status": database, "version": release_id(), "database": database}, status=200 if healthy else 503
    )
