-- A line of seeds/points_deductions.csv on the wrong club: it isn't published, because no club with that number
-- played in that league-season, or the club with that number has another name. A league-season that isn't loaded
-- is left alone. Only a warning (ADR-0027): correct the number or the name in the list.
{{ config(severity='warn', meta={'dagster': {'ref': {'name': 'fct_points_deductions'}}}) }}

with loaded as (
    select distinct
        league,
        season
    from {{ ref('dim_team_season') }}
),

published as (
    select distinct
        league,
        season,
        team_key
    from {{ ref('fct_points_deductions') }}
)

select
    d.league,
    d.season,
    d.team_id,
    d.name,
    t.name as name_that_season
from {{ ref('points_deductions') }} as d
inner join loaded as l on d.league = l.league and d.season = l.season
left join published as p on d.league = p.league and d.season = p.season and d.team_id = p.team_key
left join {{ ref('dim_team_season') }} as t
    on d.league = t.league and d.season = t.season and d.team_id = t.team_key
where p.team_key is null or t.name is distinct from d.name
