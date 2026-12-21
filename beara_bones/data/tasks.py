"""Background tasks (Django's built-in Tasks framework; run by `manage.py db_worker`)."""

import logging
import sys
from typing import Any

from django.tasks import task

logger = logging.getLogger(__name__)


def _call_and_flush(name: str, **options: Any) -> None:
    """Run a management command, then flush stdout. Under systemd the worker's stdout is a pipe, so
    block-buffered: without the flush the run's summary line ("...; published 12 tables, ...") would
    sit in the buffer instead of reaching `journalctl -u beara-worker`. Flushed on failure too."""
    from django.core.management import call_command

    try:
        call_command(name, **options)
    finally:
        sys.stdout.flush()


@task
def run_football_pipeline_task(source: str = "task", seasons: list[int] | None = None) -> None:
    """Run the football pipeline management command: the current season, or the given seasons."""
    logger.info("Starting football pipeline task (source=%s, seasons=%s)", source, seasons or "current")
    if seasons:
        _call_and_flush("run_football_pipeline", source=source, seasons=seasons)
    else:
        _call_and_flush("run_football_pipeline", source=source)
    logger.info("Football pipeline task finished")


@task
def rebuild_football_task() -> None:
    """Rebuild every stored League x Season through the gated stages (Soda + dbt each)."""
    logger.info("Starting football rebuild task")
    _call_and_flush("rebuild_football_from_storage")
    logger.info("Football rebuild task finished")
