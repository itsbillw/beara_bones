"""
Rebuild football data in the database from the object store (no API calls).
For each League×Season, the latest passed raw pull goes through the stage function again:
dlt (skipped if the warehouse already has it), dbt and Soda, then the load. A pair with no
passed pull is skipped with a warning. With --check-only, run the gates and load nothing.
Shares run_football_pipeline's lock: only one pipeline run at a time.
"""

from django.core.management.base import BaseCommand, CommandError

from data.pipeline_runner import alert_text, fail_interrupted_runs, run_with_pipeline_run
from football import notify, stages
from football.locking import PipelineLock

TRIGGER = "mgmt_cmd_rebuild"


def _has_passed_pull(league: int, season: int) -> bool:
    from football import object_store, raw_store

    client = object_store.get_s3_client()
    return raw_store.latest_passed_pull(client, object_store.football_bucket(), league, season) is not None


class Command(BaseCommand):
    help = "Rebuild the database from the latest passed raw pull of every League×Season"

    def add_arguments(self, parser):
        parser.add_argument(
            "--check-only",
            action="store_true",
            help="Run the Soda and dbt gates and report; load nothing and record no runs.",
        )

    def _attempt(self, lid: int, say: int, *, check_only: bool, load) -> str:
        """Returns the line to print on success. Raises on any failure (GatesFailed for gate failures, FileNotFoundError for no passed pull)."""
        source = stages.Source.RAW
        if check_only:
            result = stages.run_league_season(lid, say, source=source, load=None)
            if result.failures:
                raise stages.GatesFailed(result)
            from data.fixture_diff import diff_against_db

            return f"league={lid} season={say}: ok {diff_against_db(result.rows_under_test, lid, say)}"
        run_with_pipeline_run(
            league_id=lid,
            season_year=say,
            source=f"{TRIGGER}_{source.value}",
            execute=lambda run_id: stages.run_or_raise(lid, say, source=source, load=load, run_id=str(run_id)),
        )
        return f"league={lid} season={say}: loaded from raw"

    def _skip(self, reason: str) -> None:
        self.stdout.write(self.style.WARNING(f"{reason}; skipping."))

    def handle(self, *args, **options):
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
                    if not _has_passed_pull(lid, say):
                        self._skip(f"No passed raw pull for league={lid} season={say}")
                        continue
                    self.stdout.write(f"Rebuilding from raw: league={lid} season={say}")
                    try:
                        line = self._attempt(lid, say, check_only=check_only, load=load_fixtures)
                    except FileNotFoundError as exc:
                        self._skip(str(exc))
                    except Exception as exc:
                        failed[(lid, say)] = str(exc)
                        self.stdout.write(
                            self.style.ERROR(f"Rebuild from raw failed for league={lid} season={say}:\n{exc}")
                        )
                    else:
                        self.stdout.write(line)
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
