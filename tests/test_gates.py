"""Tests for the Soda gate, against real DuckDB and the real contract."""

import os
from datetime import UTC, datetime
from pathlib import Path

import duckdb

from football.gates import GateFailure, run_dbt, run_soda
from football.warehouse import stage_rows


def _row(**overrides) -> dict:
    row = {
        "fixture_id": 1,
        "date": datetime(2025, 1, 15, 15, 0, tzinfo=UTC),
        "status_short": "FT",
        "league_id": 39,
        "league_season": 2025,
        "home_team_name": "A",
        "away_team_name": "B",
        "goals_home": 2,
        "goals_away": 1,
        "halftime_home": 1,
        "halftime_away": 0,
    }
    row.update(overrides)
    return row


def _soda(tmp_path: Path, rows: list[dict], league: int = 39, season: int = 2025) -> list[GateFailure]:
    db = tmp_path / "football.duckdb"
    stage_rows(rows, db)
    return run_soda(db, league, season)


def _checks(failures: list[GateFailure]) -> list[str]:
    return [f.check for f in failures]


def test_gate_failure_str():
    assert str(GateFailure("soda", "a check", "3 rows")) == "soda: a check: 3 rows"


def test_soda_passes_valid_rows(tmp_path):
    assert _soda(tmp_path, [_row(fixture_id=1), _row(fixture_id=2)]) == []


def test_soda_flags_duplicate_fixture_id(tmp_path):
    failures = _soda(tmp_path, [_row(fixture_id=1), _row(fixture_id=1)])
    assert len(failures) == 1
    assert failures[0].tool == "soda"
    assert "unique" in failures[0].check


def test_soda_flags_finished_without_score(tmp_path):
    failures = _soda(tmp_path, [_row(goals_home=None)])
    assert "Finished fixtures have both scores" in _checks(failures)


def test_soda_allows_unplayed_without_score(tmp_path):
    rows = [_row(status_short="NS", goals_home=None, goals_away=None, halftime_home=None, halftime_away=None)]
    assert _soda(tmp_path, rows) == []


def _only(failures: list[GateFailure], check: str) -> None:
    assert _checks(failures) == [check]
    assert failures[0].tool == "soda"


def test_soda_flags_wrong_league(tmp_path):
    _only(_soda(tmp_path, [_row(league_id=140)]), "league_id is the league being loaded")


def test_soda_flags_wrong_season(tmp_path):
    _only(_soda(tmp_path, [_row(league_season=2024)]), "league_season is the season being loaded")


def test_soda_flags_unknown_status(tmp_path):
    _only(_soda(tmp_path, [_row(status_short="XX")]), "status_short is a known API-Football status")


def test_soda_flags_negative_goals(tmp_path):
    _only(_soda(tmp_path, [_row(goals_home=-1, halftime_home=None)]), "goals_home is not negative")


def test_soda_flags_halftime_above_fulltime(tmp_path):
    failures = _soda(tmp_path, [_row(goals_home=1, halftime_home=2)])
    assert "Half-time goals do not exceed full-time" in _checks(failures)


def test_soda_flags_empty_table(tmp_path):
    failures = _soda(tmp_path, [])
    assert "Fixtures table must not be empty" in _checks(failures)


def test_soda_error_is_a_failure(tmp_path):
    db = tmp_path / "empty.duckdb"
    duckdb.connect(str(db)).close()
    failures = run_soda(db, 39, 2025)
    assert [f.check for f in failures] == ["soda error"]
    assert failures[0].tool == "soda"


def test_soda_crash_is_a_failure(tmp_path, monkeypatch):
    import soda_core.contracts

    def boom(**kwargs):
        raise RuntimeError("kaboom")

    monkeypatch.setattr(soda_core.contracts, "verify_contract_locally", boom)
    failures = _soda(tmp_path, [_row()])
    assert _checks(failures) == ["soda error"]
    assert "kaboom" in failures[0].detail


def test_soda_empty_result_is_a_failure(tmp_path, monkeypatch):
    import soda_core.contracts

    class Empty:
        has_errors = False
        is_failed = False
        is_ok = True
        contract_verification_results: list = []

    monkeypatch.setattr(soda_core.contracts, "verify_contract_locally", lambda **kwargs: Empty())
    failures = _soda(tmp_path, [_row()])
    assert _checks(failures) == ["soda error"]
    assert "no contract" in failures[0].detail


# --- dbt gate ---


def _dbt(tmp_path: Path, rows: list[dict] | None) -> list[GateFailure]:
    db = tmp_path / "football.duckdb"
    if rows is not None:
        stage_rows(rows, db)
    return run_dbt(db)


def _snapshot(directory: Path) -> set[Path]:
    return {p for p in directory.rglob("*")}


def test_dbt_passes_valid_rows(tmp_path):
    assert _dbt(tmp_path, [_row(fixture_id=1), _row(fixture_id=2)]) == []


def test_dbt_does_not_depend_on_the_file_name(tmp_path):
    db = tmp_path / "f.duckdb"
    stage_rows([_row(fixture_id=1), _row(fixture_id=2)], db)
    assert run_dbt(db) == []


def test_dbt_flags_duplicate_fixture_id(tmp_path):
    failures = _dbt(tmp_path, [_row(fixture_id=1), _row(fixture_id=1)])
    assert failures
    assert all(f.tool == "dbt" for f in failures)
    assert any("unique" in f.check for f in failures)


def test_dbt_error_is_a_failure(tmp_path):
    failures = _dbt(tmp_path, None)  # no fixtures table at all
    assert failures
    assert all(f.tool == "dbt" for f in failures)


def test_dbt_runs_twice_in_one_process(tmp_path):
    good = [_row(fixture_id=1), _row(fixture_id=2)]
    bad = [_row(fixture_id=1), _row(fixture_id=1)]
    assert _dbt(tmp_path, good) == []
    assert any("unique" in f.check for f in _dbt(tmp_path, bad))
    assert _dbt(tmp_path, good) == []


def test_dbt_restores_the_environment(tmp_path, monkeypatch):
    monkeypatch.delenv("FOOTBALL_DUCKDB_PATH", raising=False)
    _dbt(tmp_path, [_row()])
    assert "FOOTBALL_DUCKDB_PATH" not in os.environ
    monkeypatch.setenv("FOOTBALL_DUCKDB_PATH", "previous")
    _dbt(tmp_path, [_row()])
    assert os.environ["FOOTBALL_DUCKDB_PATH"] == "previous"


def test_dbt_exception_is_a_failure_and_restores_the_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("FOOTBALL_DUCKDB_PATH", "previous")

    def boom(self, args):
        raise RuntimeError("boom")

    monkeypatch.setattr("dbt.cli.main.dbtRunner.invoke", boom)
    failures = _dbt(tmp_path, [_row()])
    assert [f.check for f in failures] == ["dbt error"]
    assert "boom" in failures[0].detail
    assert os.environ["FOOTBALL_DUCKDB_PATH"] == "previous"


def test_dbt_unsuccessful_with_no_result_is_a_failure(tmp_path, monkeypatch):
    class Res:
        success = False
        result = None
        exception = None

    monkeypatch.setattr("dbt.cli.main.dbtRunner.invoke", lambda self, args: Res())
    assert [f.check for f in _dbt(tmp_path, [_row()])] == ["dbt error"]


def test_dbt_writes_nothing_under_data_modelling(tmp_path):
    project = Path(__file__).resolve().parent.parent / "data_modelling"
    before = _snapshot(project)
    _dbt(tmp_path, [_row()])
    assert _snapshot(project) == before
    assert (tmp_path / "dbt" / "target").is_dir()
