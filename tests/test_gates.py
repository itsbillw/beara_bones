"""Tests for the Soda and dbt gates, against real DuckDB, the real contract and the real dbt project."""

import itertools
import json
import os
import subprocess  # nosec B404
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import duckdb
import pytest

from football.fixtures_table import COLUMNS
from football.gates import GateFailure, last_build, run_dbt, run_freshness, run_soda
from football.raw_store import make_pull_id
from football.warehouse import SOURCE_FIELDS, load_pull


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


def _write_under_test(rows: list[dict], db: Path) -> None:
    """Replace main.fixtures_under_test (the table dbt builds and Soda reads) with `rows`."""
    con = duckdb.connect(str(db))
    try:
        con.execute("DROP TABLE IF EXISTS main.fixtures_under_test")
        columns = ", ".join(f'"{name}" {sql_type}' for name, sql_type in COLUMNS.items())
        con.execute(f"CREATE TABLE main.fixtures_under_test ({columns})")
        if rows:
            placeholders = ", ".join("?" for _ in COLUMNS)
            con.executemany(
                f"INSERT INTO main.fixtures_under_test VALUES ({placeholders})",
                [[row.get(name) for name in COLUMNS] for row in rows],
            )
    finally:
        con.close()


def _soda(tmp_path: Path, rows: list[dict], league: int = 39, season: int = 2025) -> list[GateFailure]:
    db = tmp_path / "football.duckdb"
    _write_under_test(rows, db)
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


@pytest.mark.parametrize("outcome", ["NOT_EVALUATED", "EXCLUDED"])
def test_a_soda_check_that_did_not_run_is_a_failure(tmp_path, monkeypatch, outcome):
    """Soda calls the whole contract fine when a check was only skipped."""
    import soda_core.contracts

    def check(name: str, outcome: str, passed: bool) -> SimpleNamespace:
        about = SimpleNamespace(name=name, type="invalid")
        return SimpleNamespace(check=about, outcome=SimpleNamespace(name=outcome), is_failed=False, is_passed=passed)

    checks = [check("goals are not negative", "PASSED", True), check("one row per match", outcome, False)]
    result = SimpleNamespace(
        has_errors=False,
        is_failed=False,
        is_ok=True,
        contract_verification_results=[SimpleNamespace(check_results=checks)],
    )
    monkeypatch.setattr(soda_core.contracts, "verify_contract_locally", lambda **kwargs: result)
    failures = _soda(tmp_path, [_row()])
    assert _checks(failures) == ["one row per match"]
    assert outcome in failures[0].detail


# --- dbt gate ---


_PULL_TIMES = (datetime(2025, 8, 18, tzinfo=UTC) + timedelta(seconds=n) for n in itertools.count())


def _api_item(row: dict) -> dict:
    """An API fixture item holding the row's values at the paths staging reads."""
    item: dict = {}
    for name, path in SOURCE_FIELDS.items():
        value = row.get(name)
        if isinstance(value, datetime):
            value = value.isoformat()
        parent = item
        for key in path[:-1]:
            parent = parent.setdefault(key, {})
        parent[path[-1]] = value
    return item


def _load(db: Path, rows: list[dict]) -> str:
    """Load the rows as a new raw pull; returns its pull id."""
    pulled_at = next(_PULL_TIMES)
    pull_id = make_pull_id(39, 2025, pulled_at)
    assert load_pull(db, pull_id, 39, 2025, pulled_at, [{"response": [_api_item(r) for r in rows]}]) == []
    return pull_id


def _dbt(tmp_path: Path, rows: list[dict] | None, name: str = "football.duckdb") -> list[GateFailure]:
    db = tmp_path / name
    pull_id = None if rows is None else _load(db, rows)
    return run_dbt(db, pull_id)


def _snapshot(directory: Path) -> set[Path]:
    return {p for p in directory.rglob("*")}


def test_dbt_passes_valid_rows(tmp_path):
    assert _dbt(tmp_path, [_row(fixture_id=1), _row(fixture_id=2)]) == []


def test_dbt_does_not_depend_on_the_file_name(tmp_path):
    assert _dbt(tmp_path, [_row(fixture_id=1), _row(fixture_id=2)], name="f.duckdb") == []


def test_dbt_flags_duplicate_fixture_id(tmp_path):
    # Not a full duplicate: staging collapses those, as the Python flatten did.
    failures = _dbt(tmp_path, [_row(fixture_id=1), _row(fixture_id=1, goals_home=3)])
    assert failures
    assert all(f.tool == "dbt" for f in failures)
    assert any("unique" in f.check for f in failures)


def test_dbt_error_is_a_failure(tmp_path):
    failures = _dbt(tmp_path, None)  # no raw tables at all
    assert failures
    assert all(f.tool == "dbt" for f in failures)


def test_dbt_runs_twice_in_one_process(tmp_path):
    good = [_row(fixture_id=1), _row(fixture_id=2)]
    bad = [_row(fixture_id=1), _row(fixture_id=1, goals_home=3)]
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


