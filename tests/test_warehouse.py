"""Tests for the DuckDB warehouse: path settings, the dlt load of raw pulls, outcomes and the pull under test."""

import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import duckdb

from football.fixtures_table import COLUMNS
from football.gates import GateFailure
from football.warehouse import (
    DATASET,
    REPO_ROOT,
    SOURCE_FIELDS,
    delete_pulls,
    duckdb_path,
    holds_passed_pull,
    load_pull,
    pull_loaded,
    pull_outcome,
    read_under_test,
    record_outcome,
)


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


# --- dlt load of raw pulls ---


def test_dlt_does_not_use_orjson():
    """dlt called it on every load; it has faults with no fixed release (ADR-0021). dlt picks once, on import."""
    code = (
        "import football.warehouse, sys; from dlt.common.json import json; "
        "print(json.__name__, 'orjson' in sys.modules)"
    )
    out = subprocess.run([sys.executable, "-c", code], cwd=REPO_ROOT, capture_output=True, text=True, check=True)
    assert out.stdout.split() == ["dlt.common.json._simplejson", "False"]


PULLED_AT = datetime(2026, 12, 19, 13, 0, tzinfo=UTC)


def _item(fixture_id: int, periods_first: object = 45) -> dict:
    return {
        "fixture": {
            "id": fixture_id,
            "referee": None,
            "timezone": "UTC",
            "date": "2025-08-16T14:00:00+00:00",
            "timestamp": 1755352800,
            "periods": {"first": periods_first, "second": None},
            "venue": {"id": 556, "name": "Old Trafford", "city": "Manchester"},
            "status": {"long": "Match Finished", "short": "FT", "elapsed": 90},
        },
        "league": {"id": 39, "name": "Premier League", "season": 2025, "round": "Regular Season - 1"},
        "teams": {
            "home": {"id": 33, "name": "Manchester United", "winner": False},
            "away": {"id": 42, "name": "Arsenal", "winner": True},
        },
        "goals": {"home": 0, "away": 1},
        "score": {"halftime": {"home": 0, "away": 1}, "fulltime": {"home": 0, "away": 1}},
    }


def _pages(first_id: int, periods_first: object = 45) -> list[dict]:
    """Two pages of two items each."""
    ids = range(first_id, first_id + 4)
    items = [_item(i, periods_first) for i in ids]
    return [
        {"paging": {"current": 1, "total": 2}, "response": items[:2]},
        {"paging": {"current": 2, "total": 2}, "response": items[2:]},
    ]


def _load(path: Path, pull_id: str, first_id: int = 1, **kw) -> list[GateFailure]:
    return load_pull(path, pull_id, 39, 2025, PULLED_AT, _pages(first_id, **kw))


def test_source_fields_cover_columns():
    assert list(SOURCE_FIELDS) == list(COLUMNS)
    assert SOURCE_FIELDS["fixture_id"] == ("fixture", "id")
    assert SOURCE_FIELDS["halftime_home"] == ("score", "halftime", "home")
    assert SOURCE_FIELDS["referee"] == ("fixture", "referee")


def test_load_pull_appends_text_columns_and_pulls_row(tmp_path):
    path = tmp_path / "w.duckdb"
    assert _load(path, "p1") == []
    fixtures = f"{DATASET}.fixtures"
    assert _query(path, f"SELECT count(*) FROM {fixtures}") == [(4,)]
    assert _query(path, f"SELECT DISTINCT typeof(fixture__date) FROM {fixtures}") == [("VARCHAR",)]
    assert _query(path, f"SELECT count(fixture__referee) FROM {fixtures}") == [(0,)]
    flattened = ["__".join(p) for p in SOURCE_FIELDS.values()]
    described = {r[0]: r[1] for r in _query(path, f"DESCRIBE {fixtures}")}
    assert all(described[name] == "VARCHAR" for name in flattened)
    assert {"_pull_id", "_league", "_season", "_page"} <= described.keys()
    assert _query(
        path, f"SELECT fixture__id, fixture__date, score__halftime__away, _page FROM {fixtures} ORDER BY 1"
    ) == [
        ("1", "2025-08-16T14:00:00+00:00", "1", 1),
        ("2", "2025-08-16T14:00:00+00:00", "1", 1),
        ("3", "2025-08-16T14:00:00+00:00", "1", 2),
        ("4", "2025-08-16T14:00:00+00:00", "1", 2),
    ]
    assert _query(path, f"SELECT DISTINCT _pull_id, _league, _season FROM {fixtures}") == [("p1", 39, 2025)]
    assert _query(path, f"SELECT pull_id, league, season, pulled_at, legacy_import FROM {DATASET}.pulls") == [
        ("p1", 39, 2025, PULLED_AT, False)
    ]
    assert pull_loaded(path, "p1")
    assert not pull_loaded(path, "p2")


