"""
Delete raw pulls past retention (FOOTBALL_RAW_RETENTION_DAYS, default 90), keeping the newest and
the fullest passed pull of every league-season, and any that can't be counted (ADR-0031).
--dry-run deletes nothing. Prints a count; -v 2 lists each pull. Takes the pipeline lock.
"""

from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from football import retention
from football.locking import PipelineLock
from football.object_store import football_bucket, get_s3_client
from football.warehouse import duckdb_path


class Command(BaseCommand):
    help = "Delete raw pulls older than the retention period (keeps each league-season's newest and fullest)"

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Count the pulls that would be deleted (-v 2 lists them); delete nothing.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        dry_run = options["dry_run"]
        lock = PipelineLock()
        if not lock.acquire():
            raise CommandError("Another pipeline run is in progress; try again when it finishes.")
        with lock:
            try:
                ids = retention.prune_raw(get_s3_client(), football_bucket(), duckdb_path(), dry_run=dry_run)
            except ValueError as exc:
                raise CommandError(str(exc)) from exc
        verb = "would delete" if dry_run else "deleted"
        if options.get("verbosity", 1) >= 2:
            for pull_id in ids:
                self.stdout.write(f"{verb} {pull_id}")
        self.stdout.write(f"{verb} {len(ids)} pull(s)")
