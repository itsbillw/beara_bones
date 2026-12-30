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


def _info(league, season, age_days, state="passed", *, extra=timedelta(0), size=(10, 10)):
    pulled_at = (TODAY - timedelta(days=age_days) - extra).replace(microsecond=0)
    manifest = None if state == "unfinished" else {"format_version": 1}
    outcome = None
    if state in ("passed", "failed", "empty"):
        outcome = {"status": state}
        if size is not None:
            outcome["results"], outcome["rows"] = size
    return PullInfo(make_pull_id(league, season, pulled_at), league, season, pulled_at, manifest, outcome)


def _size(pull):
    """What plan_prune's `fullness` gives: (games with a result, games), or None if the copy can't be counted."""
    outcome = pull.outcome or {}
    return (outcome["results"], outcome["rows"]) if "results" in outcome else None


def _plan(pulls, fullness=_size):
    return retention.plan_prune(pulls, TODAY, 90, fullness=fullness)


def _ids(pulls):
    return {p.pull_id for p in pulls}


def test_newest_passed_pull_is_kept_however_old():
    old = _info(39, 2022, 10 * 365)  # a finished season's last good pull
    assert _plan([old]) == []


@pytest.mark.parametrize("state", ["failed", "unfinished", "unchecked"])
def test_non_passed_pull_older_than_retention_is_deleted(state):
    pull = _info(39, 2025, 91, state)
    assert _plan([pull]) == [pull]


def test_pull_exactly_at_the_limit_is_kept():
    pull = _info(39, 2025, 90, "failed")
    assert _plan([pull]) == []


def test_superseded_passed_pull_older_than_retention_is_deleted():
    old = _info(39, 2025, 91)
    new = _info(39, 2025, 5)
    assert _plan([old, new]) == [old]


def test_superseded_passed_pull_within_retention_is_kept():
    assert _plan([_info(39, 2025, 60), _info(39, 2025, 5)]) == []


def test_newest_passed_is_per_league_season():
    a = _info(39, 2025, 200)
    b = _info(140, 2025, 200)
    c = _info(39, 2024, 200)
    assert _plan([a, b, c]) == []


def test_newer_failed_pull_does_not_protect_or_replace_the_passed_one():
    passed = _info(39, 2025, 200)
    failed = _info(39, 2025, 100, "failed")
    assert _plan([passed, failed]) == [failed]


def test_the_fullest_accepted_copy_is_kept_however_old():
    old = _info(39, 2025, 200, size=(160, 380))
    newest = _info(39, 2025, 100, size=(3, 12))
    assert _plan([old, newest]) == []
    assert _plan([old, _info(39, 2025, 5, size=(3, 12))]) == []


def test_results_count_before_games_and_newest_wins_a_tie():
    most_results = _info(39, 2025, 200, size=(160, 380))
    most_games = _info(39, 2025, 150, size=(150, 384))
    newest = _info(39, 2025, 5, size=(1, 12))
    assert _plan([most_results, most_games, newest]) == [most_games]
    more_games = _info(39, 2025, 200, size=(160, 380))
    fewer_games = _info(39, 2025, 120, size=(160, 379))
    assert _plan([more_games, fewer_games, newest]) == [fewer_games]
    older = _info(39, 2025, 200, size=(160, 380))
    younger = _info(39, 2025, 150, size=(160, 380))
    assert _plan([older, younger, newest]) == [older]


def test_a_later_fuller_copy_replaces_the_old_fullest():
    old_fullest = _info(39, 2025, 200, size=(160, 380))
    fuller = _info(39, 2025, 150, size=(200, 380))
    newest = _info(39, 2025, 95, size=(3, 12))
    assert _plan([old_fullest, fuller, newest]) == [old_fullest]


def test_a_copy_that_cannot_be_counted_is_kept():
    unknown = _info(39, 2025, 200, size=None)
    small = _info(39, 2025, 150, size=(1, 12))
    newest = _info(39, 2025, 5, size=(160, 380))
    assert _plan([unknown, small, newest]) == [small]


def test_if_the_newest_cannot_be_counted_every_accepted_copy_is_kept():
    pulls = [
        _info(39, 2025, 200, size=(160, 380)),
        _info(39, 2025, 150, size=(1, 12)),
        _info(39, 2025, 5, size=None),
    ]
    failed = _info(39, 2025, 120, "failed")
    assert _plan([*pulls, failed]) == [failed]


@pytest.mark.parametrize("state", ["failed", "unfinished", "unchecked", "empty"])
def test_only_an_accepted_copy_can_be_the_fullest(state):
    fuller = _info(39, 2025, 200, state, size=(380, 380))
    accepted = _info(39, 2025, 150, size=(1, 12))
    assert _plan([fuller, accepted]) == [fuller]


def test_only_copies_that_might_go_are_counted():
    asked = []

    def spy(pull):
        asked.append(pull)
        return _size(pull)

    assert _plan([_info(39, 2025, age) for age in range(1, 91)], spy) == []
    assert _plan([_info(39, 2025, 500)], spy) == []  # a season's only accepted copy
    assert _plan([_info(39, 2025, 500), _info(39, 2025, 5, "failed")], spy) == []
    assert asked == []


def test_a_copy_inside_the_limit_is_not_counted_unless_it_is_the_newest():
    old, middle, newest = _info(39, 2025, 100), _info(39, 2025, 50), _info(39, 2025, 5)
    asked = []

    def spy(pull):
        asked.append(pull.pull_id)
        return _size(pull)

    _plan([old, middle, newest], spy)
    assert sorted(asked) == sorted([old.pull_id, newest.pull_id])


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


