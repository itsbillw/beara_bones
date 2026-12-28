"""Elo ratings per league: the rating-series points and the season spans, as one long table.

kind 'point' rows carry (league, season, team_key, seq, day, rating); kind 'season' rows carry
(league, season, start_day, end_day, rating_scale). The maths is football.elo: `rate` for a league with a
scale of its own, `rate_together` for leagues that share one, as the list league_ladder says (ADR-0029).
Every played, dated game of the league counts, on the page or not, in date, fixture_id order.

The rows go back to DuckDB in bulk, through a temporary CSV: row-by-row inserts cost about a
millisecond a row, minutes for every league.
"""

import csv
import tempfile
from pathlib import Path

from football.elo import START, EloGame, rate, rate_together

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
    "rating_scale": "BIGINT",
}


def _top_and_start(league, ladder, played):
    """The top league of the scale that `league` is on, and where its own ratings start.

    A league with no games in the warehouse breaks the ladder: there is nothing to share with it."""
    above, gap = ladder.get(league, (None, 0))
    if above not in played:
        return league, START
    top, start = _top_and_start(above, ladder, played)
    return top, start - gap


def _rate_by_scale(by_league, ladder):
    """(league, the scale it shares or None, its points, its seasons) for each league, by id."""
    scales = {}  # the top league's id: {league: start}
    for league in by_league:
        top, start = _top_and_start(league, ladder, by_league)
        scales.setdefault(top, {})[league] = start
    rated = []
    for top, start in scales.items():
        if len(start) == 1:
            rated.append((top, None, *rate(by_league[top])))
        else:
            together = rate_together({league: by_league[league] for league in start}, start)
            rated += [(league, top, *result) for league, result in together.items()]
    return sorted(rated, key=lambda each: each[0])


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

    ladder = {
        league: (above, gap)
        for league, above, gap in dbt.ref("league_ladder").project("league, league_above, rating_gap").fetchall()
    }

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
            for league, scale, points, seasons in _rate_by_scale(by_league, ladder):
                writer.writerows(
                    (league, "point", p.season, p.team, names[league][p.team], p.seq, p.day, p.rating, None, None, None)
                    for p in points
                )
                writer.writerows(
                    (league, "season", s.season, None, None, None, None, None, s.start_day, s.end_day, scale)
                    for s in seasons
                )
        session.execute(
            "insert into elo_rows_tmp select * from read_csv(?, header = false, columns = ?, quote = '\"', "
            "escape = '\"', allow_quoted_nulls = false, auto_detect = false)",
            [str(path), COLUMNS],
        )
    return session.sql("select * from elo_rows_tmp")
