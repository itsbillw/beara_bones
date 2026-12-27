"""The publisher: copy the serving marts from DuckDB into Postgres serving.* and swap them in at once."""

import json
import shutil
import threading
from pathlib import Path

import duckdb
import psycopg
import pytest
from psycopg import sql

from football import serving
from football.gates import SERVING_MARTS, GateFailure
from football.serving import PublishResult, ensure_serving_schema, publish_marts
from football.testing import build_marts

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "marts"


def _page(name: str) -> dict:
    page: dict = json.loads((FIXTURES / f"{name}.json").read_text())
    return page


@pytest.fixture(scope="module")
def big_warehouse(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return build_marts(
        tmp_path_factory.mktemp("big"),
        {
            (39, 2025): _page("league39_six_teams"),
            (998, 2025): _page("league998_ten_teams"),
            (997, 2025): _page("league997_six_teams"),
            (357, 2010): _page("empty"),
        },
    )


@pytest.fixture(scope="module")
def small_warehouse(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return build_marts(tmp_path_factory.mktemp("small"), {(997, 2025): _page("league997_six_teams")})


def _copy(db: Path, tmp_path: Path, name: str) -> Path:
    """A private copy of a module warehouse, so a publish's dbt build can't touch another test's."""
    (tmp_path / name).mkdir()
    return Path(shutil.copy(db, tmp_path / name / "football.duckdb"))


def _mart_counts(db: Path) -> dict[str, int]:
    con = duckdb.connect(str(db), read_only=True)
    try:
        return {t: con.execute(f"select count(*) from main.{t}").fetchone()[0] for t in SERVING_MARTS}  # nosec B608
    finally:
        con.close()


def _serving_tables(conninfo: str) -> set[str]:
    with psycopg.connect(conninfo) as conn:
        rows = conn.execute("select table_name from information_schema.tables where table_schema = 'serving'")
        return {r[0] for r in rows}


def _serving_counts(conninfo: str) -> dict[str, int]:
    with psycopg.connect(conninfo) as conn:
        return {
            t: conn.execute(sql.SQL("select count(*) from serving.{}").format(sql.Identifier(t))).fetchone()[0]
            for t in SERVING_MARTS
        }


def _log_rows(conninfo: str) -> list[tuple]:
    with psycopg.connect(conninfo) as conn:
        rows: list[tuple] = conn.execute(
            "select run_id, rows, seconds, dbt_seconds, copy_seconds from serving.publish_log order by id"
        ).fetchall()
        return rows


@pytest.fixture
def no_dbt(monkeypatch: pytest.MonkeyPatch) -> None:
    """Skip the dbt rebuild: the module warehouses are already built."""
    monkeypatch.setattr(serving, "run_dbt", lambda *args, **kwargs: [])


def test_publish_creates_tables_and_log(tmp_path, big_warehouse, pg_conninfo, monkeypatch):
    db = _copy(big_warehouse, tmp_path, "a")
    selects = []
    real_run_dbt = serving.run_dbt
    monkeypatch.setattr(
        serving,
        "run_dbt",
        lambda db_path, pull_id, *, select=None: (
            selects.append(select) or real_run_dbt(db_path, pull_id, select=select)
        ),
    )

    result = publish_marts(db, pg_conninfo, run_id="run-1")

    assert selects == ["fixtures_current+ table_places team_codes league_ladder league_notes points_deductions"]
    assert result.published, result.failures
    expected = _mart_counts(db)
    assert result.rows == expected
    assert list(result.rows) == list(SERVING_MARTS)
    assert _serving_tables(pg_conninfo) == set(SERVING_MARTS) | {"publish_log"}
    assert _serving_counts(pg_conninfo) == expected
    [(run_id, rows, seconds, dbt_seconds, copy_seconds)] = _log_rows(pg_conninfo)
    assert (run_id, rows) == ("run-1", expected)
    assert seconds == pytest.approx(result.seconds)
    assert (dbt_seconds, copy_seconds) == pytest.approx((result.dbt_seconds, result.copy_seconds))
    assert result.dbt_seconds > 0 and result.copy_seconds > 0
    assert result.seconds == pytest.approx(result.dbt_seconds + result.copy_seconds)
    total = sum(expected.values())
    assert str(result) == (
        f"published {len(SERVING_MARTS)} tables, {total:,} rows in {result.seconds:.1f}s"
        f" (dbt {result.dbt_seconds:.1f}s, copy {result.copy_seconds:.1f}s)"
    )


def test_published_values_round_trip(tmp_path, big_warehouse, pg_conninfo, no_dbt):
    db = _copy(big_warehouse, tmp_path, "a")
    publish_marts(db, pg_conninfo, run_id="run-1")

    order = "order by league, season, fixture_id"
    con = duckdb.connect(str(db), read_only=True)
    try:
        con.execute("set TimeZone = 'UTC'")
        want = con.execute(f"select fixture_id, date, k, in_page, venue_name from main.fct_matches {order}").fetchall()  # nosec B608
        want_ppg = con.execute(
            "select team_key, ppg from main.fct_team_season order by league, season, team_key"
        ).fetchall()
    finally:
        con.close()
    with psycopg.connect(pg_conninfo) as conn:
        got = conn.execute(
            f"select fixture_id, date, k, in_page, venue_name from serving.fct_matches {order}"
        ).fetchall()  # nosec B608
        got_ppg = conn.execute(
            "select team_key, ppg from serving.fct_team_season order by league, season, team_key"
        ).fetchall()
        types = dict(
            conn.execute(
                "select column_name, data_type from information_schema.columns"
                " where table_schema = 'serving' and table_name = 'fct_matches'"
            ).fetchall()
        )
        indexes = {
            r[0] for r in conn.execute("select indexname from pg_indexes where schemaname = 'serving'").fetchall()
        }
    assert got == want
    assert all(d.utcoffset() is not None for _, d, *_ in got)
    assert got_ppg == want_ppg
    assert types["date"] == "timestamp with time zone"
    assert types["round_number"] == "integer"
    assert types["in_page"] == "boolean"
    assert types["venue_name"] == "text"
    assert {
        "fct_matches_league_season_idx",
        "fct_matches_home_team_id_idx",
        "fct_matches_league_id_league_season_date_idx",  # the Fixture admin's default ordering and filters
        "fct_head_to_head_team_a_team_b_idx",
    } <= indexes
    assert not any("_next" in name for name in indexes)


def test_failed_marts_do_not_publish(tmp_path, big_warehouse, pg_conninfo, monkeypatch):
    db = _copy(big_warehouse, tmp_path, "a")
    failure = GateFailure("dbt", "fct_matches", "boom")
    monkeypatch.setattr(serving, "run_dbt", lambda *args, **kwargs: [failure])

    result = publish_marts(db, pg_conninfo, run_id="run-1")

    assert not result.published
    assert result.failures == [failure]
    assert result.rows == {}
    assert str(result) == "not published: 1 failure(s): dbt: fct_matches: boom"
    with psycopg.connect(pg_conninfo) as conn:
        assert conn.execute("select count(*) from pg_namespace where nspname = 'serving'").fetchone() == (0,)


def test_failed_copy_keeps_old_tables(tmp_path, big_warehouse, small_warehouse, pg_conninfo, no_dbt, monkeypatch):
    first = _copy(big_warehouse, tmp_path, "a")
    publish_marts(first, pg_conninfo, run_id="run-1")
    before = _serving_counts(pg_conninfo)

    real_copy = serving._copy_mart
    calls = []

    def copy_then_fail(*args, **kwargs):
        calls.append(args)
        if len(calls) == 3:
            raise RuntimeError("copy died")
        return real_copy(*args, **kwargs)

    monkeypatch.setattr(serving, "_copy_mart", copy_then_fail)
    with pytest.raises(RuntimeError, match="copy died"):
        publish_marts(_copy(small_warehouse, tmp_path, "b"), pg_conninfo, run_id="run-2")

    assert _serving_counts(pg_conninfo) == before
    assert _serving_tables(pg_conninfo) == set(SERVING_MARTS) | {"publish_log"}
    assert [r[0] for r in _log_rows(pg_conninfo)] == ["run-1"]


def test_reader_sees_old_or_new_set(tmp_path, big_warehouse, small_warehouse, pg_conninfo, no_dbt, monkeypatch):
    first, second = SERVING_MARTS[0], SERVING_MARTS[1]  # the swap takes them in this order
    old_db, new_db = _copy(big_warehouse, tmp_path, "a"), _copy(small_warehouse, tmp_path, "b")
    old, new = _mart_counts(old_db), _mart_counts(new_db)
    assert (old[first], old[second]) != (new[first], new[second])
    publish_marts(old_db, pg_conninfo, run_id="run-1")

    filled, go = threading.Event(), threading.Event()
    real_swap = serving._swap

    def paused_swap(*args, **kwargs):
        filled.set()
        assert go.wait(30)
        return real_swap(*args, **kwargs)

    monkeypatch.setattr(serving, "_swap", paused_swap)
    outcome: list = []
    publisher = threading.Thread(target=lambda: outcome.append(publish_marts(new_db, pg_conninfo, run_id="run-2")))
    publisher.start()
    try:
        assert filled.wait(60)
        query = sql.SQL("select count(*) from serving.{}")
        with psycopg.connect(pg_conninfo) as reader:
            with reader.transaction():
                a = reader.execute(query.format(sql.Identifier(first))).fetchone()[0]
                go.set()  # the swap now waits for this transaction's lock on `first`
                b = reader.execute(query.format(sql.Identifier(second))).fetchone()[0]
                assert not outcome  # the publish can't commit while this transaction holds `first`
            assert (a, b) == (old[first], old[second])
    finally:
        go.set()
        publisher.join(60)
    assert outcome and outcome[0].published
    counts = _serving_counts(pg_conninfo)
    assert (counts[first], counts[second]) == (new[first], new[second])


def _serving_oids(conninfo: str) -> dict[str, int]:
    """The committed serving tables' oids, read from the catalog (no table locks)."""
    with psycopg.connect(conninfo, autocommit=True) as conn:
        rows = conn.execute(
            "select c.relname, c.oid::bigint from pg_class c join pg_namespace n on n.oid = c.relnamespace"
            " where n.nspname = 'serving' and c.relkind = 'r' and c.relname <> 'publish_log'"
        ).fetchall()
        return dict(rows)


def test_swap_commits_every_table_at_once(tmp_path, big_warehouse, pg_conninfo, no_dbt, monkeypatch):
    db = _copy(big_warehouse, tmp_path, "a")
    publish_marts(db, pg_conninfo, run_id="run-1")
    before = _serving_oids(pg_conninfo)
    assert set(before) == set(SERVING_MARTS)

    seen_mid_swap = []
    real_swap = serving._swap

    def swap_then_look(*args, **kwargs):
        real_swap(*args, **kwargs)
        seen_mid_swap.append(_serving_oids(pg_conninfo))  # every table swapped, nothing committed yet

    monkeypatch.setattr(serving, "_swap", swap_then_look)
    publish_marts(db, pg_conninfo, run_id="run-2")

    assert seen_mid_swap == [before]
    after = _serving_oids(pg_conninfo)
    assert set(after) == set(SERVING_MARTS)
    assert not set(after.values()) & set(before.values())


def test_publish_is_repeatable(tmp_path, big_warehouse, pg_conninfo):
    db = _copy(big_warehouse, tmp_path, "a")
    one = publish_marts(db, pg_conninfo, run_id="run-1")
    two = publish_marts(db, pg_conninfo, run_id="run-2")

    assert one.published and two.published
    assert one.rows == two.rows == _serving_counts(pg_conninfo)
    assert [r[0] for r in _log_rows(pg_conninfo)] == ["run-1", "run-2"]
    assert _serving_tables(pg_conninfo) == set(SERVING_MARTS) | {"publish_log"}


def test_unknown_type_raises(tmp_path, pg_conninfo, no_dbt, monkeypatch):
    db = tmp_path / "odd.duckdb"
    con = duckdb.connect(str(db))
    con.execute("create table main.fct_matches as select 1::hugeint as big")
    con.close()
    monkeypatch.setattr(serving, "SERVING_MARTS", ("fct_matches",))

    with pytest.raises(ValueError, match="HUGEINT"):
        publish_marts(db, pg_conninfo, run_id="run-1")

    assert _serving_tables(pg_conninfo) == {"publish_log"}


def test_ensure_serving_schema_is_idempotent(pg_conninfo):
    ensure_serving_schema(pg_conninfo)
    ensure_serving_schema(pg_conninfo)
    assert _serving_tables(pg_conninfo) == {"publish_log"}


def test_result_strings():
    published = PublishResult(
        rows={"a": 1000, "b": 234}, seconds=14.24, failures=[], dbt_seconds=9.0, copy_seconds=5.24
    )
    assert str(published) == "published 2 tables, 1,234 rows in 14.2s (dbt 9.0s, copy 5.2s)"
    failures = [GateFailure("dbt", "x", "y"), GateFailure("dbt", "z", "w")]
    assert str(PublishResult(rows={}, seconds=1.0, failures=failures)) == "not published: 2 failure(s): dbt: x: y"


def test_ensure_serving_schema_adds_the_split_to_an_older_publish_log(pg_conninfo):
    with psycopg.connect(pg_conninfo) as conn:
        conn.execute("CREATE SCHEMA serving")
        conn.execute(
            "CREATE TABLE serving.publish_log (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,"
            " run_id text NOT NULL, finished_at timestamptz NOT NULL DEFAULT now(), rows jsonb NOT NULL,"
            " seconds double precision NOT NULL)"
        )
    ensure_serving_schema(pg_conninfo)
    assert _log_rows(pg_conninfo) == []  # the query names dbt_seconds and copy_seconds


def test_every_serving_mart_has_an_index_entry():
    assert list(serving.SERVING_INDEXES) == list(SERVING_MARTS)


def test_a_reader_holding_a_lock_fails_the_publish_cleanly(
    tmp_path, big_warehouse, small_warehouse, pg_conninfo, no_dbt, monkeypatch
):
    """The swap waits at most SWAP_LOCK_TIMEOUT for a reader; then the publish fails and the old set stays."""
    publish_marts(_copy(big_warehouse, tmp_path, "a"), pg_conninfo, run_id="run-1")
    before = _serving_counts(pg_conninfo)
    monkeypatch.setattr(serving, "SWAP_LOCK_TIMEOUT", "200ms")
    with psycopg.connect(pg_conninfo) as reader, reader.transaction():
        reader.execute("select count(*) from serving.fct_head_to_head")  # holds ACCESS SHARE until the end
        with pytest.raises(serving.PublishBusy, match="still in place"):
            publish_marts(_copy(small_warehouse, tmp_path, "b"), pg_conninfo, run_id="run-2")
    assert _serving_counts(pg_conninfo) == before
    assert _serving_tables(pg_conninfo) == set(SERVING_MARTS) | {"publish_log"}
    assert [r[0] for r in _log_rows(pg_conninfo)] == ["run-1"]


def test_every_table_is_analyzed_before_the_swap(tmp_path, big_warehouse, pg_conninfo, no_dbt):
    publish_marts(_copy(big_warehouse, tmp_path, "a"), pg_conninfo, run_id="run-1")
    with psycopg.connect(pg_conninfo) as conn:
        analyzed = dict(
            conn.execute(
                "select relname, last_analyze is not null from pg_stat_user_tables where schemaname = 'serving'"
            ).fetchall()
        )
    assert {mart: analyzed.get(mart) for mart in SERVING_MARTS} == dict.fromkeys(SERVING_MARTS, True)
