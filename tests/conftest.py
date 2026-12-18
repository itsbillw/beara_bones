"""Shared pytest fixtures."""

from pathlib import Path

import pytest

from football.locking import LOCK_FILE_ENV


@pytest.fixture(autouse=True)
def _pipeline_lock_in_tmp(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Give each test its own pipeline lock file, never data/football/.refresh.lock (see football.locking)."""
    path = tmp_path_factory.mktemp("pipeline-lock") / ".refresh.lock"
    monkeypatch.setenv(LOCK_FILE_ENV, str(path))
    return path
