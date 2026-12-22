"""
Django management command: a diagnostic pull of football fixtures from API-Football.

Usage: python manage.py ingest_football [--league 39] [--season 2026]

Season is the API start year (2026 = 2026/27) and defaults to the current season.
The pull is saved as a new raw pull with no outcome: nothing loads it, and retention
removes it. It takes the pipeline lock, and fails if another run holds it.
"""

from typing import Any

from django.core.management.base import BaseCommand, CommandParser

from football.ingest import run_ingest
from football.seasons import DEFAULT_LEAGUE, current_season


class Command(BaseCommand):
    help = "Fetch fixtures from API-Football and save them as a new raw pull (diagnostic; loads nothing)"

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "--league",
            type=int,
            default=DEFAULT_LEAGUE,
            help=f"League ID (default: {DEFAULT_LEAGUE})",
        )
        parser.add_argument(
            "--season",
            type=int,
            default=None,
            help=f"Season start year (default: current season, {current_season()})",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        league = options["league"]
        season = options["season"]
        try:
            pull_id = run_ingest(league=league, season=season)
            self.stdout.write(self.style.SUCCESS(f"Saved raw pull: {pull_id}"))
        except Exception as e:
            self.stdout.write(self.style.ERROR(str(e)))
            raise SystemExit(1) from e
