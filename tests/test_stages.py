"""Tests for the shared stage function: gate order, blocking, promotion and loading."""

import pytest

from football import stages
from football.gates import GateFailure
from football.stages import GatesFailed, Source, run_league_season, run_or_raise

LEAGUE, SEASON = 39, 2025
RAW = {"response": [{"marker": "raw"}]}
ROWS = [{"fixture_id": 1}, {"fixture_id": 2}]
SODA_FAIL = GateFailure("soda", "fixture_id must be unique", "1 duplicate")
DBT_FAIL = GateFailure("dbt", "unique_fixture_id", "failed")


class Harness:
    """Records every side effect in order, with the gates and the object store faked."""

    def __init__(self, monkeypatch, tmp_path, soda=None, dbt=None, processed=ROWS):
        self.calls: list[str] = []
        self.puts: dict[str, dict] = {}
        self.loaded: list[tuple] = []
        monkeypatch.setenv("FOOTBALL_DUCKDB_PATH", str(tmp_path / "f.duckdb"))
        monkeypatch.setattr(stages, "get_s3_client", lambda: "client")
        monkeypatch.setattr(stages, "football_bucket", lambda: "bucket")
        monkeypatch.setattr(stages, "ensure_bucket", lambda c, b: self.calls.append("ensure_bucket"))
        monkeypatch.setattr(stages, "fetch_raw", lambda league, season: RAW)
        monkeypatch.setattr(stages, "get_json_object", lambda c, b, key: self._get(key))
        monkeypatch.setattr(stages, "put_raw", self._put)
        monkeypatch.setattr(stages, "transform_raw", lambda raw: ROWS)
        monkeypatch.setattr(stages, "load_processed_parquet", lambda league, season: processed)
        monkeypatch.setattr(stages, "stage_rows", lambda rows, path: self.calls.append("stage"))
        monkeypatch.setattr(stages, "run_soda", lambda db, league, season: self._gate("soda", soda))
        monkeypatch.setattr(stages, "run_dbt", lambda db, pull_id: self._gate("dbt", dbt))
        monkeypatch.setattr(stages, "sync_crests_from_response", lambda raw: self.calls.append("crests"))
        monkeypatch.setattr(stages, "upload_processed_parquet", lambda *a, **k: self.calls.append("upload"))

    def _get(self, key):
        self.calls.append(f"get {key}")
        return RAW

    def _put(self, client, bucket, data, key):
        self.calls.append(f"put {key}")
        self.puts[key] = data
        return key

    def _gate(self, name, failures):
        self.calls.append(name)
        return list(failures or [])

    def loader(self, rows, league, season):
        self.calls.append("load")
        self.loaded.append((rows, league, season))
        return len(rows)

    def run(self, source=Source.API, **kwargs):
        kwargs.setdefault("load", self.loader)
        return run_league_season(LEAGUE, SEASON, source=source, **kwargs)


PENDING = "raw/_pending/league_39_season_2025.json"
REAL = "raw/league_39_season_2025.json"


def test_passing_gates_load_promote_and_upload(monkeypatch, tmp_path):
    h = Harness(monkeypatch, tmp_path)
    result = h.run()
    assert h.calls == [
        "ensure_bucket",
        f"put {PENDING}",
        "stage",
        "soda",
        "dbt",
        f"put {REAL}",
        "crests",
        "load",
        "upload",
    ]
    assert result.passed
    assert result.loaded
    assert result.rows == 2
    assert result.source is Source.API
    assert h.loaded == [(ROWS, LEAGUE, SEASON)]
    assert set(result.timings) == {"rows", "soda", "dbt", "load"}


def test_soda_failure_blocks_load_and_promotion(monkeypatch, tmp_path):
    h = Harness(monkeypatch, tmp_path, soda=[SODA_FAIL])
    result = h.run()
    assert result.failures == [SODA_FAIL]
    assert not result.loaded
    assert REAL not in h.puts
    assert not {"crests", "load", "upload"} & set(h.calls)


def test_dbt_failure_blocks_load(monkeypatch, tmp_path):
    h = Harness(monkeypatch, tmp_path, dbt=[DBT_FAIL])
    result = h.run()
    assert result.failures == [DBT_FAIL]
    assert not result.loaded
    assert REAL not in h.puts
    assert not {"crests", "load", "upload"} & set(h.calls)


def test_both_gates_run_even_if_soda_fails(monkeypatch, tmp_path):
    h = Harness(monkeypatch, tmp_path, soda=[SODA_FAIL], dbt=[DBT_FAIL])
    result = h.run()
    assert h.calls.count("soda") == 1
    assert h.calls.count("dbt") == 1
    assert result.failures == [SODA_FAIL, DBT_FAIL]


def test_check_only_never_loads_or_promotes(monkeypatch, tmp_path):
    h = Harness(monkeypatch, tmp_path)
    result = h.run(load=None)
    assert result.passed
    assert not result.loaded
    assert REAL not in h.puts
    assert not {"crests", "load", "upload"} & set(h.calls)
    assert "soda" in h.calls
    assert "dbt" in h.calls


def test_processed_source_never_uploads_or_syncs_crests(monkeypatch, tmp_path):
    h = Harness(monkeypatch, tmp_path)
    result = h.run(source=Source.PROCESSED)
    assert result.loaded
    assert h.calls == ["stage", "soda", "dbt", "load"]


def test_raw_source_reads_real_key_and_does_not_rewrite_it(monkeypatch, tmp_path):
    h = Harness(monkeypatch, tmp_path)
    h.run(source=Source.RAW)
    assert h.calls == [f"get {REAL}", "stage", "soda", "dbt", "crests", "load", "upload"]


