-- Who went up and down, judged by the league each club plays in next season: one row per club that moved, with
-- how many moved that way. Lines that look odd are still here; fct_team_moves leaves them out.
with timing as (
    select * from {{ ref('int_fixture_timing') }}
),

-- A club belongs to a league-season if it has a matchweek game there; a play-off alone doesn't count.
clubs as (
    select
        league,
        season,
        home_key as team_key
    from timing
    where is_matchweek_game
    union
    select
        league,
        season,
        away_key
    from timing
    where is_matchweek_game
),

playoff_clubs as (
    select
        league,
        season,
        home_key as team_key
    from timing
    where is_playoff_game
    union
    select
        league,
        season,
        away_key
    from timing
    where is_playoff_game
),

-- Up: in the league above next season. Down: in neither that one nor its old one. A club that stays has none.
directions as (
    select
        c.league,
        c.season,
        c.team_key,
        case
            when u.team_key is not null then 'up'
            when n.team_key is null then 'down'
        end as direction
    from clubs as c
    inner join {{ ref('int_seasons') }} as s on c.league = s.league and c.season = s.season
    left join clubs as n on c.league = n.league and c.season + 1 = n.season and c.team_key = n.team_key
    left join clubs as u on s.league_above = u.league and c.season + 1 = u.season and c.team_key = u.team_key
    where s.moves_known
)

select
    d.league,
    d.season,
    d.team_key,
    d.direction,
    p.team_key is not null as in_playoffs,
    count(*) over (partition by d.league, d.season, d.direction) as clubs_in_line
from directions as d
left join playoff_clubs as p on d.league = p.league and d.season = p.season and d.team_key = p.team_key
where d.direction is not null
