"""Tests for the shared stage function: pull, dlt, dbt, Soda, then the decision (outcome, crests, fixtures_current)."""

import itertools
import json
from datetime import UTC, datetime, timedelta
from functools import partial
from typing import Literal

import duckdb
import httpx
import pytest

from football import extract, raw_store, stages
from football.comparison import EMPTY, FEWER_GAMES, TOOL, UNDER_ACCEPTED, UNREADABLE, Accept
from football.extract import Pull
from football.gates import CURRENT_SELECT, DBT_PROJECT_DIR, POST_LOAD_SELECT, SERVING_MARTS, GateFailure
from football.stages import GatesFailed, Source, run_league_season, run_or_raise
from football.warehouse import holds_passed_pull, pull_outcome, record_outcome
from tests.fakes import FakeMinio

LEAGUE, SEASON = 39, 2025
BUCKET = "football"
ROWS = [{"fixture_id": 1}, {"fixture_id": 2}]
SODA_FAIL = GateFailure("soda", "fixture_id must be unique", "1 duplicate")
DBT_FAIL = GateFailure("dbt", "unique_fixture_id", "failed")
T0 = datetime(2026, 12, 19, 6, 0, tzinfo=UTC)


def _outcome(client: FakeMinio, pull_id: str) -> dict | None:
    data = client.objects.get(raw_store.outcome_key(pull_id))
    return None if data is None else json.loads(data)


def _seed_pull(
    client: FakeMinio,
    pulled_at: datetime,
    pages: list[dict],
    status: Literal["passed", "failed"] | None,
    rows: int = 1,
) -> str:
    """Write a finished pull (pages, manifest and, if given, an outcome) straight into the fake bucket."""
    pull_id = raw_store.make_pull_id(LEAGUE, SEASON, pulled_at)
    entries = []
    for n, page in enumerate(pages, start=1):
        key = raw_store.page_key(pull_id, n)
        raw_store.write_once(client, BUCKET, key, json.dumps(page).encode())
        entries.append({"number": n, "key": key})
    manifest = {"format_version": 1, "pull_id": pull_id, "pages": entries, "legacy_import": False}
    raw_store.write_once(client, BUCKET, raw_store.manifest_key(pull_id), json.dumps(manifest).encode())
    if status is not None:
        raw_store.write_outcome(client, BUCKET, pull_id, status=status, run_id="old", rows=rows, failures=[])
    return pull_id


# --- Unit tests: the gates, dlt and the extractor faked; the bucket is FakeMinio ---


class Harness:
    """Records every side effect in order, with the gates, dlt and the extractor faked."""

    PAGES = [{"response": [{"marker": "page-1"}]}, {"response": [{"marker": "page-2"}]}]

    def __init__(self, monkeypatch, tmp_path, soda=None, dbt=None, dlt=None, outcome_in_warehouse=None, current=None):
        self.calls: list[str] = []
        self.client = FakeMinio()
        self.outcome_in_warehouse = outcome_in_warehouse
        self.pull_id = raw_store.make_pull_id(LEAGUE, SEASON, T0)
        monkeypatch.setenv("FOOTBALL_DUCKDB_PATH", str(tmp_path / "f.duckdb"))
        monkeypatch.setattr(stages, "get_s3_client", lambda: self.client)
        monkeypatch.setattr(stages, "football_bucket", lambda: BUCKET)
        monkeypatch.setattr(stages, "pull_fixtures", self._pull)
        monkeypatch.setattr(stages, "load_pull", self._load_pull(dlt))
        self.gate_failures = {"+fixtures_under_test": dbt, POST_LOAD_SELECT: current}
        monkeypatch.setattr(stages, "drop_under_test", lambda db: self.calls.append("drop under test"))
        monkeypatch.setattr(stages, "run_dbt", self._dbt)
        monkeypatch.setattr(stages, "run_soda", lambda db, league, season: self._gate("soda", soda))
        monkeypatch.setattr(stages, "read_under_test", lambda db, pull_id: list(ROWS))
        monkeypatch.setattr(stages, "pull_outcome", lambda db, pull_id: self.outcome_in_warehouse)
        monkeypatch.setattr(stages, "record_outcome", self._record)
        monkeypatch.setattr(stages, "sync_crests_from_response", self._crests)
        self.held = outcome_in_warehouse == "passed"  # does the data file hold a passed pull of the league-season?
        monkeypatch.setattr(stages, "holds_passed_pull", lambda db, league, season: self.held)

    def _pull(self, league, season, *, run_id, client, bucket):
        self.calls.append(f"pull {run_id}")
        pull_id = _seed_pull(client, T0, self.PAGES, status=None)
        return Pull(pull_id=pull_id, manifest={}, pages=self.PAGES)

    def _load_pull(self, failures):
        def load_pull(db, pull_id, league, season, pulled_at, pages, *, legacy_import=False):
            self.calls.append("dlt")
            self.dlt_args = (pull_id, league, season, pulled_at, pages)
            return list(failures or [])

        return load_pull

    def _dbt(self, db, pull_id, *, select=None):
        name = f"dbt {pull_id}" if select is None else f"dbt {pull_id} select {select}"
        return self._gate(name, self.gate_failures[select])

    def _gate(self, name, failures):
        self.calls.append(name)
        return list(failures or [])

    def _record(self, db, pull_id, status):
        self.calls.append(f"record {status}")
        self.held = self.held or status == "passed"
        # The bucket outcome, if any, must already be written.
        self.calls.append(f"bucket outcome {(_outcome(self.client, pull_id) or {}).get('status')}")

    def _crests(self, raw):
        self.calls.append("crests")
        self.crest_items = raw["response"]

    def run(self, source=Source.API, **kwargs):
        return run_league_season(LEAGUE, SEASON, source=source, **kwargs)