def test_dbt_that_ran_nothing_is_a_failure(tmp_path, monkeypatch):
    """dbt calls it a success when a selector matches no model or check."""
    ran_nothing = SimpleNamespace(success=True, result=SimpleNamespace(results=[]), exception=None)
    monkeypatch.setattr("dbt.cli.main.dbtRunner.invoke", lambda self, args: ran_nothing)
    failures = _dbt(tmp_path, [_row()])
    assert [f.check for f in failures] == ["dbt error"]
    assert "no nodes" in failures[0].detail


def test_dbt_writes_nothing_under_data_modelling(tmp_path):
    project = Path(__file__).resolve().parent.parent / "data_modelling"
    before = _snapshot(project)
    _dbt(tmp_path, [_row()])
    assert _snapshot(project) == before
    assert (tmp_path / "dbt" / "target").is_dir()


def test_dbt_releases_the_warehouse_file(tmp_path):
    # dbt-duckdb keeps its DuckDB connection open after a build; that held the file's lock for
    # the life of the process (blocking other processes) and outlived a deleted warehouse file.
    assert _dbt(tmp_path, [_row()]) == []
    db = tmp_path / "football.duckdb"
    code = f"import duckdb; duckdb.connect({str(db)!r}).execute('CREATE TABLE probe (a INT)')"
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False)  # nosec B603
    assert done.returncode == 0, done.stderr[-500:]


def _outcomes(db: Path, *rows: tuple[str, float]) -> Path:
    """A warehouse holding only pull_outcomes: (status, hours ago) per row."""
    now = datetime.now(UTC)
    with duckdb.connect(str(db)) as con:
        con.execute("CREATE SCHEMA IF NOT EXISTS raw_api_football")
        con.execute(
            "CREATE TABLE raw_api_football.pull_outcomes "
            "(pull_id VARCHAR NOT NULL, status VARCHAR NOT NULL, decided_at TIMESTAMPTZ NOT NULL)"
        )
        for n, (status, hours) in enumerate(rows):
            con.execute(
                "INSERT INTO raw_api_football.pull_outcomes VALUES (?, ?, ?)",
                [f"p{n}", status, now - timedelta(hours=hours)],
            )
    return db


def test_freshness_passes_with_a_recent_passed_pull(tmp_path):
    result = run_freshness(_outcomes(tmp_path / "f.duckdb", ("passed", 2)))
    assert result.status == "pass"
    assert "2h" in result.detail
    assert str(result) == "freshness ok (newest passed pull 2h old)"


def test_freshness_warns_after_36_hours(tmp_path):
    result = run_freshness(_outcomes(tmp_path / "f.duckdb", ("passed", 40), ("failed", 1)))
    assert result.status == "warn"
    assert "40h" in result.detail
    assert str(result).startswith("freshness warn: ")


def test_freshness_with_no_passed_pull_warns(tmp_path):
    result = run_freshness(_outcomes(tmp_path / "f.duckdb", ("failed", 1)))
    assert result.status == "warn"
    assert "no passed pull" in result.detail


def test_freshness_without_the_outcomes_table_warns(tmp_path):
    db = tmp_path / "f.duckdb"
    duckdb.connect(str(db)).close()
    result = run_freshness(db)
    assert result.status == "warn"
    assert "no passed pull" in result.detail


def test_freshness_crash_is_an_error(tmp_path, monkeypatch):
    def boom(self, args):
        raise RuntimeError("boom")

    monkeypatch.setattr("dbt.cli.main.dbtRunner.invoke", boom)
    result = run_freshness(_outcomes(tmp_path / "f.duckdb", ("passed", 2)))
    assert result.status == "error"
    assert "boom" in result.detail
    assert str(result).startswith("freshness unknown: ")


def test_freshness_releases_the_warehouse_file(tmp_path):
    db = _outcomes(tmp_path / "f.duckdb", ("passed", 2))
    run_freshness(db)
    code = f"import duckdb; duckdb.connect({str(db)!r}).execute('CREATE TABLE probe (a INT)')"
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False)  # nosec B603
    assert done.returncode == 0, done.stderr[-500:]


def test_only_a_build_since_then_is_read(tmp_path):
    warehouse = tmp_path / "football.duckdb"
    built = datetime(2026, 1, 2, 23, 45, tzinfo=UTC)
    assert last_build(warehouse, since=built) == []  # there never was one
    results = tmp_path / "dbt" / "target" / "run_results.json"
    results.parent.mkdir(parents=True)
    metadata = {"generated_at": "2026-01-02T23:45:00.000000Z"}
    results.write_text(json.dumps({"metadata": metadata, "results": [{"unique_id": "model.x"}]}))
    assert last_build(warehouse, since=built) == [{"unique_id": "model.x"}]
    assert last_build(warehouse, since=built + timedelta(seconds=1)) == []