def test_pull_loaded_false_without_warehouse(tmp_path):
    path = tmp_path / "missing.duckdb"
    assert not pull_loaded(path, "p1")
    assert not path.exists()


def test_load_pull_idempotent(tmp_path):
    path = tmp_path / "w.duckdb"
    _load(path, "p1")
    assert _load(path, "p1") == []
    assert _query(path, f"SELECT count(*) FROM {DATASET}.fixtures") == [(4,)]
    assert _query(path, f"SELECT count(*) FROM {DATASET}.pulls") == [(1,)]


def test_second_pull_appends(tmp_path):
    path = tmp_path / "w.duckdb"
    _load(path, "p1")
    _load(path, "p2", first_id=5)
    assert _query(path, f"SELECT _pull_id, count(*) FROM {DATASET}.fixtures GROUP BY 1 ORDER BY 1") == [
        ("p1", 4),
        ("p2", 4),
    ]


def test_empty_pull_still_creates_declared_columns(tmp_path):
    path = tmp_path / "w.duckdb"
    assert load_pull(path, "p0", 39, 2027, PULLED_AT, [{"paging": {"current": 1, "total": 1}, "response": []}]) == []
    described = {r[0] for r in _query(path, f"DESCRIBE {DATASET}.fixtures")}
    assert {"__".join(p) for p in SOURCE_FIELDS.values()} | {"_pull_id", "_league", "_season", "_page"} <= described
    assert _query(path, f"SELECT count(*) FROM {DATASET}.fixtures") == [(0,)]
    assert pull_loaded(path, "p0")


def test_type_change_on_undeclared_column_is_gate_failure(tmp_path):
    path = tmp_path / "w.duckdb"
    assert _load(path, "p1", periods_first=45) == []
    failures = _load(path, "p2", first_id=5, periods_first="x")
    assert len(failures) == 1
    assert (failures[0].tool, failures[0].check) == ("dlt", "schema contract")
    assert "fixture__periods__first" in failures[0].detail
    assert len(failures[0].detail) <= 500
    assert not pull_loaded(path, "p2")
    # The refused package doesn't block later pulls.
    assert _load(path, "p3", first_id=9) == []
    assert _query(path, f"SELECT DISTINCT _pull_id FROM {DATASET}.fixtures ORDER BY 1") == [("p1",), ("p3",)]


def test_delete_pulls_removes_rows_everywhere(tmp_path):
    path = tmp_path / "w.duckdb"
    _load(path, "p1")
    _load(path, "p2", first_id=5)
    record_outcome(path, "p1", "passed")
    record_outcome(path, "p2", "failed")
    delete_pulls(path, ["p1"])
    assert _query(path, f"SELECT DISTINCT _pull_id FROM {DATASET}.fixtures") == [("p2",)]
    assert _query(path, f"SELECT pull_id FROM {DATASET}.pulls") == [("p2",)]
    assert _query(path, f"SELECT pull_id FROM {DATASET}.pull_outcomes") == [("p2",)]
    assert not pull_loaded(path, "p1")
    # A deleted pull can be loaded again.
    assert _load(path, "p1") == []
    assert _query(path, f"SELECT count(*) FROM {DATASET}.fixtures") == [(8,)]


def test_delete_pulls_without_tables(tmp_path):
    path = tmp_path / "w.duckdb"
    delete_pulls(path, ["p1"])
    delete_pulls(path, [])


def test_record_outcome(tmp_path):
    path = tmp_path / "w.duckdb"
    record_outcome(path, "p1", "failed")
    rows = _query(path, f"SELECT pull_id, status, decided_at FROM {DATASET}.pull_outcomes")
    assert [(r[0], r[1]) for r in rows] == [("p1", "failed")]
    decided_at = rows[0][2]
    assert decided_at.tzinfo is not None
    assert abs((datetime.now(UTC) - decided_at).total_seconds()) < 60


