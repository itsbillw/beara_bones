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
see football.locking. The run itself is data.batch_runner, shared with rebuild_football_from_storage.

--scheduled is for a systemd timer, where Dagster doesn't run the nightly refresh (docs/deployment.md). Like
Dagster's, that run also checks dbt source freshness, adds it to the summary line (alerting when stale), and pushes
the result to the Uptime Kuma push monitor, "up" with the summary or "down" with the reason. Only nightly runs push,
so a manual refresh never hides a dead schedule.

A download that has lost games or results is refused (ADR-0033). --accept-games, with --accept-results, accepts a
real drop, for one league and season, by naming the fewest that the new download may have (docs/pipeline.md).
"""

import logging
from collections.abc import Callable
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from data.batch_runner import BatchRunner, NothingToRun, Pair
from data.models import League, Season
from football import gates, heartbeat, notify, stages
from football.comparison import Accept

logger = logging.getLogger(__name__)

NOTHING_TO_RUN = "No League or Season to refresh. Add them in Admin."
ACCEPT_ONE_EACH = (
    "To accept a smaller download, type both the league and the season: "
    "make pipeline LEAGUE=357 SEASON=2026 ACCEPT_GAMES=171"
)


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
        parser.add_argument(
            "--accept-games",
            type=int,
            metavar="N",
            help="Accept a smaller download with at least N games. Needs one --league and one --season.",
        )
        parser.add_argument(
            "--accept-results",
            type=int,
            metavar="N",
            help="With --accept-games, if results have gone: at least N games with a result.",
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

    def _accept(self, options: dict[str, Any]) -> Accept | None:
        """The numbers that the owner accepts, or None. Raises CommandError before anything runs."""
        games, results = options.get("accept_games"), options.get("accept_results")
        if games is None and results is None:
            return None
        if games is None:
            raise CommandError("To accept a smaller download, type the number of games too: ACCEPT_GAMES=171")
        if games < 1 or (results is not None and results < 0):
            raise CommandError("ACCEPT_GAMES must be 1 or more, and ACCEPT_RESULTS 0 or more.")
        for flag in ("--from-storage", "--check-only", "--scheduled"):
            if options.get(flag[2:].replace("-", "_")):
                raise CommandError(f"Accepting a smaller download can't be used with {flag}.")
        leagues, seasons = options.get("leagues") or [], options.get("seasons") or []
        if options.get("all_seasons") or len(leagues) != 1 or len(seasons) != 1:
            raise CommandError(ACCEPT_ONE_EACH)
        return Accept(games, results)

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
        self._accept(options)  # a mistyped command ends here, and never tells Uptime Kuma that the nightly run failed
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
        runner, find_pairs = self.prepare(options)
        try:
            return runner.run(find_pairs)
        except NothingToRun:
            if options.get("scheduled"):  # it has nothing to do: that is a broken setup, not a quiet night
                raise CommandError(NOTHING_TO_RUN) from None
            self.stdout.write(self.style.WARNING(NOTHING_TO_RUN))
            return NOTHING_TO_RUN

    def prepare(self, options: dict[str, Any]) -> tuple[BatchRunner, Callable[[], list[Pair]]]:
        """The runner for these options, and what finds its league-seasons. Dagster's nightly run uses it too."""
        scheduled = options.get("scheduled", False)
        accept = self._accept(options)
        if accept:
            logger.info(
                "Accepting a smaller download of league=%s season=%s: at least %s games%s",
                options["leagues"][0],
                options["seasons"][0],
                accept.games,
                "" if accept.results is None else f", {accept.results} with a result",
            )
        runner = BatchRunner(
            stdout=self.stdout,
            style=self.style,
            name="Pipeline",
            trigger=options.get("source", "mgmt_cmd_run_football_pipeline"),
            stage_source=stages.Source.RAW if options.get("from_storage") else stages.Source.API,
            check_only=options.get("check_only", False),
            accept=accept,
            nightly=scheduled,
            verbosity=options.get("verbosity", 1),
            before_publish=self._prune_raw,
            closing_note=(lambda: str(self._freshness())) if scheduled else None,
        )
        return runner, lambda: self._pairs(options)
