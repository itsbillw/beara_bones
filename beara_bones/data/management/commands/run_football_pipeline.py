"""
Run the football pipeline: every league-season goes through football.stages, which saves a raw
pull, loads it into the warehouse and runs dbt and the Soda contract as blocking gates; a pull that
passes becomes current. At the end, a run that made anything current publishes the marts the site reads.

By default it refreshes each league's current season for its calendar (Season.is_current for
August–May leagues, Season.is_current_calendar for calendar-year ones; see League.calendar):
finished seasons are static, so fetching them again wastes API calls. Pass --season
to backfill particular seasons, or --all-seasons for everything, and --league to limit
a run to some leagues (e.g. backfilling a newly added one:
`run_football_pipeline --league 357 --all-seasons`).
--from-storage re-runs the latest passed raw pull already stored, without calling the API; --check-only
runs the gates, decides nothing and prints the diff against the site. Only one pipeline run at a time:
see football.locking.

--scheduled is for the nightly timer (docs/deployment.md): it also checks dbt source freshness, adds it to
the summary line (alerting when stale), and pushes the result to the Uptime Kuma push monitor, "up" with the
summary or "down" with the reason. Only scheduled runs push, so a manual refresh never hides a dead timer.
"""

import logging
import uuid
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from data import publishing
from data.batch_report import BatchReport, quiet_pipeline_logs
from data.models import League
from data.pipeline_runner import alert_text, fail_interrupted_runs, run_with_pipeline_run
from football import gates, heartbeat, notify, stages
from football.locking import PipelineLock

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Pull → warehouse → dbt and Soda gates → publish, for every league in the current season"

    def add_arguments(self, parser: CommandParser) -> None:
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
        parser.add_argument(
            "--from-storage",
            action="store_true",
            help="Use the latest passed raw pull in the object store instead of calling the API.",
        )
        parser.add_argument(
            "--check-only",
            action="store_true",
            help="Run the Soda and dbt gates and report the diff against the site; decide nothing, record no runs.",
        )
        parser.add_argument(
            "--scheduled",
            action="store_true",
            help="The nightly timer's run: check source freshness and push the result to Uptime Kuma.",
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

    def _pairs(self, options: dict[str, Any]) -> list[tuple[int, int]]:
        """(league id, season year) to refresh. By default each league's current season for its calendar
        (Season.objects.current(league.calendar)); --season and --all-seasons give every league those seasons."""
        from data.models import Season

        leagues = self._leagues(options)
        if options.get("all_seasons") or options.get("seasons"):
            seasons = Season.objects.all()
            if not options.get("all_seasons"):
                seasons = seasons.filter(api_year__in=options["seasons"])
            years = [season.api_year for season in seasons]
            return [(league.id, year) for league in leagues for year in years]
        current = {calendar: Season.objects.current(calendar) for calendar in {league.calendar for league in leagues}}
        return [(league.id, season.api_year) for league in leagues if (season := current[league.calendar])]

    def _leagues(self, options: dict[str, Any]) -> list[League]:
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

    def _prune_raw(self) -> None:
        """Retention, under the lock already held. A failure is logged and alerted, never raised."""
        try:
            from football import retention
            from football.object_store import football_bucket, get_s3_client
            from football.warehouse import duckdb_path

            deleted = retention.prune_raw(get_s3_client(), football_bucket(), duckdb_path())
            if deleted:
                self.stdout.write(f"Retention removed {len(deleted)} raw pull(s).")
        except Exception as exc:
            logger.exception("Raw-pull retention failed")
            notify.notify(f"Football pipeline: raw-pull retention failed: {exc}")

    def _freshness(self) -> gates.Freshness:
        """Source freshness of passed pulls, under the lock already held; alerts when not fresh."""
        from football.warehouse import duckdb_path

        freshness = gates.run_freshness(duckdb_path())
        if freshness.status != "pass":
            notify.notify(f"Football pipeline: {freshness}")
        return freshness

    def handle(self, *args: Any, **options: Any) -> None:
        if not options.get("scheduled"):
            self._run(options)
            return
        if options.get("check_only"):
            raise CommandError("--scheduled cannot be combined with --check-only.")
        try:
            summary = self._run(options)
        except BaseException as exc:
            heartbeat.push("down", str(exc) or type(exc).__name__)
            raise
        heartbeat.push("up", summary)

    def _run(self, options: dict[str, Any]) -> str:
        """The run itself; returns the summary line, or raises CommandError when anything failed."""
        scheduled = options.get("scheduled", False)
        trigger = options.get("source", "mgmt_cmd_run_football_pipeline")
        check_only = options.get("check_only", False)
        verbose = options.get("verbosity", 1) >= 2
        stage_source = stages.Source.RAW if options.get("from_storage") else stages.Source.API
        from data.fixture_diff import diff_against_db

        lock = PipelineLock()
        if not lock.acquire():
            raise CommandError("Another pipeline run is in progress; try again when it finishes.")

        with lock, quiet_pipeline_logs(options.get("verbosity", 1)):
            interrupted = fail_interrupted_runs()
            if interrupted:
                self.stdout.write(self.style.WARNING(f"Marked {interrupted} interrupted run(s) as failed."))
            pairs = self._pairs(options)
            if not pairs:
                message = "No League or Season to refresh. Add them in Admin."
                if scheduled:  # the timer has nothing to do: that is a broken setup, not a quiet night
                    raise CommandError(message)
                self.stdout.write(self.style.WARNING(message))
                return message
            total = len(pairs)
            batch_id = uuid.uuid4()
            # The status panel reads the batch size and id from the lock.
            lock.update_info(seasons=sorted({sy for _, sy in pairs}), total_pairs=total, batch_id=str(batch_id))
            failed: dict[tuple[int, int], str] = {}
            report = BatchReport()
            loaded_any = False
            for lid, sy in pairs:
                if verbose:
                    self.stdout.write(f"Processing league={lid} season={sy} ...")
                try:
                    if check_only:
                        result = stages.run_league_season(lid, sy, source=stage_source, check_only=True)
                        if result.failures:
                            raise stages.GatesFailed(result)
                        if result.empty:
                            report.count(lid, sy, "empty")
                            if verbose:
                                self.stdout.write(f"league={lid} season={sy}: empty (no data from the API)")
                            continue
                        diff = diff_against_db(result.rows_under_test, lid, sy)
                        report.count(lid, sy, "identical" if diff.identical else "differ")
                        if verbose or not diff.identical:
                            self.stdout.write(f"league={lid} season={sy}: ok {diff}")
                    else:
                        results: list[stages.StageResult] = []

                        def execute(
                            run_id: int, lid: int = lid, sy: int = sy, results: list[stages.StageResult] = results
                        ) -> stages.StageResult:
                            result = stages.run_or_raise(lid, sy, source=stage_source, run_id=str(run_id))
                            results.append(result)
                            return result

                        run_with_pipeline_run(
                            league_id=lid, season_year=sy, source=trigger, execute=execute, batch_id=batch_id
                        )
                        if results and getattr(results[0], "empty", False) is True:
                            report.count(lid, sy, "empty")
                        else:
                            loaded_any = True
                            report.count(lid, sy, "loaded")
                except Exception as exc:
                    failed[(lid, sy)] = str(exc)
                    report.failed.append((lid, sy))
                    self.stdout.write(
                        self.style.ERROR(f"Pipeline failed for league={lid} season={sy}:\n{exc}"),
                    )
            if not check_only:
                self._prune_raw()
            published = None
            publish_failed = False
            if loaded_any and not check_only:
                published = publishing.publish_at_end(self.stdout, batch_id)
                publish_failed = published is None or not published.published
            for heading, lines in report.grouped():
                self.stdout.write(self.style.WARNING(heading))
                for line in lines:
                    self.stdout.write(line)
            summary = report.summary(check_only=check_only) + publishing.published_suffix(published)
            if scheduled:
                summary += f"; {self._freshness()}"
            self.stdout.write(summary)
            if failed:
                if not check_only:
                    notify.notify(alert_text(trigger, failed, total))
                raise CommandError(f"{len(failed)} league-season(s) failed")
            if publish_failed:
                raise CommandError("Publish failed; the previous serving tables are still in place.")
            self.stdout.write(self.style.SUCCESS("Pipeline completed."))
            return summary
