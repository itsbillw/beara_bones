"""Elo ratings per league: the rating-series points and the season spans, as one long table.

kind 'point' rows carry (league, season, team_key, seq, day, rating); kind 'season' rows carry
(league, season, start_day, end_day). The maths is football.elo.rate, ported from data/elo.py.
Every played, dated game of the league counts, on the page or not, in date, fixture_id order.

The rows go back to DuckDB in bulk, through a temporary CSV: row-by-row inserts cost about a
millisecond a row, minutes for every league.
"""

import csv
import tempfile
from pathlib import Path

from football.elo import EloGame, rate

COLUMNS = {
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
}


def model(dbt, session):
    dbt.config(materialized="table")
    games = dbt.ref("fct_matches").filter(
        "state = 'played' and date is not null and home_key is not null and away_key is not null"
    )
    rows = (
        games.project(
            "league, season, fixture_id, home_key, away_key, goals_home, goals_away, home_team_name, away_team_name, "
            "cast(floor(epoch(date) / 86400) as bigint) as day, date"
        )
        .order("league, date, fixture_id")
        .fetchall()
    )

    by_league: dict[int, list[EloGame]] = {}
    names: dict[int, dict[int, str | None]] = {}  # the last name seen for each team key, per league
    for league, season, fixture_id, home, away, goals_home, goals_away, home_name, away_name, day, _date in rows:
        names.setdefault(league, {}).update({home: home_name, away: away_name})
        by_league.setdefault(league, []).append(EloGame(season, day, fixture_id, home, away, goals_home, goals_away))

    session.execute("drop table if exists elo_rows_tmp")
    columns = ", ".join(f"{name} {kind}" for name, kind in COLUMNS.items())
    session.execute(f"create temp table elo_rows_tmp ({columns})")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "elo_rows.csv"
        with path.open("w", newline="", encoding="utf-8") as f:
            # QUOTE_NOTNULL: None is a bare empty field (NULL), every value is quoted (so "" stays "").
            writer = csv.writer(f, quoting=csv.QUOTE_NOTNULL)
            for league in sorted(by_league):
                points, seasons = rate(by_league[league])
                writer.writerows(
                    (league, "point", p.season, p.team, names[league][p.team], p.seq, p.day, p.rating, None, None)
                    for p in points
                )
                writer.writerows(
                    (league, "season", s.season, None, None, None, None, None, s.start_day, s.end_day) for s in seasons
                )
        session.execute(
            "insert into elo_rows_tmp select * from read_csv(?, header = false, columns = ?, quote = '\"', "
            "escape = '\"', allow_quoted_nulls = false, auto_detect = false)",
            [str(path), COLUMNS],
        )
    return session.sql("select * from elo_rows_tmp")
