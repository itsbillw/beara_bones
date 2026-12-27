-- A line of seeds/points_deductions.csv on the wrong club: no club with that number played in that league-season,
-- or the club with that number has another name. With no such number the line isn't published. With another name
-- it is, and the points do come off that club. A league-season that isn't loaded is left alone. Only a warning
-- (ADR-0027): correct the number or the name in the list.
{{ config(severity='warn', meta={'dagster': {'ref': {'name': 'fct_points_deductions'}}}) }}

-- Nothing is read from the published table. The line below still makes this check run after it, and lets Dagster
-- show the warning on it: Dagster only shows a check on a table that the check depends on.
-- depends_on: {{ ref('fct_points_deductions') }}

with loaded as (
    select distinct
        league,
        season
    from {{ ref('dim_team_season') }}
)

select
    d.league,
    d.season,
    d.team_id,
    d.name,
    t.name as name_that_season
from {{ ref('points_deductions') }} as d
inner join loaded as l on d.league = l.league and d.season = l.season
left join {{ ref('dim_team_season') }} as t
    on d.league = t.league and d.season = t.season and d.team_id = t.team_key
-- A number that isn't in the season finds no club. It is asked for by itself: a line with a blank name has no name
-- to differ from.
where t.team_key is null or t.name is distinct from d.name
