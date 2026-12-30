"""Tests of the home app: backups."""

import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from unittest import mock

from data.models import League
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import connection
from django.test import TestCase, TransactionTestCase, override_settings

_FAKE_DUMP = """#!{python}
import json, os, stat, sys
from pathlib import Path

if sys.argv[1:] == ["--version"]:
    print(os.environ.get("FAKE_PG_DUMP_VERSION", "pg_dump (PostgreSQL) 17.2"))
    sys.exit(0)

passfile = os.environ.get("PGPASSFILE", "")
Path(os.environ["FAKE_DUMP_RECORD"]).write_text(json.dumps({{
    "argv": sys.argv[1:],
    "env": dict(os.environ),
    "passfile": passfile,
    "passfile_mode": stat.S_IMODE(os.stat(passfile).st_mode) if passfile else None,
    "passfile_text": Path(passfile).read_text() if passfile else None,
}}))
code = int(os.environ.get("FAKE_DUMP_EXIT", "0"))
if code:
    sys.stderr.write('FATAL:  password authentication failed for user "beara"\\n')
else:
    sys.stdout.write("-- dump of " + sys.argv[-1] + "\\n")
sys.exit(code)
"""


def _pg_dump_major(path: str) -> int | None:
    out = subprocess.run([path, "--version"], capture_output=True, text=True, check=False).stdout
    found = re.search(r"\)\s*(\d+)", out)
    return int(found.group(1)) if found else None


_FAKE_RCLONE = """#!{python}
import json, os, shutil, sys
from pathlib import Path

args = sys.argv[1:]
with open(os.environ["FAKE_RCLONE_RECORD"], "a") as f:
    env = {{k: v for k, v in os.environ.items() if k.startswith("RCLONE_")}}
    f.write(json.dumps({{"argv": args, "env": env}}) + "\\n")
if os.environ.get("FAKE_RCLONE_FAIL_ON") == args[0]:
    sys.stderr.write("ERROR : Failed to copy: AccessDenied\\n")
    sys.exit(int(os.environ.get("FAKE_RCLONE_FAIL_CODE", "1")))
root = Path(os.environ.get("FAKE_RCLONE_ROOT", "/nonexistent"))

def local(remote_path):
    return root / remote_path.split(":", 1)[1].split("/", 1)[1]

if args[0] == "lsf":
    folder = local(args[1])
    if not folder.is_dir():
        sys.exit(3)
    if "--dirs-only" in args:
        for p in sorted(q for q in folder.iterdir() if q.is_dir()):
            print(p.name + "/")
    else:
        for p in sorted(folder.glob("*.sql.gz")):
            print(p.name)
elif args[0] == "copyto":
    shutil.copyfile(local(args[1]), args[2])
elif args[0] == "purge":
    shutil.rmtree(local(args[1]))
"""


STORE_ENV = {
    "S3_ENDPOINT": "http://127.0.0.1:3900",
    "S3_ACCESS_KEY": "GKaccess",
    "S3_SECRET_KEY": "store-secret-zq9",  # pragma: allowlist secret
    "S3_REGION": "garage",
    "S3_FOOTBALL_BUCKET": "football",
}


