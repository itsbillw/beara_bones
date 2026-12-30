"""
Off-site copies of the backups, and a restore test that proves the newest one loads.

``copy_offsite`` (``manage.py offsite_backup``, nightly) copies ``backups/*.sql.gz`` and the object
store's football bucket (the raw pulls and the clubs' badges) to an rclone remote: ``BACKUP_REMOTE``,
such as ``offsite:beara``, defined in the deploy user's rclone.conf (B2, R2, another machine; wrap it
in an rclone ``crypt`` remote so the copy is encrypted). It only ever copies, never syncs: a bucket
wiped by mistake can't wipe its backup. A file that changes is kept, before it is replaced, under
``replaced/<UTC time>/``. Dumps older than the retention period are pruned, and so are replaced files
replaced longer ago than that (by the folder's time: a replaced file keeps its old modification time).

The object store is reached as an rclone remote named ``bearastore``, configured by environment
variables from the ``S3_*`` settings, so its keys never appear on a command line.

``restore_latest`` (``manage.py restore_test``, twice a month) fetches the newest dump from the remote,
checks that it was not cut short, loads it with ``psql`` into a scratch database (``RESTORE_TEST_DB_NAME``,
created once by an admin, owned by the app's database user and marked with the comment ``SCRATCH_MARKER``),
checks that every table is there with users and a publish in it, and empties the scratch database again,
whether or not the check passed.
"""

import gzip
import os
import re
import shutil
import subprocess
import tempfile
import zlib
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import psycopg
from django.apps import apps
from psycopg import sql

from football import object_store

from .backup import _passfile

STORE = "bearastore"
RETENTION_DAYS = 90
MAX_DUMP_AGE = timedelta(hours=36)
STAMP_FORMAT = "%Y%m%dT%H%M%SZ"
SCRATCH_MARKER = "beara restore test scratch"  # the scratch database's comment; any other database is refused
DUMP_END = "PostgreSQL database dump complete"  # pg_dump writes this last, so a dump without it was cut short
DIRECTORY_NOT_FOUND = 3  # rclone's exit code when the path doesn't exist yet
_DUMP_NAME = re.compile(r"^.+-(\d{8}T\d{6}Z)\.sql\.gz$")


class OffsiteFailed(RuntimeError):
    """The off-site copy or the restore test failed; the message says where."""


def _rclone() -> str:
    found = shutil.which("rclone")
    if not found:
        raise OffsiteFailed("rclone not found: apt install rclone")
    return found


def store_env() -> dict[str, str]:
    """rclone's configuration for the object store, as RCLONE_CONFIG_<REMOTE>_* variables.

    A box in docs/deployment.md uses it too ("Restoring from off-site").
    """
    try:
        conn = object_store.connection_settings()
    except object_store.ObjectStoreNotConfigured as exc:
        raise OffsiteFailed(str(exc)) from exc
    prefix = f"RCLONE_CONFIG_{STORE.upper()}_"
    return {
        prefix + "TYPE": "s3",
        prefix + "PROVIDER": "Other",
        prefix + "ENDPOINT": f"{'https' if conn['secure'] else 'http'}://{conn['endpoint']}",
        prefix + "ACCESS_KEY_ID": conn["access_key"],
        prefix + "SECRET_ACCESS_KEY": conn["secret_key"],
        prefix + "REGION": conn["region"] or "",
        prefix + "FORCE_PATH_STYLE": "true",
    }


def _run(argv: Sequence[str], env: Mapping[str, str] | None = None, ok: tuple[int, ...] = (0,)) -> str:
    try:
        result = subprocess.run(
            list(argv), env=dict(env) if env is not None else None, capture_output=True, text=True, check=False
        )
    except OSError as exc:
        raise OffsiteFailed(f"could not run {Path(argv[0]).name}: {exc}") from exc
    if result.returncode not in ok:
        message = (result.stderr or result.stdout).strip()[-500:]
        raise OffsiteFailed(f"{Path(argv[0]).name} {argv[1]} exited with {result.returncode}: {message}")
    return result.stdout


