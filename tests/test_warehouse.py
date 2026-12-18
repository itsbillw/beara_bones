"""Tests for the working DuckDB: path settings and staging rows."""

from datetime import UTC, datetime
from pathlib import Path

import duckdb

from football.fixtures_table import COLUMNS
from football.warehouse import REPO_ROOT, duckdb_path, stage_rows


def _row(fixture_id: int) -> dict:
    return {
        "fixture_id": fixture_id,
        "date": datetime(2025, 1, 15, 15, 0, tzinfo=UTC),
        "status_short": "FT",
        "league_id": 39,
        "league_season": 2025,
        "home_team_name": "A",
        "away_team_name": "B",
        "goals_home": 2,
        "goals_away": 1,
    }


def _query(path: Path, sql: str) -> list:
    con = duckdb.connect(str(path))
    try:
        return list(con.execute(sql).fetchall())
    finally:
        con.close()


def test_stage_rows_creates_typed_table(tmp_path):
    path = tmp_path / "f.duckdb"
    stage_rows([_row(1), _row(2)], path)
    described = _query(path, "DESCRIBE main.fixtures")
    # DuckDB reports TIMESTAMPTZ by its long name.
    expected = [(n, t.replace("TIMESTAMPTZ", "TIMESTAMP WITH TIME ZONE")) for n, t in COLUMNS.items()]
    assert [(r[0], r[1]) for r in described] == expected
    assert _query(path, "SELECT count(*) FROM main.fixtures") == [(2,)]


def test_stage_rows_replaces_previous_rows(tmp_path):
    path = tmp_path / "f.duckdb"
    stage_rows([_row(1), _row(2)], path)
    stage_rows([_row(3)], path)
    assert _query(path, "SELECT fixture_id FROM main.fixtures") == [(3,)]


def test_stage_rows_empty_creates_empty_table(tmp_path):
    path = tmp_path / "f.duckdb"
    stage_rows([], path)
    assert _query(path, "SELECT count(*) FROM main.fixtures") == [(0,)]


def test_duckdb_path_env_override(tmp_path, monkeypatch):
    target = tmp_path / "sub" / "x.duckdb"
    monkeypatch.setenv("FOOTBALL_DUCKDB_PATH", str(target))
    assert duckdb_path() == target
    assert target.parent.is_dir()


def test_duckdb_path_relative_to_repo_root(monkeypatch):
    monkeypatch.setenv("FOOTBALL_DUCKDB_PATH", "data/football/other.duckdb")
    assert duckdb_path() == REPO_ROOT / "data/football/other.duckdb"


def test_duckdb_path_default(monkeypatch):
    monkeypatch.delenv("FOOTBALL_DUCKDB_PATH", raising=False)
    assert duckdb_path() == REPO_ROOT / "data/football/football.duckdb"
