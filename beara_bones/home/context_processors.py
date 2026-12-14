"""Template context shared by every page."""

from django.http import HttpRequest
from django.templatetags.static import static

from .services import SELF_HOSTED_SERVICES, Service

OG_IMAGE = "home/images/og-card.png"


def self_hosted_services(request: HttpRequest) -> dict[str, tuple[Service, ...]]:
    """Expose the self-hosted services list to the navbar and landing page."""
    return {"self_hosted_services": SELF_HOSTED_SERVICES}


def site_meta(request: HttpRequest) -> dict[str, str]:
    """Absolute URLs for the canonical link and link previews (query strings dropped)."""
    return {
        "canonical_url": request.build_absolute_uri(request.path),
        "og_image_url": request.build_absolute_uri(static(OG_IMAGE)),
    }
