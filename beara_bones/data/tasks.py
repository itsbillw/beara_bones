"""Background tasks (Django's built-in Tasks framework; run by `manage.py db_worker`)."""

import logging

from django.tasks import task

logger = logging.getLogger(__name__)


@task
def run_football_pipeline_task(source: str = "task", seasons: list[int] | None = None) -> None:
    """Run the football pipeline management command: the current season, or the given seasons."""
    from django.core.management import call_command

    logger.info("Starting football pipeline task (source=%s, seasons=%s)", source, seasons or "current")
    if seasons:
        call_command("run_football_pipeline", source=source, seasons=seasons)
    else:
        call_command("run_football_pipeline", source=source)
    logger.info("Football pipeline task finished")


@task
def rebuild_football_task() -> None:
    """Rebuild every stored League x Season through the gated stages (Soda + dbt each)."""
    from django.core.management import call_command

    logger.info("Starting football rebuild task")
    call_command("rebuild_football_from_storage")
    logger.info("Football rebuild task finished")