def test_passing_writes_passed_outcome_then_crests_then_builds_current(monkeypatch, tmp_path):
    h = Harness(monkeypatch, tmp_path)
    result = h.run(run_id="run-7")
    assert h.calls == [
        "pull run-7",
        "dlt",
        "drop under test",
        f"dbt {h.pull_id} select +fixtures_under_test",
        "soda",
        "record passed",
        "bucket outcome passed",
        "crests",
        f"dbt {h.pull_id} select {POST_LOAD_SELECT}",
    ]
    assert set(result.timings) == {"pull", "dlt", "dbt", "soda", "decide", "current"}
    assert result.passed
    assert result.loaded
    assert result.pull_id == h.pull_id
    assert result.rows == 2
    assert result.rows_under_test == ROWS
    assert h.crest_items == [{"marker": "page-1"}, {"marker": "page-2"}]
    assert h.dlt_args == (h.pull_id, LEAGUE, SEASON, T0, Harness.PAGES)
    outcome = _outcome(h.client, h.pull_id)
    assert outcome["status"] == "passed"
    assert outcome["rows"] == 2
    assert outcome["failures"] == []


def test_run_id_defaults_to_a_uuid(monkeypatch, tmp_path):
    h = Harness(monkeypatch, tmp_path)
    h.run()
    run_id = _outcome(h.client, h.pull_id)["run_id"]
    assert len(run_id) == 36
    assert h.calls[0] == f"pull {run_id}"


def test_failed_gate_writes_failed_outcome_and_skips_crests_and_current(monkeypatch, tmp_path):
    h = Harness(monkeypatch, tmp_path, soda=[SODA_FAIL], dbt=[DBT_FAIL])
    result = h.run(run_id="run-1")
    assert result.failures == [DBT_FAIL, SODA_FAIL]
    assert not result.loaded
    assert result.rows == 2
    assert result.rows_under_test == []
    assert "crests" not in h.calls
    assert not any(c.startswith("record") or POST_LOAD_SELECT in c for c in h.calls)
    outcome = _outcome(h.client, h.pull_id)
    assert outcome["status"] == "failed"
    assert outcome["failures"] == [str(DBT_FAIL), str(SODA_FAIL)]
    assert outcome["run_id"] == "run-1"


def test_failed_current_build_after_the_pass_raises(monkeypatch, tmp_path):
    current_fail = GateFailure("dbt", "unique_fixtures_current", "1 duplicate")
    h = Harness(monkeypatch, tmp_path, current=[current_fail])
    with pytest.raises(stages.CurrentBuildFailed, match="unique_fixtures_current"):
        h.run()
    assert h.calls[-2:] == ["crests", f"dbt {h.pull_id} select {POST_LOAD_SELECT}"]
    assert _outcome(h.client, h.pull_id)["status"] == "passed"  # the pass stands


def test_dlt_refusal_skips_dbt_and_soda_and_fails(monkeypatch, tmp_path):
    refusal = GateFailure("dlt", "schema contract", "type changed")
    h = Harness(monkeypatch, tmp_path, dlt=[refusal])
    result = h.run()
    assert result.failures == [refusal]
    assert result.rows == 0
    assert not any(c.startswith("dbt") or c == "soda" for c in h.calls)
    assert _outcome(h.client, h.pull_id)["status"] == "failed"
    assert "crests" not in h.calls


def test_check_only_writes_no_outcome_and_fills_rows_under_test(monkeypatch, tmp_path):
    h = Harness(monkeypatch, tmp_path)
    result = h.run(check_only=True)
    assert result.passed
    assert not result.loaded
    assert result.rows_under_test == ROWS
    assert _outcome(h.client, h.pull_id) is None
    assert "crests" not in h.calls
    assert not any(c.startswith("record") or POST_LOAD_SELECT in c for c in h.calls)


def test_check_only_with_failures_writes_no_outcome(monkeypatch, tmp_path):
    h = Harness(monkeypatch, tmp_path, soda=[SODA_FAIL])
    result = h.run(check_only=True)
    assert result.failures == [SODA_FAIL]
    assert result.rows_under_test == []
    assert _outcome(h.client, h.pull_id) is None


