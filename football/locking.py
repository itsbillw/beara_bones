"""
The football pipeline lock: only one run at a time.

The lock is an ``flock`` on ``data/football/.refresh.lock``. The kernel drops it
when the holding process exits for any reason (finished, crashed, killed,
rebooted), so a dead run never leaves the pipeline locked. The file itself
stays on disk between runs and must not be deleted: its presence means nothing.
Deleting it while a run holds the lock would let a second run lock a new file.

While a run holds the lock, the file carries JSON about it (pid, start time,
batch size) for the status panel; read it with ``lock_info``.

The ``PIPELINE_LOCK_FILE`` environment variable moves the lock elsewhere. The test
suites set it, so tests never take the lock a real run in the same checkout uses.
Every process that runs or watches the pipeline must agree on it.
"""

from __future__ import annotations

import fcntl
import json
import os
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

# Repo root = parent of football/
REPO_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = REPO_ROOT / "data" / "football"
DEFAULT_LOCK_FILE = DATA_DIR / ".refresh.lock"
LOCK_FILE_ENV = "PIPELINE_LOCK_FILE"

_POLL_SECONDS = 0.05


class PipelineLocked(RuntimeError):
    """Another pipeline run holds the lock."""


def get_pipeline_lock_file() -> Path:
    """Return the lock file path: ``$PIPELINE_LOCK_FILE`` if set, else ``DEFAULT_LOCK_FILE``."""
    override = os.environ.get(LOCK_FILE_ENV)
    return Path(override) if override else DEFAULT_LOCK_FILE


class PipelineLock:
    """
    Exclusive lock for one pipeline run.

    Use ``acquire()``/``release()``, or ``with PipelineLock() as lock:``, which
    raises ``PipelineLocked`` if another run holds it. Waits up to ``wait``
    seconds for a holder to finish before giving up.
    """

    def __init__(self, path: Path | None = None, wait: float = 0.0) -> None:
        self.path = path or get_pipeline_lock_file()
        self.wait = wait
        self._fd: int | None = None
        self._info: dict[str, Any] = {}

    @property
    def held(self) -> bool:
        return self._fd is not None

    def acquire(self, wait: float | None = None) -> bool:
        """Take the lock; return False if another run still holds it after ``wait`` seconds."""
        if self._fd is not None:
            return True
        deadline = time.monotonic() + (self.wait if wait is None else wait)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(self.path, os.O_RDWR | os.O_CREAT, 0o644)
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    os.close(fd)
                    return False
                time.sleep(_POLL_SECONDS)
        self._fd = fd
        self._info = {}
        self.update_info(pid=os.getpid(), started_at=datetime.now(UTC).isoformat())
        return True

    def update_info(self, **info: Any) -> None:
        """Merge ``info`` into the JSON this run publishes in the lock file."""
        if self._fd is None:
            raise RuntimeError("update_info() needs the lock to be held")
        self._info.update(info)
        data = json.dumps(self._info).encode()
        os.ftruncate(self._fd, 0)
        os.pwrite(self._fd, data, 0)

    def release(self) -> None:
        """Drop the lock. The file stays: see the module docstring."""
        if self._fd is None:
            return
        fd, self._fd = self._fd, None
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)

    def __enter__(self) -> PipelineLock:
        if not self.acquire():
            raise PipelineLocked(f"Another pipeline run holds {self.path}")
        return self

    def __exit__(self, *exc: object) -> None:
        self.release()


def lock_info(path: Path | None = None) -> dict[str, Any] | None:
    """
    Describe the run holding the lock, or return None if no run holds it.

    The dict is what the holder wrote (``pid``, ``started_at`` and anything
    passed to ``update_info``); it is empty if the file could not be parsed.
    """
    path = path or get_pipeline_lock_file()
    try:
        fd = os.open(path, os.O_RDONLY)
    except FileNotFoundError:
        return None
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError:
            pass
        else:
            fcntl.flock(fd, fcntl.LOCK_UN)
            return None
        raw = os.pread(fd, 64 * 1024, 0)
    finally:
        os.close(fd)
    try:
        info = json.loads(raw)
    except ValueError:
        return {}
    return info if isinstance(info, dict) else {}


def is_locked(path: Path | None = None) -> bool:
    """True while a pipeline run holds the lock."""
    return lock_info(path) is not None
