"""The dbt marts (team identity, league-seasons, matchweeks, tables, team stats, records, game state)
built from hand-made fixture pages."""

import csv
import json
import zlib
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import duckdb
import pytest

from football.api_pages import api_page
from football.elo import EloGame, rate
from football.gates import DBT_PROJECT_DIR, SERVING_MARTS, last_build, run_dbt
from football.team_keys import team_key
from football.testing import build_marts, league_rows, story_pages
from tests.test_elo import _fixture_games

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "marts"


def _page(name: str) -> dict:
    page: dict = json.loads((FIXTURES / f"{name}.json").read_text())
    return page


def _query(db: Path, sql: str) -> list:
    con = duckdb.connect(str(db), read_only=True)
    try:
        return list(con.execute(sql).fetchall())
    finally:
        con.close()


# Expected values are the short names the site showed before the marts (Project D).
SHORT_NAMES = {
    "1. FC Köln": "1KÖ",
    "AC Milan": "AMI",
    "AFC Bournemouth": "BOU",
    "Arsenal": "ARS",
    "Borussia Dortmund": "BDO",
    "Juventus": "JUV",
    "Liverpool": "LIV",
    "Manchester City": "MCI",
    "Manchester United": "MUN",
    "Paris Saint Germain": "PSA",
    "Real Madrid": "RMA",
    "Tottenham": "TOT",
}


def test_short_names_match_python(tmp_path):
    db = build_marts(tmp_path, {(996, 2025): _page("names")})
    assert dict(_query(db, "select name, short_name from main.dim_team")) == SHORT_NAMES


def _warnings(db: Path) -> set[str]:
    """The checks that warned in the warehouse's last build."""
    results = last_build(db, since=datetime(2000, 1, 1, tzinfo=UTC))
    return {r["unique_id"].split(".")[2] for r in results if r["status"] == "warn"}


def _one_game(home: tuple[int, str], away: tuple[int, str], league: int = 40, season: int = 2025) -> dict:
    # A number of its own for each league-season: the same number in two of them fails a gate.
    row = {"fixture_id": league * 10_000 + season, "date": datetime(2025, 8, 16, 14, tzinfo=UTC), "status_short": "NS"}
    row |= {"league_name": "L", "league_round": "Regular Season - 1", "home_team_id": home[0]}
    row |= {"home_team_name": home[1], "away_team_id": away[0], "away_team_name": away[1]}
    return api_page(league, season, [row])


NEW_CODES = {
    (1356, "Blackpool"): "BPL", (3850, "Drogheda United"): "DRO", (535, "Malaga"): "MGA",
    (82, "Montpellier"): "MTP", (102, "Nancy"): "NCY", (652, "Shamrock Rovers"): "SHA",
    (3842, "Sligo Rovers"): "SLI", (720, "Valladolid"): "VLD",
}  # fmt: skip


def test_the_code_list_is_the_designs():
    rows = csv.DictReader((DBT_PROJECT_DIR / "seeds" / "team_codes.csv").open())
    assert {(int(r["team_id"]), r["name"]): r["code"] for r in rows} == NEW_CODES


def test_a_listed_club_has_its_own_code_in_both_team_tables(tmp_path):
    db = build_marts(tmp_path, {(40, 2025): _one_game((1356, "Blackpool"), (67, "Blackburn"))})
    for table in ("dim_team", "dim_team_season"):
        assert dict(_query(db, f"select name, short_name from main.{table}")) == {
            "Blackpool": "BPL",
            "Blackburn": "BLA",
        }
    assert "warn_shared_team_codes" not in _warnings(db)


def test_two_clubs_with_one_code_only_warn(tmp_path):
    db = build_marts(tmp_path, {(40, 2025): _one_game((1, "Monaco"), (2, "Montrose"))})  # asserts the build passed
    assert "warn_shared_team_codes" in _warnings(db)


def test_a_playoff_only_club_on_a_rivals_code_warns(tmp_path):
    page = _one_game((1, "Monaco"), (3, "Lens"))
    row = {"fixture_id": 2, "date": datetime(2026, 5, 16, 14, tzinfo=UTC), "status_short": "NS"}
    row |= {"league_name": "L", "league_round": "Relegation Round", "home_team_id": 3, "home_team_name": "Lens"}
    row |= {"away_team_id": 2, "away_team_name": "Montrose"}
    page["response"] += api_page(40, 2025, [row])["response"]
    page["results"] = len(page["response"])
    db = build_marts(tmp_path, {(40, 2025): page})
    assert _query(db, "select name from main.dim_team_season order by name") == [("Lens",), ("Monaco",)]
    assert "warn_shared_team_codes" in _warnings(db)


def test_zones_seed_and_default(tmp_path):
    db = build_marts(
        tmp_path,
        {
            (39, 2025): _page("league39_six_teams"),
            (998, 2025): _page("league998_ten_teams"),
            (997, 2025): _page("league997_six_teams"),
        },
    )
    zones = {league: json.loads(z) for league, z in _query(db, "select league, zones from main.dim_league_season")}
    assert zones[39] == [
        {"from": 1, "to": 4, "label": "Champions League", "kind": "ucl"},
        {"from": 5, "to": 5, "label": "Europa League", "kind": "uel"},
        {"from": 18, "to": 20, "label": "Relegation", "kind": "rel"},
    ]
    assert zones[998] == [
        {"from": 1, "to": 4, "label": "Top four", "kind": "ucl"},
        {"from": 8, "to": 10, "label": "Relegation", "kind": "rel"},
    ]
    assert zones[997] == []


