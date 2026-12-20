-- The first and last game day of each league-season that has Elo games (days since 1970-01-01, UTC).
{{ config(materialized='table', contract={'enforced': true}) }}

select
    cast(league as bigint) as league,
    cast(season as bigint) as season,
    cast(start_day as bigint) as start_day,
    cast(end_day as bigint) as end_day
from {{ ref('int_elo_ratings') }}
where kind = 'season'
order by league, season
