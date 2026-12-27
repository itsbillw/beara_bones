-- The games the fixtures card has something extra to say about: rearranged ones, and play-off legs.
{{ config(materialized='table', contract={'enforced': true}) }}

select
    cast(league as bigint) as league,
    cast(season as bigint) as season,
    cast(fixture_id as bigint) as fixture_id,
    coalesce(is_rearranged, false) as is_rearranged,
    cast(leg as integer) as leg
from {{ ref('int_fixture_timing') }}
where is_rearranged or leg is not null
order by league, season, fixture_id
