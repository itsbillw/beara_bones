"""
Django management command: ingest football fixtures from RapidAPI to the object store.

Usage: python manage.py ingest_football [--league 39] [--season 2026]

Season is the API start year (2026 = 2026/27) and defaults to the current season.
"""

from django.core.management.base import BaseCommand

from football.ingest import run_ingest
from football.seasons import DEFAULT_LEAGUE, current_season


class Command(BaseCommand):
    help = "Fetch fixtures from RapidAPI and store raw JSON in the object store"

    def add_arguments(self, parser):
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

    def handle(self, *args, **options):
        league = options["league"]
        season = options["season"]
        try:
            key = run_ingest(league=league, season=season)
            self.stdout.write(self.style.SUCCESS(f"Ingested to object store: {key}"))
        except Exception as e:
            self.stdout.write(self.style.ERROR(str(e)))
            raise SystemExit(1) from e