def test_empty_league_season_has_no_rows(tmp_path):
    db = build_marts(tmp_path, {(357, 2010): _page("empty"), (997, 2025): _page("league997_six_teams")})
    assert _query(db, "select count(*) from main.dim_league_season where league = 357") == [(0,)]
    assert _query(db, "select count(*) from main.int_matches where league = 357") == [(0,)]
    assert _query(db, "select count(*) from main.int_team_matches where league = 357") == [(0,)]


def test_empty_only_warehouse_builds_with_no_rows(tmp_path):
    db = build_marts(tmp_path, {(357, 2010): _page("empty")})
    for model in (
        "int_matches",
        "int_team_matches",
        "int_team_keys",
        "dim_team",
        "dim_league_season",
        "fct_matches",
        "fct_matchweeks",
        "fct_standings_by_round",
        "fct_team_season",
        "fct_season_records",
        "fct_game_state",
        "int_fixture_timing",
        "int_seasons",
        "dim_season_fixtures",
        "fct_fixture_labels",
        "int_team_moves",
        "fct_team_moves",
        "fct_points_deductions",
        "dim_season_table",
    ):
        assert _query(db, f"select count(*) from main.{model}") == [(0,)], model


def test_team_without_api_id_gets_the_python_key_and_no_crest(tmp_path):
    db = build_marts(tmp_path, {(995, 2025): _page("mixed_stages")})
    expected = -(zlib.crc32(b"Some FC") % 10**8) - 1
    assert team_key(None, "Some FC") == expected
    assert _query(db, "select team_key, team_id, has_crest from main.dim_team where name = 'Some FC'") == [
        (expected, None, False)
    ]
    # It appears on both sides of the regular matches and is never given a positive key.
    assert _query(db, "select count(*) from main.int_team_matches where team_key = " + str(expected)) == [(2,)]
    assert _query(db, "select has_crest from main.dim_team where name = 'Alpha'") == [(True,)]


def test_playoff_rows_leave_the_page_unless_nothing_is_regular(tmp_path):
    db = build_marts(tmp_path, {(995, 2025): _page("mixed_stages"), (994, 2025): _page("cup_only")})
    rows = _query(db, "select league, stage, in_page from main.int_matches order by league, fixture_id")
    assert rows == [(994, "playoff", True), (995, "regular", True), (995, "regular", True), (995, "playoff", False)]
    assert _query(db, "select team_count, total_rounds from main.dim_league_season where league = 995") == [(2, 2)]


def test_team_matches_have_two_ordered_sides_with_half_time_state(tmp_path):
    db = build_marts(tmp_path, {(995, 2025): _page("mixed_stages")})
    rows = _query(
        db,
        "select seq, is_home, gf, ga, result, points, ht_state from main.int_team_matches "
        "where team_key = 1 order by seq",
    )
    assert rows == [(1, True, 2, 1, "W", 3, "lead"), (2, False, 0, 0, "D", 1, "level")]


VIEWS = ("overall", "home", "away", "form", "ht")


def test_matchweeks_of_a_numbered_season(tmp_path):
    db = build_marts(tmp_path, {(39, 2025): _page("league39_six_teams")})
    weeks = _query(db, "select k, label, short, round, games from main.fct_matchweeks order by k")
    assert weeks[0] == (0, "Start", None, 0, 0)
    rounds = _query(db, "select total_rounds from main.dim_league_season")[0][0]
    assert [w[1:4] for w in weeks[1:]] == [(f"Matchweek {r}", f"MW{r}", r) for r in range(1, rounds + 1)]
    games = [w[4] for w in weeks]
    assert games == sorted(games)
    assert games[-1] == _query(db, "select count(*) from main.int_matches where state = 'played' and in_page")[0][0]


def test_every_team_has_one_row_per_matchweek_and_view_with_positions_1_to_n(tmp_path):
    db = build_marts(tmp_path, {(39, 2025): _page("league39_six_teams"), (995, 2025): _page("mixed_stages")})
    for league, teams in ((39, 6), (995, 2)):
        ks = _query(db, f"select count(*) from main.fct_matchweeks where league = {league}")[0][0]
        assert _query(db, f"select count(*) from main.fct_standings_by_round where league = {league}") == [
            (teams * ks * len(VIEWS),)
        ]
        positions = _query(
            db,
            f"select k, view, list(pos order by pos) from main.fct_standings_by_round "
            f"where league = {league} group by all",
        )
        assert len(positions) == ks * len(VIEWS)
        assert all(p == list(range(1, teams + 1)) for _, _, p in positions)


def test_last_overall_table_totals_every_counted_game(tmp_path):
    db = build_marts(tmp_path, {(998, 2025): _page("league998_ten_teams")})
    table = _query(
        db,
        "select team_key, p, gf, ga, pts from main.fct_standings_by_round "
        "where view = 'overall' and k = (select max(k) from main.fct_matchweeks) order by team_key",
    )
    totals = _query(
        db,
        "select team_key, count(*), sum(gf), sum(ga), sum(points) from main.int_team_matches "
        "group by team_key order by team_key",
    )
    assert table == totals
    pts = [
        r[0]
        for r in _query(
            db,
            "select pts from main.fct_standings_by_round where view = 'overall' "
            "and k = (select max(k) from main.fct_matchweeks) order by pos",
        )
    ]
    assert pts == sorted(pts, reverse=True)


def test_fct_matches_keeps_every_fixture_and_gives_played_page_games_a_k(tmp_path):
    db = build_marts(tmp_path, {(995, 2025): _page("mixed_stages"), (994, 2025): _page("cup_only")})
    rows = _query(db, "select league, fixture_id, stage, in_page, k from main.fct_matches order by league, fixture_id")
    assert rows == [
        (994, 500, "playoff", True, 1),
        (995, 400, "regular", True, 1),
        (995, 401, "regular", True, 2),
        (995, 402, "playoff", False, None),
    ]
    keys = _query(db, "select match_key from main.fct_matches order by league, fixture_id")
    assert keys == [("994-2025-500",), ("995-2025-400",), ("995-2025-401",), ("995-2025-402",)]


