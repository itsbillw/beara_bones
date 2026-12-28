-- A club that went down but didn't finish at the bottom: as many clubs from the foot of the last overall table as
-- went down should be the ones that did. A difference usually means a points deduction is missing from
-- seeds/points_deductions.csv. A table note in seeds/league_notes.csv says it is explained, and silences it.
-- Only a warning (ADR-0027).
{{ config(severity='warn', meta={'dagster': {'ref': {'name': 'fct_standings_by_round'}}}) }}

with went_down as (
    select
        league,
        season,
        team_key
    from {{ ref('fct_team_moves') }}
    where direction = 'down'
),

how_many as (
    select
        league,
        season,
        count(*) as clubs
    from went_down
    group by league, season
),

last_tables as (
    select
        league,
        season,
        team_key,
        pos
    from {{ ref('fct_standings_by_round') }}
    where view = 'overall'
    qualify k = max(k) over (partition by league, season)
),

bottom as (
    select
        t.league,
        t.season,
        t.team_key
    from last_tables as t
    inner join how_many as h on t.league = h.league and t.season = h.season
    qualify row_number() over (partition by t.league, t.season order by t.pos desc) <= h.clubs
)

select
    d.league,
    d.season,
    d.team_key
from went_down as d
left join bottom as b on d.league = b.league and d.season = b.season and d.team_key = b.team_key
left join {{ ref('league_notes') }} as n on d.league = n.league and d.season = n.season and n.kind = 'table'
where b.team_key is null and n.league is null
