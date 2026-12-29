-- (These rules came from the page's old JavaScript, since removed: "the JS" below is that code.)
-- The league table at every matchweek k, in five views, one row per team. Ports tableAt,
-- addResult and compareTotals from season.js (the overall view is also buildModel's walk):
-- the games counted at k are the first `games` played games in date, fixture_id order.
--   overall: every counted game; home / away: only the team's home / away games;
--   form: only each team's last six counted games; ht: only games with both half-time
--   values, counted at the half-time score.
-- Points: 3 for a win and 1 for a draw. The overall view alone also takes off the points a club was docked by
-- that matchweek (fct_points_deductions, ADR-0028), so it can go below zero; a club's record stays as played.
-- Order: points, goal difference, goals scored, then the name in locale order (ICU), as
-- compareTotals. The name is the one the season payload gives the team: its first in
-- date, fixture_id order on the page. form is the last five counted fixture ids, oldest first.
{{ config(materialized='table') }}

with weeks as (
    select
        league,
        season,
        k,
        games
    from {{ ref('fct_matchweeks') }}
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

appearances as (
    select
        *,
        row_number() over (partition by league, season order by date nulls last, fixture_id, side) as appearance
    from sides
),

teams as (
    -- The payload registers each team the first time it appears; ties in name keep that order.
    select
        league,
        season,
        team_key,
        coalesce(name, '') as name,
        appearance
    from appearances
    qualify row_number() over (partition by league, season, team_key order by appearance) = 1
),

counted as (
    select
        w.league,
        w.season,
        w.k,
        tm.team_key,
        tm.seq,
        tm.fixture_id,
        tm.is_home,
        tm.gf,
        tm.ga,
        tm.ht_gf,
        tm.ht_ga,
        row_number() over (partition by w.league, w.season, w.k, tm.team_key order by tm.seq desc) as recency
    from weeks as w
    inner join {{ ref('int_team_matches') }} as tm
        on w.league = tm.league and w.season = tm.season and w.games >= tm.seq
),

view_sides as (
    select
        league,
        season,
        k,
        'overall' as view,
        team_key,
        seq,
        fixture_id,
        gf,
        ga
    from counted
    union all
    select
        league,
        season,
        k,
        'home',
        team_key,
        seq,
        fixture_id,
        gf,
        ga
    from counted
    where is_home
    union all
    select
        league,
        season,
        k,
        'away',
        team_key,
        seq,
        fixture_id,
        gf,
        ga
    from counted
    where not is_home
    union all
    select
        league,
        season,
        k,
        'form',
        team_key,
        seq,
        fixture_id,
        gf,
        ga
    from counted
    where recency <= 6
    union all
    select
        league,
        season,
        k,
        'ht',
        team_key,
        seq,
        fixture_id,
        ht_gf,
        ht_ga
    from counted
    where ht_gf is not null and ht_ga is not null
),

totals as (
    select
        league,
        season,
        k,
        view,
        team_key,
        count(*) as p,
        count(*) filter (where gf > ga) as w,
        count(*) filter (where gf = ga) as d,
        count(*) filter (where gf < ga) as l,
        sum(gf) as gf,
        sum(ga) as ga,
        list(fixture_id order by seq) as fixtures
    from view_sides
    group by league, season, k, view, team_key
),

views as (
    select unnest(['overall', 'home', 'away', 'form', 'ht']) as view
),

grid as (
    select
        w.league,
        w.season,
        w.k,
        v.view,
        t.team_key,
        t.name,
        t.appearance
    from weeks as w
    inner join teams as t on w.league = t.league and w.season = t.season
    cross join views as v
),

rows as (
    select
        g.league,
        g.season,
        g.k,
        g.view,
        g.team_key,
        g.name,
        g.appearance,
        coalesce(t.p, 0) as p,
        coalesce(t.w, 0) as w,
        coalesce(t.d, 0) as d,
        coalesce(t.l, 0) as l,
        coalesce(t.gf, 0) as gf,
        coalesce(t.ga, 0) as ga,
        coalesce(t.fixtures, []::bigint[]) as fixtures
    from grid as g
    left join totals as t using (league, season, k, view, team_key)
),

docked as (
    -- The points off a club at each matchweek: every line that counts from that matchweek or an earlier one.
    select
        w.league,
        w.season,
        w.k,
        'overall' as view,
        l.team_key,
        sum(l.points)::bigint as points_off
    from weeks as w
    inner join {{ ref('fct_points_deductions') }} as l
        on w.league = l.league and w.season = l.season and w.k >= l.k
    group by w.league, w.season, w.k, l.team_key
),

scored as (
    select
        r.*,
        r.gf - r.ga as gd,
        3 * r.w + r.d - coalesce(o.points_off, 0) as pts
    from rows as r
    left join docked as o using (league, season, k, view, team_key)
)

select
    league,
    season,
    k,
    view,
    team_key,
    row_number() over (
        partition by league, season, k, view
        order by pts desc, gd desc, gf desc, name collate en_us, name asc, appearance asc
    ) as pos,
    p,
    w,
    d,
    l,
    gf::bigint as gf,
    ga::bigint as ga,
    gd::bigint as gd,
    pts,
    to_json(list_slice(fixtures, greatest(len(fixtures) - 4, 1), len(fixtures)))::varchar as form
from scored