class DatabaseBackupTests(TestCase):
    """home.backup: a gzipped pg_dump that keeps the password off the command line and out of the env."""

    PASSWORD = "p:ss\\zq9"  # pragma: allowlist secret
    DB = {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": "beara",
        "USER": "beara",
        "PASSWORD": PASSWORD,
        "HOST": "127.0.0.1",
        "PORT": "5432",
    }

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.backups = self.tmp / "backups"
        self._original_path = os.environ["PATH"]
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir()
        fake = bin_dir / "pg_dump"
        fake.write_text(_FAKE_DUMP.format(python=sys.executable))
        fake.chmod(0o755)
        self.record = self.tmp / "record.json"
        self.scratch = self.tmp / "scratch"  # where the passfile is made
        self.scratch.mkdir()
        scratch = mock.patch("tempfile.tempdir", str(self.scratch))
        scratch.start()
        self.addCleanup(scratch.stop)
        env = mock.patch.dict(
            os.environ,
            {"PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}", "FAKE_DUMP_RECORD": str(self.record)},
        )
        env.start()
        self.addCleanup(env.stop)

    def _backup(self, **kwargs: Any) -> Path:
        from home.backup import backup_database

        return backup_database(self.DB, self.backups, **kwargs)

    def test_writes_gzipped_dump_with_private_mode(self) -> None:
        import gzip
        import stat

        path = self._backup(now=datetime(2026, 12, 19, 12, 0, tzinfo=UTC))
        self.assertEqual(path, self.backups / "beara-20261219T120000Z.sql.gz")
        self.assertEqual(gzip.decompress(path.read_bytes()).decode(), "-- dump of beara\n")
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(self.backups.stat().st_mode), 0o700)

    def test_password_never_on_command_line_or_env(self) -> None:
        self._backup()
        record = json.loads(self.record.read_text())
        self.assertNotIn(self.PASSWORD, " ".join(record["argv"]))
        self.assertNotIn("zq9", " ".join(record["argv"]))
        self.assertFalse([k for k, v in record["env"].items() if "zq9" in v and k != "PGPASSFILE"])
        self.assertNotIn("PGPASSWORD", record["env"])
        self.assertTrue(record["passfile"])
        self.assertEqual(record["passfile_mode"], 0o600)
        self.assertFalse(Path(record["passfile"]).exists())

    def test_passfile_escapes_colon_and_backslash(self) -> None:
        self._backup()
        record = json.loads(self.record.read_text())
        self.assertEqual(record["passfile_text"], "127.0.0.1:5432:beara:beara:p\\:ss\\\\zq9\n")

    def test_passes_host_port_user_and_dbname(self) -> None:
        self._backup()
        argv = json.loads(self.record.read_text())["argv"]
        for flag, value in (("--host", "127.0.0.1"), ("--port", "5432"), ("--username", "beara")):
            self.assertEqual(argv[argv.index(flag) + 1], value)
        self.assertIn("--no-password", argv)
        self.assertEqual(argv[-1], "beara")

    def test_failed_dump_leaves_nothing(self) -> None:
        from home.backup import BackupFailed

        with mock.patch.dict(os.environ, {"FAKE_DUMP_EXIT": "1"}):
            with self.assertRaisesMessage(BackupFailed, "password authentication failed"):
                self._backup()
        self.assertEqual(list(self.backups.iterdir()), [])
        self.assertFalse(Path(json.loads(self.record.read_text())["passfile"]).exists())
        self.assertEqual(list(self.scratch.iterdir()), [])

    def test_keeps_newest_ten(self) -> None:
        self.backups.mkdir()
        for day in range(1, 13):
            (self.backups / f"beara-202612{day:02d}T000000Z.sql.gz").write_bytes(b"old")
        (self.backups / "notes.txt").write_text("keep me")
        newest = self._backup(now=datetime(2026, 12, 18, tzinfo=UTC))
        names = sorted(p.name for p in self.backups.iterdir())
        self.assertEqual(len(names), 11)  # ten dumps and notes.txt
        self.assertIn(newest.name, names)
        self.assertIn("notes.txt", names)
        self.assertNotIn("beara-20261201T000000Z.sql.gz", names)
        self.assertNotIn("beara-20261203T000000Z.sql.gz", names)
        self.assertIn("beara-20261204T000000Z.sql.gz", names)

    def test_refuses_non_postgres_engine(self) -> None:
        from home.backup import BackupFailed, backup_database

        with self.assertRaisesMessage(BackupFailed, "Postgres"):
            backup_database({"ENGINE": "django.db.backends.oracle", "NAME": "beara"}, self.backups)

    def test_missing_pg_dump(self) -> None:
        from home.backup import BackupFailed

        with mock.patch.dict(os.environ, {"PATH": ""}):
            with self.assertRaisesMessage(BackupFailed, "postgresql-client-17"):
                self._backup()

    def test_refuses_pg_dump_older_than_server(self) -> None:
        from home.backup import BackupFailed

        with (
            mock.patch.dict(os.environ, {"FAKE_PG_DUMP_VERSION": "pg_dump (PostgreSQL) 15.10"}),
            mock.patch("home.backup._server_version_num", return_value=170002),
        ):
            with self.assertRaises(BackupFailed) as caught:
                self._backup()
        self.assertIn("15", str(caught.exception))
        self.assertIn("17", str(caught.exception))
        self.assertFalse(self.record.exists())  # no dump ran
        self.assertFalse(self.backups.exists() and list(self.backups.iterdir()))

    def _assert_failed_cleanly(self) -> None:
        self.assertFalse(self.backups.exists() and list(self.backups.iterdir()))
        self.assertEqual(list(self.scratch.iterdir()), [])  # no passfile left behind

    def test_database_down_is_a_backup_failure(self) -> None:
        from django.db import OperationalError

        from home.backup import BackupFailed

        with mock.patch("home.backup._server_version_num", side_effect=OperationalError("down")):
            with self.assertRaisesMessage(BackupFailed, "down"):
                self._backup()
        self._assert_failed_cleanly()

    def test_pg_dump_that_cannot_run_is_a_backup_failure(self) -> None:
        from home.backup import BackupFailed

        (self.tmp / "bin" / "pg_dump").chmod(0o644)  # no exec bit, so which() skips it...
        with mock.patch("home.backup.shutil.which", return_value=str(self.tmp / "bin" / "pg_dump")):
            with self.assertRaisesMessage(BackupFailed, "could not run"):  # ...but the path is given anyway
                self._backup()
        self._assert_failed_cleanly()

    def test_pg_dump_that_cannot_start_the_dump_is_a_backup_failure(self) -> None:
        from home.backup import BackupFailed

        with mock.patch("home.backup.subprocess.Popen", side_effect=PermissionError("denied")):
            with self.assertRaisesMessage(BackupFailed, "denied"):
                self._backup()
        self._assert_failed_cleanly()

    def test_accepts_pg_dump_newer_than_server(self) -> None:
        with (
            mock.patch.dict(os.environ, {"FAKE_PG_DUMP_VERSION": "pg_dump (PostgreSQL) 18.1"}),
            mock.patch("home.backup._server_version_num", return_value=170002),
        ):
            self.assertTrue(self._backup().exists())

    def test_real_dump_of_test_database(self) -> None:
        import gzip

        real = shutil.which("pg_dump", path=self._original_path)
        if not real:
            raise unittest.SkipTest("pg_dump is not installed")
        with connection.cursor() as cursor:
            server_major = cursor.connection.info.server_version // 10000
        client_major = _pg_dump_major(real)
        if client_major is None or client_major < server_major:
            self.skipTest(f"local pg_dump {client_major} is older than the Postgres {server_major} server")
        from home.backup import backup_database

        with mock.patch.dict(os.environ, {"PATH": self._original_path}):
            path = backup_database(dict(connection.settings_dict), self.backups)
        self.assertIn("CREATE TABLE public.data_league (", gzip.decompress(path.read_bytes()).decode())

    def test_command_reports_a_failed_backup_as_a_command_error(self) -> None:
        from django.core.management import CommandError, call_command

        from home.backup import BackupFailed

        failure = BackupFailed("pg_dump exited with 1: password authentication failed")
        with (
            mock.patch("home.management.commands.backup_db.backup_database", side_effect=failure),
            self.assertRaisesMessage(CommandError, "password authentication failed"),
        ):
            call_command("backup_db", dir=str(self.backups))


