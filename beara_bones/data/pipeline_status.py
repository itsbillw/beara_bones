"""Pipeline status aggregation for the Data dashboard UI."""

from datetime import UTC, datetime, timedelta
from typing import Any

from django.db import connection
from django.db.models import Q
from django.utils import timezone

from data import refusals
from data.models import League, PipelineRun, Season, season_label_for
from data.pipeline_runner import INTERRUPTED_SUMMARY
from data.serving_models import Fixture
from data.serving_payload import published_version
from football.locking import lock_info

RECENT_RUNS = 5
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
        "refused": refusals.reason(run),
        "not_put_back": refusals.not_put_back_detail(run),
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "finished_at": run.finished_at.isoformat() if run.finished_at else None,
        "batch_id": str(run.batch_id) if run.batch_id else None,
        "pull_id": run.pull_id,
        "rows": run.rows,
        "timings": run.timings,
        "timings_text": _timings_text(run.timings or {}),
    }


def _batch_key(run: PipelineRun) -> str:
    """What the page knows a batch by. A run without a batch id is a batch of its own."""
    return str(run.batch_id) if run.batch_id else f"run-{run.pk}"


def _newest_batch() -> list[PipelineRun]:
    """The runs of the newest batch, newest first."""
    newest = PipelineRun.objects.order_by("-started_at", "-id").first()
    if newest is None:
        return []
    if newest.batch_id is None:
        return [newest]
    return list(PipelineRun.objects.filter(batch_id=newest.batch_id).order_by("-started_at", "-id"))


def _earlier_batch(info: dict[str, Any] | None) -> str | None:
    """The newest batch that isn't the lock holder's own: one that the page mustn't take for news."""
    runs = PipelineRun.objects.order_by("-started_at", "-id")
    own = (info or {}).get("batch_id")
    if own:
        runs = runs.exclude(batch_id=own)
    newest = runs.first()
    return _batch_key(newest) if newest else None


def _last_published_at() -> datetime | None:
    if published_version() is None:
        return None
    with connection.cursor() as cursor:
        cursor.execute("SELECT max(finished_at) FROM serving.publish_log")
        finished: datetime | None = cursor.fetchone()[0]
        return finished


def _shows_ours(run: PipelineRun) -> bool:
    """
    Whether the site still shows our copy of a refused run's league-season: it has games of it, and the run
    didn't find the data file left without our copy. The status can't ask the file store, as the message does.
    """
    if refusals.not_put_back(run) or published_version() is None:  # no serving tables before the first publish
        return False
    return Fixture.objects.filter(league_id=run.league_id, league_season=run.season_year).exists()


def _not_on_site() -> Q:
    """
    Which successful runs loaded games that haven't reached the site: finished after the last publish, of a
    batch that didn't publish. Runs turn SUCCESS first, and the publish comes after; any later publish, such
    as one typed by hand, carries them too. A run with no rows loaded nothing, and one without rows or a
    batch id (an older one) can't be told. A check-only run leaves no PipelineRun.
    """
    unpublished = Q(status=PipelineRun.Status.SUCCESS, rows__gt=0, batch_id__isnull=False)
    published_at = _last_published_at()
    if published_at is not None:
        unpublished &= Q(finished_at__gt=published_at)
    batches = set(PipelineRun.objects.filter(unpublished).values_list("batch_id", flat=True))
    done = refusals.published_among([str(batch) for batch in batches])
    return unpublished & ~Q(batch_id__in=done)


def _last_batch(runs: list[PipelineRun], not_on_site: Q) -> dict[str, Any] | None:
    """How a finished batch went. The page knows a new result by its id."""
    if not runs:
        return None
    # Nothing holds the lock, so a run still marked RUNNING was interrupted: it didn't succeed.
    succeeded = [run for run in runs if run.status == PipelineRun.Status.SUCCESS]
    if len(succeeded) == len(runs):
        outcome = "success"
    else:
        outcome = "partial" if succeeded else "failed"
    refused = [(run, reason) for run in runs if (reason := refusals.reason(run))]
    return {
        "id": _batch_key(runs[0]),
        "outcome": outcome,
        "refused": [
            {
                "league_name": _league_name(run.league_id),
                "season_label": _season_label(run.league_id, run.season_year),
                "reason": reason,
                "shows_ours": _shows_ours(run),
            }
            for run, reason in refused
        ],
        "failed": len(runs) - len(succeeded) - len(refused),
        "publish_failed": PipelineRun.objects.filter(not_on_site, pk__in=[run.pk for run in runs]).exists(),
        # The number of leagues, when every one succeeded and the supplier had no games for any.
        "nothing_new": len(runs) if len(succeeded) == len(runs) and all(run.rows == 0 for run in runs) else 0,
    }


def _last_refresh(not_on_site: Q) -> PipelineRun | None:
    """
    The newest successful run that brought games and whose games reached the site. One whose rows are
    unknown counts; one with none brought nothing.
    """
    runs = PipelineRun.objects.filter(status=PipelineRun.Status.SUCCESS).exclude(Q(rows=0) | not_on_site)
    return runs.order_by("-started_at", "-id").first()


def _recent_runs(batch: list[PipelineRun]) -> list[PipelineRun]:
    """The batch's refused runs, then the newest others: five in all, or every refused one."""
    refused = [run for run in batch if refusals.reason(run)]
    others = PipelineRun.objects.exclude(pk__in=[run.pk for run in refused]).order_by("-started_at", "-id")
    return refused + list(others[: max(RECENT_RUNS - len(refused), 0)])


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

    not_on_site = _not_on_site()
    latest = _last_refresh(not_on_site)
    last_success_at = latest.finished_at.isoformat() if latest and latest.finished_at else None

    batch = [] if running else _newest_batch()
    recent = _recent_runs(batch)
    last_batch = _last_batch(batch, not_on_site)
    behind = not running and PipelineRun.objects.filter(not_on_site).exists()
    # Ask once more: a run that started while we read has no result yet.
    if not running and (late := lock_info()) is not None:
        running, info, last_batch, behind = True, late, None, False

    recent_runs = [_serialize_run(run, live=running) for run in recent]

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
        "last_batch": last_batch,
        # Whatever the newest batch did: games that an earlier one loaded may still be waiting.
        "data_not_on_site": behind,
        "earlier_batch": _earlier_batch(info) if running else None,
        "recent_runs": recent_runs,
        "batch_items": batch_items,
        "now": timezone.now().isoformat(),
    }