def test_raw_pass_reads_latest_passed_pull_and_writes_no_outcome(monkeypatch, tmp_path):
    h = Harness(monkeypatch, tmp_path)
    pages = [{"response": [{"marker": "stored"}]}]
    older = _seed_pull(h.client, T0 - timedelta(days=2), pages, status="passed")
    newer_failed = _seed_pull(h.client, T0 - timedelta(days=1), [{"response": []}], status="failed")
    before = dict(h.client.objects)
    result = h.run(source=Source.RAW)
    assert result.loaded
    assert result.pull_id == older
    assert h.dlt_args == (older, LEAGUE, SEASON, T0 - timedelta(days=2), pages)
    assert h.calls == [
        "dlt",
        "drop under test",
        f"dbt {older} select +fixtures_under_test",
        "soda",
        "record passed",
        "bucket outcome passed",
        "crests",
        f"dbt {older} select {POST_LOAD_SELECT}",
    ]
    assert h.client.objects == before  # nothing written to the bucket
    assert _outcome(h.client, newer_failed)["status"] == "failed"


def test_raw_pass_does_not_record_outcome_the_warehouse_already_has(monkeypatch, tmp_path):
    h = Harness(monkeypatch, tmp_path, outcome_in_warehouse="passed")
    _seed_pull(h.client, T0, Harness.PAGES, status="passed")
    h.run(source=Source.RAW)
    assert not any(c.startswith("record") for c in h.calls)
    assert h.calls[-2:] == ["crests", f"dbt {h.pull_id} select {POST_LOAD_SELECT}"]


def test_raw_failure_writes_no_outcome(monkeypatch, tmp_path):
    h = Harness(monkeypatch, tmp_path, soda=[SODA_FAIL])
    pull_id = _seed_pull(h.client, T0, Harness.PAGES, status="passed")
    before = dict(h.client.objects)
    result = h.run(source=Source.RAW)
    assert not result.loaded
    assert h.client.objects == before
    assert _outcome(h.client, pull_id)["status"] == "passed"


def test_raw_with_no_passed_pull_raises_file_not_found(monkeypatch, tmp_path):
    h = Harness(monkeypatch, tmp_path)
    _seed_pull(h.client, T0, Harness.PAGES, status="failed")
    with pytest.raises(FileNotFoundError):
        h.run(source=Source.RAW)
    assert h.calls == []


def test_run_or_raise_raises_gates_failed_with_lines(monkeypatch, tmp_path):
    Harness(monkeypatch, tmp_path, soda=[SODA_FAIL], dbt=[DBT_FAIL])
    with pytest.raises(GatesFailed) as excinfo:
        run_or_raise(LEAGUE, SEASON, source=Source.API, run_id="r")
    assert str(excinfo.value) == f"{DBT_FAIL}\n{SODA_FAIL}"
    assert excinfo.value.result.failures == [DBT_FAIL, SODA_FAIL]


def test_run_or_raise_returns_result_when_passing(monkeypatch, tmp_path):
    h = Harness(monkeypatch, tmp_path)
    result = run_or_raise(LEAGUE, SEASON, source=Source.API, run_id="r")
    assert result.loaded
    assert _outcome(h.client, h.pull_id)["run_id"] == "r"


# --- A shrunken download is refused before it is loaded (ADR-0033) ---

YESTERDAY = T0 - timedelta(days=1)
NOT_PUT_BACK_FAILURE = GateFailure(
    "comparison",
    "Our copy couldn't be put back",
    "The Pi's football data file has no copy of this league, and no stored copy could be loaded into it. "
    "Until the league loads again, it can be missing from the site.",
)


def _games(games: int, results: int = 0) -> list[dict]:
    """One page of `games` games, numbered from 1, the first `results` of them with a result."""
    items = []
    for number in range(1, games + 1):
        played = number <= results
        score = 1 if played else None
        status = {"short": "FT" if played else "NS"}
        items.append({"fixture": {"id": number, "status": status}, "goals": {"home": score, "away": score}})
    return [{"response": items}]


def _comparing(monkeypatch, tmp_path, *, comes, have=None, in_data_file="passed", **harness):
    """A Harness whose download brings `comes`, with `have` as the copy in use (None: no copy)."""
    h = Harness(monkeypatch, tmp_path, outcome_in_warehouse=in_data_file, **harness)
    h.PAGES = comes
    h.copy = None if have is None else _seed_pull(h.client, YESTERDAY, have, status="passed")
    return h


def _spy_on_the_stage(monkeypatch) -> list[Source]:
    """The sources that the stage function calls itself with."""
    calls: list[Source] = []

    def spy(league, season, **kwargs):
        calls.append(kwargs["source"])
        return run_league_season(league, season, **kwargs)

    monkeypatch.setattr(stages, "run_league_season", spy)
    return calls


