-- (These rules came from the page's old JavaScript, since removed: "the JS" below is that code.)
-- One row per team on the page per league-season: points per game, goals, clean sheets, best runs
-- and the current streak. Ports teamStats, currentStreak and the per-team pass of renderRecords
-- from season.js, over every played, dated page game (model.played) in date, fixture_id order.
-- A team with no played game (only upcoming fixtures) has a row: rates are 0, as the JS, and no streak.
-- currentStreak, first that applies: won_run (last two or more won), unbeaten (four or more without
-- defeat), lost_run (last two or more lost), winless (four or more without a win), else last_result
-- (streak_n null: the label has no number).
{{ config(materialized='table') }}

with teams as (
    select distinct
        league,
        season,
        team_key
    from (
        select
            league,
            season,
            home_key as team_key
        from {{ ref('int_matches') }}
        where in_page
        union all
        select
            league,
            season,
            away_key
        from {{ ref('int_matches') }}
        where in_page
    )
),

results as (
    select
        league,
        season,
        team_key,
        seq,
        is_home,
        gf,
        ga,
        result,
        case result when 'W' then 3 when 'D' then 1 else 0 end as points,
        row_number() over (partition by league, season, team_key order by seq desc) as from_last
    from {{ ref('int_team_matches') }}
),

runs as (
    -- Gaps and islands: a run of wins ends at each non-win, an unbeaten run at each defeat.
    select
        *,
        count(*) filter (where result <> 'W') over (
            partition by league, season, team_key order by seq rows between unbounded preceding and current row
        ) as win_island,
        count(*) filter (where result = 'L') over (
            partition by league, season, team_key order by seq rows between unbounded preceding and current row
        ) as unbeaten_island
    from results
),

best_win as (
    select
        league,
        season,
        team_key,
        max(n) as best_win_run
    from (
        select
            league,
            season,
            team_key,
            count(*) filter (where result = 'W') as n
        from runs
        group by league, season, team_key, win_island
    )
    group by league, season, team_key
),

best_unbeaten as (
    select
        league,
        season,
        team_key,
        max(n) as best_unbeaten_run
    from (
        select
            league,
            season,
            team_key,
            count(*) filter (where result <> 'L') as n
        from runs
        group by league, season, team_key, unbeaten_island
    )
    group by league, season, team_key
),

last_results as (
    select
        league,
        season,
        team_key,
        result as last_result
    from results
    where from_last = 1
),

totals as (
    -- ppg as the JS: the integer points total divided by the number of games, as doubles.
    select
        r.league,
        r.season,
        r.team_key,
        count(*) as played,
        sum(r.points)::double / count(*)::double as ppg,
        sum(r.points) filter (where r.is_home)::double
        / nullif(count(*) filter (where r.is_home), 0)::double as home_ppg,
        sum(r.points) filter (where not r.is_home)::double
        / nullif(count(*) filter (where not r.is_home), 0)::double as away_ppg,
        sum(r.points) filter (where r.from_last <= 6)::double
        / count(*) filter (where r.from_last <= 6)::double as form_ppg,
        count(*) filter (where r.ga = 0) as clean_sheets,
        count(*) filter (where r.gf = 0) as failed_to_score,
        sum(r.gf) as gf,
        sum(r.ga) as ga,
        -- Counting back from the last game: games like the last, games without defeat, games without a win.
        coalesce(min(r.from_last) filter (where r.result <> l.last_result), count(*) + 1) - 1 as same,
        coalesce(min(r.from_last) filter (where r.result = 'L'), count(*) + 1) - 1 as unbeaten,
        coalesce(min(r.from_last) filter (where r.result = 'W'), count(*) + 1) - 1 as winless,
        any_value(l.last_result) as last_result
    from results as r
    inner join last_results as l using (league, season, team_key)
    group by r.league, r.season, r.team_key
),

streaks as (
    select
        *,
        case
            when last_result = 'W' and same >= 2 then 'won_run'
            when unbeaten >= 4 then 'unbeaten'
            when last_result = 'L' and same >= 2 then 'lost_run'
            when winless >= 4 then 'winless'
            else 'last_result'
        end as streak_kind
    from totals
)

select
    t.league,
    t.season,
    t.team_key,
    coalesce(s.played, 0)::bigint as played,
    coalesce(s.ppg, 0)::double as ppg,
    coalesce(s.home_ppg, 0)::double as home_ppg,
    coalesce(s.away_ppg, 0)::double as away_ppg,
    coalesce(s.form_ppg, 0)::double as form_ppg,
    coalesce(s.clean_sheets, 0)::bigint as clean_sheets,
    coalesce(s.failed_to_score, 0)::bigint as failed_to_score,
    coalesce(s.gf, 0)::bigint as gf,
    coalesce(s.ga, 0)::bigint as ga,
    coalesce(w.best_win_run, 0)::bigint as best_win_run,
    coalesce(u.best_unbeaten_run, 0)::bigint as best_unbeaten_run,
    s.streak_kind,
    case s.streak_kind
        when 'won_run' then s.same
        when 'unbeaten' then s.unbeaten
        when 'lost_run' then s.same
        when 'winless' then s.winless
    end::bigint as streak_n,
    s.last_result
from teams as t
left join streaks as s using (league, season, team_key)
left join best_win as w using (league, season, team_key)
left join best_unbeaten as u using (league, season, team_key)
