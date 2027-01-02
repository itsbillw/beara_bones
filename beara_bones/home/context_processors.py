"""Template context shared by every page."""

import re

from beara_bones.release import release_id
from django.conf import settings
from django.http import HttpRequest
from django.templatetags.static import static

from .services import SELF_HOSTED_SERVICES, Service

OG_IMAGE = "home/images/og-card.png"
OG_IMAGE_ALT = "itsbillw: a Django playground on a Raspberry Pi"


def self_hosted_services(request: HttpRequest) -> dict[str, tuple[Service, ...]]:
    """Expose the self-hosted services list to the navbar and landing page."""
    return {"self_hosted_services": SELF_HOSTED_SERVICES}


def release(request: HttpRequest) -> dict[str, str]:
    """The commit the site is running, for the footer; empty when it isn't running from one."""
    version = release_id()
    return {"release_commit": version if re.fullmatch(r"[0-9a-f]{7,40}", version) else ""}


def site_meta(request: HttpRequest) -> dict[str, str]:
    """Absolute URLs for the canonical link and link previews, and the picture in words. Query strings are
    dropped; the football page has its own of all three (data/views.py link_tags)."""
    return {
        "canonical_url": request.build_absolute_uri(request.path),
        "og_image_url": request.build_absolute_uri(static(OG_IMAGE)),
        "og_image_alt": OG_IMAGE_ALT,
    }


def contact(request: HttpRequest) -> dict[str, str]:
    """How to reach the owner, for the footer and the About page; an empty one has no link."""
    return {
        "contact_email": settings.CONTACT_EMAIL,
        "mastodon_url": settings.MASTODON_URL,
        "instagram_url": settings.INSTAGRAM_URL,
    }
