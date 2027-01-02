"""Small well-known files every site serves: sitemap, robots.txt, security.txt, web manifest, favicon.

They're views rather than static files so absolute URLs follow the request's host and
scheme, and static references keep their hashed (cache-busting) names.
"""

import logging
from datetime import timedelta

from django.conf import settings
from django.contrib.sitemaps import Sitemap
from django.db import Error
from django.http import Http404, HttpRequest, HttpResponse, HttpResponseRedirect, JsonResponse
from django.templatetags.static import static
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_GET

from .about_me_access import is_shown
from .error_alerts import page_failed

logger = logging.getLogger(__name__)

THEME_COLOR = "#306263"
BACKGROUND_COLOR = "#f0f4f4"

# Paths that aren't pages: private areas, HTMX fragments and JSON endpoints.
ROBOTS_DISALLOW = (
    "/admin/",
    "/_landing/",
    "/_site/",
    "/data/api/",
    "/data/refresh",
    "/data/pipeline/",
)


def _about_me_is_shown() -> bool:
    try:
        return is_shown()
    except Error:
        logger.exception("Could not look up the About me page, so the sitemap leaves it out")
        page_failed()
        return False


class PublicPagesSitemap(Sitemap):
    """The public pages worth indexing. The poem stays a homepage secret."""

    changefreq = "weekly"

    def items(self) -> list[str]:
        about_me = ["home:about_me"] if _about_me_is_shown() else []
        return ["home:index", "home:about", *about_me, "data:data", "data:how_it_works"]

    def location(self, item: str) -> str:
        return str(reverse(item))

    def priority(self, item: str) -> float:
        return 1.0 if item == "home:index" else 0.8


SITEMAPS = {"pages": PublicPagesSitemap}

DAY = 60 * 60 * 24


@require_GET
@cache_control(public=True, max_age=DAY)
def robots_txt(request: HttpRequest) -> HttpResponse:
    lines = ["User-agent: *", *(f"Disallow: {path}" for path in ROBOTS_DISALLOW), ""]
    lines.append(f"Sitemap: {request.build_absolute_uri(reverse('home:sitemap'))}")
    return HttpResponse("\n".join(lines) + "\n", content_type="text/plain; charset=utf-8")


@require_GET
@cache_control(public=True, max_age=DAY)
def security_txt(request: HttpRequest) -> HttpResponse:
    """RFC 9116. Expires is required and must be under a year away, so it rolls forward.

    A contact is required too, so without one in the settings there is no file.
    """
    if not settings.CONTACT_EMAIL:
        raise Http404("No CONTACT_EMAIL in the settings")
    expires = (timezone.now() + timedelta(days=180)).replace(microsecond=0)
    lines = [
        f"Contact: mailto:{settings.CONTACT_EMAIL}",
        f"Expires: {expires.isoformat().replace('+00:00', 'Z')}",
        "Preferred-Languages: en",
        f"Canonical: {request.build_absolute_uri(reverse('home:security_txt'))}",
    ]
    return HttpResponse("\n".join(lines) + "\n", content_type="text/plain; charset=utf-8")


@require_GET
@cache_control(public=True, max_age=DAY)
def webmanifest(request: HttpRequest) -> JsonResponse:
    """Name, colours and icons for 'Add to home screen'."""
    icon = "home/icons/icon-{}.png"
    manifest = {
        "name": "itsbillw",
        "short_name": "itsbillw",
        "description": "A Django playground on a Raspberry Pi, with football data and self-hosted services.",
        "start_url": "/",
        "scope": "/",
        "display": "standalone",
        "theme_color": THEME_COLOR,
        "background_color": BACKGROUND_COLOR,
        "icons": [
            {"src": static(icon.format(192)), "sizes": "192x192", "type": "image/png"},
            {"src": static(icon.format(512)), "sizes": "512x512", "type": "image/png"},
            {
                "src": static("home/icons/icon-maskable-512.png"),
                "sizes": "512x512",
                "type": "image/png",
                "purpose": "maskable",
            },
        ],
    }
    return JsonResponse(manifest, content_type="application/manifest+json")


@require_GET
@cache_control(public=True, max_age=DAY)
def favicon_ico(request: HttpRequest) -> HttpResponseRedirect:
    """Browsers and crawlers ask for /favicon.ico regardless of <link rel=icon>."""
    return HttpResponseRedirect(static("home/images/tukibill-64.png"))
