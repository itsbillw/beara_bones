-- A line of clubs going up or down with the wrong number on it, which fct_team_moves leaves off the page: "up"
-- must be exactly clubs_up, "down" 1 to 4. A line of nobody counts. Only a warning (ADR-0027).
{{ config(severity='warn', meta={'dagster': {'ref': {'name': 'int_team_moves'}}}) }}

with seasons as (
    select * from {{ ref('int_seasons') }}
    where moves_known
),

-- Every line a season should have, so that one with no club on it is seen too.
expected as (
    select
        league,
        season,
        'down' as direction,
        1 as fewest,
        4 as most
    from seasons
    union all
    select
        league,
        season,
        'up',
        clubs_up as fewest,
        clubs_up as most
    from seasons
    where league_above is not null
),

lines as (
    select
        league,
        season,
        direction,
        count(*) as clubs
    from {{ ref('int_team_moves') }}
    group by league, season, direction
)

select
    e.league,
    e.season,
    e.direction,
    coalesce(l.clubs, 0) as clubs
from expected as e
left join lines as l on e.league = l.league and e.season = l.season and e.direction = l.direction
where coalesce(l.clubs, 0) not between e.fewest and e.most
