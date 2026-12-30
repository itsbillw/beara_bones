import json
from datetime import UTC, datetime, timedelta, timezone
from typing import Any, cast

import pytest
from minio.error import S3Error

from football.object_store import object_exists
from football.raw_store import (
    RAW_PREFIX,
    decided_pulls_newest_first,
    delete_pull,
    latest_passed_pull,
    list_pulls,
    make_pull_id,
    manifest_key,
    outcome_key,
    page_key,
    parse_pull_id,
    pull_exists,
    pull_prefix,
    read_pages,
    stored_contents,
    write_once,
    write_outcome,
)
from tests.fakes import FakeMinio

BUCKET = "football"


def _t(hour: int) -> datetime:
    return datetime(2026, 12, 19, hour, 0, 0, tzinfo=UTC)


def _seed(client, league, season, when, *, manifest=True, outcome=None, pages=2):
    pid = make_pull_id(league, season, when)
    for n in range(1, pages + 1):
        write_once(client, BUCKET, page_key(pid, n), f"page{n}".encode())
    if manifest:
        body = {"format_version": 1, "pages": [{"number": n, "key": page_key(pid, n)} for n in range(1, pages + 1)]}
        write_once(client, BUCKET, manifest_key(pid), json.dumps(body).encode())
    if outcome:
        write_outcome(client, BUCKET, pid, status=outcome, run_id="r", rows=3, failures=[])
    return pid


def test_pull_id_round_trip():
    when = datetime(2026, 12, 19, 7, 0, 0, 123, tzinfo=timezone(timedelta(hours=1)))
    pid = make_pull_id(39, 2025, when)
    assert pid == "league=39/season=2025/pulled_at=20261219T060000Z"
    assert parse_pull_id(pid) == (39, 2025, datetime(2026, 12, 19, 6, 0, tzinfo=UTC))
    assert page_key(pid, 2) == f"{RAW_PREFIX}/{pid}/page-002.json"
    assert pull_prefix(pid) == f"{RAW_PREFIX}/{pid}/"
    assert manifest_key(pid).endswith("/_manifest.json")
    assert outcome_key(pid).endswith("/_outcome.json")


def test_write_once_refuses_existing_key():
    c = FakeMinio()
    write_once(c, BUCKET, "k", b"one")
    with pytest.raises(FileExistsError):
        write_once(c, BUCKET, "k", b"two")
    assert c.objects["k"] == b"one"


def test_states():
    c = FakeMinio()
    pid = make_pull_id(39, 2025, _t(6))
    assert not pull_exists(c, BUCKET, pid)
    write_once(c, BUCKET, page_key(pid, 1), b"x")
    assert pull_exists(c, BUCKET, pid)
    assert list_pulls(c, BUCKET)[0].state == "unfinished"
    write_once(c, BUCKET, manifest_key(pid), b'{"pages": []}')
    assert list_pulls(c, BUCKET)[0].state == "unchecked"
    write_outcome(c, BUCKET, pid, status="passed", run_id="r", rows=1, failures=[])
    info = list_pulls(c, BUCKET)[0]
    assert info.state == "passed"
    assert info.outcome is not None and info.outcome["rows"] == 1
    assert set(info.outcome) == {"status", "decided_at", "run_id", "rows", "failures"}
    c2 = FakeMinio()
    pid2 = _seed(c2, 39, 2025, _t(6), outcome="failed")
    assert list_pulls(c2, BUCKET)[0].state == "failed"
    assert object_exists(c2, BUCKET, outcome_key(pid2))


def test_latest_passed_skips_newer_unfinished_unchecked_and_failed():
    c = FakeMinio()
    t1 = _seed(c, 39, 2025, _t(1), outcome="passed")
    _seed(c, 39, 2025, _t(2), outcome="failed")
    _seed(c, 39, 2025, _t(3))
    _seed(c, 39, 2025, _t(4), manifest=False)
    got = latest_passed_pull(c, BUCKET, 39, 2025)
    assert got is not None and got.pull_id == t1
    assert latest_passed_pull(c, BUCKET, 39, 2024) is None


