"""
Shared orchestration helpers for football pipeline runs.

This module is responsible for creating and updating PipelineRun records while
delegating the actual work (pull, gates, decision) to callables passed in by
management commands or other entrypoints.
"""

import uuid
from collections.abc import Callable, Iterable
from typing import TYPE_CHECKING, cast

from django.utils import timezone

from data.models import PipelineRun

if TYPE_CHECKING:
    from football.gates import GateFailure
    from football.stages import StageResult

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


_METADATA_FIELDS = ["pull_id", "rows", "timings", "failures"]


def _record(
    run: PipelineRun,
    *,
    pull_id: str | None,
    rows: int | None = None,
    timings: dict[str, float] | None = None,
    failures: Iterable[GateFailure] = (),
) -> None:
    """Copy what the stage reported onto the run (saved by the caller)."""
    run.pull_id = pull_id or ""
    run.rows = rows
    run.timings = {step: round(seconds, 2) for step, seconds in (timings or {}).items()}
    run.failures = [{"tool": f.tool, "check": f.check, "detail": f.detail} for f in failures]


def _record_result(run: PipelineRun, result: StageResult) -> None:
    _record(run, pull_id=result.pull_id, rows=result.rows, timings=result.timings, failures=result.failures)


def run_with_pipeline_run(
    *,
    league_id: int | None,
    season_year: int | None,
    source: str,
    execute: Callable[[int], StageResult | None],
    batch_id: uuid.UUID | None = None,
) -> PipelineRun:
    """
    Execute the given callable while tracking status in a PipelineRun row.

    The execute callable does the pipeline work and is called with the run's id
    (football.stages records it on the raw pull it decides). The StageResult it returns
    (pull id, rows, timings) is kept on the run; so is the one a GatesFailed carries, and
    the pull id and failures of a CurrentBuildFailed. Any exception raised by execute is
    recorded on the PipelineRun, then re-raised. ``batch_id`` groups the runs of one
    command invocation; it is also the run_id of that invocation's publish.
    """
    from football.stages import CurrentBuildFailed, GatesFailed, StageResult

    run = cast(
        PipelineRun,
        PipelineRun.objects.create(
            league_id=league_id,
            season_year=season_year,
            source=source,
            status=PipelineRun.Status.RUNNING,
            started_at=timezone.now(),
            batch_id=batch_id,
        ),
    )
    try:
        result = execute(run.pk)
    except Exception as exc:
        run.status = PipelineRun.Status.FAILED
        run.error_summary = str(exc)
        run.finished_at = timezone.now()
        fields = ["status", "error_summary", "finished_at"]
        if isinstance(exc, GatesFailed):
            _record_result(run, exc.result)
            fields += _METADATA_FIELDS
        elif isinstance(exc, CurrentBuildFailed):
            _record(run, pull_id=exc.pull_id, failures=exc.failures)
            fields += _METADATA_FIELDS
        run.save(update_fields=fields)
        raise
    else:
        run.status = PipelineRun.Status.SUCCESS
        run.finished_at = timezone.now()
        fields = ["status", "finished_at"]
        if isinstance(result, StageResult):
            _record_result(run, result)
            fields += _METADATA_FIELDS
        run.save(update_fields=fields)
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
