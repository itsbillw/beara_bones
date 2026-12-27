-- Two clubs in one league-season on one code, which a phone can't tell apart. Only a warning: give one of them
-- a code in seeds/team_codes.csv. meta names a table so that Dagster shows the check, which reads more than one.
{{ config(severity='warn', meta={'dagster': {'ref': {'name': 'dim_team_season'}}}) }}

with page_clubs as (
    select
        league,
        season,
        team_key,
        short_name
    from {{ ref('dim_team_season') }}
),

playoff_sides as (
    select
        league,
        season,
        home_key as team_key
    from {{ ref('int_matches') }}
    where stage = 'playoff'
    union
    select
        league,
        season,
        away_key
    from {{ ref('int_matches') }}
    where stage = 'playoff'
),

-- Clubs met only in a play-off have no row for the season, so their code comes from dim_team.
playoff_only as (
    select
        p.league,
        p.season,
        p.team_key,
        t.short_name
    from playoff_sides as p
    inner join {{ ref('dim_team') }} as t on p.team_key = t.team_key
    left join page_clubs as c on p.league = c.league and p.season = c.season and p.team_key = c.team_key
    where c.team_key is null
),

clubs as (
    select * from page_clubs
    union all
    select * from playoff_only
)

select
    league,
    season,
    short_name,
    count(*) as clubs
from clubs
group by league, season, short_name
having count(*) > 1
