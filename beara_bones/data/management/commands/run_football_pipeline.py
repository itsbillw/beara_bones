"""
Run the football pipeline: ingest → transform → load to MariaDB → upload processed Parquet.

By default it refreshes only the current season (Season.is_current) for every league:
finished seasons are static, so fetching them again wastes API calls. Pass --season
to backfill particular seasons, or --all-seasons for everything, and --league to limit
a run to some leagues (e.g. backfilling a newly added one:
`run_football_pipeline --league 357 --all-seasons`).
Uses a lock file to prevent overlapping runs.
"""

import json

from django.core.management.base import BaseCommand

from data.pipeline_runner import run_with_pipeline_run
from football.locking import acquire_lock, get_pipeline_lock_file, pipeline_lock

LOCK_FILE = get_pipeline_lock_file()


class Command(BaseCommand):
    help = "Ingest → transform → load → upload processed Parquet, for every league in the current season"

    def add_arguments(self, parser):
        parser.add_argument(
            "--source",
            default="mgmt_cmd_run_football_pipeline",
            help="Trigger source recorded on PipelineRun rows.",
        )
        parser.add_argument(
            "--league",
            type=int,
            action="append",
            dest="leagues",
            metavar="ID",
            help="API league id to refresh (repeatable), e.g. --league 357. Default: every league in Admin.",
        )
        scope = parser.add_mutually_exclusive_group()
        scope.add_argument(
            "--season",
            type=int,
            action="append",
            dest="seasons",
            metavar="YEAR",
            help="Season start year to refresh (repeatable), e.g. --season 2019. Default: the current season.",
        )
        scope.add_argument(
            "--all-seasons",
            action="store_true",
            help="Refresh every season, finished ones included.",
        )

    def _seasons(self, options) -> list:
        from data.models import Season

        if options.get("all_seasons"):
            return list(Season.objects.all())
        years = options.get("seasons")
        if years:
            return list(Season.objects.filter(api_year__in=years))
        current = Season.objects.current()
        return [current] if current else []

    def _leagues(self, options) -> list:
        from data.models import League

        ids = options.get("leagues")
        if not ids:
            return list(League.objects.all())
        leagues = list(League.objects.filter(id__in=ids))
        missing = sorted(set(ids) - {league.id for league in leagues})
        if missing:
            self.stdout.write(
                self.style.WARNING(
                    f"Not in Admin, skipped: league {', '.join(map(str, missing))}. Add it under Data → Leagues.",
                ),
            )
        return leagues

    def handle(self, *args, **options):
        source = options.get("source", "mgmt_cmd_run_football_pipeline")
        from data.loading import load_fixtures
        from football.ingest import run_ingest
        from football.processed import upload_processed_parquet
        from football.transform import run_transform

        LOCK_FILE.parent.mkdir(parents=True, exist_ok=True)
        if not acquire_lock(LOCK_FILE, fail_if_exists=True):
            self.stdout.write(
                self.style.ERROR(
                    f"Lock file exists; another run may be in progress. Remove {LOCK_FILE} to force.",
                ),
            )
            raise SystemExit(1)

        with pipeline_lock(LOCK_FILE):
            leagues = self._leagues(options)
            seasons = self._seasons(options)
            if not leagues or not seasons:
                self.stdout.write(
                    self.style.WARNING("No League or Season to refresh. Add them in Admin."),
                )
                return
            # The status panel reads the batch size from the lock file.
            LOCK_FILE.write_text(
                json.dumps({"seasons": [s.api_year for s in seasons], "total_pairs": len(leagues) * len(seasons)}),
            )
            for league in leagues:
                for season in seasons:
                    lid = league.id
                    sy = season.api_year
                    self.stdout.write(
                        f"Processing league={lid} season={sy} ...",
                    )

                    def _execute() -> None:
                        run_ingest(league=lid, season=sy)
                        rows = run_transform(
                            league=lid,
                            season=sy,
                            write_files=False,
                        )
                        load_fixtures(rows, lid, sy)
                        upload_processed_parquet(rows, lid, sy)

                    try:
                        run_with_pipeline_run(
                            league_id=lid,
                            season_year=sy,
                            source=source,
                            execute=_execute,
                        )
                    except Exception as exc:
                        self.stdout.write(
                            self.style.ERROR(
                                f"Pipeline failed for league={lid} season={sy}: {exc}",
                            ),
                        )
            try:
                from data.cache_utils import invalidate_football_dashboard_cache

                invalidate_football_dashboard_cache()
            except Exception:  # nosec B110
                pass
            self.stdout.write(self.style.SUCCESS("Pipeline completed."))
