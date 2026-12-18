"""
Rebuild football data in MariaDB from the object store (no API calls).
For each League×Season: try processed Parquet first (load only); else try raw JSON.
With --from-raw, skip processed Parquet: re-transform the raw JSON and rewrite the Parquet.
Use that after the transform gains columns (older Parquet files lack them).
Shares run_football_pipeline's lock: only one pipeline run at a time.
"""

from django.core.management.base import BaseCommand, CommandError

from data.pipeline_runner import fail_interrupted_runs, run_with_pipeline_run
from football.locking import PipelineLock, get_pipeline_lock_file

LOCK_FILE = get_pipeline_lock_file()


def _object_exists(bucket: str, key: str) -> bool:
    from football.object_store import get_s3_client, object_exists

    return object_exists(get_s3_client(), bucket, key)


class Command(BaseCommand):
    help = "Rebuild MariaDB from the object store (processed Parquet or raw JSON) for all League×Season"

    def add_arguments(self, parser):
        parser.add_argument(
            "--from-raw",
            action="store_true",
            help="Ignore processed Parquet: re-transform raw JSON and rewrite the Parquet "
            "(after the transform gains columns).",
        )

    def handle(self, *args, **options):
        from_raw = options.get("from_raw", False)
        from data.loading import load_fixtures
        from data.models import League, Season
        from football.object_store import football_bucket
        from football.processed import (
            load_processed_parquet,
            upload_processed_parquet,
        )
        from football.transform import run_transform

        raw_bucket = football_bucket()

        lock = PipelineLock(LOCK_FILE)
        if not lock.acquire():
            raise CommandError("Another pipeline run is in progress; try again when it finishes.")

        with lock:
            interrupted = fail_interrupted_runs()
            if interrupted:
                self.stdout.write(self.style.WARNING(f"Marked {interrupted} interrupted run(s) as failed."))
            leagues = list(League.objects.all())
            seasons = list(Season.objects.all())
            if not leagues or not seasons:
                self.stdout.write(
                    self.style.WARNING("No League or Season in DB. Add them in Admin."),
                )
                return
            for league in leagues:
                for season in seasons:
                    lid, say = league.id, season.api_year
                    # Prefer processed Parquet (faster), unless asked for raw
                    rows = (
                        None
                        if from_raw
                        else load_processed_parquet(
                            lid,
                            say,
                            bucket=raw_bucket,
                        )
                    )
                    if rows:
                        self.stdout.write(
                            f"Loading from processed: league={lid} season={say}",
                        )

                        def _execute_processed() -> None:
                            load_fixtures(rows, lid, say)

                        try:
                            run_with_pipeline_run(
                                league_id=lid,
                                season_year=say,
                                source="mgmt_cmd_rebuild_processed",
                                execute=_execute_processed,
                            )
                        except Exception as exc:
                            self.stdout.write(
                                self.style.ERROR(
                                    f"Rebuild from processed failed for league={lid} season={say}: {exc}",
                                ),
                            )
                        continue
                    # Fall back to raw JSON
                    key = f"raw/league_{lid}_season_{say}.json"
                    if not _object_exists(raw_bucket, key):
                        self.stdout.write(
                            self.style.WARNING(
                                f"No raw or processed data for league={lid} season={say}; skipping.",
                            ),
                        )
                        continue
                    self.stdout.write(f"Rebuilding from raw: league={lid} season={say}")
                    rows = run_transform(
                        bucket=raw_bucket,
                        object_key=key,
                        league=lid,
                        season=say,
                        write_files=False,
                    )

                    def _execute_raw() -> None:
                        load_fixtures(rows, lid, say)
                        upload_processed_parquet(rows, lid, say, bucket=raw_bucket)

                    try:
                        run_with_pipeline_run(
                            league_id=lid,
                            season_year=say,
                            source="mgmt_cmd_rebuild_raw",
                            execute=_execute_raw,
                        )
                    except Exception as exc:
                        self.stdout.write(
                            self.style.ERROR(
                                f"Rebuild from raw failed for league={lid} season={say}: {exc}",
                            ),
                        )
            self.stdout.write(self.style.SUCCESS("Rebuild completed."))
