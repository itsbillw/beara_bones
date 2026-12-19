"""The negative team key of every name that has a fixture side with no API team id.

DuckDB has no CRC-32, so the keys come from football.team_keys, the single copy of the rule.
"""

from football.team_keys import team_key


def model(dbt, session):
    dbt.config(materialized="table")
    fixtures = dbt.ref("fixtures_current")
    home = fixtures.filter("home_team_id is null and home_team_name is not null").project("home_team_name as name")
    away = fixtures.filter("away_team_id is null and away_team_name is not null").project("away_team_name as name")
    names = sorted(name for (name,) in home.union(away).distinct().fetchall())
    if not names:
        return session.sql("select cast(null as varchar) as name, cast(null as bigint) as team_key where false")
    values = ", ".join("(?, ?)" for _ in names)
    params = [value for name in names for value in (name, team_key(None, name))]
    return session.sql(
        f"select cast(name as varchar) as name, cast(team_key as bigint) as team_key from (values {values}) as t(name, team_key)",
        params=params,
    )
