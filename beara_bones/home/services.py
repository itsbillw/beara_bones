"""Self-hosted services shown on the landing page and in the navbar dropdown.

Single source of truth: edit this list to add, rename or remove a service.
"""

from typing import NamedTuple


class Service(NamedTuple):
    name: str
    url: str
    icon: str  # Bootstrap Icons class suffix, e.g. "cast" -> "bi-cast"
    tagline: str


SELF_HOSTED_SERVICES: tuple[Service, ...] = (
    Service("Opencloud", "https://cloud.itsbillw.eu/", "cloud-arrow-up-fill", "Files & sync"),
    Service("Jellyfin", "https://jelly.itsbillw.eu/", "cast", "Streaming"),
    Service("Audiobookshelf", "https://books.itsbillw.eu/", "book-half", "Audiobooks"),
    # Garage's admin UI is local-only (SSH tunnel), so the card links to the project instead.
    Service("Garage", "https://garagehq.deuxfleurs.fr/", "hdd-stack-fill", "Object storage"),
    Service("Status", "https://status.itsbillw.eu/", "clipboard2-pulse-fill", "Uptime Kuma"),
    Service("Netdata", "https://monitor.itsbillw.eu/", "speedometer2", "Monitoring"),
)
