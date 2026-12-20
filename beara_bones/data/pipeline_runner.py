"""
Shared orchestration helpers for football pipeline runs.

This module is responsible for creating and updating PipelineRun records while
delegating the actual work (pull, gates, decision) to callables passed in by
management commands or other entrypoints.
"""

from collections.abc import Callable
from typing import Any, cast

from django.utils import timezone

from data.models import PipelineRun

INTERRUPTED_SUMMARY = "Interrupted: the process running it stopped before it finished."


def fail_interrupted_runs() -> int:
    """
    Mark runs still RUNNING as FAILED: their process died (crash, kill, reboot).

    Call only while holding the pipeline lock, when no other run can be live.
    ``finished_at`` stays empty because nobody saw when the run stopped.
    """
    updated: int = PipelineRun.objects.filter(status=PipelineRun.Status.RUNNING).update(
        status=PipelineRun.Status.FAILED,
        error_summary=INTERRUPTED_SUMMARY,
    )
    return updated


def run_with_pipeline_run(
    *,
    league_id: int | None,
    season_year: int | None,
    source: str,
    execute: Callable[[int], Any],
) -> PipelineRun:
    """
    Execute the given callable while tracking status in a PipelineRun row.

    The execute callable does the pipeline work and is called with the run's id
    (football.stages records it on the raw pull it decides). Any exception raised
    by execute will be captured and recorded on the PipelineRun, then re-raised.
    """
    run = cast(
        PipelineRun,
        PipelineRun.objects.create(
            league_id=league_id,
            season_year=season_year,
            source=source,
            status=PipelineRun.Status.RUNNING,
            started_at=timezone.now(),
        ),
    )
    try:
        execute(run.pk)
    except Exception as exc:  # pragma: no cover - behavior asserted via higher level tests
        run.status = PipelineRun.Status.FAILED
        run.error_summary = str(exc)
        run.finished_at = timezone.now()
        run.save(update_fields=["status", "error_summary", "finished_at"])
        raise
    else:
        run.status = PipelineRun.Status.SUCCESS
        run.finished_at = timezone.now()
        run.save(update_fields=["status", "finished_at"])
        return run


def alert_text(trigger: str, failed: dict[tuple[int, int], str], total: int) -> str:
    """The Telegram text for a run: a headline, then up to 3 failure lines per failed league-season."""
    lines = [f"Football pipeline failed ({trigger}): {len(failed)} of {total} league-seasons"]
    for (league, season), message in failed.items():
        lines.extend(f"league={league} season={season}: {line}" for line in message.splitlines()[:3])
    return "\n".join(lines)


def latest_successful_run(
    league_id: int | None = None,
    season_year: int | None = None,
) -> PipelineRun | None:
    """
    Return the most recent successful PipelineRun for the given scope, or None.
    """
    qs = PipelineRun.objects.filter(status=PipelineRun.Status.SUCCESS)
    if league_id is not None:
        qs = qs.filter(league_id=league_id)
    if season_year is not None:
        qs = qs.filter(season_year=season_year)
    return cast("PipelineRun | None", qs.order_by("-started_at", "-id").first())