def test_a_shrunken_download_is_refused_before_it_is_loaded(monkeypatch, tmp_path):
    h = _comparing(monkeypatch, tmp_path, comes=_games(12, 3), have=_games(380, 161))
    result = h.run(run_id="r")
    assert h.calls == ["pull r"]  # no dlt, dbt or Soda, and nothing recorded
    [failure] = result.failures
    assert (failure.tool, failure.check) == (TOOL, FEWER_GAMES)
    assert not result.loaded and not result.empty
    assert result.rows == 12
    assert set(result.timings) == {"pull"}
    outcome = _outcome(h.client, h.pull_id)
    assert (outcome["status"], outcome["rows"]) == ("failed", 12)
    assert set(outcome or {}) == {"status", "decided_at", "run_id", "rows", "failures"}
    assert outcome["failures"] == [str(failure)]


def test_the_same_shrunken_download_is_refused_again(monkeypatch, tmp_path):
    h = _comparing(monkeypatch, tmp_path, comes=_games(12), have=_games(380))
    first = h.run()
    monkeypatch.setattr(
        stages,
        "pull_fixtures",
        lambda *a, **k: Pull(
            pull_id=_seed_pull(h.client, T0 + timedelta(days=1), h.PAGES, status=None), manifest={}, pages=h.PAGES
        ),
    )
    assert h.run().failures == first.failures  # still compared with the good copy, not the refused one


@pytest.mark.parametrize(
    ("have", "rows", "refused"),
    [(_games(4, 2), 4, True), (None, 0, False), (_games(0), 0, False)],
    ids=["a full copy", "no copy", "a passed copy of no games"],
)
def test_an_empty_answer_is_refused_only_when_our_copy_has_games(monkeypatch, tmp_path, have, rows, refused):
    h = Harness(monkeypatch, tmp_path, outcome_in_warehouse="passed")
    h.PAGES = _games(0)
    if have is not None:
        _seed_pull(h.client, YESTERDAY, have, status="passed", rows=rows)
    result = h.run()
    assert [f.check for f in result.failures] == ([EMPTY] if refused else [])
    assert result.empty is not refused
    assert result.rows == 0
    assert _outcome(h.client, h.pull_id)["status"] == ("failed" if refused else "empty")
    assert "dlt" not in h.calls


def test_a_copy_that_cannot_be_read_refuses_the_download_and_says_why(monkeypatch, tmp_path):
    h = _comparing(monkeypatch, tmp_path, comes=_games(12, 3), have=_games(12, 3), in_data_file=None)
    del h.client.objects[raw_store.page_key(h.copy, 1)]
    sources = _spy_on_the_stage(monkeypatch)
    failure, not_put_back = h.run().failures
    assert failure.check == UNREADABLE
    assert failure.detail.startswith("Our copy couldn't be read (a stored file is missing or damaged). ")
    assert "12 games, 3 of them with a result" in failure.detail
    assert "dlt" not in h.calls
    assert sources == [Source.RAW]  # tried, as the error may pass; a damaged copy can't be loaded
    assert not_put_back == NOT_PUT_BACK_FAILURE


def test_a_copy_that_cannot_be_read_is_accepted_with_both_numbers_named(monkeypatch, tmp_path):
    h = _comparing(monkeypatch, tmp_path, comes=_games(12, 3), have=_games(12, 3))
    del h.client.objects[raw_store.page_key(h.copy, 1)]
    result = run_or_raise(LEAGUE, SEASON, source=Source.API, run_id="r", accept=Accept(12, 3))
    assert result.loaded


@pytest.mark.parametrize(
    "stored",
    [[{"response": [{"marker": "another shape"}]}], [{"results": 380}], [["not a page"]]],
    ids=["no game numbers", "no response", "not an object"],
)
def test_a_copy_of_the_wrong_shape_is_unreadable_not_empty(monkeypatch, tmp_path, stored):
    h = Harness(monkeypatch, tmp_path, outcome_in_warehouse="passed")
    h.PAGES = _games(12)
    _seed_pull(h.client, YESTERDAY, stored, status="passed", rows=380)
    assert [f.check for f in h.run().failures] == [UNREADABLE]
    assert "dlt" not in h.calls


def test_a_file_store_that_goes_away_after_the_download_refuses_it(monkeypatch, tmp_path):
    h = _comparing(monkeypatch, tmp_path, comes=_games(12), have=_games(12))

    def away(*args, **kwargs):
        raise ConnectionError("the store does not answer")

    monkeypatch.setattr(h.client, "list_objects", away)
    [failure] = h.run().failures
    assert failure.check == UNREADABLE
    assert failure.detail.startswith("Our copy couldn't be read (the file store didn't answer). ")
    assert "dlt" not in h.calls


def test_the_errors_kind_is_logged_and_the_message_gives_a_plain_reason(monkeypatch, tmp_path, caplog):
    h = _comparing(monkeypatch, tmp_path, comes=_games(12, 3), have=_games(380, 161))
    error = "x" * 6000 + "\nsecond line"

    def away(*args, **kwargs):
        raise RuntimeError(error)

    monkeypatch.setattr(h.client, "list_objects", away)
    with caplog.at_level("WARNING", logger="football.stages"):
        [failure] = h.run().failures
    assert str(failure) == (
        "comparison: Our copy couldn't be read: Our copy couldn't be read (the log says why). "
        "The new download has 12 games, 3 of them with a result."
    )
    [said] = [r.getMessage() for r in caplog.records if r.getMessage().startswith("Could not read our copy")]
    assert said == "Could not read our copy of league=39 season=2025: RuntimeError"
    assert "second line" not in caplog.text  # the store's words can hold an address or a file's name


