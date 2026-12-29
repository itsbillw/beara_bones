-- (These rules came from the page's old JavaScript, since removed: "the JS" below is that code.)
-- The season's records, one row per record in the order renderRecords (season.js) lists them:
-- a fixture for the two match records, a team for the rest, and the value shown.
-- renderRecords sorts a copy and takes the first; the sort is stable, so ties go to the first in
-- input order. Matches: model.played, in date, fixture_id order (played, dated page games).
-- Teams: model.ids, the payload's teams sorted by name with Python's sorted (code point order, not
-- locale), the name being the first seen on the page (date, fixture_id; ADR-0011); equal names keep
-- the order the payload met them in. A team with no played game competes with zeros, except for the
-- meanest defence, which zero would win. A league-season with no played game has no records.
{{ config(materialized='table') }}

with page as (
    select * from {{ ref('fct_matches') }}
    where in_page
),

played as (
    select
        league,
        season,
        fixture_id,
        abs(goals_home - goals_away) as margin,
        goals_home + goals_away as goals,
        row_number() over (partition by league, season order by date, fixture_id) as seq
    from page
    where state = 'played' and date is not null
),

sides as (
    select
        league,
        season,
        date,
        fixture_id,
        0 as side,
        home_key as team_key,
        home_team_name as name
    from page
    union all
    select
        league,
        season,
        date,
        fixture_id,
        1,
        away_key,
        away_team_name
    from page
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

teams as (
    select
        s.*,
        row_number()
            over (
                partition by s.league, s.season
                order by n.name collate "binary", n.appearance  -- noqa: RF02
            )
            as payload_order
    from {{ ref('fct_team_season') }} as s
    inner join first_names as n using (league, season, team_key)
),

match_records as (
    select
        league,
        season,
        1 as ordinal,
        'biggest_win' as record,
        fixture_id,
        margin::double as value
    from played
    qualify row_number() over (partition by league, season order by margin desc, goals desc, seq asc) = 1
    union all
    select
        league,
        season,
        2,
        'goal_fest',
        fixture_id,
        goals::double
    from played
    qualify row_number() over (partition by league, season order by goals desc, seq asc) = 1
),

team_values as (
    select
        league,
        season,
        team_key,
        payload_order,
        3 as ordinal,
        'longest_winning_run' as record,
        best_win_run::double as value
    from teams
    union all
    select
        league,
        season,
        team_key,
        payload_order,
        4,
        'longest_unbeaten_run',
        best_unbeaten_run::double
    from teams
    union all
    select
        league,
        season,
        team_key,
        payload_order,
        5,
        'form_team',
        form_ppg::double
    from teams
    union all
    select
        league,
        season,
        team_key,
        payload_order,
        6,
        'most_goals',
        gf::double
    from teams
    union all
    select
        league,
        season,
        team_key,
        payload_order,
        7,
        'meanest_defence',
        ga::double
    from teams
    where played > 0
    union all
    select
        league,
        season,
        team_key,
        payload_order,
        8,
        'most_clean_sheets',
        clean_sheets::double
    from teams
    union all
    select
        league,
        season,
        team_key,
        payload_order,
        9,
        'fortress',
        home_ppg::double
    from teams
    union all
    select
        league,
        season,
        team_key,
        payload_order,
        10,
        'best_travellers',
        away_ppg::double
    from teams
),

team_records as (
    select
        league,
        season,
        ordinal,
        record,
        team_key,
        value
    from team_values as v
    where
        exists (
            select 1 from played as p
            where p.league = v.league and p.season = v.season
        )
    -- Meanest defence is the one record sorted ascending (fewest conceded).
    qualify row_number() over (
        partition by league, season, ordinal
        order by case when record = 'meanest_defence' then -value else value end desc, payload_order
    ) = 1
)

select
    league,
    season,
    ordinal,
    record,
    fixture_id::bigint as fixture_id,
    null::bigint as team_key,
    value
from match_records
union all
select
    league,
    season,
    ordinal,
    record,
    null::bigint,
    team_key::bigint,
    value
from team_records