def copy_offsite(
    remote: str,
    backups_dir: Path,
    *,
    now: datetime | None = None,
    retention_days: int = RETENTION_DAYS,
) -> str:
    """Copy the dumps and the football bucket to the remote and prune what is past retention; a summary."""
    rclone = _rclone()
    env = {**os.environ, **store_env()}
    remote = remote.rstrip("/")
    stamp = (now or datetime.now(UTC)).strftime(STAMP_FORMAT)
    bucket = object_store.football_bucket()

    _run([rclone, "copy", str(backups_dir), f"{remote}/db", "--include", "*.sql.gz"], env)
    _run(
        [
            rclone,
            "copy",
            f"{STORE}:{bucket}",
            f"{remote}/{bucket}",
            "--backup-dir",
            f"{remote}/replaced/{stamp}/{bucket}",
        ],
        env,
    )
    age = f"{retention_days}d"
    prune_ok = (0, DIRECTORY_NOT_FOUND)
    _run([rclone, "delete", f"{remote}/db", "--min-age", age, "--include", "*.sql.gz"], env, ok=prune_ok)
    # Replaced files keep their old modification times, so they are pruned by the time in their folder's
    # name (when they were replaced), never by file age.
    cutoff = (now or datetime.now(UTC)) - timedelta(days=retention_days)
    listing = _run([rclone, "lsf", f"{remote}/replaced", "--dirs-only"], env, ok=prune_ok)
    for entry in listing.split():
        folder = entry.rstrip("/")
        try:
            replaced_at = datetime.strptime(folder, STAMP_FORMAT).replace(tzinfo=UTC)
        except ValueError:
            continue  # not one of ours: leave it
        if replaced_at < cutoff:
            _run([rclone, "purge", f"{remote}/replaced/{folder}"], env)
    return f"copied the dumps and the {bucket} bucket to {remote}"


def _conninfo(db: Mapping[str, Any], name: str) -> str:
    return str(
        psycopg.conninfo.make_conninfo(
            host=db.get("HOST") or None,
            port=db.get("PORT") or None,
            user=db.get("USER") or None,
            password=db.get("PASSWORD") or None,
            dbname=name,
        )
    )


def _empty(conninfo: str) -> None:
    """Drop every schema in the scratch database and recreate an empty public. Refuses a database whose
    comment isn't SCRATCH_MARKER, so a mistyped name can't empty another database."""
    with psycopg.connect(conninfo, autocommit=True) as conn:
        row = conn.execute(
            "SELECT shobj_description(oid, 'pg_database') FROM pg_database WHERE datname = current_database()"
        ).fetchone()
        if not row or row[0] != SCRATCH_MARKER:
            raise OffsiteFailed(
                "the scratch database isn't marked as one "
                f"(its comment must be '{SCRATCH_MARKER}'), so it was left alone"
            )
        schemas = [
            row[0]
            for row in conn.execute(
                "SELECT nspname FROM pg_namespace WHERE nspname NOT LIKE 'pg\\_%' AND nspname <> 'information_schema'"
            )
        ]
        for schema in schemas:
            conn.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))
        conn.execute("CREATE SCHEMA public")


def _newest_dump(rclone: str, remote: str, now: datetime, max_age: timedelta) -> tuple[str, datetime]:
    names = _run([rclone, "lsf", f"{remote}/db", "--files-only", "--include", "*.sql.gz"]).split()
    dated = []
    for name in names:
        found = _DUMP_NAME.match(name)
        if found:
            dated.append((datetime.strptime(found.group(1), STAMP_FORMAT).replace(tzinfo=UTC), name))
    if not dated:
        raise OffsiteFailed(f"no dumps found in {remote}/db")
    when, name = max(dated)
    if now - when > max_age:
        raise OffsiteFailed(f"the newest dump, {name}, is {(now - when).days} days old")
    return name, when