def test_a_rebuild_is_never_compared(monkeypatch, tmp_path):
    h = Harness(monkeypatch, tmp_path)
    _seed_pull(h.client, T0 - timedelta(days=2), _games(380, 161), status="passed")
    newest = _seed_pull(h.client, YESTERDAY, _games(12, 3), status="passed")
    result = h.run(source=Source.RAW)
    assert result.failures == []
    assert result.pull_id == newest


def test_check_only_says_what_would_be_refused_and_writes_nothing(monkeypatch, tmp_path):
    h = _comparing(monkeypatch, tmp_path, comes=_games(12), have=_games(380), in_data_file=None)
    sources = _spy_on_the_stage(monkeypatch)
    result = h.run(check_only=True)
    assert [f.check for f in result.failures] == [FEWER_GAMES]
    assert _outcome(h.client, h.pull_id) is None
    assert h.calls == [h.calls[0]] and h.calls[0].startswith("pull ")
    assert sources == []


def test_a_first_download_needs_no_copy(monkeypatch, tmp_path):
    h = _comparing(monkeypatch, tmp_path, comes=_games(12, 3))
    result = h.run()
    assert result.failures == [] and result.loaded


@pytest.mark.parametrize(("in_data_file", "loads"), [(None, [Source.RAW]), ("passed", [])])
def test_a_refusal_loads_our_copy_if_the_data_file_lacks_it(monkeypatch, tmp_path, in_data_file, loads):
    h = _comparing(monkeypatch, tmp_path, comes=_games(12), have=_games(380), in_data_file=in_data_file)
    sources = _spy_on_the_stage(monkeypatch)
    result = h.run(run_id="r")
    assert sources == loads
    assert [f.check for f in result.failures] == [FEWER_GAMES]
    assert not result.loaded
    assert ("dlt" in h.calls) is bool(loads)
    if loads:
        assert h.dlt_args[0] == h.copy


@pytest.mark.parametrize("fails", ["soda", "current"], ids=["its gates fail", "it raises"])
def test_our_copy_failing_to_load_never_hides_the_refusal(monkeypatch, tmp_path, caplog, fails):
    h = _comparing(monkeypatch, tmp_path, comes=_games(12), have=_games(380), in_data_file=None, **{fails: [SODA_FAIL]})
    result = h.run()
    assert result.failures[0].check == FEWER_GAMES
    # Where only the rebuild of fixtures_current raised, the pass is recorded, and the publish builds it again.
    assert result.failures[1:] == ([NOT_PUT_BACK_FAILURE] if fails == "soda" else [])
    assert _outcome(h.client, h.pull_id)["status"] == "failed"
    assert _outcome(h.client, h.pull_id)["failures"] == [str(result.failures[0])]
    assert any(r.levelname == "ERROR" and h.copy in r.getMessage() for r in caplog.records)


def _store_away(h, monkeypatch, times: int = 1000) -> None:
    """The next `times` listings of the store fail."""
    real = h.client.list_objects
    left = [times]

    def listing(*args, **kwargs):
        if left[0]:
            left[0] -= 1
            raise ConnectionError("the store does not answer")
        return real(*args, **kwargs)

    monkeypatch.setattr(h.client, "list_objects", listing)


def test_a_copy_that_could_not_be_looked_up_once_is_still_loaded(monkeypatch, tmp_path):
    h = _comparing(monkeypatch, tmp_path, comes=_games(12), have=_games(12), in_data_file=None)
    _store_away(h, monkeypatch, times=1)
    sources = _spy_on_the_stage(monkeypatch)
    assert [f.check for f in h.run().failures] == [UNREADABLE]
    assert sources == [Source.RAW]
    assert h.dlt_args[0] == h.copy


@pytest.mark.parametrize(("in_data_file", "failures"), [(None, 2), ("passed", 1)])
def test_a_copy_that_cannot_be_looked_up_at_all(monkeypatch, tmp_path, in_data_file, failures):
    h = _comparing(monkeypatch, tmp_path, comes=_games(12), have=_games(12), in_data_file=in_data_file)
    _store_away(h, monkeypatch)
    result = h.run()
    assert [f.check for f in result.failures][0] == UNREADABLE
    assert len(result.failures) == failures
    assert "dlt" not in h.calls


def test_a_season_that_we_never_had_is_never_said_to_be_missing(monkeypatch, tmp_path):
    h = _comparing(monkeypatch, tmp_path, comes=_games(12), in_data_file=None)
    sources = _spy_on_the_stage(monkeypatch)
    assert [f.check for f in h.run(accept=Accept(13)).failures] == [UNDER_ACCEPTED]
    assert sources == []