def test_read_under_test_returns_columns_in_order(tmp_path):
    path = tmp_path / "w.duckdb"
    row = {name: None for name in COLUMNS} | _row(7) | {"date": datetime(2025, 8, 16, 14, 0, tzinfo=UTC)}
    con = duckdb.connect(str(path))
    try:
        columns = ", ".join(f'"{n}" {t}' for n, t in reversed(COLUMNS.items()))
        con.execute(f"CREATE TABLE main.fixtures_under_test ({columns})")
        names = list(reversed(COLUMNS))
        con.execute(
            f"INSERT INTO main.fixtures_under_test VALUES ({', '.join('?' for _ in names)})",
            [row[n] for n in names],
        )
    finally:
        con.close()
    rows = read_under_test(path)
    assert rows == [row]
    assert list(rows[0]) == list(COLUMNS)
    assert rows[0]["date"].utcoffset().total_seconds() == 0


def test_load_pull_missing_object_is_null_and_non_scalar_is_json_text(tmp_path):
    path = tmp_path / "w.duckdb"
    item = _item(1)
    del item["score"]
    item["fixture"]["venue"]["name"] = {"en": "Old Trafford"}
    pages = [{"paging": {"current": 1, "total": 1}, "response": [item]}]
    assert load_pull(path, "p1", 39, 2025, PULLED_AT, pages) == []
    assert _query(
        path, f"SELECT score__halftime__home, fixture__venue__name, fixture__timestamp FROM {DATASET}.fixtures"
    ) == [(None, '{"en": "Old Trafford"}', "1755352800")]
    assert item["fixture"]["timestamp"] == 1755352800  # the caller's pages are not changed


def test_pull_outcome_none_without_warehouse_or_rows(tmp_path):
    path = tmp_path / "w.duckdb"
    assert pull_outcome(path, "p1") is None
    assert not path.exists()
    record_outcome(path, "p2", "passed")
    assert pull_outcome(path, "p1") is None


def test_pull_outcome_is_the_latest_recorded(tmp_path):
    path = tmp_path / "w.duckdb"
    record_outcome(path, "p1", "failed")
    record_outcome(path, "p1", "passed")
    assert pull_outcome(path, "p1") == "passed"


def test_pull_outcome_tie_goes_to_failed(tmp_path):
    path = tmp_path / "w.duckdb"
    record_outcome(path, "p1", "passed")
    con = duckdb.connect(str(path))
    try:
        con.execute(
            f"INSERT INTO {DATASET}.pull_outcomes SELECT pull_id, 'failed', decided_at FROM {DATASET}.pull_outcomes"
        )
    finally:
        con.close()
    assert pull_outcome(path, "p1") == "failed"


def test_read_under_test_filters_to_the_pull(tmp_path):
    path = tmp_path / "w.duckdb"
    con = duckdb.connect(str(path))
    try:
        columns = ", ".join(f'"{n}" {t}' for n, t in COLUMNS.items())
        con.execute(f"CREATE TABLE main.fixtures_under_test ({columns}, pull_id VARCHAR)")
        nulls = ", ".join("NULL" for _ in list(COLUMNS)[1:])
        con.execute(f"INSERT INTO main.fixtures_under_test VALUES (1, {nulls}, 'a'), (2, {nulls}, 'b')")
    finally:
        con.close()
    assert [r["fixture_id"] for r in read_under_test(path, "b")] == [2]
    assert read_under_test(path, "c") == []


def test_drop_under_test_drops_the_table_and_tolerates_absence(tmp_path):
    import duckdb

    from football.warehouse import drop_under_test

    db = tmp_path / "w.duckdb"
    drop_under_test(db)  # no file
    con = duckdb.connect(str(db))
    con.execute("CREATE TABLE main.fixtures_under_test AS SELECT 1 AS x")
    con.close()
    drop_under_test(db)
    drop_under_test(db)
    con = duckdb.connect(str(db))
    assert con.execute(
        "SELECT count(*) FROM information_schema.tables WHERE table_name='fixtures_under_test'"
    ).fetchone() == (0,)
    con.close()


def test_holds_passed_pull_is_asked_by_league_and_season(tmp_path):
    path = tmp_path / "w.duckdb"
    assert not holds_passed_pull(path, 39, 2025)
    assert not path.exists()
    _load(path, "p1")  # league 39, season 2025
    assert not holds_passed_pull(path, 39, 2025)  # loaded, and not decided
    record_outcome(path, "p1", "passed")
    assert holds_passed_pull(path, 39, 2025)
    assert not holds_passed_pull(path, 39, 2024)
    assert not holds_passed_pull(path, 40, 2025)
    record_outcome(path, "p1", "failed")
    assert not holds_passed_pull(path, 39, 2025)  # the latest outcome counts, as in fixtures_current
