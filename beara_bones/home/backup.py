"""
Back up the Postgres database to a gzipped SQL dump (``manage.py backup_db``).

``make deploy`` runs it before ``migrate``, so a backup that fails stops the deploy. The
password goes to ``pg_dump`` through a temporary passfile (``PGPASSFILE``) only this user can
read: it is not passed on the command line or in a new environment variable, where other users
could see it. (The child process still inherits whatever is already in the environment, such as
values loaded from ``.env``.)
``pg_dump`` must be at least as new as the server, or the dump is refused. Dumps are plain
SQL, private (0600), and only the newest ``keep`` are kept.

To restore one, follow "Restore a database backup" in docs/deployment.md. It loads the dump beside the live
database and then swaps the names, so a bad dump can't cost the live one.
"""

import gzip
import os
import re
import shutil
import subprocess
import tempfile
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from django.db import DatabaseError, connections

POSTGRES_ENGINE = "django.db.backends.postgresql"


class BackupFailed(RuntimeError):
    """The dump could not be made; nothing was written."""


def _passfile_field(value: Any) -> str:
    """A passfile field, where ':' and '\\' must be escaped with a backslash."""
    return str(value).replace("\\", "\\\\").replace(":", "\\:")


def _passfile(db: Mapping[str, Any]) -> Path:
    fields = (db.get("HOST") or "*", db.get("PORT") or "*", db["NAME"], db.get("USER") or "*", db.get("PASSWORD", ""))
    fd, name = tempfile.mkstemp(prefix="backup-", suffix=".pgpass")  # mode 0600
    try:
        with os.fdopen(fd, "w") as f:
            f.write(":".join(_passfile_field(v) for v in fields) + "\n")
    except BaseException:
        Path(name).unlink(missing_ok=True)
        raise
    return Path(name)


def _server_version_num() -> int:
    """The server's version number, read from the default connection (the one ``backup_db`` backs up)."""
    with connections["default"].cursor() as cursor:
        cursor.execute("SHOW server_version_num")
        return int(cursor.fetchone()[0])


def _client_major(dump: str) -> tuple[int, str]:
    """The major version of ``pg_dump``, and the version line it printed."""
    try:
        result = subprocess.run([dump, "--version"], capture_output=True, text=True, check=False)
    except OSError as exc:
        raise BackupFailed(f"could not run {dump}: {exc}") from exc
    line = result.stdout.strip()
    found = re.search(r"\)\s*(\d+)", line)
    if result.returncode != 0 or not found:
        raise BackupFailed(f"could not read the version of {dump}: {line or result.stderr.strip()}")
    return int(found.group(1)), line


def _prune(dest_dir: Path, name: str, keep: int) -> None:
    dumps = sorted(dest_dir.glob(f"{name}-*.sql.gz"))
    for old in dumps[: max(len(dumps) - keep, 0)]:
        old.unlink()


def backup_database(
    db: Mapping[str, Any],
    dest_dir: Path,
    *,
    keep: int = 10,
    now: datetime | None = None,
) -> Path:
    """Dump the database described by a Django DATABASES entry; return the new file."""
    if db.get("ENGINE") != POSTGRES_ENGINE:
        raise BackupFailed(f"backup_db only backs up Postgres, not {db.get('ENGINE')}")
    dump = shutil.which("pg_dump")
    if not dump:
        raise BackupFailed("pg_dump not found: install the Postgres client (apt install postgresql-client-17)")
    client, version_line = _client_major(dump)
    try:
        server = _server_version_num() // 10000
    except DatabaseError as exc:
        raise BackupFailed(f"could not read the Postgres server version: {exc}") from exc
    if client < server:
        raise BackupFailed(
            f"pg_dump is older than the server ({version_line}, server is Postgres {server}): "
            "install postgresql-client-17 from the PGDG repository"
        )

    try:
        dest_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    except OSError as exc:
        raise BackupFailed(f"could not create {dest_dir}: {exc}") from exc
    name = str(db["NAME"])
    stamp = (now or datetime.now(UTC)).strftime("%Y%m%dT%H%M%SZ")
    final = dest_dir / f"{name}-{stamp}.sql.gz"
    partial = final.with_name(final.name + ".partial")
    passfile = _passfile(db)
    try:
        with tempfile.TemporaryFile() as errors:
            with (
                os.fdopen(os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as raw,
                gzip.GzipFile(fileobj=raw, mode="wb") as out,
            ):
                try:
                    proc = subprocess.Popen(
                        [
                            dump,
                            "--no-password",
                            *(["--host", str(db["HOST"])] if db.get("HOST") else []),
                            *(["--port", str(db["PORT"])] if db.get("PORT") else []),
                            *(["--username", str(db["USER"])] if db.get("USER") else []),
                            name,
                        ],
                        env={**os.environ, "PGPASSFILE": str(passfile)},
                        stdout=subprocess.PIPE,
                        stderr=errors,
                    )
                except OSError as exc:
                    raise BackupFailed(f"could not run {dump}: {exc}") from exc
                assert proc.stdout is not None
                try:
                    shutil.copyfileobj(proc.stdout, out)
                except BaseException:
                    proc.kill()  # don't leave it blocked on a full pipe
                    proc.wait()
                    raise
                code = proc.wait()
            if code != 0:
                errors.seek(0)
                message = errors.read().decode(errors="replace").strip()
                raise BackupFailed(f"{Path(dump).name} exited with {code}: {message}")
        os.replace(partial, final)
    finally:
        passfile.unlink(missing_ok=True)
        partial.unlink(missing_ok=True)
    _prune(dest_dir, name, keep)
    return final
