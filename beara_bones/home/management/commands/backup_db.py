"""Back up the database to backups/ (gzipped SQL), keeping the newest few. See home.backup."""

from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import connections

from home.backup import BackupFailed, backup_database


class Command(BaseCommand):
    help = "Dump the Postgres database to backups/<name>-<UTC time>.sql.gz and prune old dumps"

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "--dir",
            default=str(Path(settings.BASE_DIR).parent / "backups"),
            help="Directory for the dumps (default: backups/ in the repo root).",
        )
        parser.add_argument("--keep", type=int, default=10, help="How many dumps to keep (default: 10).")

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            path = backup_database(connections["default"].settings_dict, Path(options["dir"]), keep=options["keep"])
        except BackupFailed as exc:
            raise CommandError(str(exc)) from exc
        size_kib = path.stat().st_size / 1024
        self.stdout.write(self.style.SUCCESS(f"Backed up the database to {path} ({size_kib:,.0f} KiB)"))