def test_team_season_has_every_page_team_and_totals_its_played_games(tmp_path):
    db = build_marts(tmp_path, {(39, 2025): _page("league39_six_teams"), (995, 2025): _page("mixed_stages")})
    assert _query(db, "select league, count(*) from main.fct_team_season group by league order by league") == [
        (39, 6),
        (995, 2),
    ]
    stats = _query(
        db,
        "select league, team_key, played, gf, ga, round(ppg * played) from main.fct_team_season "
        "order by league, team_key",
    )
    totals = _query(
        db,
        "select league, team_key, count(*), sum(gf), sum(ga), sum(points) from main.int_team_matches "
        "group by league, team_key order by league, team_key",
    )
    assert stats == totals


def test_season_records_list_the_ten_records_in_order(tmp_path):
    db = build_marts(tmp_path, {(39, 2025): _page("league39_six_teams")})
    rows = _query(
        db, "select record, fixture_id is null, team_key is null from main.fct_season_records order by ordinal"
    )
    assert rows == [
        ("biggest_win", False, True),
        ("goal_fest", False, True),
        *[
            (record, True, False)
            for record in (
                "longest_winning_run",
                "longest_unbeaten_run",
                "form_team",
                "most_goals",
                "meanest_defence",
                "most_clean_sheets",
                "fortress",
                "best_travellers",
            )
        ],
    ]
    # The most goals record is the highest gf in fct_team_season.
    assert _query(
        db,
        "select r.value = (select max(gf) from main.fct_team_season where league = 39) "
        "from main.fct_season_records as r where league = 39 and record = 'most_goals'",
    ) == [(True,)]


def test_game_state_has_a_league_row_and_a_row_per_team(tmp_path):
    db = build_marts(tmp_path, {(995, 2025): _page("mixed_stages")})
    rows = _query(
        db,
        "select team_key, games, lead_w, level_d, behind_l, leader_won, level_at_ht, first_half_goals "
        "from main.fct_game_state order by team_key nulls first",
    )
    some_fc = -(zlib.crc32(b"Some FC") % 10**8) - 1
    # Fixture 400: Alpha (1) led 1-0 at half time and won 2-1. Fixture 401: level 0-0, drawn 0-0.
    assert rows == [
        (None, 2, None, None, None, 1, 1, 1),
        (some_fc, 2, 0, 1, 1, None, None, None),
        (1, 2, 1, 1, 0, None, None, None),
    ]


def test_elo_marts_equal_the_python_series_with_every_stage_and_negative_keys(tmp_path):
    from tests.test_elo import _series_of  # noqa: PLC0415

    db = build_marts(tmp_path, {(995, 2025): _page("mixed_stages"), (39, 2025): _page("league39_six_teams")})
    some_fc = team_key(None, "Some FC")
    # League 995: the playoff "Final" (402) counts, and Some FC keeps its negative key.
    day = lambda iso: (datetime.fromisoformat(iso).date() - date(1970, 1, 1)).days  # noqa: E731
    games = [
        EloGame(2025, day("2025-08-16"), 400, 1, some_fc, 2, 1),
        EloGame(2025, day("2025-08-23"), 401, some_fc, 1, 0, 0),
        EloGame(2025, day("2025-08-30"), 402, 1, some_fc, 1, 0),
    ]
    expected = _series_of(rate(games)[0])  # football.elo.rate is itself pinned to the old numbers in test_elo
    rows = _query(db, "select team_key, seq, day, season, rating from main.fct_elo_ratings where league = 995")
    got: dict[int, list[list[int]]] = {}
    for team, _seq, d, season, rating in sorted(rows, key=lambda r: (r[0], r[1])):
        got.setdefault(team, []).append([d, season, rating])
    assert got == expected
    assert {1, some_fc} == set(got)
    assert _query(db, "select start_day, end_day from main.fct_elo_seasons where league = 995") == [
        (day("2025-08-16"), day("2025-08-30"))
    ]
    # And league 39 equals rate() over its played games.
    points, _ = rate(_fixture_games("league39_six_teams"))
    rows39 = _query(db, "select team_key, seq, day, season, rating from main.fct_elo_ratings where league = 39")
    assert _series_of(
        [type("P", (), {"team": t, "seq": s, "day": d, "season": y, "rating": r}) for t, s, d, y, r in rows39]
    ) == _series_of(points)


def test_elo_models_build_with_no_games(tmp_path):
    db = build_marts(tmp_path, {(357, 2010): _page("empty")})
    assert _query(db, "select count(*) from main.fct_elo_ratings") == [(0,)]
    assert _query(db, "select count(*) from main.fct_elo_seasons") == [(0,)]
    assert _query(db, "select count(*) from main.fct_head_to_head") == [(0,)]


def test_head_to_head_spans_leagues_and_stages_with_a_lower_id_first(tmp_path):
    db = build_marts(
        tmp_path,
        {
            (39, 2025): _page("league39_six_teams"),
            (997, 2025): _page("league997_six_teams"),
            (994, 2025): _page("cup_only"),
        },
    )
    # Teams 1 and 2 drew 0-0 twice (leagues 39 and 997) and 1 beat 2 1-0 in the cup final.
    assert _query(db, "select * from main.fct_head_to_head where team_a = 1 and team_b = 2") == [
        (1, 2, 3, 1, 0, 2, 1, 0)
    ]
    # 3 hosts 4 and loses 0-1 in both leagues: the higher id wins from the lower id's side.
    assert _query(db, "select * from main.fct_head_to_head where team_a = 3 and team_b = 4") == [
        (3, 4, 2, 0, 2, 0, 0, 2)
    ]
    assert _query(db, "select count(*) from main.fct_head_to_head where team_a >= team_b") == [(0,)]


