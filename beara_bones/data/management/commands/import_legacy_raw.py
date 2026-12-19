"""
Import the old raw/league_{L}_season_{S}.json files as the first pulls of the immutable raw layer.
Originals are left in place. Prints what was imported, skipped (already imported), has only a
processed Parquet, and failed. Exits non-zero on any failure. Takes the pipeline lock.
"""

from django.core.management.base import BaseCommand, CommandError

from football import object_store
from football.legacy_import import import_legacy_raw
from football.locking import PipelineLock


class Command(BaseCommand):
    help = "Import legacy raw league-season files as the first raw pulls"

    def handle(self, *args, **options):
        lock = PipelineLock()
        if not lock.acquire():
            raise CommandError("Another pipeline run is in progress; try again when it finishes.")
        with lock:
            report = import_legacy_raw(object_store.get_s3_client(), object_store.football_bucket())

        self.stdout.write(f"Imported ({len(report.imported)}):")
        for pull_id in report.imported:
            self.stdout.write(f"  {pull_id}")
        self.stdout.write(f"Skipped, already imported ({len(report.skipped)}):")
        for league, season in report.skipped:
            self.stdout.write(f"  league={league} season={season}")
        self.stdout.write(f"Processed only, no raw file ({len(report.processed_only)}):")
        for league, season in report.processed_only:
            self.stdout.write(f"  league={league} season={season}")
        if report.errors:
            self.stdout.write(self.style.ERROR(f"Errors ({len(report.errors)}):"))
            for league, season, msg in report.errors:
                self.stdout.write(self.style.ERROR(f"  league={league} season={season}: {msg}"))
            raise CommandError(f"{len(report.errors)} league-season(s) failed to import")
