-- (These rules came from the page's old JavaScript, since removed: "the JS" below is that code.)
-- Half-time game state per league-season: one row per team on the page (teamGameState in
-- football_models.js) and one league row with team_key null (leagueGameState), over every played,
-- dated page game (model.played) that has both half-time values.
--   Team rows: games; W/D/L and n after leading, level and behind at half time; points won from
--   behind; points dropped from a lead (3 minus the points won); goals for and against by half.
--   The league row: games; how often the half-time leader won, drew or lost; games level at half
--   time; goals by half. Columns that belong to the other kind of row are null.
{{ config(materialized='table') }}

with page as (
    select
        league,
        season,
        home_key,
        away_key
    from {{ ref('int_matches') }}
    where in_page
),

league_seasons as (
    select distinct
        league,
        season
    from page
),

teams as (
    select distinct
        league,
        season,
        team_key
    from (
        select
            league,
            season,
            home_key as team_key
        from page
        union all
        select
            league,
            season,
            away_key
        from page
    )
),

sides as (
    select
        *,
        case result when 'W' then 3 when 'D' then 1 else 0 end as result_points
    from {{ ref('int_team_matches') }}
    where ht_state is not null
),

team_totals as (
    select
        league,
        season,
        team_key,
        count(*) as games,
        count(*) filter (where ht_state = 'lead' and result = 'W') as lead_w,
        count(*) filter (where ht_state = 'lead' and result = 'D') as lead_d,
        count(*) filter (where ht_state = 'lead' and result = 'L') as lead_l,
        count(*) filter (where ht_state = 'lead') as lead_n,
        count(*) filter (where ht_state = 'level' and result = 'W') as level_w,
        count(*) filter (where ht_state = 'level' and result = 'D') as level_d,
        count(*) filter (where ht_state = 'level' and result = 'L') as level_l,
        count(*) filter (where ht_state = 'level') as level_n,
        count(*) filter (where ht_state = 'behind' and result = 'W') as behind_w,
        count(*) filter (where ht_state = 'behind' and result = 'D') as behind_d,
        count(*) filter (where ht_state = 'behind' and result = 'L') as behind_l,
        count(*) filter (where ht_state = 'behind') as behind_n,
        coalesce(sum(result_points) filter (where ht_state = 'behind'), 0) as points_won_from_behind,
        coalesce(sum(3 - result_points) filter (where ht_state = 'lead'), 0) as points_dropped_from_lead,
        sum(ht_gf) as goals_for_1,
        sum(gf - ht_gf) as goals_for_2,
        sum(ht_ga) as goals_against_1,
        sum(ga - ht_ga) as goals_against_2
    from sides
    group by league, season, team_key
),

league_totals as (
    -- One side per game: the home side. Leading at home means the home side led; behind, the away side.
    select
        league,
        season,
        count(*) as games,
        count(*) filter (where (ht_state = 'lead' and result = 'W') or (ht_state = 'behind' and result = 'L'))
            as leader_won,
        count(*) filter (where ht_state <> 'level' and result = 'D') as leader_drew,
        count(*) filter (where (ht_state = 'lead' and result = 'L') or (ht_state = 'behind' and result = 'W'))
            as leader_lost,
        count(*) filter (where ht_state = 'level') as level_at_ht,
        sum(ht_gf + ht_ga) as first_half_goals,
        sum(gf + ga - ht_gf - ht_ga) as second_half_goals
    from sides
    where is_home
    group by league, season
)

select
    l.league,
    l.season,
    null::bigint as team_key,
    coalesce(t.games, 0)::bigint as games,
    null::bigint as lead_w,
    null::bigint as lead_d,
    null::bigint as lead_l,
    null::bigint as lead_n,
    null::bigint as level_w,
    null::bigint as level_d,
    null::bigint as level_l,
    null::bigint as level_n,
    null::bigint as behind_w,
    null::bigint as behind_d,
    null::bigint as behind_l,
    null::bigint as behind_n,
    null::bigint as points_won_from_behind,
    null::bigint as points_dropped_from_lead,
    null::bigint as goals_for_1,
    null::bigint as goals_for_2,
    null::bigint as goals_against_1,
    null::bigint as goals_against_2,
    coalesce(t.leader_won, 0)::bigint as leader_won,
    coalesce(t.leader_drew, 0)::bigint as leader_drew,
    coalesce(t.leader_lost, 0)::bigint as leader_lost,
    coalesce(t.level_at_ht, 0)::bigint as level_at_ht,
    coalesce(t.first_half_goals, 0)::bigint as first_half_goals,
    coalesce(t.second_half_goals, 0)::bigint as second_half_goals
from league_seasons as l
left join league_totals as t using (league, season)
union all
select
    m.league,
    m.season,
    m.team_key::bigint,
    coalesce(t.games, 0)::bigint,
    coalesce(t.lead_w, 0)::bigint,
    coalesce(t.lead_d, 0)::bigint,
    coalesce(t.lead_l, 0)::bigint,
    coalesce(t.lead_n, 0)::bigint,
    coalesce(t.level_w, 0)::bigint,
    coalesce(t.level_d, 0)::bigint,
    coalesce(t.level_l, 0)::bigint,
    coalesce(t.level_n, 0)::bigint,
    coalesce(t.behind_w, 0)::bigint,
    coalesce(t.behind_d, 0)::bigint,
    coalesce(t.behind_l, 0)::bigint,
    coalesce(t.behind_n, 0)::bigint,
    coalesce(t.points_won_from_behind, 0)::bigint,
    coalesce(t.points_dropped_from_lead, 0)::bigint,
    coalesce(t.goals_for_1, 0)::bigint,
    coalesce(t.goals_for_2, 0)::bigint,
    coalesce(t.goals_against_1, 0)::bigint,
    coalesce(t.goals_against_2, 0)::bigint,
    null::bigint,
    null::bigint,
    null::bigint,
    null::bigint,
    null::bigint,
    null::bigint
from teams as m
left join team_totals as t using (league, season, team_key)
