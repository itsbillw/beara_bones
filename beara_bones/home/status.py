"""Live service status from the public Uptime Kuma status page.

Monitors are matched to services by name (case and surrounding whitespace ignored).
Uptime Kuma doesn't monitor itself, so the service hosted at UPTIME_KUMA_URL counts as
up whenever its status page answers.
Results are cached briefly so the landing page never waits on Uptime Kuma for long.
"""

from __future__ import annotations

import logging
from typing import Any, NamedTuple
from urllib.parse import urlsplit

import requests
from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger(__name__)

CACHE_KEY = "home:uptime-kuma:status"
CACHE_SECONDS = 60
REQUEST_TIMEOUT = 3
# Stored alongside the monitors when the fetch succeeds; no monitor name can match it.
KUMA_SELF = "\x00uptime-kuma"


class MonitorStatus(NamedTuple):
    up: bool
    uptime_24h: float | None  # 0..1


def _normalise(name: str) -> str:
    return name.strip().casefold()


def _fetch() -> dict[str, MonitorStatus]:
    base = settings.UPTIME_KUMA_URL.rstrip("/")
    slug = settings.UPTIME_KUMA_STATUS_SLUG
    page = requests.get(f"{base}/api/status-page/{slug}", timeout=REQUEST_TIMEOUT)
    page.raise_for_status()
    beats = requests.get(f"{base}/api/status-page/heartbeat/{slug}", timeout=REQUEST_TIMEOUT)
    beats.raise_for_status()

    page_data: dict[str, Any] = page.json()
    beat_data: dict[str, Any] = beats.json()
    heartbeats: dict[str, list[dict[str, Any]]] = beat_data.get("heartbeatList", {})
    uptimes: dict[str, float] = beat_data.get("uptimeList", {})

    statuses: dict[str, MonitorStatus] = {}
    for group in page_data.get("publicGroupList", []):
        for monitor in group.get("monitorList", []):
            monitor_id = str(monitor["id"])
            history = heartbeats.get(monitor_id) or []
            if not history:
                continue
            statuses[_normalise(monitor["name"])] = MonitorStatus(
                up=history[-1].get("status") == 1,
                uptime_24h=uptimes.get(f"{monitor_id}_24"),
            )
    statuses[KUMA_SELF] = MonitorStatus(up=True, uptime_24h=None)
    return statuses


def get_monitor_statuses() -> dict[str, MonitorStatus]:
    """Return {normalised monitor name: status}, or {} if disabled or unreachable."""
    if not settings.UPTIME_KUMA_URL:
        return {}
    cached = cache.get(CACHE_KEY)
    if cached is not None:
        return {name: MonitorStatus(*value) for name, value in cached.items()}
    try:
        statuses = _fetch()
    except (requests.RequestException, ValueError, KeyError, TypeError):
        logger.warning("Uptime Kuma status unavailable", exc_info=True)
        statuses = {}
    # Cache failures too, so an outage doesn't add a timeout to every page load.
    cache.set(CACHE_KEY, {name: tuple(value) for name, value in statuses.items()}, CACHE_SECONDS)
    return statuses


def status_for(name: str, statuses: dict[str, MonitorStatus]) -> MonitorStatus | None:
    return statuses.get(_normalise(name))


def _host(url: str) -> str:
    return (urlsplit(url).hostname or "").casefold()


def status_for_service(name: str, url: str, statuses: dict[str, MonitorStatus]) -> MonitorStatus | None:
    """A service's monitor status; the Uptime Kuma service itself is up if it answered."""
    found = status_for(name, statuses)
    if found is None and _host(url) and _host(url) == _host(settings.UPTIME_KUMA_URL):
        found = statuses.get(KUMA_SELF)
    return found