def _pages(results, games):
    """One stored page with `games` games, the first `results` of them played."""
    return [
        {
            "response": [
                {
                    "fixture": {"id": n, "status": {"short": "FT" if n <= results else "NS"}},
                    "goals": {"home": 1, "away": 0} if n <= results else {"home": None, "away": None},
                }
                for n in range(1, games + 1)
            ]
        }
    ]


def _seed_copy(client, age_days, pages, outcome=None, *, season=2025):
    """An accepted copy as stored: by default with an outcome from before "results" was written."""
    info = _info(39, season, age_days)
    pid = info.pull_id
    entries = []
    for n, page in enumerate(pages, start=1):
        body = page if isinstance(page, bytes) else json.dumps(page).encode()
        write_once(client, BUCKET, page_key(pid, n), body)
        entries.append({"number": n, "key": page_key(pid, n)})
    write_once(client, BUCKET, manifest_key(pid), json.dumps({"format_version": 1, "pages": entries}).encode())
    games = sum(len(p.get("response", [])) for p in pages if isinstance(p, dict))
    stored = {"status": "passed", "rows": games} if outcome is None else {"status": "passed", **outcome}
    write_once(client, BUCKET, outcome_key(pid), json.dumps(stored).encode())
    return pid


def _prune(client, tmp_path, **kwargs):
    return retention.prune_raw(client, BUCKET, tmp_path / "none.duckdb", today=TODAY, **kwargs)


def test_old_outcomes_without_a_results_count_are_counted_from_their_pages(tmp_path):
    client = FakeMinio()
    fullest = _seed_copy(client, 200, _pages(160, 380))
    smaller = _seed_copy(client, 150, _pages(150, 384))
    newest = _seed_copy(client, 100, _pages(3, 12))
    assert _prune(client, tmp_path) == [smaller]
    assert {p.pull_id for p in list_pulls(client, BUCKET)} == {fullest, newest}


def test_counts_in_the_outcome_are_used_without_reading_the_pages(tmp_path):
    client = FakeMinio()
    _seed_copy(client, 200, [b"not json"], {"rows": 380, "results": 160})
    smaller = _seed_copy(client, 150, [b"not json"], {"rows": 380, "results": 1})
    _seed_copy(client, 5, [b"not json"], {"rows": 12, "results": 3})
    assert _prune(client, tmp_path) == [smaller]


@pytest.mark.parametrize(
    "outcome",
    [
        {"rows": 380, "results": "160"},
        {"rows": "380", "results": 160},
        {"rows": 380, "results": 160.0},
        {"rows": 380, "results": True},
        {"rows": -1, "results": 160},
        {"rows": 380, "results": None},
    ],
)
def test_numbers_that_cannot_be_trusted_are_counted_from_the_pages(tmp_path, outcome):
    client = FakeMinio()
    counted_low = _seed_copy(client, 200, _pages(1, 12), outcome)
    _seed_copy(client, 100, _pages(3, 12))
    assert _prune(client, tmp_path) == [counted_low]


@pytest.mark.parametrize(
    ("pages", "outcome"),
    [
        ([b"not json"], {"rows": 380}),
        ([b"[1, 2]"], {"rows": 380}),  # valid JSON of the wrong shape
        ([{"response": "cut"}], {"rows": 380}),
        ([{"something": "else"}], {"rows": 380}),
        ([], {"rows": 380}),
        ([{}], {"rows": "380"}),
        ([{}], {"rows": 380.0}),
    ],
)
def test_a_damaged_copy_is_kept_and_the_log_names_it(tmp_path, caplog, pages, outcome):
    client = FakeMinio()
    _seed_copy(client, 200, pages, outcome)
    newest = _seed_copy(client, 100, _pages(3, 12))
    with caplog.at_level("WARNING", logger="football.retention"):
        assert _prune(client, tmp_path) == []
    [record] = caplog.records
    assert record.levelname == "WARNING"
    assert "pulled_at=" in record.getMessage()
    assert newest not in record.getMessage()


class _PagesAway(FakeMinio):
    """The store gives the outcomes and manifests, then fails on one season's pages."""

    def get_object(self, bucket, key, *args, **kwargs):
        if "season=2024/" in key and "page-" in key:
            raise ConnectionError("the store is away")
        return super().get_object(bucket, key, *args, **kwargs)


def test_a_store_that_fails_on_one_season_does_not_stop_the_others(tmp_path, caplog):
    client = _PagesAway()
    kept = [_seed_copy(client, age, _pages(1, 12), season=2024) for age in (200, 100)]
    stale = _seed_copy(client, 200, _pages(1, 12))
    newest = _seed_copy(client, 100, _pages(3, 12))
    with caplog.at_level("WARNING", logger="football.retention"):
        assert _prune(client, tmp_path) == [stale]
    assert {p.pull_id for p in list_pulls(client, BUCKET)} == {*kept, newest}
    assert kept[1] in caplog.text  # the newest of the season that couldn't be counted
    assert "the store is away" in caplog.text


def test_a_dry_run_lists_exactly_what_a_real_run_deletes_and_a_second_run_nothing(tmp_path):
    client = FakeMinio()
    _seed_copy(client, 300, _pages(160, 380))
    _seed_copy(client, 250, [b"not json"], {"rows": 380})
    stale = _seed_copy(client, 200, _pages(150, 380))
    _seed_copy(client, 100, _pages(3, 12))
    listed = _prune(client, tmp_path, dry_run=True)
    assert listed == [stale]
    assert _prune(client, tmp_path) == listed
    assert _prune(client, tmp_path) == []