def test_upload_processed_false_skips_upload(monkeypatch, tmp_path):
    h = Harness(monkeypatch, tmp_path)
    h.run(upload_processed=False)
    assert "load" in h.calls
    assert "upload" not in h.calls


def test_processed_missing_raises_file_not_found(monkeypatch, tmp_path):
    h = Harness(monkeypatch, tmp_path, processed=None)
    with pytest.raises(FileNotFoundError):
        h.run(source=Source.PROCESSED)
    assert not h.loaded


def test_run_or_raise_raises_gates_failed_with_lines(monkeypatch, tmp_path):
    h = Harness(monkeypatch, tmp_path, soda=[SODA_FAIL], dbt=[DBT_FAIL])
    with pytest.raises(GatesFailed) as excinfo:
        run_or_raise(LEAGUE, SEASON, source=Source.API, load=h.loader)
    assert str(excinfo.value) == f"{SODA_FAIL}\n{DBT_FAIL}"
    assert excinfo.value.result.failures == [SODA_FAIL, DBT_FAIL]


def test_run_or_raise_returns_result_when_passing(monkeypatch, tmp_path):
    h = Harness(monkeypatch, tmp_path)
    assert run_or_raise(LEAGUE, SEASON, source=Source.API, load=h.loader).loaded


# --- Real DuckDB, Soda and dbt, with the object store faked by a dict ---


class MemoryStore:
    def __init__(self, monkeypatch, tmp_path):
        self.objects: dict[str, dict] = {}
        self.loaded: list[tuple] = []
        monkeypatch.setenv("FOOTBALL_DUCKDB_PATH", str(tmp_path / "f.duckdb"))
        monkeypatch.setattr(stages, "get_s3_client", lambda: "client")
        monkeypatch.setattr(stages, "football_bucket", lambda: "bucket")
        monkeypatch.setattr(stages, "ensure_bucket", lambda c, b: None)
        monkeypatch.setattr(stages, "put_raw", self._put)
        monkeypatch.setattr(stages, "get_json_object", lambda c, b, key: self.objects[key])
        monkeypatch.setattr(stages, "sync_crests_from_response", lambda raw: None)
        monkeypatch.setattr(stages, "upload_processed_parquet", lambda *a, **k: "key")

    def _put(self, client, bucket, data, key):
        self.objects[key] = data
        return key

    def loader(self, rows, league, season):
        self.loaded.append((rows, league, season))
        return len(rows)


def _item(fixture_id, status, home=None, away=None, ht=(None, None), referee=None):
    return {
        "fixture": {
            "id": fixture_id,
            "date": "2025-08-16T14:00:00+00:00",
            "timestamp": 1755352800,
            "referee": referee,
            "status": {"short": status, "long": status},
            "venue": {"id": 1, "name": "Ground"},
        },
        "league": {"id": LEAGUE, "name": "Premier League", "season": SEASON, "round": "Regular Season - 1"},
        "teams": {"home": {"id": 1, "name": "A"}, "away": {"id": 2, "name": "B"}},
        "goals": {"home": home, "away": away},
        "score": {"halftime": {"home": ht[0], "away": ht[1]}},
    }


def _raw(*items):
    return {"response": list(items)}


def _four():
    return [
        _item(1, "FT", 2, 1, (1, 0), "Thomas Bramall, England"),
        _item(2, "FT", 0, 0, (0, 0), "Sam Barrott, England"),
        _item(3, "NS"),
        _item(4, "PST"),
    ]


@pytest.mark.xfail(reason="rewritten in Task 5", strict=True)
def test_raw_source_end_to_end(monkeypatch, tmp_path):
    store = MemoryStore(monkeypatch, tmp_path)
    store.objects[REAL] = _raw(*_four())
    result = run_league_season(LEAGUE, SEASON, source=Source.RAW, load=store.loader)
    assert result.failures == []
    assert result.loaded
    assert result.rows == 4
    assert len(store.loaded[0][0]) == 4


def test_end_to_end_duplicate_fixture_id_fails_both_gates(monkeypatch, tmp_path):
    store = MemoryStore(monkeypatch, tmp_path)
    store.objects[REAL] = _raw(*_four(), _item(1, "FT", 3, 3, (1, 1), "Someone Else, England"))
    result = run_league_season(LEAGUE, SEASON, source=Source.RAW, load=store.loader)
    assert {f.tool for f in result.failures} == {"soda", "dbt"}
    assert not result.loaded
    assert store.loaded == []


@pytest.mark.xfail(reason="rewritten in Task 5", strict=True)
def test_end_to_end_finished_fixture_without_score_fails_soda_only(monkeypatch, tmp_path):
    store = MemoryStore(monkeypatch, tmp_path)
    store.objects[REAL] = _raw(*_four()[1:], _item(1, "FT"))
    result = run_league_season(LEAGUE, SEASON, source=Source.RAW, load=store.loader)
    assert {f.tool for f in result.failures} == {"soda"}
    assert not result.loaded
    assert store.loaded == []


def test_empty_api_response_is_blocked(monkeypatch, tmp_path):
    store = MemoryStore(monkeypatch, tmp_path)
    monkeypatch.setattr(stages, "fetch_raw", lambda league, season: {"response": []})
    # sync_crests must not even be reached; make a call fail loudly if it is
    monkeypatch.setattr(stages, "sync_crests_from_response", lambda raw: pytest.fail("crests synced"))
    result = run_league_season(LEAGUE, SEASON, source=Source.API, load=store.loader)
    assert result.failures
    assert not result.loaded
    assert REAL not in store.objects
    assert PENDING in store.objects
    assert store.loaded == []
