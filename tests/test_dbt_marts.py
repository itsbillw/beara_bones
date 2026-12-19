"""The dbt marts (team identity, league-seasons) built from hand-made fixture pages."""

import json
import zlib
from pathlib import Path

import duckdb

from football.team_keys import team_key
from football.testing import build_marts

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


# Expected values come from the retired data.season.short_name.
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
    for model in ("int_matches", "int_team_matches", "int_team_keys", "dim_team", "dim_league_season"):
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
