-- One row per team on the page per league-season, named as the old season payload named it: the name
-- first seen among the page's fixtures (date, fixture_id order; ADR-0011). team_order is the payload's
-- order, Python's sorted by name (code points, not locale), exact ties in first-appearance order (its
-- stable sort), as fct_season_records breaks them (fct_standings_by_round sorts by en_us collation first).
-- A code in seeds/team_codes.csv wins over the rule (a club's team_key is its API id when it has one).
{{ config(materialized='table') }}

with sides as (
    select
        league,
        season,
        date,
        fixture_id,
        0 as side,
        home_key as team_key,
        home_team_name as name
    from {{ ref('int_matches') }}
    where in_page
    union all
    select
        league,
        season,
        date,
        fixture_id,
        1,
        away_key,
        away_team_name
    from {{ ref('int_matches') }}
    where in_page
),

first_names as (
    select
        league,
        season,
        team_key,
        coalesce(name, '') as name,
        row_number() over (partition by league, season order by date nulls last, fixture_id, side) as appearance
    from sides
    qualify row_number() over (partition by league, season, team_key order by date nulls last, fixture_id, side) = 1
),

coded as (
    select
        first_names.*,
        codes.code
    from first_names
    left join {{ ref('team_codes') }} as codes on first_names.team_key = codes.team_id
)

select
    league::bigint as league,
    season::bigint as season,
    team_key::bigint as team_key,
    name,
    coalesce(code, {{ short_name('name') }}) as short_name,
    (row_number() over (partition by league, season order by name collate "binary", appearance))::integer as team_order
from coded