@pytest.mark.parametrize(("have", "have_copy"), [(None, False), (_games(380, 161), True)])
def test_a_refused_accept_says_whether_we_have_a_copy(monkeypatch, tmp_path, have, have_copy):
    h = _comparing(monkeypatch, tmp_path, comes=_games(12, 3), have=have)
    assert h.run(accept=Accept(13)).have_copy is have_copy


def test_a_copy_that_could_not_be_looked_up_is_not_said_to_be_missing(monkeypatch, tmp_path):
    h = _comparing(monkeypatch, tmp_path, comes=_games(12, 3), have=_games(380, 161))

    def away(*args, **kwargs):
        raise ConnectionError("no answer")

    monkeypatch.setattr(h.client, "list_objects", away)
    assert h.run(accept=Accept(13)).have_copy is True


def test_a_data_file_that_cannot_be_asked_counts_as_lacking_our_copy(monkeypatch, tmp_path, caplog):
    h = _comparing(monkeypatch, tmp_path, comes=_games(12), have=_games(380))

    def broken(db, league, season):
        raise OSError("the file is damaged")

    monkeypatch.setattr(stages, "holds_passed_pull", broken)
    result = h.run()
    assert [f.check for f in result.failures] == [FEWER_GAMES, "Our copy couldn't be put back"]
    assert any(r.levelname == "ERROR" and "data file" in r.getMessage() for r in caplog.records)


def test_check_only_adds_no_second_failure(monkeypatch, tmp_path):
    h = _comparing(monkeypatch, tmp_path, comes=_games(12), have=_games(380), in_data_file=None)
    assert [f.check for f in h.run(check_only=True).failures] == [FEWER_GAMES]


def test_a_refusal_is_logged_even_if_its_outcome_cannot_be_written(monkeypatch, tmp_path, caplog):
    h = _comparing(monkeypatch, tmp_path, comes=_games(12), have=_games(380))

    def away(*args, **kwargs):
        raise ConnectionError("the store does not answer")

    monkeypatch.setattr(stages, "write_outcome", away)
    with pytest.raises(ConnectionError):
        h.run()
    assert any("was refused" in r.getMessage() and FEWER_GAMES in r.getMessage() for r in caplog.records)


# --- Real chain: extractor (httpx.MockTransport), FakeMinio, dlt, DuckDB, dbt and Soda ---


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
        "teams": {"home": {"id": 1, "name": "A", "logo": "x"}, "away": {"id": 2, "name": "B", "logo": "y"}},
        "goals": {"home": home, "away": away},
        "score": {"halftime": {"home": ht[0], "away": ht[1]}},
    }


def _four():
    return [
        _item(1, "FT", 2, 1, (1, 0), "Thomas Bramall, England"),
        _item(2, "FT", 0, 0, (0, 0), "Sam Barrott, England"),
        _item(3, "NS"),
        _item(4, "PST"),
    ]


def _body(items) -> bytes:
    return json.dumps(
        {"errors": [], "results": len(items), "paging": {"current": 1, "total": 1}, "response": items}
    ).encode()


class Chain:
    """The real chain with only the network, crest downloads and (unless given a client) the bucket faked."""

    def __init__(self, monkeypatch, tmp_path, client=None, bucket=BUCKET):
        self.client = client or FakeMinio()
        self.db = tmp_path / "football.duckdb"
        self.crests = 0
        self.body = _body(_four())
        clock = (T0 + timedelta(minutes=n) for n in itertools.count())
        monkeypatch.setenv("RAPIDAPI_KEY", "k")
        monkeypatch.setenv("FOOTBALL_DUCKDB_PATH", str(self.db))
        monkeypatch.setattr(stages, "get_s3_client", lambda: self.client)
        monkeypatch.setattr(stages, "football_bucket", lambda: bucket)
        http = httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(200, content=self.body)))
        clock_now = partial(next, clock)
        monkeypatch.setattr(
            stages,
            "pull_fixtures",
            partial(extract.pull_fixtures, http=http, now=clock_now, sleep=lambda s: None),
        )
        monkeypatch.setattr(stages, "sync_crests_from_response", self._crests)

    def _crests(self, raw):
        self.crests += 1

    def run(self, source=Source.API, items=None, accept=None):
        if items is not None:
            self.body = _body(items)
        return run_league_season(LEAGUE, SEASON, source=source, run_id="run-1", accept=accept)

    def query(self, sql):
        con = duckdb.connect(str(self.db))
        try:
            return con.execute(sql).fetchall()
        finally:
            con.close()


def test_api_end_to_end_loads_and_marks_passed(monkeypatch, tmp_path):
    chain = Chain(monkeypatch, tmp_path)
    result = chain.run()
    assert result.failures == []
    assert result.loaded
    assert result.rows == 4
    assert sorted(r["fixture_id"] for r in result.rows_under_test) == [1, 2, 3, 4]
    assert chain.crests == 1
    assert _outcome(chain.client, result.pull_id)["status"] == "passed"
    latest = raw_store.latest_passed_pull(chain.client, BUCKET, LEAGUE, SEASON)
    assert latest is not None and latest.pull_id == result.pull_id
    assert pull_outcome(chain.db, result.pull_id) == "passed"
    assert chain.query("SELECT count(*) FROM main.fixtures_current") == [(4,)]


