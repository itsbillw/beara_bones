"""
Import the old raw/league_{L}_season_{S}.json files as the first pulls of the immutable raw layer.
Originals are left in place. Prints counts, the league-seasons with only a processed Parquet file,
and every error; -v 2 also lists each imported pull and skipped league-season. Exits non-zero on
any error. Takes the pipeline lock.
"""

from typing import Any

from django.core.management.base import BaseCommand, CommandError

from data.batch_report import group_by_league
from football import object_store
from football.legacy_import import import_legacy_raw
from football.locking import PipelineLock


class Command(BaseCommand):
    help = "Import legacy raw league-season files as the first raw pulls"

    def handle(self, *args: Any, **options: Any) -> None:
        lock = PipelineLock()
        if not lock.acquire():
            raise CommandError("Another pipeline run is in progress; try again when it finishes.")
        with lock:
            report = import_legacy_raw(object_store.get_s3_client(), object_store.football_bucket())

        if options.get("verbosity", 1) >= 2:
            for pull_id in report.imported:
                self.stdout.write(f"imported {pull_id}")
            for line in group_by_league(report.skipped):
                self.stdout.write(f"already imported {line}")
        if report.processed_only:
            self.stdout.write(self.style.WARNING("Only processed Parquet, no raw file:"))
            for line in group_by_league(report.processed_only):
                self.stdout.write(f"  {line}")
        self.stdout.write(
            f"Imported {len(report.imported)}, skipped {len(report.skipped)} (already imported), "
            f"{len(report.processed_only)} with only processed Parquet, {len(report.errors)} errors"
        )
        if report.errors:
            self.stdout.write(self.style.ERROR(f"Errors ({len(report.errors)}):"))
            for league, season, msg in report.errors:
                self.stdout.write(self.style.ERROR(f"  league={league} season={season}: {msg}"))
            raise CommandError(f"{len(report.errors)} league-season(s) failed to import")