class _FakeRcloneMixin:
    """A fake rclone on PATH that records each call (argv and RCLONE_* env) and serves a local "remote"."""

    REMOTE = "offsite:beara"

    def _install_fake_rclone(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir()
        fake = bin_dir / "rclone"
        fake.write_text(_FAKE_RCLONE.format(python=sys.executable))
        fake.chmod(0o755)
        self.record = self.tmp / "rclone.jsonl"
        self.remote_root = self.tmp / "remote"
        (self.remote_root / "db").mkdir(parents=True)
        env = mock.patch.dict(
            os.environ,
            {
                "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
                "FAKE_RCLONE_RECORD": str(self.record),
                "FAKE_RCLONE_ROOT": str(self.remote_root),
            },
        )
        env.start()
        self.addCleanup(env.stop)

    def _calls(self) -> list[dict[str, Any]]:
        if not self.record.exists():
            return []
        return [json.loads(line) for line in self.record.read_text().splitlines()]


class OffsiteBackupTests(_FakeRcloneMixin, TestCase):
    """home.offsite.copy_offsite: dumps and the football bucket to the rclone remote, never deleting a live copy."""

    def setUp(self) -> None:
        self._install_fake_rclone()
        self.backups = self.tmp / "backups"
        self.backups.mkdir()
        (self.backups / "beara-20261221T043000Z.sql.gz").write_bytes(b"dump")
        store = mock.patch.dict(os.environ, STORE_ENV)
        store.start()
        self.addCleanup(store.stop)

    def _copy(self) -> str:
        from home.offsite import copy_offsite

        return copy_offsite(self.REMOTE, self.backups, now=datetime(2026, 12, 21, 4, 30, tzinfo=UTC))

    def test_copies_dumps_then_the_football_bucket_then_prunes_old_dumps(self) -> None:
        self.assertEqual(self._copy(), "copied the dumps and the football bucket to offsite:beara")
        argvs = [c["argv"] for c in self._calls()]
        self.assertEqual(argvs[0][:3], ["copy", str(self.backups), "offsite:beara/db"])
        self.assertIn("*.sql.gz", argvs[0])
        self.assertEqual(argvs[1][:3], ["copy", "bearastore:football", "offsite:beara/football"])
        self.assertEqual(argvs[2][:2], ["delete", "offsite:beara/db"])
        self.assertEqual(argvs[2][argvs[2].index("--min-age") + 1], "90d")
        self.assertEqual(argvs[3][:3], ["lsf", "offsite:beara/replaced", "--dirs-only"])
        self.assertEqual(len(argvs), 4)  # nothing under replaced/ yet, so nothing to purge

    def test_replaced_folders_are_pruned_by_the_date_in_their_name_not_file_age(self) -> None:
        """A replaced file keeps its old modification time; pruning by file age would delete it at once."""
        old = self.remote_root / "replaced" / "20260901T043000Z" / "football"
        recent = self.remote_root / "replaced" / "20261220T043000Z" / "football"
        for folder in (old, recent):
            folder.mkdir(parents=True)
            (folder / "doc.txt").write_text("previous version")
        os.utime(recent / "doc.txt", (0, 0))  # modified in 1970, replaced yesterday
        self._copy()
        self.assertFalse(old.parent.exists())
        self.assertTrue((recent / "doc.txt").exists())
        purges = [c["argv"] for c in self._calls() if c["argv"][0] == "purge"]
        self.assertEqual(purges, [["purge", "offsite:beara/replaced/20260901T043000Z"]])

    def test_never_syncs_so_a_wiped_bucket_cannot_wipe_the_backup(self) -> None:
        self._copy()
        self.assertFalse([c for c in self._calls() if c["argv"][0] in ("sync", "move")])
        deletes = [c["argv"] for c in self._calls() if c["argv"][0] == "delete"]
        self.assertEqual([d[1] for d in deletes], ["offsite:beara/db"])  # only dumps are pruned by age

    def test_replaced_files_are_kept_under_a_dated_folder(self) -> None:
        self._copy()
        football = self._calls()[1]["argv"]
        replaced = football[football.index("--backup-dir") + 1]
        self.assertEqual(replaced, "offsite:beara/replaced/20261221T043000Z/football")

    def test_store_keys_reach_rclone_only_through_its_environment(self) -> None:
        self._copy()
        calls = self._calls()
        self.assertFalse([c for c in calls if any("zq9" in a or "GKaccess" in a for a in c["argv"])])
        env = calls[1]["env"]
        self.assertEqual(env["RCLONE_CONFIG_BEARASTORE_TYPE"], "s3")
        self.assertEqual(env["RCLONE_CONFIG_BEARASTORE_ENDPOINT"], "http://127.0.0.1:3900")
        self.assertEqual(env["RCLONE_CONFIG_BEARASTORE_SECRET_ACCESS_KEY"], STORE_ENV["S3_SECRET_KEY"])
        self.assertEqual(env["RCLONE_CONFIG_BEARASTORE_REGION"], "garage")
        self.assertEqual(env["RCLONE_CONFIG_BEARASTORE_FORCE_PATH_STYLE"], "true")

    def test_a_failed_copy_is_an_offsite_failure_with_rclones_message(self) -> None:
        from home.offsite import OffsiteFailed

        with mock.patch.dict(os.environ, {"FAKE_RCLONE_FAIL_ON": "copy"}):
            with self.assertRaisesMessage(OffsiteFailed, "AccessDenied"):
                self._copy()
        self.assertEqual(len(self._calls()), 1)  # stops at the first failure

    def test_pruning_a_folder_that_does_not_exist_yet_is_fine(self) -> None:
        """rclone exits 3 ("directory not found") when replaced/ doesn't exist yet, as on the first run."""
        with mock.patch.dict(os.environ, {"FAKE_RCLONE_FAIL_ON": "delete", "FAKE_RCLONE_FAIL_CODE": "3"}):
            self._copy()
        self.assertEqual(len(self._calls()), 4)

    def test_missing_rclone(self) -> None:
        from home.offsite import OffsiteFailed

        with mock.patch.dict(os.environ, {"PATH": ""}):
            with self.assertRaisesMessage(OffsiteFailed, "apt install rclone"):
                self._copy()

    def test_an_unconfigured_store_fails_before_copying_anything(self) -> None:
        from home.offsite import OffsiteFailed

        with mock.patch.dict(os.environ, {"S3_ENDPOINT": ""}):
            with self.assertRaisesMessage(OffsiteFailed, "S3_ENDPOINT"):
                self._copy()
        self.assertEqual(self._calls(), [])

    @mock.patch("home.management.commands.offsite_backup.notify")
    @mock.patch("home.management.commands.offsite_backup.push")
    @mock.patch("home.management.commands.offsite_backup.backup_database")
    def test_command_dumps_copies_and_pushes_up(self, dump: Any, push: Any, notify: Any) -> None:
        dump.return_value = self.backups / "beara-20261221T043000Z.sql.gz"
        out = io.StringIO()
        with override_settings(BACKUP_REMOTE=self.REMOTE):
            call_command("offsite_backup", dir=str(self.backups), stdout=out)
        dump.assert_called_once()
        self.assertEqual(push.call_args.args[0], "up")
        self.assertEqual(push.call_args.kwargs["url_env"], "BACKUP_PUSH_URL")
        notify.assert_not_called()
        self.assertIn("offsite:beara", out.getvalue())

    @mock.patch("home.management.commands.offsite_backup.notify")
    @mock.patch("home.management.commands.offsite_backup.push")
    @mock.patch("home.management.commands.offsite_backup.backup_database")
    def test_command_failure_pushes_down_alerts_and_errors(self, dump: Any, push: Any, notify: Any) -> None:
        from django.core.management import CommandError

        dump.return_value = self.backups / "beara-20261221T043000Z.sql.gz"
        with (
            override_settings(BACKUP_REMOTE=self.REMOTE),
            mock.patch.dict(os.environ, {"FAKE_RCLONE_FAIL_ON": "copy"}),
            self.assertRaisesMessage(CommandError, "AccessDenied"),
        ):
            call_command("offsite_backup", dir=str(self.backups), stdout=io.StringIO())
        self.assertEqual(push.call_args.args[0], "down")
        self.assertIn("AccessDenied", notify.call_args.args[0])

    @mock.patch("home.management.commands.offsite_backup.notify")
    @mock.patch("home.management.commands.offsite_backup.push")
    @mock.patch("home.management.commands.offsite_backup.backup_database", side_effect=MemoryError("boom"))
    def test_command_alerts_on_an_unexpected_error_too(self, _dump: Any, push: Any, notify: Any) -> None:
        with override_settings(BACKUP_REMOTE=self.REMOTE), self.assertRaises(MemoryError):
            call_command("offsite_backup", dir=str(self.backups), stdout=io.StringIO())
        self.assertEqual(push.call_args.args[0], "down")
        self.assertIn("boom", notify.call_args.args[0])

    @mock.patch("home.management.commands.offsite_backup.notify")
    @mock.patch("home.management.commands.offsite_backup.push")
    def test_command_needs_a_remote(self, push: Any, notify: Any) -> None:
        from django.core.management import CommandError

        with override_settings(BACKUP_REMOTE=""), self.assertRaisesMessage(CommandError, "BACKUP_REMOTE"):
            call_command("offsite_backup", dir=str(self.backups), stdout=io.StringIO())
        self.assertEqual(push.call_args.args[0], "down")


class RestoreTestTests(_FakeRcloneMixin, TransactionTestCase):
    """home.offsite.restore_latest: the newest off-site dump loads into a scratch database and holds data.

    Real pg_dump and psql against the test server; only rclone is faked."""

    def setUp(self) -> None:
        import psycopg

        self._install_fake_rclone()
        real = shutil.which("pg_dump", path=os.environ["PATH"])
        if real is None or not shutil.which("psql"):
            self.skipTest("the Postgres client tools are not installed")
        assert real is not None
        with connection.cursor() as cursor:
            server_major = cursor.connection.info.server_version // 10000
        client_major = _pg_dump_major(real)
        if client_major is None or client_major < server_major:
            self.skipTest(f"local pg_dump {client_major} is older than the Postgres {server_major} server")
        self.live = dict(connection.settings_dict)
        self.scratch_name = f"{self.live['NAME']}_restore_test"
        self.conninfo = psycopg.conninfo.make_conninfo(
            host=self.live["HOST"] or None,
            port=self.live["PORT"] or None,
            user=self.live["USER"],
            password=self.live["PASSWORD"],
            dbname=self.live["NAME"],
        )
        with psycopg.connect(self.conninfo, autocommit=True) as conn:
            conn.execute(f'DROP DATABASE IF EXISTS "{self.scratch_name}"')
            conn.execute(f'CREATE DATABASE "{self.scratch_name}"')
            conn.execute(f"COMMENT ON DATABASE \"{self.scratch_name}\" IS 'beara restore test scratch'")
        self.addCleanup(self._drop_scratch)
        get_user_model().objects.create_user("bill", "b@example.com", "pw-1")
        League.objects.get_or_create(id=39, defaults={"name": "Premier League", "order": 0})
        # Earlier tests may have published a real serving schema, which later tests read: add one
        # publish_log row and remove it again, and drop the schema only if this test created it.
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT EXISTS (SELECT 1 FROM pg_catalog.pg_class c"
                " JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace"
                " WHERE n.nspname = 'serving' AND c.relname = 'publish_log')"
            )
            existed = cursor.fetchone()[0]
            if not existed:
                cursor.execute("CREATE SCHEMA serving")
                cursor.execute(
                    "CREATE TABLE serving.publish_log (id bigserial PRIMARY KEY, run_id text NOT NULL,"
                    " rows jsonb NOT NULL, seconds double precision NOT NULL)"
                )
            cursor.execute(
                "INSERT INTO serving.publish_log (run_id, rows, seconds) VALUES ('restore-test', '{}', 0) RETURNING id"
            )
            row_id = cursor.fetchone()[0]
            cursor.execute("SELECT count(*) FROM serving.publish_log")
            self.publishes = cursor.fetchone()[0]
        self.addCleanup(self._undo_serving, existed, row_id)

    def _undo_serving(self, existed: bool, row_id: int) -> None:
        with connection.cursor() as cursor:
            if existed:
                cursor.execute("DELETE FROM serving.publish_log WHERE id = %s", [row_id])
            else:
                cursor.execute("DROP SCHEMA serving CASCADE")

    def _drop_scratch(self) -> None:
        import psycopg

        with psycopg.connect(self.conninfo, autocommit=True) as conn:
            conn.execute(f'DROP DATABASE IF EXISTS "{self.scratch_name}" WITH (FORCE)')

    def _dump(self, when: datetime) -> Path:
        from home.backup import backup_database

        return backup_database(self.live, self.remote_root / "db", now=when)

    def _scratch_tables(self) -> list[str]:
        import psycopg

        info = psycopg.conninfo.make_conninfo(self.conninfo, dbname=self.scratch_name)
        with psycopg.connect(info) as conn:
            rows = conn.execute(
                "SELECT table_schema || '.' || table_name FROM information_schema.tables"
                " WHERE table_schema NOT IN ('pg_catalog', 'information_schema')"
            ).fetchall()
        return [r[0] for r in rows]

    def _restore(self, now: datetime, **kwargs: Any) -> str:
        from home.offsite import restore_latest

        return restore_latest(self.REMOTE, self.live, self.scratch_name, now=now, **kwargs)

    def test_the_newest_dump_restores_with_its_data_and_the_scratch_db_is_emptied(self) -> None:
        self._dump(datetime(2026, 12, 19, 4, 30, tzinfo=UTC))
        (self.remote_root / "db" / "beara-20261218T043000Z.sql.gz").write_bytes(b"not a dump")  # older, ignored
        newest = self._dump(datetime(2026, 12, 20, 4, 30, tzinfo=UTC))
        summary = self._restore(datetime(2026, 12, 20, 12, 0, tzinfo=UTC))
        self.assertIn(newest.name, summary)
        self.assertIn("1 users", summary)
        self.assertIn(f"{self.publishes} publishes", summary)
        self.assertEqual(self._scratch_tables(), [])
        self.assertEqual([c["argv"][0] for c in self._calls()], ["lsf", "copyto"])

    def test_a_stale_newest_dump_fails(self) -> None:
        from home.offsite import OffsiteFailed

        self._dump(datetime(2026, 12, 10, 4, 30, tzinfo=UTC))
        with self.assertRaisesMessage(OffsiteFailed, "old"):
            self._restore(datetime(2026, 12, 20, 12, 0, tzinfo=UTC))

    def test_no_dumps_fails(self) -> None:
        from home.offsite import OffsiteFailed

        with self.assertRaisesMessage(OffsiteFailed, "no dumps"):
            self._restore(datetime(2026, 12, 20, 12, 0, tzinfo=UTC))

    def test_a_broken_dump_fails_and_leaves_the_scratch_db_empty(self) -> None:
        import gzip

        from home.offsite import OffsiteFailed

        (self.remote_root / "db" / "beara-20261220T043000Z.sql.gz").write_bytes(
            # It ends as a whole dump does, so that it gets as far as psql.
            gzip.compress(
                b"CREATE TABLE public.half (id int);\nTHIS IS NOT SQL;\n-- PostgreSQL database dump complete\n"
            )
        )
        with self.assertRaisesMessage(OffsiteFailed, "psql"):
            self._restore(datetime(2026, 12, 20, 12, 0, tzinfo=UTC))
        self.assertEqual(self._scratch_tables(), [])

    def test_a_broken_row_is_a_restore_failure_that_does_not_show_the_row(self) -> None:
        """The message goes further than the log, so it may say where the dump is broken, but not what is in it."""
        import gzip

        from home.offsite import OffsiteFailed

        whole = self._dump(datetime(2026, 12, 20, 4, 30, tzinfo=UTC))
        text = gzip.decompress(whole.read_bytes())
        (row,) = [line for line in text.splitlines() if b"\tb@example.com\t" in line]
        whole.write_bytes(gzip.compress(text.replace(row, row + b"\tone-column-too-many")))
        with self.assertRaisesMessage(OffsiteFailed, "psql") as raised:
            self._restore(datetime(2026, 12, 20, 12, 0, tzinfo=UTC))
        message = str(raised.exception)
        self.assertRegex(message, r"dump\.sql:\d+: ERROR: ")
        for value in row.decode().split("\t"):
            if len(value) > 3:  # shorter ones, such as an id, can be in any message
                self.assertNotIn(value, message)

    def test_a_missing_scratch_database_is_a_restore_failure_that_says_how_to_create_it(self) -> None:
        from home.offsite import OffsiteFailed, restore_latest

        self._dump(datetime(2026, 12, 20, 4, 30, tzinfo=UTC))
        self._drop_scratch()
        with self.assertRaisesMessage(OffsiteFailed, "createdb") as raised:
            restore_latest(self.REMOTE, self.live, self.scratch_name, now=datetime(2026, 12, 20, 12, 0, tzinfo=UTC))
        # Without the comment the next run would refuse the database, so the command must set it.
        self.assertIn(f'{self.scratch_name} "beara restore test scratch"', str(raised.exception))

    def test_a_truncated_dump_is_a_restore_failure(self) -> None:
        from home.offsite import OffsiteFailed

        whole = self._dump(datetime(2026, 12, 20, 4, 30, tzinfo=UTC))
        whole.write_bytes(whole.read_bytes()[: len(whole.read_bytes()) // 2])
        with self.assertRaisesMessage(OffsiteFailed, "could not read"):
            self._restore(datetime(2026, 12, 20, 12, 0, tzinfo=UTC))

    def test_a_cut_short_dump_in_a_sound_file_is_a_restore_failure(self) -> None:
        import gzip

        from home.offsite import OffsiteFailed

        whole = self._dump(datetime(2026, 12, 20, 4, 30, tzinfo=UTC))
        text = gzip.decompress(whole.read_bytes())
        end = text.index(b"-- PostgreSQL database dump complete")
        whole.write_bytes(gzip.compress(text[:end]))  # every table and row is there: only the last lines are not
        with self.assertRaisesMessage(OffsiteFailed, "is cut short"):
            self._restore(datetime(2026, 12, 20, 12, 0, tzinfo=UTC))

    def test_a_database_not_marked_as_scratch_is_never_emptied(self) -> None:
        import psycopg

        from home.offsite import OffsiteFailed

        self._dump(datetime(2026, 12, 20, 4, 30, tzinfo=UTC))
        info = psycopg.conninfo.make_conninfo(self.conninfo, dbname=self.scratch_name)
        with psycopg.connect(self.conninfo, autocommit=True) as conn:
            conn.execute(f'COMMENT ON DATABASE "{self.scratch_name}" IS NULL')
        with psycopg.connect(info, autocommit=True) as conn:
            conn.execute("CREATE TABLE precious (id int)")
        with self.assertRaisesMessage(OffsiteFailed, "beara restore test scratch"):
            self._restore(datetime(2026, 12, 20, 12, 0, tzinfo=UTC))
        self.assertEqual(self._scratch_tables(), ["public.precious"])

    def test_refuses_to_restore_over_the_live_database(self) -> None:
        from home.offsite import OffsiteFailed, restore_latest

        with self.assertRaisesMessage(OffsiteFailed, "live database"):
            restore_latest(self.REMOTE, self.live, self.live["NAME"])
        self.assertEqual(self._calls(), [])

    @mock.patch("home.management.commands.restore_test.notify")
    @mock.patch("home.management.commands.restore_test.push")
    @mock.patch("home.management.commands.restore_test.restore_latest", side_effect=MemoryError("boom"))
    def test_command_alerts_on_an_unexpected_error_too(self, _restore: Any, push: Any, notify: Any) -> None:
        with override_settings(BACKUP_REMOTE=self.REMOTE), self.assertRaises(MemoryError):
            call_command("restore_test", stdout=io.StringIO())
        self.assertEqual(push.call_args.args[0], "down")
        self.assertIn("boom", notify.call_args.args[0])

    @mock.patch("home.management.commands.restore_test.notify")
    @mock.patch("home.management.commands.restore_test.push")
    def test_command_pushes_up_on_success_and_down_on_failure(self, push: Any, notify: Any) -> None:
        from django.core.management import CommandError

        with override_settings(BACKUP_REMOTE=self.REMOTE, RESTORE_TEST_DB_NAME=self.scratch_name):
            with self.assertRaisesMessage(CommandError, "no dumps"):
                call_command("restore_test", stdout=io.StringIO())
            self.assertEqual(push.call_args.args[0], "down")
            self.assertEqual(push.call_args.kwargs["url_env"], "RESTORE_TEST_PUSH_URL")
            self.assertIn("no dumps", notify.call_args.args[0])
            self._dump(datetime.now(UTC))
            call_command("restore_test", stdout=io.StringIO())
        self.assertEqual(push.call_args.args[0], "up")
