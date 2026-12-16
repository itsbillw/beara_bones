"""Enqueue and track football pipeline jobs."""

from __future__ import annotations

import logging
import subprocess  # nosec B404
import sys
from pathlib import Path

from django.conf import settings

from football.locking import get_pipeline_lock_file

logger = logging.getLogger(__name__)


def _subprocess_refresh(source: str, seasons: list[int] | None) -> dict[str, str]:
    """Run the pipeline in a detached process (when no task worker is running)."""
    lock_file = get_pipeline_lock_file()
    if lock_file.exists():
        return {"status": "already_running", "message": "Pipeline already in progress"}
    repo_root = Path(settings.BASE_DIR).parent
    season_args = [arg for year in seasons or [] for arg in ("--season", str(year))]
    subprocess.Popen(  # nosec B603
        [
            sys.executable,
            "beara_bones/manage.py",
            "run_football_pipeline",
            "--source",
            source,
            *season_args,
        ],
        cwd=str(repo_root),
        start_new_session=True,
    )
    return {"status": "started", "message": "Refresh started"}


def _task_refresh(source: str, seasons: list[int] | None) -> dict[str, str]:
    from data.tasks import run_football_pipeline_task

    lock_file = get_pipeline_lock_file()
    if lock_file.exists():
        return {"status": "already_running", "message": "Pipeline already in progress"}

    result = (
        run_football_pipeline_task.enqueue(source, seasons) if seasons else run_football_pipeline_task.enqueue(source)
    )
    return {"status": "started", "message": "Refresh queued", "source": source, "task_id": result.id}


def enqueue_pipeline_refresh(source: str = "web", seasons: list[int] | None = None) -> dict[str, str]:
    """Queue a pipeline refresh for the task worker, or start a subprocess without one.

    ``seasons`` lists API season years to refresh; by default only the current season.
    """
    if settings.TASK_WORKER:
        try:
            return _task_refresh(source, seasons)
        except Exception:
            logger.exception("Task enqueue failed; falling back to subprocess refresh")

    return _subprocess_refresh(source, seasons)