def _check(conninfo: str) -> tuple[int, int, int]:
    """(tables, users, publishes) in the restored database; raises if a table is missing or empty of both."""
    tables = sorted(
        {
            model._meta.db_table
            for model in apps.get_models(include_auto_created=True)
            if model._meta.managed and not model._meta.proxy
        }
    )
    with psycopg.connect(conninfo) as conn:
        for table in tables:
            try:
                conn.execute(sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(table)))
            except psycopg.Error as exc:
                raise OffsiteFailed(f"the restored database has no {table} table: {exc}") from exc
        users = conn.execute("SELECT count(*) FROM auth_user").fetchone()
        try:
            publishes = conn.execute("SELECT count(*) FROM serving.publish_log").fetchone()
        except psycopg.Error as exc:
            raise OffsiteFailed(f"the restored database has no serving.publish_log: {exc}") from exc
    n_users, n_publishes = (users or (0,))[0], (publishes or (0,))[0]
    if not n_users or not n_publishes:
        raise OffsiteFailed(f"the restored database is missing data: {n_users} users, {n_publishes} publishes")
    return len(tables), n_users, n_publishes


def restore_latest(
    remote: str,
    live_db: Mapping[str, Any],
    scratch_name: str,
    *,
    now: datetime | None = None,
    max_age: timedelta = MAX_DUMP_AGE,
) -> str:
    """Load the newest off-site dump into the scratch database and check it; a summary."""
    if scratch_name == live_db["NAME"]:
        raise OffsiteFailed(f"refusing to restore into the live database ({scratch_name})")
    psql = shutil.which("psql")
    if not psql:
        raise OffsiteFailed("psql not found: install the Postgres client (apt install postgresql-client-17)")
    rclone = _rclone()
    remote = remote.rstrip("/")
    now = now or datetime.now(UTC)
    name, when = _newest_dump(rclone, remote, now, max_age)
    scratch = _conninfo(live_db, scratch_name)
    scratch_db = {**live_db, "NAME": scratch_name}

    with tempfile.TemporaryDirectory(prefix="restore-test-") as tmp:
        dump = Path(tmp) / name
        _run([rclone, "copyto", f"{remote}/db/{name}", str(dump)])
        plain = Path(tmp) / "dump.sql"
        try:
            with gzip.open(dump, "rb") as src, plain.open("wb") as dst:
                shutil.copyfileobj(src, dst)
        except (OSError, EOFError, zlib.error) as exc:
            raise OffsiteFailed(f"could not read {name}: {exc}") from exc
        # A file can be sound, and load without an error, with the end of the dump missing.
        with plain.open("rb") as tail:
            tail.seek(max(0, plain.stat().st_size - 2000))
            if DUMP_END.encode() not in tail.read():
                raise OffsiteFailed(f"{name} is cut short: it doesn't end with '{DUMP_END}'")
        try:
            _empty(scratch)
        except psycopg.Error as exc:
            raise OffsiteFailed(
                f"could not use the scratch database {scratch_name}: {exc}. Create it once with "
                f"sudo -u postgres createdb -O {live_db.get('USER') or '<db user>'} {scratch_name} "
                f'"{SCRATCH_MARKER}"'
            ) from exc
        passfile = _passfile(scratch_db)
        try:
            _run(
                [
                    psql,
                    "--no-password",
                    "--quiet",
                    "--no-psqlrc",
                    "-v",
                    "ON_ERROR_STOP=1",
                    "-v",
                    "VERBOSITY=terse",  # or an error quotes the row that it is about
                    "--single-transaction",
                    *(["--host", str(live_db["HOST"])] if live_db.get("HOST") else []),
                    *(["--port", str(live_db["PORT"])] if live_db.get("PORT") else []),
                    *(["--username", str(live_db["USER"])] if live_db.get("USER") else []),
                    "--dbname",
                    scratch_name,
                    "--file",
                    str(plain),
                ],
                {**os.environ, "PGPASSFILE": str(passfile)},
            )
            tables, users, publishes = _check(scratch)
        except psycopg.Error as exc:
            raise OffsiteFailed(f"could not check the restored database: {exc}") from exc
        finally:
            passfile.unlink(missing_ok=True)
            try:
                _empty(scratch)
                cleanup_error = None
            except psycopg.Error as exc:  # reported below, unless an earlier failure is already on its way
                cleanup_error = exc
        if cleanup_error is not None:
            raise OffsiteFailed(f"could not empty the scratch database {scratch_name}: {cleanup_error}")
    hours = (now - when).total_seconds() / 3600
    return f"restored {name} ({hours:.0f}h old): {tables} tables, {users} users, {publishes} publishes"
