"""dbt staging against a real dlt-loaded warehouse: parity with the Python flatten, and pull selection."""

import copy
import json
from datetime import UTC, datetime
from pathlib import Path

import duckdb

from football.gates import run_dbt
from football.raw_store import make_pull_id
from football.transform import transform_raw
from football.warehouse import load_pull, read_under_test, record_outcome

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures" / "api_football"
LEAGUE, SEASON = 39, 2025


def _page() -> dict:
    return json.loads((FIXTURES_DIR / "parity_page.json").read_text())


def _golden() -> list[dict]:
    return json.loads((FIXTURES_DIR / "parity_expected.json").read_text())


def _comparable(rows: list[dict]) -> list[dict]:
    """Rows with `date` as an ISO string, sorted, so lists compare regardless of order."""

    def iso(value: object) -> object:
        return value.isoformat() if isinstance(value, datetime) else value

    out = [{**row, "date": iso(row["date"])} for row in rows]
    return sorted(out, key=lambda row: json.dumps(row, sort_keys=True))


def _load(db: Path, pulled_at: datetime, page: dict) -> str:
    pull_id = make_pull_id(LEAGUE, SEASON, pulled_at)
    assert load_pull(db, pull_id, LEAGUE, SEASON, pulled_at, [page]) == []
    return pull_id


def _query(db: Path, sql: str) -> list:
    con = duckdb.connect(str(db))
    try:
        return list(con.execute(sql).fetchall())
    finally:
        con.close()


def _item(fixture_id: int, **goals) -> dict:
    item = copy.deepcopy(_page()["response"][0])
    item["fixture"]["id"] = fixture_id
    item["goals"].update(goals)
    return item


def test_staging_matches_python_flatten(tmp_path):
    db = tmp_path / "football.duckdb"
    page = _page()
    pull_id = _load(db, datetime(2025, 8, 18, 6, 0, tzinfo=UTC), page)
    assert run_dbt(db, pull_id) == []
    staged = _comparable(read_under_test(db))
    assert staged == _comparable(transform_raw(page))
    assert staged == _comparable(_golden())


def test_under_test_empty_without_var(tmp_path):
    db = tmp_path / "football.duckdb"
    _load(db, datetime(2025, 8, 18, 6, 0, tzinfo=UTC), _page())
    assert run_dbt(db, None) == []
    assert _query(db, "SELECT count(*) FROM main.fixtures_under_test") == [(0,)]


def test_current_uses_latest_passed_only(tmp_path):
    db = tmp_path / "football.duckdb"
    older = _load(db, datetime(2025, 8, 18, 6, 0, tzinfo=UTC), {"response": [_item(1), _item(2)]})
    record_outcome(db, older, "passed")
    _load(db, datetime(2025, 8, 19, 6, 0, tzinfo=UTC), {"response": [_item(1), _item(2), _item(3)]})
    assert run_dbt(db, None) == []
    rows = _query(db, "SELECT pull_id, fixture_id FROM main.fixtures_current ORDER BY fixture_id")
    assert rows == [(older, 1), (older, 2)]


def test_failed_old_pull_does_not_fail_later_runs(tmp_path):
    db = tmp_path / "football.duckdb"
    pull_a = _load(db, datetime(2025, 8, 18, 6, 0, tzinfo=UTC), {"response": [_item(1, home=1), _item(1, home=2)]})
    record_outcome(db, pull_a, "failed")
    pull_b = _load(db, datetime(2025, 8, 19, 6, 0, tzinfo=UTC), {"response": [_item(1), _item(2)]})
    assert run_dbt(db, pull_b) == []
    assert _query(db, "SELECT count(*) FROM main.fixtures_under_test") == [(2,)]
