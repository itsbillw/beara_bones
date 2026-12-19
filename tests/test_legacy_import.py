import hashlib
import json
from datetime import UTC, datetime

from football.legacy_import import import_legacy_raw
from football.raw_store import RAW_PREFIX, latest_passed_pull, make_pull_id, page_key, read_pages
from tests.fakes import FakeMinio

BUCKET = "football"
T1 = datetime(2025, 3, 1, 12, 0, 5, tzinfo=UTC)
T2 = datetime(2025, 4, 2, 8, 30, 0, tzinfo=UTC)


def _seed(client: FakeMinio, key: str, body: bytes, when: datetime = T1) -> None:
    client.objects[key] = body
    client.modified[key] = when


def _body(n: int) -> bytes:
    return json.dumps({"response": [{"fixture": {"id": i}} for i in range(n)]}, indent=1).encode()


def _client() -> FakeMinio:
    c = FakeMinio()
    _seed(c, "raw/league_39_season_2024.json", _body(3), T1)
    _seed(c, "raw/league_140_season_2024.json", _body(2), T2)
    return c


def test_imports_files_as_passed_pulls_with_exact_bytes():
    c = _client()
    report = import_legacy_raw(c, BUCKET)
    assert sorted(report.imported) == sorted([make_pull_id(39, 2024, T1), make_pull_id(140, 2024, T2)])
    info = latest_passed_pull(c, BUCKET, 39, 2024)
    assert info is not None and info.pulled_at == T1
    assert read_pages(c, BUCKET, info) == [_body(3)]
    m = info.manifest
    assert m is not None
    assert m["legacy_import"] is True and m["run_id"] == "legacy-import" and m["quota"] is None
    assert m["params"] == {"league": 39, "season": 2024}
    assert m["pages"][0]["http_status"] is None
    assert m["pages"][0]["sha256"] == hashlib.sha256(_body(3)).hexdigest()
    assert m["pages"][0]["results"] == 3
    assert m["pages"][0]["key"] == page_key(info.pull_id, 1)
    assert "not byte-exact" in m["note"]
    assert info.outcome is not None and info.outcome["rows"] == 3 and info.outcome["run_id"] == "legacy-import"


def test_second_run_skips_and_originals_remain():
    c = _client()
    import_legacy_raw(c, BUCKET)
    before = dict(c.objects)
    report = import_legacy_raw(c, BUCKET)
    assert report.imported == []
    assert sorted(report.skipped) == [(39, 2024), (140, 2024)]
    assert c.objects == before
    assert "raw/league_39_season_2024.json" in c.objects


def test_processed_only_reported_and_pending_ignored():
    c = _client()
    c.objects["processed/league_78_season_2023.parquet"] = b"x"
    c.objects["processed/league_39_season_2024.parquet"] = b"x"
    _seed(c, "raw/_pending/league_9_season_2024.json", _body(1))
    report = import_legacy_raw(c, BUCKET)
    assert report.processed_only == [(78, 2023)]
    assert len(report.imported) == 2
    assert not any("league=9/" in k for k in c.objects)


def test_partial_pull_and_bad_body_are_errors_not_overwritten():
    c = _client()
    partial = page_key(make_pull_id(39, 2024, T1), 1)
    c.objects[partial] = b"partial"
    _seed(c, "raw/league_7_season_2024.json", b"not json")
    _seed(c, "raw/league_8_season_2024.json", b'{"response": {}}')
    report = import_legacy_raw(c, BUCKET)
    assert sorted((lg, se) for lg, se, _ in report.errors) == [(7, 2024), (8, 2024), (39, 2024)]
    assert c.objects[partial] == b"partial"
    assert report.imported == [make_pull_id(140, 2024, T2)]
    assert all(k.startswith(("raw/league_", "processed/")) or k.startswith(RAW_PREFIX) for k in c.objects)


def test_manifest_without_outcome_is_completed_on_rerun():
    c = _client()
    import_legacy_raw(c, BUCKET)
    pull_id = make_pull_id(39, 2024, T1)
    outcome = f"{RAW_PREFIX}/{pull_id}/_outcome.json"
    del c.objects[outcome]
    assert latest_passed_pull(c, BUCKET, 39, 2024) is None
    before = {k: v for k, v in c.objects.items()}
    report = import_legacy_raw(c, BUCKET)
    assert report.imported == [pull_id]
    assert report.skipped == [(140, 2024)]
    info = latest_passed_pull(c, BUCKET, 39, 2024)
    assert info is not None and info.outcome is not None and info.outcome["rows"] == 3
    assert {k: v for k, v in c.objects.items() if k != outcome} == before
