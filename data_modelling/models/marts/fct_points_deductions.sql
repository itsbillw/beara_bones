-- Published: each line of seeds/points_deductions.csv, with the matchweek its points come off from (ADR-0028).
-- That is Start for a line dated before the first played game, or while nothing has been played. Otherwise it is
-- the first matchweek that ends on or after the line's date, in London. A line dated after every matchweek so far
-- counts in the latest one, and moves to its own when that has been played.
-- A line for a club that isn't in the season is left out; tests/warn_deductions_on_the_wrong_club.sql warns.
{{ config(materialized='table', contract={'enforced': true}) }}

with lines as (
    select
        d.league,
        d.season,
        d.team_id as team_key,
        d.points,
        d.applies_from,
        d.reason
    from {{ ref('points_deductions') }} as d
    inner join {{ ref('dim_team_season') }} as t
        on d.league = t.league and d.season = t.season and d.team_id = t.team_key
),

first_days as (
    select
        league,
        season,
        cast(min(date at time zone 'Europe/London') as date) as first_day
    from {{ ref('int_matches') }}
    where in_page and state = 'played'
    group by league, season
),

week_ends as (
    select
        league,
        season,
        k,
        cast(cutoff at time zone 'Europe/London' as date) as last_day
    from {{ ref('fct_matchweeks') }}
    where k > 0
),

placed as (
    select
        l.league,
        l.season,
        l.team_key,
        l.points,
        l.applies_from,
        l.reason,
        case
            when f.first_day is null or l.applies_from < f.first_day then 0
            else coalesce(min(w.k) filter (where w.last_day >= l.applies_from), max(w.k), 0)
        end as k
    from lines as l
    left join first_days as f on l.league = f.league and l.season = f.season
    left join week_ends as w on l.league = w.league and l.season = w.season
    group by l.league, l.season, l.team_key, l.points, l.applies_from, l.reason, f.first_day
)

select
    cast(league as bigint) as league,
    cast(season as bigint) as season,
    cast(team_key as bigint) as team_key,
    cast(
        row_number() over (partition by league, season order by applies_from, team_key, points, reason) as integer
    ) as seq,
    cast(k as bigint) as k,
    cast(points as bigint) as points,
    cast(reason as varchar) as reason
from placed
order by league, season, seq
