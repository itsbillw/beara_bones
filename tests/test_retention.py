import json
from datetime import UTC, datetime, timedelta

import pytest

from football import retention, warehouse
from football.raw_store import (
    PullInfo,
    list_pulls,
    make_pull_id,
    manifest_key,
    outcome_key,
    page_key,
    write_once,
)
from tests.fakes import FakeMinio

BUCKET = "football"
TODAY = datetime(2026, 12, 19, 12, 0, 0, tzinfo=UTC)


def _info(league, season, age_days, state="passed", *, extra=timedelta(0)):
    pulled_at = (TODAY - timedelta(days=age_days) - extra).replace(microsecond=0)
    manifest = None if state == "unfinished" else {"format_version": 1}
    outcome = None
    if state in ("passed", "failed"):
        outcome = {"status": state}
    return PullInfo(make_pull_id(league, season, pulled_at), league, season, pulled_at, manifest, outcome)


def _ids(pulls):
    return {p.pull_id for p in pulls}


def test_newest_passed_pull_is_kept_however_old():
    old = _info(39, 2025, 400)
    assert retention.plan_prune([old], TODAY, 90) == []


def test_finished_seasons_only_passed_pull_is_kept_for_years():
    assert retention.plan_prune([_info(39, 2022, 3 * 365)], TODAY, 90) == []


@pytest.mark.parametrize("state", ["failed", "unfinished", "unchecked"])
def test_non_passed_pull_older_than_retention_is_deleted(state):
    pull = _info(39, 2025, 91, state)
    assert retention.plan_prune([pull], TODAY, 90) == [pull]


def test_pull_exactly_at_the_limit_is_kept():
    pull = _info(39, 2025, 90, "failed")
    assert retention.plan_prune([pull], TODAY, 90) == []


def test_superseded_passed_pull_older_than_retention_is_deleted():
    old = _info(39, 2025, 91)
    new = _info(39, 2025, 5)
    assert retention.plan_prune([old, new], TODAY, 90) == [old]


def test_superseded_passed_pull_within_retention_is_kept():
    assert retention.plan_prune([_info(39, 2025, 60), _info(39, 2025, 5)], TODAY, 90) == []


def test_newest_passed_is_per_league_season():
    a = _info(39, 2025, 200)
    b = _info(140, 2025, 200)
    c = _info(39, 2024, 200)
    assert retention.plan_prune([a, b, c], TODAY, 90) == []


def test_newer_failed_pull_does_not_protect_or_replace_the_passed_one():
    passed = _info(39, 2025, 200)
    failed = _info(39, 2025, 100, "failed")
    assert retention.plan_prune([passed, failed], TODAY, 90) == [failed]


def _seed(client, league, season, age_days, state="passed"):
    info = _info(league, season, age_days, state)
    pid = info.pull_id
    write_once(client, BUCKET, page_key(pid, 1), b"{}")
    if info.manifest is not None:
        write_once(client, BUCKET, manifest_key(pid), json.dumps(info.manifest).encode())
    if info.outcome is not None:
        write_once(client, BUCKET, outcome_key(pid), json.dumps(info.outcome).encode())
    return pid


def _warehouse_with(db_path, pull_ids):
    con = warehouse._connect(db_path)
    try:
        warehouse._ensure_outcomes(con)
        for pid in pull_ids:
            con.execute(f"INSERT INTO {warehouse.DATASET}.pull_outcomes VALUES (?, 'passed', now())", [pid])
    finally:
        con.close()


def _outcome_ids(db_path):
    con = warehouse._connect(db_path)
    try:
        rows = con.execute(f"SELECT pull_id FROM {warehouse.DATASET}.pull_outcomes").fetchall()
    finally:
        con.close()
    return {r[0] for r in rows}


def _setup(tmp_path):
    client = FakeMinio()
    keep = _seed(client, 39, 2025, 5)
    stale = _seed(client, 39, 2025, 100)
    db = tmp_path / "wh.duckdb"
    _warehouse_with(db, [keep, stale])
    return client, db, keep, stale


def test_dry_run_deletes_nothing(tmp_path):
    client, db, keep, stale = _setup(tmp_path)
    before = dict(client.objects)
    assert retention.prune_raw(client, BUCKET, db, today=TODAY, dry_run=True) == [stale]
    assert client.objects == before
    assert _outcome_ids(db) == {keep, stale}


def test_prune_removes_s3_keys_and_warehouse_rows(tmp_path):
    client, db, keep, stale = _setup(tmp_path)
    assert retention.prune_raw(client, BUCKET, db, today=TODAY) == [stale]
    assert {p.pull_id for p in list_pulls(client, BUCKET)} == {keep}
    assert _outcome_ids(db) == {keep}


def test_prune_does_not_create_a_missing_warehouse(tmp_path):
    client = FakeMinio()
    stale = _seed(client, 39, 2025, 100)
    _seed(client, 39, 2025, 5)
    db = tmp_path / "none.duckdb"
    assert retention.prune_raw(client, BUCKET, db, today=TODAY) == [stale]
    assert not db.exists()


def test_prune_logs_each_deleted_pull(tmp_path, caplog):
    client, db, _keep, stale = _setup(tmp_path)
    with caplog.at_level("INFO", logger="football.retention"):
        retention.prune_raw(client, BUCKET, db, today=TODAY)
    assert stale in caplog.text


def test_retention_days_default_and_env(monkeypatch):
    monkeypatch.delenv("FOOTBALL_RAW_RETENTION_DAYS", raising=False)
    assert retention.retention_days() == 90
    monkeypatch.setenv("FOOTBALL_RAW_RETENTION_DAYS", "30")
    assert retention.retention_days() == 30


@pytest.mark.parametrize("value", ["abc", "0", "-5", "1.5"])
def test_invalid_retention_days_raises(monkeypatch, value):
    monkeypatch.setenv("FOOTBALL_RAW_RETENTION_DAYS", value)
    with pytest.raises(ValueError, match="FOOTBALL_RAW_RETENTION_DAYS"):
        retention.retention_days()


def test_prune_uses_env_retention(tmp_path, monkeypatch):
    client, db, _keep, _stale = _setup(tmp_path)
    monkeypatch.setenv("FOOTBALL_RAW_RETENTION_DAYS", "1000")
    assert retention.prune_raw(client, BUCKET, db, today=TODAY) == []
