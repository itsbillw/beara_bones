"""
Back up the MariaDB database to a gzipped SQL dump (``manage.py backup_db``).

``make deploy`` runs it before ``migrate``. The password goes to ``mariadb-dump`` in a
temporary defaults file only this user can read, never on the command line, where any
user could see it in the process list. Dumps are private (0600) and only the newest
``keep`` are kept.

Restore one with: ``gunzip -c backups/<file>.sql.gz | mariadb <database>``.
"""

from __future__ import annotations

import gzip
import os
import shutil
import subprocess  # nosec B404
import tempfile
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

MYSQL_ENGINE = "django.db.backends.mysql"


class BackupFailed(RuntimeError):
    """The dump could not be made; nothing was written."""


def _option(value: Any) -> str:
    """A value quoted for a MySQL option file, which would otherwise read '#' as a comment."""
    return '"' + str(value).replace("\\", "\\\\").replace('"', '\\"') + '"'


def _defaults_file(db: Mapping[str, Any]) -> Path:
    lines = ["[client]"]
    for key, option in (("USER", "user"), ("PASSWORD", "password"), ("HOST", "host"), ("PORT", "port")):
        if db.get(key):
            lines.append(f"{option}={_option(db[key])}")
    fd, name = tempfile.mkstemp(prefix="backup-", suffix=".cnf")  # mode 0600
    with os.fdopen(fd, "w") as f:
        f.write("\n".join(lines) + "\n")
    return Path(name)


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
    if db.get("ENGINE") != MYSQL_ENGINE:
        raise BackupFailed(f"backup_db only backs up MariaDB/MySQL, not {db.get('ENGINE')}")
    dump = shutil.which("mariadb-dump") or shutil.which("mysqldump")
    if not dump:
        raise BackupFailed("mariadb-dump not found: install the MariaDB client (apt install mariadb-client)")

    dest_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    name = str(db["NAME"])
    stamp = (now or datetime.now(UTC)).strftime("%Y%m%dT%H%M%SZ")
    final = dest_dir / f"{name}-{stamp}.sql.gz"
    partial = final.with_name(final.name + ".partial")
    defaults = _defaults_file(db)
    try:
        with tempfile.TemporaryFile() as errors:
            with (
                os.fdopen(os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as raw,
                gzip.GzipFile(fileobj=raw, mode="wb") as out,
            ):
                proc = subprocess.Popen(  # nosec B603
                    [
                        dump,
                        f"--defaults-extra-file={defaults}",  # must come first
                        "--single-transaction",
                        "--quick",
                        "--no-tablespaces",
                        "--default-character-set=utf8mb4",
                        name,
                    ],
                    stdout=subprocess.PIPE,
                    stderr=errors,
                )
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
        defaults.unlink(missing_ok=True)
        partial.unlink(missing_ok=True)
    _prune(dest_dir, name, keep)
    return final
