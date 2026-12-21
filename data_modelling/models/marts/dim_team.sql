-- One row per team key on any fixture, of any stage (a playoff-only team has a row).
-- Ports team_key and short_name from the old data/season.py.
{{ config(materialized='table') }}

with sides as (
    select
        home_key as team_key,
        home_team_id as team_id,
        home_team_name as name,
        date,
        fixture_id
    from {{ ref('int_matches') }}
    union all
    select
        away_key,
        away_team_id,
        away_team_name,
        date,
        fixture_id
    from {{ ref('int_matches') }}
),

latest as (
    select
        team_key,
        team_id,
        name
    from sides
    where team_key is not null and name is not null
    qualify row_number() over (partition by team_key order by date desc nulls last, fixture_id desc) = 1
),

words as (
    select
        *,
        list_filter(
            regexp_split_to_array(name, '[^\p{L}\p{N}_]+'),
            w -> w <> '' and lower(w) not in ('fc', 'afc', 'cf', 'the', 'de')
        ) as ws
    from latest
)

select
    team_key,
    team_id,
    name,
    case
        when len(ws) = 0 then upper(left(name, 3))
        when len(ws) = 1 then upper(left(ws[1], 3))
        else upper(left(ws[1], 1) || left(ws[2], 2))
    end as short_name,
    team_key > 0 as has_crest
from words