def test_h2h_ignores_teams_without_ids(tmp_path):
    db = build_marts(tmp_path, {(995, 2025): _page("mixed_stages")})
    # Alpha (1) meets only "Some FC", which has no API id: no pair row, and a negative key never appears.
    assert _query(db, "select count(*) from main.fct_head_to_head") == [(0,)]


def test_every_serving_mart_has_enforced_contract(tmp_path):
    db = build_marts(tmp_path, {(39, 2025): _page("league39_six_teams")})
    manifest = json.loads((db.parent / "dbt" / "target" / "manifest.json").read_text())
    tagged = {
        n["name"]: n for n in manifest["nodes"].values() if n["resource_type"] == "model" and "serving" in n["tags"]
    }
    assert set(tagged) == set(SERVING_MARTS)
    for name, node in tagged.items():
        assert node["contract"]["enforced"] is True, name
        assert node["columns"], name
        missing = [c for c, col in node["columns"].items() if not col.get("data_type")]
        assert missing == [], f"{name}: no data_type on {missing}"


def test_serving_marts_are_in_publish_order():
    assert SERVING_MARTS[:4] == ("fct_matches", "dim_team", "dim_team_season", "dim_league_season")
    assert len(SERVING_MARTS) == len(set(SERVING_MARTS)) == 17


def test_exposure_depends_on_every_serving_mart(tmp_path):
    db = build_marts(tmp_path, {(39, 2025): _page("league39_six_teams")})
    manifest = json.loads((db.parent / "dbt" / "target" / "manifest.json").read_text())
    (exposure,) = manifest["exposures"].values()
    depends = {n.split(".")[-1] for n in exposure["depends_on"]["nodes"]}
    assert depends == set(SERVING_MARTS)
    assert exposure["type"] == "application"


def test_playoff_only_team_is_in_dim_team_but_not_dim_team_season(tmp_path):
    db = build_marts(tmp_path, {(993, 2025): _page("playoff_only_team")})  # the build runs the relationships tests
    assert _query(db, "select team_key from main.dim_team order by team_key") == [(1,), (2,), (3,)]
    assert _query(db, "select team_key from main.dim_team_season order by team_key") == [(1,), (2,)]


def test_dim_team_season_names_are_first_seen_with_a_code_point_order(tmp_path):
    db = build_marts(tmp_path, {(993, 2025): _page("playoff_only_team"), (998, 2025): _page("league998_ten_teams")})
    rows = _query(
        db,
        "select team_key, name, short_name, team_order from main.dim_team_season where league = 993 order by team_key",
    )
    assert rows == [
        (1, "Alpha Old", "AOL", 1),
        (2, "Beta", "BET", 2),
    ]  # first name in the league-season, not the latest
    assert _query(db, "select name from main.dim_team where team_key = 1") == [("Alpha",)]
    names = _query(db, "select name, team_order from main.dim_team_season where league = 998 order by team_order")
    assert [n for n, _ in names] == sorted(n for n, _ in names)
    assert [o for _, o in names] == list(range(1, len(names) + 1))


def test_elo_name_is_the_last_name_seen_for_the_team_in_the_league(tmp_path):
    db = build_marts(tmp_path, {(993, 2025): _page("playoff_only_team")})
    rows = _query(db, "select distinct team_key, name from main.fct_elo_ratings order by team_key")
    assert rows == [(1, "Alpha"), (2, "Beta"), (3, "Gamma")]


