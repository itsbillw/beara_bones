"""
Reading refused downloads from the run history: what was said, and which night of refusals it is (ADR-0033).

It reads only what the runs hold and the publish log, so the site can use it as well as the pipeline
(ADR-0020).
"""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import connection

from data.models import League, PipelineRun, Season, season_label_for
from data.serving_payload import published_version
from football import comparison


def refusal(run: PipelineRun) -> dict[str, str] | None:
    """The failure that refused the download, or None. A run can have a second one, after the refusal."""
    return next((failure for failure in run.failures if failure.get("tool") == comparison.TOOL), None)


def reason(run: PipelineRun) -> str:
    """The comparison's sentences, or "" if it didn't refuse this run."""
    found = refusal(run)
    return found["detail"] if found else ""


def not_put_back_detail(run: PipelineRun) -> str:
    """What the run said after its refusal when our copy couldn't be put back; "" otherwise."""
    return next(
        (
            failure["detail"]
            for failure in run.failures
            if failure.get("tool") == comparison.TOOL and failure.get("check") == comparison.NOT_PUT_BACK
        ),
        "",
    )


def not_put_back(run: PipelineRun) -> bool:
    """Whether the refused run left the data file without a copy of the league-season."""
    return bool(not_put_back_detail(run))


def published_among(batch_ids: list[str]) -> set[str]:
    """Those of these batches that published: the publish log has a row for each that did."""
    if not batch_ids or published_version() is None:  # no log before the first publish
        return set()
    with connection.cursor() as cursor:
        cursor.execute("SELECT run_id FROM serving.publish_log WHERE run_id = ANY(%s)", [batch_ids])
        return {row[0] for row in cursor.fetchall()}


def published(batch_ids: list[str]) -> bool:
    """Whether any of these batches published."""
    return bool(published_among(batch_ids))


def _night(started_at: datetime) -> date:
    """A night runs from noon to noon in Spain: twelve hours back on the clock there, then the date."""
    return (started_at.astimezone(ZoneInfo(settings.TIME_ZONE)) - timedelta(hours=12)).date()


def nights_refused(league: int, season: int, pull_id: str) -> int:
    """
    The nights with a refused download since the last one that loaded, up to `pull_id`.

    Pull ids of one league-season sort by time. A rebuild runs an old pull id again, so it changes nothing.
    """
    runs = PipelineRun.objects.filter(league_id=league, season_year=season)
    loaded = runs.filter(status=PipelineRun.Status.SUCCESS, pull_id__lt=pull_id).order_by("-pull_id")
    since = loaded.values_list("pull_id", flat=True).first() or ""
    refused = runs.filter(status=PipelineRun.Status.FAILED, pull_id__gt=since, pull_id__lte=pull_id)
    return len({_night(run.started_at) for run in refused if reason(run)})


def season_name(league: int, season: int) -> str:
    """As the site names them; the league's number if it isn't in Admin."""
    name = League.objects.filter(id=league).values_list("name", flat=True).first() or f"League {league}"
    return f"{name} {season_label_for(league, season)}"


def is_past(league: int, season: int) -> bool:
    """Whether a routine refresh leaves this season alone."""
    calendar = League.objects.filter(id=league).values_list("calendar", flat=True).first()
    current = Season.objects.current(calendar) if calendar else Season.objects.current()
    return current is not None and season != current.api_year
