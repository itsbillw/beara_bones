"""Dump the database, then copy the dumps and the football bucket off-site. See home.offsite."""

from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import connections

from football.heartbeat import push
from football.notify import notify
from home.backup import BackupFailed, backup_database
from home.offsite import RETENTION_DAYS, OffsiteFailed, copy_offsite


class Command(BaseCommand):
    help = "Back up the database, then copy backups/ and the football bucket to BACKUP_REMOTE (rclone)"

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "--dir",
            default=str(Path(settings.BASE_DIR).parent / "backups"),
            help="Directory for the dumps (default: backups/ in the repo root).",
        )
        parser.add_argument("--keep", type=int, default=10, help="Local dumps to keep (default: 10).")
        parser.add_argument("--remote", default=None, help="rclone remote path (default: BACKUP_REMOTE).")
        parser.add_argument(
            "--retention-days",
            type=int,
            default=RETENTION_DAYS,
            help=f"Prune off-site dumps and replaced files older than this (default: {RETENTION_DAYS}).",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        remote = options["remote"] or getattr(settings, "BACKUP_REMOTE", "")
        try:
            if not remote:
                raise OffsiteFailed("set BACKUP_REMOTE (an rclone remote path, e.g. offsite:beara) in .env")
            dest = Path(options["dir"])
            backup_database(connections["default"].settings_dict, dest, keep=options["keep"])
            summary = copy_offsite(remote, dest, retention_days=options["retention_days"])
        except (BackupFailed, OffsiteFailed) as exc:
            push("down", f"off-site backup failed: {exc}", url_env="BACKUP_PUSH_URL")
            notify(f"Off-site backup failed: {exc}")
            raise CommandError(str(exc)) from exc
        except Exception as exc:  # anything unexpected must still page someone
            push("down", f"off-site backup crashed: {exc!r}", url_env="BACKUP_PUSH_URL")
            notify(f"Off-site backup crashed: {exc!r}")
            raise
        push("up", summary, url_env="BACKUP_PUSH_URL")
        self.stdout.write(self.style.SUCCESS(summary.capitalize()))
