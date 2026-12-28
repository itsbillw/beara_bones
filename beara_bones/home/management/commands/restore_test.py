"""Restore the newest off-site dump into a scratch database and check it. See home.offsite."""

from datetime import timedelta
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import connections

from football.heartbeat import push
from football.notify import notify
from home.offsite import MAX_DUMP_AGE, OffsiteFailed, restore_latest


class Command(BaseCommand):
    help = "Load the newest dump from BACKUP_REMOTE into RESTORE_TEST_DB_NAME, check it, then empty it"

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--remote", default=None, help="rclone remote path (default: BACKUP_REMOTE).")
        parser.add_argument("--db", default=None, help="Scratch database (default: RESTORE_TEST_DB_NAME).")
        parser.add_argument(
            "--max-age-hours",
            type=float,
            default=MAX_DUMP_AGE.total_seconds() / 3600,
            help="Fail if the newest dump is older than this (default: 36).",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        live = connections["default"].settings_dict
        remote = options["remote"] or getattr(settings, "BACKUP_REMOTE", "")
        scratch = options["db"] or getattr(settings, "RESTORE_TEST_DB_NAME", "") or f"{live['NAME']}_restore_test"
        try:
            if not remote:
                raise OffsiteFailed("set BACKUP_REMOTE (an rclone remote path, e.g. offsite:beara) in .env")
            summary = restore_latest(remote, live, scratch, max_age=timedelta(hours=options["max_age_hours"]))
        except OffsiteFailed as exc:
            push("down", f"restore test failed: {exc}", url_env="RESTORE_TEST_PUSH_URL")
            notify(f"Restore test failed: {exc}")
            raise CommandError(str(exc)) from exc
        except Exception as exc:  # anything unexpected must still page someone
            push("down", f"restore test crashed: {exc!r}", url_env="RESTORE_TEST_PUSH_URL")
            notify(f"Restore test crashed: {exc!r}")
            raise
        push("up", summary, url_env="RESTORE_TEST_PUSH_URL")
        self.stdout.write(self.style.SUCCESS(summary.capitalize()))
