"""Live system vitals for the About page, read from a local Netdata agent.

One request to Netdata's ``/api/v1/allmetrics?format=json`` returns the latest value
of every chart. Each vital is picked by chart *context* (``system.cpu``, ``system.ram``
and so on), so it doesn't depend on chart ids that vary between machines. A vital that
isn't found is left out rather than failing the rest.

Netdata in a container can't see the host's root filesystem, and often has no temperature
sensor. Since the site runs on the machine itself, those two fall back to reading the
host directly: ``shutil.disk_usage("/")`` and ``/sys/class/thermal``.

Only summary numbers leave this module: no hostnames, addresses or process names.
Results are cached briefly, so visitors never reach Netdata directly and a page full
of polling tabs costs Netdata one request every few seconds at most.
"""

from __future__ import annotations

import logging
import shutil
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any

import requests
from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger(__name__)

CACHE_KEY = "home:netdata:vitals"
CACHE_SECONDS = 15
REQUEST_TIMEOUT = 2
THERMAL_ROOT = Path("/sys/class/thermal")

Charts = dict[str, dict[str, Any]]


@dataclass(frozen=True)
class Vitals:
    cpu_pct: float | None = None
    temp_c: float | None = None
    mem_used_gb: float | None = None
    mem_total_gb: float | None = None
    uptime_s: int | None = None
    disk_used_pct: float | None = None
    disk_total_gb: float | None = None
    net_in_mbps: float | None = None
    net_out_mbps: float | None = None

    @property
    def empty(self) -> bool:
        return all(value is None for value in asdict(self).values())

    @property
    def uptime_label(self) -> str | None:
        """'23 days', '1 day', '5 hours' or '12 minutes'."""
        if self.uptime_s is None:
            return None
        for unit, seconds in (("day", 86400), ("hour", 3600), ("minute", 60)):
            count = self.uptime_s // seconds
            if count:
                return f"{count} {unit}{'' if count == 1 else 's'}"
        return "just now"


def _values(chart: dict[str, Any]) -> dict[str, float]:
    """{dimension name: latest value} for a chart, skipping missing values."""
    out: dict[str, float] = {}
    for dim_id, dim in (chart.get("dimensions") or {}).items():
        value = dim.get("value")
        if isinstance(value, int | float):
            out[str(dim.get("name") or dim_id)] = float(value)
    return out


def _by_context(charts: Charts, context: str) -> list[tuple[str, dict[str, Any]]]:
    return [(chart_id, chart) for chart_id, chart in charts.items() if chart.get("context") == context]


def _first(charts: Charts, context: str, prefer: str = "") -> dict[str, float]:
    """Values of the first chart with this context, preferring a chart id containing `prefer`."""
    found = _by_context(charts, context)
    found.sort(key=lambda item: (prefer not in item[0], item[0]))
    return _values(found[0][1]) if found else {}


def _cpu(charts: Charts) -> float | None:
    values = _first(charts, "system.cpu")
    if not values:
        return None
    return sum(value for name, value in values.items() if name != "idle")


def _temperature(charts: Charts) -> float | None:
    """The CPU's temperature: any chart in °C whose context mentions temperature."""

    def is_celsius_temperature(chart: dict[str, Any]) -> bool:
        units = str(chart.get("units", "")).casefold()
        return "temperature" in str(chart.get("context", "")) and ("celsius" in units or "°c" in units)

    candidates = [(chart_id, chart) for chart_id, chart in charts.items() if is_celsius_temperature(chart)]
    # Prefer the SoC sensor (cpu_thermal on a Raspberry Pi) over drives or the case.
    candidates.sort(key=lambda item: (not any(word in item[0] for word in ("cpu", "thermal", "soc")), item[0]))
    for _chart_id, chart in candidates:
        values = [value for value in _values(chart).values() if 0 < value < 150]
        if values:
            return max(values)
    return None


def _memory(charts: Charts) -> tuple[float | None, float | None]:
    """(used, total) in GB from system.ram, which Netdata reports in MiB."""
    values = _first(charts, "system.ram")
    if "used" not in values:
        return None, None
    to_gb = 1024**2 / 1000**3
    return values["used"] * to_gb, sum(values.values()) * to_gb


