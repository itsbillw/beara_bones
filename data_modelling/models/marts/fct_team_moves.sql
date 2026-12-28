-- Published: the clubs that went up or down, for the fixtures card. An odd line, one with the wrong number of
-- clubs, is left out rather than shown; tests/warn_odd_team_moves.sql warns about it (ADR-0027).
{{ config(materialized='table', contract={'enforced': true}) }}

select
    cast(m.league as bigint) as league,
    cast(m.season as bigint) as season,
    cast(m.team_key as bigint) as team_key,
    cast(m.direction as varchar) as direction,
    coalesce(m.in_playoffs, false) as in_playoffs
from {{ ref('int_team_moves') }} as m
left join {{ ref('league_ladder') }} as a on m.league = a.league
where
    (m.direction = 'up' and m.clubs_in_line = a.clubs_up)
    or (m.direction = 'down' and m.clubs_in_line between 1 and 4)
order by league, season, direction, team_key