def test_duplicate_fixture_id_fails_soda_and_dbt_and_marks_failed(monkeypatch, tmp_path):
    chain = Chain(monkeypatch, tmp_path)
    # Not a full duplicate (staging collapses those): the same id with a different score.
    result = chain.run(items=[*_four(), _item(1, "FT", 3, 3, (1, 1), "Someone Else, England")])
    assert {f.tool for f in result.failures} == {"soda", "dbt"}
    assert not result.loaded
    assert chain.crests == 0
    outcome = _outcome(chain.client, result.pull_id)
    assert outcome["status"] == "failed"
    assert outcome["failures"] == [str(f) for f in result.failures]
    assert result.rows == 5


def test_an_accepted_download_still_passes_the_other_checks(monkeypatch, tmp_path):
    chain = Chain(monkeypatch, tmp_path)
    ours = chain.run().pull_id
    # One game where we have four, and it comes twice with different scores.
    smaller = [_four()[0], _item(1, "FT", 3, 3, (1, 1), "Someone Else, England")]
    assert {f.check for f in chain.run(items=smaller).failures} == {FEWER_GAMES}
    result = chain.run(items=smaller, accept=Accept(1, 1))
    assert {f.tool for f in result.failures} == {"soda", "dbt"}
    assert not result.loaded
    assert _outcome(chain.client, result.pull_id)["status"] == "failed"
    latest = raw_store.latest_passed_pull(chain.client, BUCKET, LEAGUE, SEASON)
    assert latest is not None and latest.pull_id == ours


def test_finished_without_score_fails_soda_only(monkeypatch, tmp_path):
    chain = Chain(monkeypatch, tmp_path)
    result = chain.run(items=[*_four()[1:], _item(1, "FT")])
    assert {f.tool for f in result.failures} == {"soda"}
    assert not result.loaded
    assert _outcome(chain.client, result.pull_id)["status"] == "failed"


def test_empty_api_response_is_saved_and_marked_empty_not_failed(monkeypatch, tmp_path):
    chain = Chain(monkeypatch, tmp_path)
    result = chain.run(items=[])
    assert result.empty
    assert result.failures == []
    assert not result.loaded
    assert chain.crests == 0
    assert result.rows == 0
    # The pull is saved, and marked empty: no gates ran, nothing was loaded into the warehouse.
    assert raw_store.page_key(result.pull_id, 1) in chain.client.objects
    assert _outcome(chain.client, result.pull_id)["status"] == "empty"
    assert raw_store.latest_passed_pull(chain.client, BUCKET, LEAGUE, SEASON) is None
    assert not chain.db.exists() or chain.query(
        "SELECT count(*) FROM information_schema.tables WHERE table_name = 'fixtures_under_test'"
    ) == [(0,)]


def test_empty_api_response_does_not_raise_from_run_or_raise(monkeypatch, tmp_path):
    chain = Chain(monkeypatch, tmp_path)
    chain.body = _body([])
    result = run_or_raise(LEAGUE, SEASON, source=Source.API, run_id="r")
    assert result.empty and not result.loaded


def test_empty_legacy_pull_on_rebuild_is_empty_not_failed(monkeypatch, tmp_path):
    chain = Chain(monkeypatch, tmp_path)
    pull_id = _seed_pull(chain.client, T0, [{"errors": [], "results": 0, "response": []}], status="passed")
    before = dict(chain.client.objects)
    result = chain.run(source=Source.RAW)
    assert result.empty and result.failures == [] and not result.loaded
    assert result.pull_id == pull_id
    assert chain.client.objects == before  # a rebuild never rewrites an old pull's outcome


def test_empty_check_only_writes_nothing(monkeypatch, tmp_path):
    chain = Chain(monkeypatch, tmp_path)
    chain.body = _body([])
    result = run_league_season(LEAGUE, SEASON, source=Source.API, check_only=True, run_id="r")
    assert result.empty and result.failures == []
    assert result.pull_id
    assert _outcome(chain.client, result.pull_id) is None


def test_awarded_match_with_half_time_above_full_time_passes(monkeypatch, tmp_path):
    # Ligue 1 2013, Nantes v Bastia: awarded 0-3 (AWD, "Technical Loss") after a 1-0 half-time.
    chain = Chain(monkeypatch, tmp_path)
    result = chain.run(items=[*_four()[1:], _item(1, "AWD", 0, 3, (1, 0))])
    assert result.failures == []
    assert result.loaded


def test_played_match_with_half_time_above_full_time_still_fails(monkeypatch, tmp_path):
    chain = Chain(monkeypatch, tmp_path)
    result = chain.run(items=[*_four()[1:], _item(1, "FT", 0, 3, (1, 0))])
    assert [f.check for f in result.failures] == ["Half-time goals do not exceed full-time"]


