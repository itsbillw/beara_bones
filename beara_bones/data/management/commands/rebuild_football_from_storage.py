"""
Rebuild football data in the database from the object store (no API calls).
For each League×Season: try processed Parquet first (load only); if it is missing or fails the
gates, fall back to the raw JSON. With --from-raw, skip processed Parquet: re-run the raw JSON
through the gates and rewrite the Parquet. Use that after the transform gains columns (older
Parquet files lack them). With --check-only, run the gates and load nothing.
Shares run_football_pipeline's lock: only one pipeline run at a time.
"""

from django.core.management.base import BaseCommand, CommandError

from data.pipeline_runner import alert_text, fail_interrupted_runs, run_with_pipeline_run
from football import notify, stages
from football.locking import PipelineLock

TRIGGER = "mgmt_cmd_rebuild"


def _raw_exists(league: int, season: int) -> bool:
    from football.ingest_adapters import raw_key
    from football.object_store import football_bucket, get_s3_client, object_exists

    return object_exists(get_s3_client(), football_bucket(), raw_key(league, season))


def _processed_exists(league: int, season: int) -> bool:
    from football.object_store import football_bucket, get_s3_client, object_exists
    from football.processed import _key

    return object_exists(get_s3_client(), football_bucket(), _key(league, season))


class Command(BaseCommand):
    help = "Rebuild the database from the object store (processed Parquet or raw JSON) for all League×Season"

    def add_arguments(self, parser):
        parser.add_argument(
            "--from-raw",
            action="store_true",
            help="Ignore processed Parquet: re-run raw JSON through the gates and rewrite the Parquet "
            "(after the transform gains columns).",
        )
        parser.add_argument(
            "--check-only",
            action="store_true",
            help="Run the Soda and dbt gates and report; load nothing and record no runs.",
        )

    def _attempt(self, lid: int, say: int, *, source: stages.Source, check_only: bool, load) -> None:
        """One try from one source; raises on any failure (GatesFailed for gate failures)."""
        if check_only:
            result = stages.run_league_season(lid, say, source=source, load=None)
            if result.failures:
                raise stages.GatesFailed(result)
            return
        run_with_pipeline_run(
            league_id=lid,
            season_year=say,
            source=f"{TRIGGER}_{source.value}",
            execute=lambda: stages.run_or_raise(lid, say, source=source, load=load),
        )

    def handle(self, *args, **options):
        from_raw = options.get("from_raw", False)
        check_only = options.get("check_only", False)
        from data.loading import load_fixtures
        from data.models import League, Season

        lock = PipelineLock()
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
            total = len(leagues) * len(seasons)
            failed: dict[tuple[int, int], str] = {}
            loaded_any = False
            for league in leagues:
                for season in seasons:
                    lid, say = league.id, season.api_year
                    error: Exception | None = None
                    if not from_raw and _processed_exists(lid, say):
                        self.stdout.write(f"Trying processed: league={lid} season={say}")
                        try:
                            self._attempt(
                                lid, say, source=stages.Source.PROCESSED, check_only=check_only, load=load_fixtures
                            )
                        except (FileNotFoundError, stages.GatesFailed) as exc:
                            error = exc
                        except Exception as exc:
                            failed[(lid, say)] = str(exc)
                            self.stdout.write(self.style.ERROR(f"Rebuild failed for league={lid} season={say}: {exc}"))
                            continue
                        else:
                            self.stdout.write(
                                f"league={lid} season={say}: {'ok' if check_only else 'loaded'} from processed"
                            )
                            loaded_any = loaded_any or not check_only
                            continue
                    if not _raw_exists(lid, say):
                        if isinstance(error, stages.GatesFailed):
                            failed[(lid, say)] = str(error)
                            self.stdout.write(
                                self.style.ERROR(f"Rebuild failed for league={lid} season={say}:\n{error}")
                            )
                        else:
                            self.stdout.write(
                                self.style.WARNING(
                                    f"No raw or processed data for league={lid} season={say}; skipping."
                                ),
                            )
                        continue
                    if error is not None:
                        self.stdout.write(
                            self.style.WARNING(
                                f"Processed unusable for league={lid} season={say} ({error}); trying raw."
                            ),
                        )
                    self.stdout.write(f"Rebuilding from raw: league={lid} season={say}")
                    try:
                        self._attempt(lid, say, source=stages.Source.RAW, check_only=check_only, load=load_fixtures)
                    except Exception as exc:
                        failed[(lid, say)] = str(exc)
                        self.stdout.write(
                            self.style.ERROR(f"Rebuild from raw failed for league={lid} season={say}:\n{exc}")
                        )
                    else:
                        self.stdout.write(f"league={lid} season={say}: {'ok' if check_only else 'loaded'} from raw")
                        loaded_any = loaded_any or not check_only
            if loaded_any:
                try:
                    from data.cache_utils import invalidate_football_dashboard_cache

                    invalidate_football_dashboard_cache()
                except Exception:  # nosec B110
                    pass
            if failed:
                if not check_only:
                    notify.notify(alert_text(TRIGGER, failed, total))
                raise CommandError(f"{len(failed)} league-season(s) failed")
            self.stdout.write(self.style.SUCCESS("Rebuild completed."))
