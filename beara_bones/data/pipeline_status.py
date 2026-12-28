"""Pipeline status aggregation for the Data dashboard UI."""

from datetime import UTC, datetime, timedelta
from typing import Any

from django.utils import timezone

from data.models import League, PipelineRun, Season, season_label_for
from data.pipeline_runner import INTERRUPTED_SUMMARY, latest_successful_run
from football.locking import lock_info

STALE_LOCK_MAX_AGE = timedelta(hours=2)


def _season_label(league_id: int | None, year: int | None) -> str:
    """The season's label in the league's calendar ("2025/26" or "2025"); '' without a season."""
    return season_label_for(league_id, year) if year is not None else ""


def _league_name(league_id: int | None) -> str | None:
    if league_id is None:
        return None
    league = League.objects.filter(id=league_id).first()
    return league.name if league else f"League {league_id}"


# The order football.stages runs its steps in; the panel lists timings in it.
STEP_ORDER = ("pull", "dlt", "dbt", "soda", "decide", "current")


def _timings_text(timings: dict[str, float]) -> str:
    """'pull 1.2s · dlt 0.4s · dbt 2.0s' in step order (unknown steps last); '' when there are none."""
    order = {step: index for index, step in enumerate(STEP_ORDER)}
    steps = sorted(timings, key=lambda step: (order.get(step, len(order)), step))
    return " · ".join(f"{step} {timings[step]:.1f}s" for step in steps)


def _serialize_run(run: PipelineRun, *, live: bool) -> dict[str, Any]:
    """``live`` is False when no run holds the lock: a RUNNING row then belongs to a dead process."""
    interrupted = run.status == PipelineRun.Status.RUNNING and not live
    return {
        "id": run.id,
        "league_id": run.league_id,
        "season_year": run.season_year,
        "season_label": _season_label(run.league_id, run.season_year),
        "league_name": _league_name(run.league_id),
        "source": run.source,
        "status": PipelineRun.Status.FAILED if interrupted else run.status,
        "error_summary": INTERRUPTED_SUMMARY if interrupted else run.error_summary,
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "finished_at": run.finished_at.isoformat() if run.finished_at else None,
        "batch_id": str(run.batch_id) if run.batch_id else None,
        "pull_id": run.pull_id,
        "rows": run.rows,
        "timings": run.timings,
        "timings_text": _timings_text(run.timings or {}),
    }


def _started_at(info: dict[str, Any] | None) -> datetime | None:
    """When the run holding the lock started, from what it wrote there."""
    if not info:
        return None
    try:
        started = datetime.fromisoformat(str(info["started_at"]))
    except KeyError, ValueError:
        return None
    return started if started.tzinfo else started.replace(tzinfo=UTC)


def _batch_size(info: dict[str, Any] | None) -> int | None:
    """League×season pairs in the running batch, which the pipeline publishes with its lock."""
    if not info:
        return None
    try:
        return int(info["total_pairs"])
    except TypeError, KeyError, ValueError:
        return None


def get_pipeline_status() -> dict[str, Any]:
    """
    Return a JSON-serializable snapshot of pipeline activity.

    Used by GET /data/pipeline/status and the activity panel partial. Only the
    pipeline lock says whether a run is alive; a RUNNING row with nobody holding
    the lock is left over from a run that died, and is shown as failed. (The next
    run marks it failed in the database; a GET doesn't write.)
    """
    info = lock_info()
    rows = list(
        PipelineRun.objects.filter(status=PipelineRun.Status.RUNNING).order_by(
            "started_at",
        ),
    )
    # Ask again after reading the rows: a run that started meanwhile holds the
    # lock by now, and one that held it before may have just finished.
    after = lock_info()
    if info is None:
        info = after
    running = info is not None
    running_runs = rows if running else []

    lock_started = _started_at(info)
    stale_lock = lock_started is not None and timezone.now() - lock_started > STALE_LOCK_MAX_AGE

    total_pairs = _batch_size(info)
    if total_pairs is None:
        # One current season per league (its calendar's); current() is None only when there are no seasons.
        total_pairs = League.objects.count() * (1 if Season.objects.current() else 0)

    starts = [run.started_at for run in running_runs]
    if lock_started is not None:
        starts.append(lock_started)
    batch_start = min(starts) if starts else None
    batch_runs: list[PipelineRun] = []
    batch_id = (info or {}).get("batch_id") if running else None
    if batch_id:
        batch_runs = list(PipelineRun.objects.filter(batch_id=batch_id).order_by("started_at"))
    elif batch_start is not None:  # a lock without a batch id: a run on code from before batch ids
        batch_runs = list(
            PipelineRun.objects.filter(started_at__gte=batch_start).order_by(
                "started_at",
            ),
        )

    completed = sum(1 for run in batch_runs if run.status == PipelineRun.Status.SUCCESS)
    failed = sum(1 for run in batch_runs if run.status == PipelineRun.Status.FAILED)
    in_progress = sum(1 for run in batch_runs if run.status == PipelineRun.Status.RUNNING)

    current = None
    if running_runs:
        active = running_runs[0]
        current = {
            "league_id": active.league_id,
            "season_year": active.season_year,
            "season_label": _season_label(active.league_id, active.season_year),
            "league_name": _league_name(active.league_id),
        }

    errors = [
        {
            "league_id": run.league_id,
            "season_year": run.season_year,
            "season_label": _season_label(run.league_id, run.season_year),
            "league_name": _league_name(run.league_id),
            "summary": run.error_summary,
        }
        for run in batch_runs
        if run.status == PipelineRun.Status.FAILED and run.error_summary
    ]

    latest = latest_successful_run()
    last_success_at = latest.finished_at.isoformat() if latest and latest.finished_at else None

    batch_outcome = None
    if not running and batch_runs:
        if failed and completed:
            batch_outcome = "partial"
        elif failed:
            batch_outcome = "failed"
        elif completed:
            batch_outcome = "success"

    recent_runs = [_serialize_run(run, live=running) for run in PipelineRun.objects.order_by("-started_at", "-id")[:5]]

    batch_items = [_serialize_run(run, live=running) for run in batch_runs]

    return {
        "running": running,
        "stale_lock": stale_lock,
        "total_pairs": total_pairs,
        "completed": completed,
        "failed": failed,
        "in_progress": in_progress,
        "current": current,
        "last_success_at": last_success_at,
        "errors": errors,
        "batch_outcome": batch_outcome,
        "recent_runs": recent_runs,
        "batch_items": batch_items,
        "now": timezone.now().isoformat(),
    }
