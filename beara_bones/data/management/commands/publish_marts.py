"""
Publish the football marts into Postgres serving.*: rebuild them with dbt, copy them and swap them in.
Prints one line and exits 1 when nothing was published. Takes the pipeline lock.
"""

import uuid
from typing import Any

from django.core.management.base import BaseCommand, CommandError

from data import publishing
from football.locking import PipelineLock


class Command(BaseCommand):
    help = "Rebuild the dbt marts and publish them into Postgres serving.*"

    def handle(self, *args: Any, **options: Any) -> None:
        lock = PipelineLock()
        if not lock.acquire():
            raise CommandError("Another pipeline run is in progress; try again when it finishes.")
        with lock:
            # No batch of PipelineRuns here, so the publish log gets a fresh id.
            result = publishing.publish(str(uuid.uuid4()))
        self.stdout.write(str(result))
        if not result.published:
            raise CommandError("Publish failed; the previous serving tables are still in place.")