def test_failed_api_pull_never_becomes_latest_passed(monkeypatch, tmp_path):
    chain = Chain(monkeypatch, tmp_path)
    good = chain.run()
    bad = chain.run(items=[*_four(), _item(2, "FT", 5, 5, (1, 1))])
    assert good.passed and not bad.passed
    latest = raw_store.latest_passed_pull(chain.client, BUCKET, LEAGUE, SEASON)
    assert latest is not None and latest.pull_id == good.pull_id
    rows = chain.query("SELECT DISTINCT pull_id FROM main.fixtures_current")
    assert rows == [(good.pull_id,)]
    rebuilt = chain.run(source=Source.RAW)
    assert rebuilt.pull_id == good.pull_id
    assert rebuilt.loaded


def test_rebuild_into_deleted_warehouse_refills_without_duplicates(monkeypatch, tmp_path):
    chain = Chain(monkeypatch, tmp_path)
    first = chain.run()
    assert first.loaded
    chain.db.unlink()
    for _ in range(2):
        result = chain.run(source=Source.RAW)
        assert result.failures == []
        assert result.loaded
        assert result.pull_id == first.pull_id
        # Current after the first rebuild already, and no duplicates after the second.
        assert chain.query("SELECT count(*) FROM main.fixtures_current") == [(4,)]
    assert chain.query("SELECT count(*) FROM raw_api_football.fixtures") == [(4,)]
    assert chain.query("SELECT count(*) FROM raw_api_football.pull_outcomes") == [(1,)]
    # The rebuild wrote nothing to the bucket: one outcome, from the API run.
    outcomes = [k for k in chain.client.objects if k.endswith("_outcome.json")]
    assert outcomes == [raw_store.outcome_key(first.pull_id)]


def test_broken_fixtures_current_does_not_fail_the_gate_for_a_clean_pull(monkeypatch, tmp_path):
    chain = Chain(monkeypatch, tmp_path)
    bad = chain.run(items=[*_four(), _item(1, "FT", 3, 3, (1, 1), "Someone Else, England")])
    assert not bad.passed
    # A bad passed outcome (as if decided by mistake) makes fixtures_current hold duplicate fixture ids.
    record_outcome(chain.db, bad.pull_id, "passed")
    # The gate for a clean new pull builds only +fixtures_under_test, so the broken current state
    # does not fail it; the post-load build then makes the clean pull current.
    result = chain.run(items=_four())
    assert result.failures == []
    assert result.loaded
    assert chain.query("SELECT DISTINCT pull_id FROM main.fixtures_current") == [(result.pull_id,)]


def test_dbt_failure_leaves_no_stale_under_test_for_soda(monkeypatch, tmp_path):
    chain = Chain(monkeypatch, tmp_path)
    first = chain.run()
    assert first.passed
    assert chain.query("SELECT count(*) FROM main.fixtures_under_test") == [(4,)]
    monkeypatch.setattr(stages, "run_dbt", lambda db, pull_id, *, select=None: [DBT_FAIL])
    result = chain.run()
    assert not result.passed
    assert not result.loaded
    assert DBT_FAIL in result.failures
    assert any(f.tool == "soda" for f in result.failures)  # an error, not a report on the old rows
    assert chain.query("SELECT count(*) FROM information_schema.tables WHERE table_name = 'fixtures_under_test'") == [
        (0,)
    ]


def test_post_load_build_never_builds_the_serving_marts():
    """A mart failure must stop only the publish, never fail a league-season: the post-load build
    selects fixtures_current alone; the marts (and their seeds) are the publisher's."""
    assert POST_LOAD_SELECT.split() == ["fixtures_current"]
    assert not set(POST_LOAD_SELECT.split()) & set(SERVING_MARTS)


def test_the_update_reloads_every_hand_kept_list():
    assert {path.stem for path in (DBT_PROJECT_DIR / "seeds").glob("*.csv")} <= set(CURRENT_SELECT.split())


def test_loaded_league_season_builds_current_but_no_mart(monkeypatch, tmp_path):
    chain = Chain(monkeypatch, tmp_path)
    assert chain.run().loaded
    assert chain.query("SELECT count(*) FROM main.fixtures_current") == [(4,)]
    built = {name for (name,) in chain.query("SELECT table_name FROM information_schema.tables")}
    assert not built & {
        *SERVING_MARTS,
        "int_matches",
        "int_elo_ratings",
        "table_places",
        "team_codes",
        "league_ladder",
        "league_notes",
        "points_deductions",
    }


def test_our_copy_is_put_back_even_if_the_refusal_cannot_be_written(monkeypatch, tmp_path):
    chain = Chain(monkeypatch, tmp_path)
    ours = chain.run().pull_id
    chain.db.unlink()

    def away(*args, **kwargs):
        raise ConnectionError("the store does not answer")

    monkeypatch.setattr(stages, "write_outcome", away)
    with pytest.raises(ConnectionError, match="the store does not answer"):
        chain.run(items=[_four()[0]])
    assert holds_passed_pull(chain.db, LEAGUE, SEASON)
    assert chain.query("SELECT DISTINCT pull_id FROM main.fixtures_current") == [(ours,)]