def _elo_model():
    """The int_elo_ratings Python model's module, loaded from its file as dbt-duckdb does."""
    import importlib.util  # noqa: PLC0415

    path = Path(__file__).resolve().parent.parent / "data_modelling" / "models" / "intermediate" / "int_elo_ratings.py"
    spec = importlib.util.spec_from_file_location("int_elo_ratings", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_only_leagues_with_games_on_the_same_ladder_are_rated_together():
    games = {
        league: [EloGame(season, season * 365, league, 10 * league, 10 * league + 1, 2, 0) for season in (2024, 2025)]
        for league in (39, 40, 41, 78, 79)
    }
    model = _elo_model()
    starts = lambda rated: {league: (scale, points[0].rating) for league, scale, points, _ in rated}  # noqa: E731

    ladder = {40: (39, 225), 41: (40, 100), 79: (78, 150), 141: (140, 200)}
    assert starts(model._rate_by_scale(games, ladder)) == {
        39: (39, 1500), 40: (39, 1275), 41: (39, 1175), 78: (78, 1500), 79: (78, 1350)}  # fmt: skip

    del games[40], games[78]  # with a rung missing, the leagues either side of it have nothing to share
    assert model._rate_by_scale(games, ladder) == [(league, None, *rate(games[league])) for league in (39, 41, 79)]


class _FakeDbt:
    def __init__(self, relations: dict) -> None:
        self.relations = relations

    def config(self, **_kwargs) -> None:
        pass

    def ref(self, name: str):
        return self.relations[name]


def _elo_rows(con):
    """What the model makes of the made-up fct_matches, with no league above another."""
    con.execute("create table league_ladder (league bigint, league_above bigint, clubs_up integer, rating_gap integer)")
    return _elo_model().model(_FakeDbt({name: con.table(name) for name in ("fct_matches", "league_ladder")}), con)


def _synthetic_matches(con, *, seasons: int, teams: int) -> None:
    """A league of `seasons` double round-robins between `teams` teams, as fct_matches columns."""
    con.execute(
        "create table fct_matches as select 1 as league, s as season, s * 10000 + g as fixture_id,"
        f" 1 + (g % {teams}) as home_key, 1 + ((g // {teams} + 1 + g) % {teams}) as away_key,"
        " (g * 7) % 4 as goals_home, (g * 3) % 3 as goals_away,"
        " 'Team ' || (1 + (g % ?)) || ', \"the\" club' as home_team_name, 'Team B' as away_team_name,"
        " 'played' as state,"
        " timestamptz '2000-08-01 15:00:00+00' + to_days(cast(s * 365 + g // 10 as integer)) as date"
        f" from range(0, {seasons}) t1(s), range(0, {teams * (teams - 1)}) t2(g)",
        [teams],
    )
    con.execute("delete from fct_matches where home_key = away_key")


def test_elo_model_builds_twenty_thousand_points_in_seconds():
    """Guard: the model builds its relation in bulk (row-by-row inserts took ~1.2 ms a row)."""
    import time  # noqa: PLC0415

    con = duckdb.connect()
    _synthetic_matches(con, seasons=26, teams=20)
    started = time.perf_counter()
    relation = _elo_rows(con)
    count = relation.count("*").fetchone()[0]
    seconds = time.perf_counter() - started
    assert count >= 20_000
    assert seconds < 5, f"{count} rows took {seconds:.1f}s"


def test_elo_model_keeps_types_nulls_and_awkward_names():
    con = duckdb.connect()
    _synthetic_matches(con, seasons=2, teams=4)
    relation = _elo_rows(con)
    assert dict(zip(relation.columns, map(str, relation.types), strict=True)) == {
        "league": "BIGINT",
        "kind": "VARCHAR",
        "season": "BIGINT",
        "team_key": "BIGINT",
        "name": "VARCHAR",
        "seq": "BIGINT",
        "day": "BIGINT",
        "rating": "BIGINT",
        "start_day": "BIGINT",
        "end_day": "BIGINT",
        "rating_scale": "BIGINT",
    }
    names = {row[0] for row in relation.filter("kind = 'point'").project("name").fetchall()}
    assert any(name.endswith(', "the" club') for name in names)  # commas and quotes round-trip
    assert names <= {"Team B"} | {f'Team {n}, "the" club' for n in range(1, 5)}
    season_row = relation.filter("kind = 'season'").order("season").fetchall()[0]
    assert season_row[3:8] == (None, None, None, None, None)
    assert season_row[8] is not None and season_row[9] is not None


def test_dim_team_season_breaks_exact_name_ties_by_first_appearance(tmp_path):
    """Two teams with the same first-seen name keep first-appearance order (data/season.py's stable sort),
    as fct_standings_by_round and fct_season_records do, not team_key order."""
    page = _page("playoff_only_team")
    first = page["response"][0]
    first["teams"]["home"] = {"id": 9, "name": "Twin"}  # id 9 appears first
    first["teams"]["away"] = {"id": 2, "name": "Twin"}
    page["response"] = [first]
    db = build_marts(tmp_path, {(993, 2025): page})
    rows = _query(db, "select team_key, name, team_order from main.dim_team_season order by team_order")
    assert rows == [(9, "Twin", 1), (2, "Twin", 2)]


NOW = datetime(2025, 12, 27, 16, tzinfo=UTC)


@pytest.fixture(scope="module")
def story(tmp_path_factory):
    return build_marts(tmp_path_factory.mktemp("story"), story_pages(NOW), pulled_at=NOW)


def test_each_story_season_opens_on_the_right_page(story):
    found = _query(story, "select league, season, opens_playoffs, open_round, results_round, is_finished, moves_known"
                          " from main.dim_season_fixtures order by 1, 2")  # fmt: skip
    assert found == [
        (39, 2024, False, 14, 14, True, True),
        (39, 2025, False, 7, 7, False, False),
        (40, 2024, True, None, 18, True, True),
        (40, 2025, False, 8, 7, False, False),
        (78, 2023, False, 6, 6, True, True),
        (78, 2024, False, 6, 6, True, False),  # next season is only half loaded
        (78, 2025, False, 1, None, False, False),
    ]  # and no row for the cup


def test_only_games_with_something_to_say_have_labels(story):
    found = _query(
        story,
        "select league, season, is_rearranged, leg, count(*) from main.fct_fixture_labels group by all order by all",
    )
    assert found == [(39, 2025, True, None, 2), (40, 2024, False, 1, 2), (40, 2024, False, 2, 2),
                     (78, 2023, False, 1, 1), (78, 2023, False, 2, 1)]  # fmt: skip


def test_the_southampton_note_is_on_its_season(story):
    notes = _query(
        story, "select league, season, playoffs_note from main.dim_season_fixtures where playoffs_note is not null"
    )
    assert notes == [
        (40, 2025, "Southampton won their semi-final but were then expelled, so Middlesbrough played in the final.")
    ]


def test_the_story_names_every_club_that_moved(story):
    found = _query(
        story, "select league, season, direction, team_key, in_playoffs from main.fct_team_moves order by all"
    )
    assert found == [
        (39, 2024, "down", 6, False),
        (39, 2024, "down", 7, False),
        (39, 2024, "down", 8, False),
        (40, 2024, "down", 18, False),
        (40, 2024, "down", 19, False),
        (40, 2024, "down", 20, False),
        (40, 2024, "up", 11, False),
        (40, 2024, "up", 12, False),
        (40, 2024, "up", 13, True),
        (78, 2023, "down", 33, True),
        (78, 2023, "down", 34, False),
    ]  # fmt: skip  (nobody for 78/2024: its next season is only half loaded)
    assert "warn_odd_team_moves" not in _warnings(story)


def test_an_odd_set_of_moves_warns_and_names_nobody(tmp_path):
    """Five of the Bundesliga's clubs gone at once: the build passes, warns, and that line stays off the page."""
    first = datetime(2023, 8, 5, 14, tzinfo=UTC)
    old = {n: f"Old {n}" for n in range(1, 7)}
    new = {1: "Old 1", **{n: f"New {n}" for n in range(11, 16)}}
    pages = {}
    for year, teams in ((2023, old), (2024, new)):
        rows = league_rows(teams, first=first.replace(year=year), now=NOW, league_name="B", first_id=year * 100)
        pages[(78, year)] = api_page(78, year, rows)
    db = build_marts(tmp_path, pages, pulled_at=NOW)
    assert _query(db, "select * from main.fct_team_moves") == []
    assert "warn_odd_team_moves" in _warnings(db)


def test_an_awkward_season_does_not_stop_the_build(tmp_path):
    """A matchweek all called off, a game with no round number, a club with no id, and three meetings of two clubs."""
    first = NOW - timedelta(weeks=20)
    rows = league_rows({1: "A", 2: "B", 3: "C", 4: "D"}, first=first, now=NOW, league_name="L", first_id=1)
    rows[0]["status_short"], rows[1]["status_short"] = "PST", "CANC"  # all of matchweek 1
    rows[2]["league_round"] = "Regular Season"
    rows[3] |= {"home_team_id": None, "home_team_name": "No Id"}
    again = {
        "league_round": "Final",
        "home_team_id": 1,
        "home_team_name": "A",
        "away_team_id": 2,
        "away_team_name": "B",
    }
    rows += [rows[-1] | again | {"fixture_id": 100 + n, "date": NOW - timedelta(days=30 - n)} for n in range(3)]
    db = build_marts(tmp_path, {(78, 2024): api_page(78, 2024, rows)}, pulled_at=NOW)  # asserts the build passed
    assert _query(db, "select opens_playoffs, open_round, is_finished from main.dim_season_fixtures") == [
        (False, 6, True)
    ]
    assert _query(db, "select * from main.fct_fixture_labels where leg is not null") == []


RELEGATION, PLAY_OFF = "Relegation", "Relegation play-off"
UP = [(1, 2, "Automatic promotion", "ucl")]
DOWN = [(22, 24, RELEGATION, "rel")]
EUROPE = [(1, 3, "Champions League", "ucl"), (4, 4, "Champions League qualifying", "ucl")]
PLACES = {
    (40, 2011): [*UP, (3, 6, "Promotion play-offs", "uel"), *DOWN],
    (40, 2025): [*UP, (3, 6, "Promotion play-offs", "uel"), *DOWN],
    (40, 2026): [*UP, (3, 8, "Promotion play-offs", "uel"), *DOWN],
    (61, 2010): [*EUROPE, (18, 20, RELEGATION, "rel")],
    (61, 2015): [*EUROPE, (18, 20, RELEGATION, "rel")],
    (61, 2016): [*EUROPE, (18, 18, PLAY_OFF, "playoff"), (19, 20, RELEGATION, "rel")],
    (61, 2021): [*EUROPE, (18, 18, PLAY_OFF, "playoff"), (19, 20, RELEGATION, "rel")],
    (61, 2022): [*EUROPE, (17, 20, RELEGATION, "rel")],
    (61, 2023): [*EUROPE, (16, 16, PLAY_OFF, "playoff"), (17, 18, RELEGATION, "rel")],
    (61, 2026): [*EUROPE, (16, 16, PLAY_OFF, "playoff"), (17, 18, RELEGATION, "rel")],
    (357, 2019): [(1, 4, "Top four", "ucl"), (9, 9, PLAY_OFF, "playoff"), (10, 10, RELEGATION, "rel")],
    (357, 2026): [(1, 4, "Top four", "ucl"), (9, 9, PLAY_OFF, "playoff"), (10, 10, RELEGATION, "rel")],
}  # fmt: skip


def test_the_coloured_places_follow_the_season(tmp_path):
    db = build_marts(tmp_path, {key: _one_game((1, "A"), (2, "B"), *key) for key in PLACES})
    found = _query(db, "select league, season, zones from main.dim_league_season")
    assert {(league, season): [(z["from"], z["to"], z["label"], z["kind"]) for z in json.loads(zones)]
            for league, season, zones in found} == PLACES  # fmt: skip


def test_a_list_kept_in_an_old_shape_is_replaced(tmp_path):  # Review Focus 1
    db = build_marts(tmp_path, {(996, 2025): _page("names")})
    with duckdb.connect(str(db)) as con:
        con.execute("create or replace table main.table_places as select 1::bigint as league")
    assert run_dbt(db, None, select="table_places") == []


def _made_up(league, year, clubs, first, now=None):
    """A made-up season of `clubs`, one matchweek a week from `first`; every game is played unless `now` says not."""
    now = now or first + timedelta(weeks=60)
    rows = league_rows(clubs, first=first, now=now, league_name="L", first_id=(league * 10000 + year) * 1000)
    return api_page(league, year, rows)


def _clubs(size, **named):  # clubs with a name by id ("c45"), topped up to `size`
    known = {int(key[1:]): name for key, name in named.items()}
    return known | {n: f"Town {n}" for n in range(9001, 9001 + size - len(known))}


def _deductions(*lines):  # league, season, club id, name, points, date
    head = "league,season,team_id,name,points,applies_from,reason,source"
    return {
        "points_deductions": "\n".join(
            [head, *(f"{','.join(map(str, line))},broke rules,https://example.org" for line in lines)]
        )
    }


WIGAN = (40, 2019, 61, "Wigan", 12, "2020-08-04")
MADE_UP = _deductions(
    (39, 2023, 45, "Everton", 10, "2023-11-17"), (39, 2023, 45, "Everton", -4, "2024-02-26"),
    (39, 2023, 45, "Everton", 2, "2024-04-08"),
    (135, 2012, 492, "Napoli", 2, "2012-12-18"), (135, 2012, 492, "Napoli", -2, "2013-01-17"),
    (135, 2012, 499, "Atalanta", 2, "2012-07-01"), WIGAN,
    (40, 2026, 41, "Southampton", 4, "2026-07-01"), (61, 2026, 81, "Marseille", 1, "2026-12-17"),
)  # fmt: skip
MARSEILLE = _clubs(18, c81="Marseille")
AUGUST_2026 = datetime(2026, 8, 15, 14, tzinfo=UTC)


@pytest.fixture(scope="module")
def docked(tmp_path_factory):
    return build_marts(tmp_path_factory.mktemp("docked"), {
        (39, 2023): _made_up(39, 2023, _clubs(20, c45="Everton"), datetime(2023, 8, 13, 14, tzinfo=UTC)),
        (135, 2012): _made_up(135, 2012, _clubs(20, c492="Napoli", c499="Atalanta"),
                              datetime(2012, 8, 25, 14, tzinfo=UTC)),
        (40, 2019): _made_up(40, 2019, _clubs(6, c61="Wigan"), datetime(2019, 8, 3, 14, tzinfo=UTC)),
        (40, 2026): _made_up(40, 2026, _clubs(6, c41="Southampton"), AUGUST_2026, now=AUGUST_2026 - timedelta(days=1)),
        (61, 2026): _made_up(61, 2026, MARSEILLE, AUGUST_2026, now=datetime(2026, 12, 16, tzinfo=UTC)),
    }, lists=MADE_UP)  # fmt: skip


def _taken_off(db, league, season, team, view="overall"):
    """The points taken off, at each matchweek where that changed."""
    rows = _query(db, "select k, 3 * w + d - pts from main.fct_standings_by_round where view = "
                      f"'{view}' and (league, season, team_key) = ({league}, {season}, {team}) order by k")  # fmt: skip
    return {k: off for i, (k, off) in enumerate(rows) if i == 0 or off != rows[i - 1][1]}


def test_points_come_off_from_their_date(docked):
    # Everton: two of the three fall on a matchweek's last day.
    assert _taken_off(docked, 39, 2023, 45) == {0: 0, 15: 10, 29: 6, 35: 8}
    assert _taken_off(docked, 135, 2012, 492) == {0: 0, 18: 2, 22: 0}  # Napoli, given back
    assert _taken_off(docked, 135, 2012, 499) == {0: 2}  # Atalanta, from the start
    assert _taken_off(docked, 40, 2019, 61) == {0: 0, 10: 12}  # Wigan, after the last game
    for view in ("home", "away", "form", "ht"):
        assert _taken_off(docked, 40, 2019, 61, view) == {0: 0}


def test_the_published_deductions_are_numbered_by_date(docked):
    columns = "season, seq, team_key, k, points, reason"
    query = f"select {columns} from main.fct_points_deductions where league = {{}} order by season, seq"
    assert _query(docked, query.format(39)) == [
        (2023, 1, 45, 15, 10, "broke rules"),
        (2023, 2, 45, 29, -4, "broke rules"),
        (2023, 3, 45, 35, 2, "broke rules"),
    ]
    assert [row[:3] for row in _query(docked, query.format(135))] == [(2012, 1, 499), (2012, 2, 492), (2012, 3, 492)]


def test_a_deduction_changes_the_order(docked):
    places = dict(_query(docked, "select k, pos from main.fct_standings_by_round where league = 40 and season = 2019"
                                 " and team_key = 61 and view = 'overall' and k >= 9"))  # fmt: skip
    assert places == {9: 1, 10: 2}  # 30 points less 12: level with the next club, on a better goal difference


def test_a_season_not_begun_shows_points_below_zero(docked):  # Review Focus 4
    assert _query(docked, "select k, pts, pos from main.fct_standings_by_round where league = 40 and season = 2026"
                          " and team_key = 41 and view = 'overall'") == [(0, -4, 6)]  # fmt: skip
    # Without the deduction every club is level, and Southampton is first by name.


def test_a_new_ruling_counts_at_once_then_finds_its_matchweek(docked, tmp_path):  # Review Focus 3
    assert _taken_off(docked, 61, 2026, 81) == {0: 0, 18: 1}  # 17 December, with matchweek 19 still to play
    later = _made_up(61, 2026, MARSEILLE, AUGUST_2026, now=datetime(2026, 12, 22, tzinfo=UTC))
    assert _taken_off(build_marts(tmp_path, {(61, 2026): later}, lists=MADE_UP), 61, 2026, 81) == {0: 0, 19: 1}


def test_a_line_on_the_wrong_club_warns(docked, tmp_path):
    first, check = datetime(2019, 8, 3, 14, tzinfo=UTC), "warn_deductions_on_the_wrong_club"
    assert check not in _warnings(docked)
    cases = (
        ({"c61": "Some Other Club"}, WIGAN, [(61,)]),  # the wrong name: published all the same
        ({"c62": "Wigan"}, WIGAN, []),  # the wrong number: no such club, so left out
        ({"c62": "Wigan"}, (40, 2019, 61, "", 12, "2020-08-04"), []),  # the wrong number and no name
    )
    for n, (club, line, published) in enumerate(cases):
        folder = tmp_path / str(n)
        folder.mkdir()
        pages = {(40, 2019): _made_up(40, 2019, _clubs(6, **club), first)}
        db = build_marts(folder, pages, lists=_deductions(line))
        assert check in _warnings(db), line
        assert _query(db, "select team_key from main.fct_points_deductions") == published


def test_a_finished_season_has_one_champion(story):
    assert _query(story, "select league, season, champion from main.dim_season_table order by all") == [
        (39, 2024, 1), (39, 2025, None), (40, 2024, 11), (40, 2025, None),
        (78, 2023, 31), (78, 2024, 31), (78, 2025, None)]  # fmt: skip


@pytest.mark.parametrize(("status", "days"), [
    ("PST", 10),  # postponed, with a new date or still on its old one
    ("PST", -1),
    ("NS", -3),  # no result, more than two days after kick-off
    ("SUSP", -3),
])  # fmt: skip
def test_a_season_with_a_game_still_to_play_has_no_champion_until_the_next_one_is_loaded(tmp_path, status, days):
    def season(year):
        rows = league_rows({n: f"Club {n}" for n in range(1, 5)}, first=NOW - timedelta(weeks=12), now=NOW,
                           league_name="B", first_id=year * 100)  # fmt: skip
        if year != 2024:
            rows[-1] |= dict.fromkeys(("goals_home", "goals_away", "halftime_home", "halftime_away"))
            rows[-1] |= {"status_short": status, "date": NOW + timedelta(days=days)}
        return api_page(78, year, rows)

    db = build_marts(tmp_path, {(78, year): season(year) for year in (2023, 2024, 2025)}, pulled_at=NOW)
    # 2023 and 2025 have the same game left, but only 2023 has a season after it. The fixtures card calls both finished.
    assert _query(db, "select season, is_over, champion from main.dim_season_table order by season") == [
        (2023, True, 1), (2024, True, 1), (2025, False, None)]  # fmt: skip
    assert _query(db, "select distinct is_finished from main.dim_season_fixtures") == [(True,)]


def test_no_champion_when_spain_would_settle_it_another_way(tmp_path):
    def level(league):  # two clubs, one win each: level on points
        page = _made_up(league, 2013, {1: "A", 2: "B"}, datetime(2013, 8, 17, 14, tzinfo=UTC))
        page["response"][1]["goals"] = {"home": 1, "away": 0}
        return page

    ties = {"league_notes": "league,season,kind,note,source\n140,,ties,A note,https://example.org\n"}
    db = build_marts(tmp_path, {(140, 2013): level(140), (78, 2013): level(78)}, lists=ties)
    assert dict(_query(db, "select league, champion from main.dim_season_table")) == {140: None, 78: 1}


def _first_and_last(db, league, season, team):
    """A club's first and last published rating of a season."""
    sql = f"select rating from main.fct_elo_ratings where league = {league} and season = {season} and team_key = {team}"
    ratings = [rating for (rating,) in _query(db, f"{sql} order by seq")]
    return ratings[0], ratings[-1]


def _rating_scales(db):
    return set(_query(db, "select league, rating_scale from main.dim_season_table"))


def test_a_rating_follows_a_club_between_the_english_leagues(story):
    leeds, leicester = 11, 6
    _, before_promotion = _first_and_last(story, 40, 2024, leeds)
    assert _first_and_last(story, 39, 2025, leeds)[0] == pytest.approx(1500 + 0.8 * (before_promotion - 1500), abs=1)
    _, before_relegation = _first_and_last(story, 39, 2024, leicester)
    assert _first_and_last(story, 40, 2025, leicester)[0] == pytest.approx(
        1275 + 0.8 * (before_relegation - 1275), abs=1
    )


def test_the_leagues_that_share_a_rating_scale_say_so(story):
    # Not the Bundesliga: no league here is above or below it.
    assert _rating_scales(story) == {(39, 39), (40, 39), (78, None)}


def test_a_league_shares_no_scale_until_the_one_above_has_games(tmp_path):
    db = build_marts(tmp_path, {(40, 2024): story_pages(NOW)[40, 2024]}, pulled_at=NOW)
    assert _rating_scales(db) == {(40, None)}
    assert _query(db, "select distinct rating from main.fct_elo_ratings where seq = 0") == [(1500,)]


@pytest.mark.parametrize("league", [40, 140])  # with a league above it, and without
@pytest.mark.parametrize(("kind", "warns"), [("playoffs", True), ("table", False)])
def test_an_unexplained_relegation_warns_unless_a_table_note_explains_it(tmp_path, league, kind, warns):
    """The bottom club stays up and the next one goes down."""

    def season(lg, yr, *ids):
        return _made_up(lg, yr, {i: f"Club {i}" for i in ids}, datetime(yr, 8, 15, 14, tzinfo=UTC))

    pages = {(league, 2025): season(league, 2025, 1, 2, 3, 4, 5, 6)}
    if league == 40:
        pages |= {(40, 2026): season(40, 2026, 4, 6, 7, 8), (39, 2026): season(39, 2026, 1, 2, 3, 9)}
    else:
        pages[league, 2026] = season(league, 2026, 1, 2, 3, 4, 6, 7)
    note = {"league_notes": f"league,season,kind,note,source\n{league},2025,{kind},A note,https://example.org\n"}
    db = build_marts(tmp_path, pages, lists=note)
    assert ("warn_unexplained_relegation" in _warnings(db)) is warns


def test_a_season_that_adds_up_does_not_warn(story):
    assert "warn_unexplained_relegation" not in _warnings(story)
