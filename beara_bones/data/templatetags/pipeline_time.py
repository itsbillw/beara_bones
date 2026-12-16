"""Readable times for the pipeline panel: "5m ago", with the full date on hover."""

from __future__ import annotations

from datetime import datetime

from django import template
from django.utils import timezone
from django.utils.html import format_html
from django.utils.safestring import SafeString

from football.seasons import season_label as _season_label

register = template.Library()


def _parse(value: str | datetime | None) -> datetime | None:
    if isinstance(value, datetime):
        return value
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def relative_time(moment: datetime, now: datetime | None = None) -> str:
    """'just now', '5m ago', '3h ago', '2d ago'; a date once it's over a week old."""
    now = now or timezone.now()
    seconds = int((now - moment).total_seconds())
    if seconds < 60:
        return "just now"
    if seconds < 3600:
        return f"{seconds // 60}m ago"
    if seconds < 86400:
        return f"{seconds // 3600}h ago"
    if seconds < 7 * 86400:
        return f"{seconds // 86400}d ago"
    local = timezone.localtime(moment)
    fmt = "%-d %b" if local.year == timezone.localtime(now).year else "%-d %b %Y"
    return str(local.strftime(fmt))


@register.filter
def when(value: str | datetime | None) -> SafeString | str:
    """An ISO timestamp as a <time> element reading '2d ago', titled with the local date and time."""
    moment = _parse(value)
    if moment is None:
        return value or ""
    iso = moment.isoformat()
    full = timezone.localtime(moment).strftime("%a %-d %b %Y, %H:%M")
    return format_html('<time datetime="{}" title="{}">{}</time>', iso, full, relative_time(moment))


@register.filter
def duration(run: dict) -> str:
    """How long a serialized run took: '0.3s', '42s', '3m 5s'. Empty while it runs."""
    start, end = _parse(run.get("started_at")), _parse(run.get("finished_at"))
    if start is None or end is None:
        return ""
    seconds = (end - start).total_seconds()
    if seconds < 10:
        return f"{seconds:.1f}s"
    if seconds < 60:
        return f"{round(seconds)}s"
    minutes, secs = divmod(round(seconds), 60)
    return f"{minutes}m {secs}s" if secs else f"{minutes}m"


@register.filter
def season_label(year: int | None) -> str:
    """2017 -> '2017/18'."""
    return _season_label(int(year)) if year is not None else ""
