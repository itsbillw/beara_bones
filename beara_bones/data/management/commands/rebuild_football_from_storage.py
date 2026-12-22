"""
Rebuild football data from the object store (no API calls).
For each League×Season, the latest passed raw pull goes through the stage function again:
dlt (skipped if the warehouse already has it), dbt and Soda, and it becomes current; the marts
are published once at the end. A pair with no passed pull is skipped. With --check-only, run the
gates, decide nothing and print the diff against the site.
Prints only failures and (check-only) differences, then a summary; -v 2 prints every league-season.
The run itself is data.batch_runner, shared with run_football_pipeline: only one runs at a time.
"""

from typing import Any

from django.core.management.base import BaseCommand, CommandParser

from data.batch_runner import BatchRunner, NothingToRun
from data.models import League, Season
from football import stages

TRIGGER = "mgmt_cmd_rebuild"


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

    def _pairs(self) -> list[tuple[int, int]]:
        years = list(Season.objects.values_list("api_year", flat=True))
        return [(league, year) for league in League.objects.values_list("id", flat=True) for year in years]

    def handle(self, *args: Any, **options: Any) -> None:
        source = stages.Source.RAW
        runner = BatchRunner(
            stdout=self.stdout,
            style=self.style,
            name="Rebuild",
            trigger=TRIGGER,
            run_source=f"{TRIGGER}_{source.value}",
            stage_source=source,
            check_only=options.get("check_only", False),
            verbosity=options.get("verbosity", 1),
            has_pull=_has_passed_pull,
        )
        try:
            runner.run(self._pairs)
        except NothingToRun:
            self.stdout.write(self.style.WARNING("No League or Season in DB. Add them in Admin."))
