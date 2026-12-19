-- Every team's Elo rating after each game of its league, and each season's start point, in
-- series order (seq). day is days since 1970-01-01 (UTC date).
{{ config(materialized='table', contract={'enforced': true}) }}

select
    cast(league as bigint) as league,
    cast(team_key as bigint) as team_key,
    cast(seq as bigint) as seq,
    cast(day as bigint) as day,
    cast(season as bigint) as season,
    cast(rating as bigint) as rating
from {{ ref('int_elo_ratings') }}
where kind = 'point'
order by league, team_key, seq
