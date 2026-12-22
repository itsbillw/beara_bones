"""
Rebuild football data from the object store (no API calls).
For each League×Season, the latest passed raw pull goes through the stage function again:
dlt (skipped if the warehouse already has it), dbt and Soda, and it becomes current; the marts
are published once at the end. A pair with no passed pull is skipped. With --check-only, run the
gates, decide nothing and print the diff against the site.
Prints only failures and (check-only) differences, then a summary; -v 2 prints every league-season.
Shares run_football_pipeline's lock: only one pipeline run at a time.
"""

import uuid
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from data import publishing
from data.batch_report import BatchReport, quiet_pipeline_logs
from data.pipeline_runner import alert_text, fail_interrupted_runs, run_with_pipeline_run
from football import notify, stages
from football.locking import PipelineLock

TRIGGER = "mgmt_cmd_rebuild"


def _kept(results: list[stages.StageResult], result: stages.StageResult) -> stages.StageResult:
    """Append the stage's result for the caller, and return it for the PipelineRun."""
    results.append(result)
    return result


def _has_passed_pull(league: int, season: int) -> bool:
    from football import object_store, raw_store

    client = object_store.get_s3_client()
    return raw_store.latest_passed_pull(client, object_store.football_bucket(), league, season) is not None


class Command(BaseCommand):
    help = "Rebuild the warehouse and the site from the latest passed raw pull of every League×Season"

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "--check-only",
            action="store_true",
            help="Run the Soda and dbt gates and report the diff against the site; decide nothing, record no runs.",
        )

    def _attempt(self, lid: int, say: int, *, check_only: bool, batch_id: uuid.UUID) -> tuple[str, str]:
        """(line, outcome) on success; outcome is "identical", "differ", "loaded" or "empty".
        Raises on any failure (GatesFailed for gate failures, FileNotFoundError for no passed pull)."""
        source = stages.Source.RAW
        if check_only:
            result = stages.run_league_season(lid, say, source=source, check_only=True)
            if result.failures:
                raise stages.GatesFailed(result)
            if result.empty:
                return f"league={lid} season={say}: empty (no data from the API)", "empty"
            from data.fixture_diff import diff_against_db

            diff = diff_against_db(result.rows_under_test, lid, say)
            return f"league={lid} season={say}: ok {diff}", "identical" if diff.identical else "differ"
        results: list[stages.StageResult] = []
        run_with_pipeline_run(
            league_id=lid,
            season_year=say,
            source=f"{TRIGGER}_{source.value}",
            execute=lambda run_id: _kept(results, stages.run_or_raise(lid, say, source=source, run_id=str(run_id))),
            batch_id=batch_id,
        )
        if results and getattr(results[0], "empty", False) is True:
            return f"league={lid} season={say}: empty (no data from the API)", "empty"
        return f"league={lid} season={say}: loaded from raw", "loaded"

    def handle(self, *args: Any, **options: Any) -> None:
        check_only = options.get("check_only", False)
        verbose = options.get("verbosity", 1) >= 2
        from data.models import League, Season

        lock = PipelineLock()
        if not lock.acquire():
            raise CommandError("Another pipeline run is in progress; try again when it finishes.")

        with lock, quiet_pipeline_logs(options.get("verbosity", 1)):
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
            batch_id = uuid.uuid4()
            lock.update_info(batch_id=str(batch_id))  # the status panel groups the batch's runs by it
            failed: dict[tuple[int, int], str] = {}
            report = BatchReport()
            loaded_any = False
            for league in leagues:
                for season in seasons:
                    lid, say = league.id, season.api_year
                    if not _has_passed_pull(lid, say):
                        report.skipped.append((lid, say))
                        continue
                    try:
                        line, outcome = self._attempt(lid, say, check_only=check_only, batch_id=batch_id)
                    except FileNotFoundError:
                        report.skipped.append((lid, say))
                    except Exception as exc:
                        failed[(lid, say)] = str(exc)
                        report.failed.append((lid, say))
                        self.stdout.write(
                            self.style.ERROR(f"Rebuild from raw failed for league={lid} season={say}:\n{exc}")
                        )
                    else:
                        report.count(lid, say, outcome)
                        loaded_any = loaded_any or outcome == "loaded"
                        if verbose or outcome == "differ":
                            self.stdout.write(line)
            published = None
            publish_failed = False
            if loaded_any and not check_only:
                published = publishing.publish_at_end(self.stdout, batch_id)
                publish_failed = published is None or not published.published
            for heading, lines in report.grouped():
                self.stdout.write(self.style.WARNING(heading))
                for line in lines:
                    self.stdout.write(line)
            self.stdout.write(report.summary(check_only=check_only) + publishing.published_suffix(published))
            if failed:
                if not check_only:
                    notify.notify(alert_text(TRIGGER, failed, total))
                raise CommandError(f"{len(failed)} league-season(s) failed")
            if publish_failed:
                raise CommandError("Publish failed; the previous serving tables are still in place.")
            self.stdout.write(self.style.SUCCESS("Rebuild completed."))
