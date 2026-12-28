-- Which page the fixtures card opens on: one row per league-season with matchweek games.
{{ config(materialized='table', contract={'enforced': true}) }}

with timing as (
    select * from {{ ref('int_fixture_timing') }}
),

games as (
    select * from timing
    where is_matchweek_game
),

first_rounds as (
    select
        league,
        season,
        min(round_number) as first_round
    from games
    group by league, season
),

-- The matchweek with a game to play or in play whose middle game comes first. A rearranged game doesn't count.
due as (
    select
        league,
        season,
        round_number
    from games
    where is_to_come and not is_rearranged
    qualify row_number() over (partition by league, season order by middle_at nulls last, round_number) = 1
),

-- The rearranged game due soonest, for when nothing else is left.
due_late as (
    select
        league,
        season,
        round_number
    from games
    where is_to_come and is_rearranged
    qualify row_number() over (partition by league, season order by date nulls last, round_number) = 1
),

-- The latest results, leaving out games played away from their matchweek.
latest_results as (
    select
        league,
        season,
        round_number
    from games
    where state = 'played' and not is_rearranged
    qualify row_number() over (partition by league, season order by date desc nulls last, round_number asc) = 1
),

-- The last matchweek with a result; rearranged games count only when there is nothing else.
last_rounds as (
    select
        league,
        season,
        coalesce(
            max(round_number) filter (where not is_rearranged),
            max(round_number)
        ) as last_round
    from games
    where state = 'played'
    group by league, season
),

playoffs as (
    select
        league,
        season,
        bool_or(is_to_come) as has_one_to_come
    from timing
    where is_playoff_game
    group by league, season
),

chosen as (
    select
        s.league,
        s.season,
        s.is_finished,
        s.moves_known,
        s.league_above is not null as has_league_above,
        d.round_number as due_round,
        l.round_number as late_round,
        -- The play-offs, if one is to come, or (in the Championship, the league with one above) if there are any.
        d.round_number is null and l.round_number is null and p.league is not null
        and (p.has_one_to_come or s.league_above is not null) as opens_playoffs
    from {{ ref('int_seasons') }} as s
    left join due as d on s.league = d.league and s.season = d.season
    left join due_late as l on s.league = l.league and s.season = l.season
    left join playoffs as p on s.league = p.league and s.season = p.season
)

select
    cast(c.league as bigint) as league,
    cast(c.season as bigint) as season,
    coalesce(c.opens_playoffs, false) as opens_playoffs,
    cast(
        case when not c.opens_playoffs then coalesce(c.due_round, c.late_round, w.last_round, f.first_round) end
        as integer
    ) as open_round,
    cast(r.round_number as integer) as results_round,
    coalesce(c.is_finished, false) as is_finished,
    coalesce(c.moves_known, false) as moves_known,
    coalesce(c.has_league_above, false) as has_league_above,
    n.note as playoffs_note
from chosen as c
left join first_rounds as f on c.league = f.league and c.season = f.season
left join latest_results as r on c.league = r.league and c.season = r.season
left join last_rounds as w on c.league = w.league and c.season = w.season
left join {{ ref('league_notes') }} as n on c.league = n.league and c.season = n.season and n.kind = 'playoffs'
order by c.league, c.season