def _uptime(charts: Charts) -> int | None:
    values = _first(charts, "system.uptime")
    return int(next(iter(values.values()))) if values else None


def _disk(charts: Charts) -> tuple[float | None, float | None]:
    """(% used, total GB) of the root filesystem; Netdata reports GiB."""
    # Netdata names the root mount "disk_space./" or, in newer versions, "disk_space._".
    roots = ("disk_space./", "disk_space._")
    found = [chart for chart_id, chart in _by_context(charts, "disk.space") if chart_id in roots]
    values = _values(found[0]) if found else {}
    total = sum(values.values())
    if not total or "used" not in values:
        return None, None
    return 100 * values["used"] / total, total * 1024**3 / 1000**3


def _network(charts: Charts) -> tuple[float | None, float | None]:
    """(in, out) in Mbit/s from system.net (kilobits/s; Netdata reports sent as negative)."""
    values = _first(charts, "system.net")
    if not values:
        return None, None
    received, sent = values.get("received"), values.get("sent")
    return (
        abs(received) / 1000 if received is not None else None,
        abs(sent) / 1000 if sent is not None else None,
    )


def _host_temperature() -> float | None:
    """The CPU temperature from the kernel's thermal zones (millidegrees), preferring the CPU/SoC zone."""
    zones: list[tuple[bool, float]] = []
    for zone in sorted(THERMAL_ROOT.glob("thermal_zone*")):
        try:
            kind = (zone / "type").read_text().strip().casefold()
            celsius = int((zone / "temp").read_text().strip()) / 1000
        except (OSError, ValueError):
            continue
        if 0 < celsius < 150:
            zones.append((not any(word in kind for word in ("cpu", "soc")), celsius))
    return min(zones)[1] if zones else None


def _host_disk() -> tuple[float | None, float | None]:
    """(% used, total GB) of this machine's root filesystem."""
    try:
        usage = shutil.disk_usage("/")
    except OSError:
        return None, None
    if not usage.total:
        return None, None
    return 100 * usage.used / usage.total, usage.total / 1000**3


def with_host_fallbacks(vitals: Vitals) -> Vitals:
    """Fill in temperature and disk from this machine when Netdata didn't have them."""
    if vitals.temp_c is None:
        vitals = replace(vitals, temp_c=_host_temperature())
    if vitals.disk_used_pct is None:
        disk_pct, disk_total = _host_disk()
        vitals = replace(vitals, disk_used_pct=disk_pct, disk_total_gb=disk_total)
    return vitals


def parse(charts: Charts) -> Vitals:
    mem_used, mem_total = _memory(charts)
    disk_pct, disk_total = _disk(charts)
    net_in, net_out = _network(charts)
    return Vitals(
        cpu_pct=_cpu(charts),
        temp_c=_temperature(charts),
        mem_used_gb=mem_used,
        mem_total_gb=mem_total,
        uptime_s=_uptime(charts),
        disk_used_pct=disk_pct,
        disk_total_gb=disk_total,
        net_in_mbps=net_in,
        net_out_mbps=net_out,
    )


def get_vitals() -> Vitals | None:
    """The latest vitals, or None if Netdata is disabled, unreachable or says nothing useful."""
    base = settings.NETDATA_URL.rstrip("/")
    if not base:
        return None
    cached = cache.get(CACHE_KEY)
    if cached is not None:
        return Vitals(**cached) if cached else None
    vitals: Vitals | None = None
    try:
        response = requests.get(f"{base}/api/v1/allmetrics", params={"format": "json"}, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        vitals = parse(response.json())
        if not vitals.empty:
            vitals = with_host_fallbacks(vitals)
    except (requests.RequestException, ValueError, AttributeError, TypeError):
        logger.warning("Netdata vitals unavailable", exc_info=True)
    if vitals is not None and vitals.empty:
        vitals = None
    # Cache failures too ({}), so an outage doesn't add a timeout to every poll.
    cache.set(CACHE_KEY, asdict(vitals) if vitals else {}, CACHE_SECONDS)
    return vitals
