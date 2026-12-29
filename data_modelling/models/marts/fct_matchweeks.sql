-- (These rules came from the page's old JavaScript, since removed: "the JS" below is that code.)
-- The matchweeks the table scrubs through, one row per league-season and snapshot k (0 = Start).
-- Ports buildSnapshots and the walk's count from season.js. A round closes at the end of the
-- London day of its last game within 5 days of the round's median date, never before the previous
-- round closed. Under 80% numbered games, weeks are used instead: the first closes at the end of
-- the first game's London day, and each later one 7 x 24 h after (as the JS, so across a clock
-- change the hour drifts). The last cutoff is stretched to the last game.
{{ config(materialized='table') }}

with league_seasons as (
    select distinct
        league,
        season
    from {{ ref('int_matches') }}
    where in_page
),

played as (
    select
        league,
        season,
        date,
        round_number,
        -- The end of the game's London day, 23:59:59.999, back as an instant.
        ((date at time zone 'Europe/London')::date + interval '23:59:59.999') at time zone 'Europe/London' as day_end
    from {{ ref('int_matches') }}
    where in_page and state = 'played' and date is not null
),

totals as (
    select
        league,
        season,
        count(*) as n,
        count(round_number) as numbered,
        min(date) as first_date,
        max(date) as last_date,
        min(day_end) as first_day_end
    from played
    group by league, season
),

modes as (
    -- Doubles, as JS numbers: numbered >= played.length * 0.8.
    select
        *,
        numbered::double >= n::double * 0.8::double as by_round
    from totals
),

round_dates as (
    select
        p.league,
        p.season,
        p.round_number as round,
        list(p.date order by p.date) as dates
    from played as p
    inner join modes as m using (league, season)
    where m.by_round and p.round_number is not null
    group by p.league, p.season, p.round_number
),

round_medians as (
    select
        *,
        dates[len(dates) // 2 + 1] as median
    from round_dates
),

round_ends as (
    select
        league,
        season,
        round,
        list_max(list_filter(dates, d -> epoch_ms(d) - epoch_ms(median) <= 5 * 86400000)) as last_in_window
    from round_medians
),

rounds as (
    select
        league,
        season,
        round,
        'Matchweek ' || round as label,
        'MW' || round as short,
        -- max(previous close, this round's end of day) is a running max of the ends of day.
        max(
            ((last_in_window at time zone 'Europe/London')::date + interval '23:59:59.999') at time zone 'Europe/London'
        )
            over (partition by league, season order by round rows between unbounded preceding and current row) as cutoff
    from round_ends
),

week_numbers as (
    select
        league,
        season,
        last_date,
        first_day_end,
        unnest(range(1, (epoch_ms(last_date) - epoch_ms(first_day_end)) // (7 * 86400000) + 3)) as week
    from modes
    where not by_round
),

weeks as (
    select
        league,
        season,
        week as round,
        'Week ' || week as label,
        'W' || week as short,
        first_day_end + ((week - 1) * 7 * 24) * interval '1 hour' as cutoff,
        last_date
    from week_numbers
),

snapshots as (
    select
        league,
        season,
        round,
        label,
        short,
        cutoff
    from rounds
    union all
    select
        league,
        season,
        round,
        label,
        short,
        cutoff
    from weeks
    -- The JS loop runs while cutoff - 7 days < last game.
    where cutoff - (7 * 24) * interval '1 hour' < last_date
),

ordered as (
    select
        s.*,
        row_number() over (partition by s.league, s.season order by s.round) as k,
        count(*) over (partition by s.league, s.season) as snapshot_count
    from snapshots as s
),

stretched as (
    select
        n.league,
        n.season,
        n.k,
        n.label,
        n.short,
        n.round,
        case when n.k = n.snapshot_count then greatest(n.cutoff, m.last_date) else n.cutoff end as cutoff
    from ordered as n
    inner join modes as m using (league, season)
),

counted as (
    select
        s.league,
        s.season,
        s.k,
        s.label,
        s.short,
        s.round,
        s.cutoff,
        (
            select count(*) from played as p
            where p.league = s.league and p.season = s.season and p.date <= s.cutoff)
            as games
    from stretched as s
)

select
    league,
    season,
    0::bigint as k,
    'Start' as label,
    null::varchar as short,
    0 as round,
    timestamptz '1970-01-01 00:00:00+00' as cutoff,
    0::bigint as games
from league_seasons
union all
select
    league,
    season,
    k::bigint,
    label,
    short,
    round::integer,
    cutoff,
    games::bigint
from counted
