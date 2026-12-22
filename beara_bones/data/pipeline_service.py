"""Enqueue and track football pipeline jobs."""

import logging
import subprocess  # nosec B404
import sys
from importlib.util import find_spec
from pathlib import Path

from django.conf import settings

from football.locking import is_locked

logger = logging.getLogger(__name__)


def _pipeline_python() -> str:
    """The Python that has the pipeline's packages: this one, or .venv's when this is .venv-web (ADR-0020)."""
    if find_spec("dbt"):
        return sys.executable
    return str(Path(settings.BASE_DIR).parent / ".venv" / "bin" / "python")


def _subprocess_refresh(source: str, seasons: list[int] | None) -> dict[str, str]:
    """Run the pipeline in a detached process (when no task worker is running)."""
    if is_locked():
        return {"status": "already_running", "message": "Pipeline already in progress"}
    repo_root = Path(settings.BASE_DIR).parent
    season_args = [arg for year in seasons or [] for arg in ("--season", str(year))]
    subprocess.Popen(  # nosec B603
        [
            _pipeline_python(),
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

    if is_locked():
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


def _subprocess_rebuild() -> dict[str, str]:
    """Run the rebuild in a detached process (when no task worker is running)."""
    if is_locked():
        return {"status": "already_running", "message": "Pipeline already in progress"}
    repo_root = Path(settings.BASE_DIR).parent
    subprocess.Popen(  # nosec B603
        [_pipeline_python(), "beara_bones/manage.py", "rebuild_football_from_storage"],
        cwd=str(repo_root),
        start_new_session=True,
    )
    return {"status": "started", "message": "Rebuild started"}


def _task_rebuild() -> dict[str, str]:
    from data.tasks import rebuild_football_task

    if is_locked():
        return {"status": "already_running", "message": "Pipeline already in progress"}
    result = rebuild_football_task.enqueue()
    return {"status": "started", "message": "Rebuild queued", "task_id": result.id}


def enqueue_football_rebuild(source: str = "web") -> dict[str, str]:
    """Queue a rebuild from storage for the task worker, or start a subprocess without one.

    A rebuild runs Soda and dbt per league-season, so it takes minutes: never run it in a request.
    """
    if settings.TASK_WORKER:
        try:
            return _task_rebuild()
        except Exception:
            logger.exception("Task enqueue failed; falling back to subprocess rebuild (source=%s)", source)

    return _subprocess_rebuild()
