"""Template context shared by every page."""

from django.http import HttpRequest

from .services import SELF_HOSTED_SERVICES, Service


def self_hosted_services(request: HttpRequest) -> dict[str, tuple[Service, ...]]:
    """Expose the self-hosted services list to the navbar and landing page."""
    return {"self_hosted_services": SELF_HOSTED_SERVICES}
