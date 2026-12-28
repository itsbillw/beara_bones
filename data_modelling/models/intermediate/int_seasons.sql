-- One row per league-season with matchweek games: the league above it, whether it is finished or over, and
-- whether the next season is loaded well enough to say who went up and down.
-- The fixtures card reads is_finished, which passes over a postponed game and a result two days late. What names a
-- champion reads is_over, which waits for both until the next season is loaded, in case the result never comes.
with games as (
    select * from {{ ref('int_fixture_timing') }}
    where is_matchweek_game
),

clubs as (
    select
        league,
        season,
        count(distinct team_key) as clubs
    from (
        select
            league,
            season,
            home_key as team_key
        from games
        union all
        select
            league,
            season,
            away_key
        from games
    )
    group by league, season
),

seasons as (
    select
        league,
        season,
        count(*) as games,
        count(*) filter (where state = 'played') > 0 as has_begun,
        count(*) filter (where state in ('upcoming', 'live')) > 0 as has_games_left,
        not bool_or(is_to_come) and has_begun as is_finished
    from games
    group by league, season
),

-- In full: every club can have played every other home and away. A half-loaded season must name nobody.
loaded as (
    select
        s.league,
        s.season,
        s.has_begun,
        s.has_games_left,
        s.is_finished,
        s.games >= c.clubs * (c.clubs - 1) as is_in_full
    from seasons as s
    inner join clubs as c on s.league = c.league and s.season = c.season
)

select
    s.league,
    s.season,
    a.league_above,
    a.clubs_up,
    s.is_finished,
    s.has_begun and (not s.has_games_left or n.league is not null) as is_over,
    coalesce(s.is_finished and n.is_in_full and (a.league_above is null or u.is_in_full), false) as moves_known
from loaded as s
left join {{ ref('league_ladder') }} as a on s.league = a.league
left join loaded as n on s.league = n.league and s.season + 1 = n.season
left join loaded as u on a.league_above = u.league and s.season + 1 = u.season
