"""dbt staging against a real dlt-loaded warehouse: the golden flatten output, and pull selection."""

import copy
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import duckdb
import pytest

from football.gates import run_dbt
from football.raw_store import make_pull_id
from football.warehouse import DATASET, load_pull, read_under_test, record_outcome

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures" / "api_football"
LEAGUE, SEASON = 39, 2025


def _page() -> dict:
    page: dict = json.loads((FIXTURES_DIR / "parity_page.json").read_text())
    return page


def _golden() -> list[dict]:
    rows: list[dict] = json.loads((FIXTURES_DIR / "parity_expected.json").read_text())
    return rows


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
    item: dict = copy.deepcopy(_page()["response"][0])
    item["fixture"]["id"] = fixture_id
    item["goals"].update(goals)
    return item


def test_staging_matches_golden_flatten(tmp_path):
    # parity_expected.json is what the retired Python flatten returned for parity_page.json.
    db = tmp_path / "football.duckdb"
    pull_id = _load(db, datetime(2025, 8, 18, 6, 0, tzinfo=UTC), _page())
    assert run_dbt(db, pull_id) == []
    assert _comparable(read_under_test(db)) == _comparable(_golden())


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


@pytest.mark.parametrize(("status", "goals", "failed"), [("FT", 1, True), ("NS", None, False)])
def test_a_finished_game_in_two_seasons_fails(tmp_path, status, goals, failed):
    db = tmp_path / "football.duckdb"
    pulled_at = datetime(2025, 8, 18, 6, 0, tzinfo=UTC)
    for season in (2024, 2025):
        item = _item(7, home=goals, away=goals)
        item["league"]["season"] = season
        item["fixture"]["status"]["short"] = status
        pull_id = make_pull_id(LEAGUE, season, pulled_at)
        assert load_pull(db, pull_id, LEAGUE, season, pulled_at, [_page() | {"response": [item]}]) == []
        record_outcome(db, pull_id, "passed")
    failures = [f.check for f in run_dbt(db, None, select="+fixtures_current")]
    assert failures == (["unique_fixtures_current_fixture_id"] if failed else [])


def _outcome(db: Path, pull_id: str, status: str, decided_at: datetime) -> None:
    """An outcome row with an exact decided_at (record_outcome stamps the time itself)."""
    record_outcome(db, "setup", "failed")  # creates the table
    con = duckdb.connect(str(db))
    try:
        con.execute(f"DELETE FROM {DATASET}.pull_outcomes WHERE pull_id = 'setup'")
        con.execute(f"INSERT INTO {DATASET}.pull_outcomes VALUES (?, ?, ?)", [pull_id, status, decided_at])
    finally:
        con.close()


def _current_pulls(db: Path) -> list:
    return _query(db, "SELECT DISTINCT pull_id FROM main.fixtures_current")


DECIDED = datetime(2025, 8, 20, 6, 0, tzinfo=UTC)


def test_current_skips_newer_pull_whose_latest_outcome_failed(tmp_path):
    db = tmp_path / "football.duckdb"
    older = _load(db, datetime(2025, 8, 18, 6, 0, tzinfo=UTC), {"response": [_item(1)]})
    newer = _load(db, datetime(2025, 8, 19, 6, 0, tzinfo=UTC), {"response": [_item(1), _item(2)]})
    _outcome(db, older, "passed", DECIDED)
    _outcome(db, newer, "passed", DECIDED)
    _outcome(db, newer, "failed", DECIDED + timedelta(minutes=1))
    assert run_dbt(db, None) == []
    assert _current_pulls(db) == [(older,)]


def test_current_latest_of_several_outcomes_decides(tmp_path):
    db = tmp_path / "football.duckdb"
    older = _load(db, datetime(2025, 8, 18, 6, 0, tzinfo=UTC), {"response": [_item(1)]})
    newer = _load(db, datetime(2025, 8, 19, 6, 0, tzinfo=UTC), {"response": [_item(1), _item(2)]})
    _outcome(db, older, "passed", DECIDED)
    _outcome(db, newer, "failed", DECIDED)
    _outcome(db, newer, "passed", DECIDED + timedelta(minutes=1))
    assert run_dbt(db, None) == []
    assert _current_pulls(db) == [(newer,)]


def test_current_newer_of_two_passed_pulls_wins(tmp_path):
    db = tmp_path / "football.duckdb"
    older = _load(db, datetime(2025, 8, 18, 6, 0, tzinfo=UTC), {"response": [_item(1)]})
    newer = _load(db, datetime(2025, 8, 19, 6, 0, tzinfo=UTC), {"response": [_item(1), _item(2)]})
    _outcome(db, newer, "passed", DECIDED)
    _outcome(db, older, "passed", DECIDED + timedelta(minutes=1))
    assert run_dbt(db, None) == []
    assert _current_pulls(db) == [(newer,)]


@pytest.mark.parametrize("statuses", [("failed", "passed"), ("passed", "failed")])
def test_current_failed_wins_a_tie_with_passed(tmp_path, statuses):
    db = tmp_path / "football.duckdb"
    older = _load(db, datetime(2025, 8, 18, 6, 0, tzinfo=UTC), {"response": [_item(1)]})
    newer = _load(db, datetime(2025, 8, 19, 6, 0, tzinfo=UTC), {"response": [_item(1), _item(2)]})
    _outcome(db, older, "passed", DECIDED)
    for status in statuses:  # both insertion orders: without a tie-break either row could win
        _outcome(db, newer, status, DECIDED)
    assert run_dbt(db, None) == []
    assert _current_pulls(db) == [(older,)]