def test_list_pulls_filters_and_sorts():
    c = FakeMinio()
    c.objects["raw/api_football/fixtures/junk.txt"] = b""
    c.objects["other/x"] = b""
    a = _seed(c, 39, 2025, _t(5))
    b = _seed(c, 39, 2025, _t(2))
    d = _seed(c, 140, 2025, _t(1))
    e = _seed(c, 39, 2024, _t(3))
    assert [p.pull_id for p in list_pulls(c, BUCKET)] == [d, b, e, a]
    assert [p.pull_id for p in list_pulls(c, BUCKET, league=39)] == [b, e, a]
    assert [p.pull_id for p in list_pulls(c, BUCKET, league=39, season=2025)] == [b, a]
    assert [p.pull_id for p in list_pulls(c, BUCKET, season=2025)] == [d, b, a]


def test_read_pages_in_order_and_delete_pull():
    c = FakeMinio()
    pid = _seed(c, 39, 2025, _t(1), pages=3)
    other = _seed(c, 39, 2025, _t(2))
    info = list_pulls(c, BUCKET, 39, 2025)[0]
    assert info.pull_id == pid
    assert read_pages(c, BUCKET, info) == [b"page1", b"page2", b"page3"]
    assert delete_pull(c, BUCKET, pid) == 4
    assert [p.pull_id for p in list_pulls(c, BUCKET)] == [other]


def test_write_once_propagates_non_notfound_stat_error():
    class Flaky(FakeMinio):
        def stat_object(self, bucket, key, *a, **kw):
            raise S3Error(cast(Any, None), "InternalError", "boom", key, "req", None)

    c = Flaky()
    with pytest.raises(S3Error):
        write_once(c, BUCKET, "k", b"x")
    assert c.objects == {}


def test_the_copy_in_use_is_found_without_reading_every_old_one(monkeypatch):
    c = FakeMinio()
    start = datetime(2026, 9, 1, 6, 0, tzinfo=UTC)
    pids = [_seed(c, 39, 2025, start + timedelta(days=n), outcome="passed" if n < 88 else "failed") for n in range(90)]
    read: list[str] = []
    real = c.get_object

    def counted(bucket, key, *args, **kwargs):
        read.append(key)
        return real(bucket, key, *args, **kwargs)

    monkeypatch.setattr(c, "get_object", counted)
    found = latest_passed_pull(c, BUCKET, 39, 2025)
    assert found is not None and found.pull_id == pids[87]
    assert found.manifest is not None and found.state == "passed"
    assert len([key for key in read if key.endswith("_outcome.json")]) <= 3


def _stored(page: bytes, rows: int):
    c = FakeMinio()
    pid = make_pull_id(39, 2025, _t(6))
    write_once(c, BUCKET, page_key(pid, 1), page)
    write_once(c, BUCKET, manifest_key(pid), json.dumps({"pages": [{"number": 1}]}).encode())
    write_outcome(c, BUCKET, pid, status="passed", run_id="r", rows=rows, failures=[])
    return stored_contents(c, BUCKET, list_pulls(c, BUCKET)[0])


def test_stored_contents_reads_the_games_from_the_pages():
    held = _stored(b'{"response": [{"fixture": {"id": 7, "status": {"short": "NS"}}}]}', rows=1)
    assert held.games == {7}
    assert held.results == frozenset()


def test_stored_contents_raises_if_a_copy_that_held_rows_has_no_game_to_read():
    with pytest.raises(ValueError, match="held 380 rows"):
        _stored(b'{"something": "else"}', rows=380)


def test_the_newest_decided_pulls_are_read_one_at_a_time():
    client = FakeMinio()
    damaged = _seed(client, 39, 2025, _t(6), outcome="passed")
    client.objects[outcome_key(damaged)] = b"not json"
    newest = _seed(client, 39, 2025, _t(7), outcome="failed")
    _seed(client, 39, 2025, _t(8))  # no outcome: not decided
    _seed(client, 39, 2025, _t(9), manifest=False, outcome="failed")  # unfinished
    pulls = decided_pulls_newest_first(client, BUCKET, 39, 2025)
    assert next(pulls).pull_id == newest  # the damaged one, older, hasn't been read
    with pytest.raises(ValueError):
        next(pulls)
