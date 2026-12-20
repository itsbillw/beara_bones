"""Shared pytest fixtures."""

import os
import uuid
from collections.abc import Iterator

import pytest

from football.locking import LOCK_FILE_ENV


@pytest.fixture(autouse=True)
def _pipeline_lock_in_tmp(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> None:
    """Give each test its own pipeline lock file, never data/football/.refresh.lock (see football.locking)."""
    monkeypatch.setenv(LOCK_FILE_ENV, str(tmp_path_factory.mktemp("pipeline-lock") / ".refresh.lock"))


@pytest.fixture
def pg_conninfo() -> Iterator[str]:
    """
    A throwaway Postgres database, dropped afterwards. Connects with the DB_* settings Django uses
    (same defaults as beara_bones/settings/base.py); the role needs CREATEDB.
    """
    import psycopg
    from psycopg import sql
    from psycopg.conninfo import make_conninfo

    base = make_conninfo(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=os.getenv("DB_PORT", "5432"),
        user=os.getenv("DB_USER", "beara"),
        password=os.getenv("DB_PASSWORD", "beara"),
    )
    name = f"test_serving_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(make_conninfo(base, dbname=os.getenv("DB_NAME", "beara")), autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    try:
        yield make_conninfo(base, dbname=name)
    finally:
        with psycopg.connect(make_conninfo(base, dbname=os.getenv("DB_NAME", "beara")), autocommit=True) as admin:
            admin.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name)))
