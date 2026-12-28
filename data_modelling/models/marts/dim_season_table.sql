-- Published: what the league table says about a league-season besides its rows. The champion is the club in first
-- place of the last overall table once the season is over. It is left empty if the league separates level clubs
-- by a rule of its own (a ties note) and the first two are level on points, as our first may not be theirs.
-- The rating scale comes from the rows that hold the ratings, so the two can't disagree (ADR-0029).
{{ config(materialized='table', contract={'enforced': true}) }}

with last_tables as (
    select
        league,
        season,
        team_key,
        pos,
        pts
    from {{ ref('fct_standings_by_round') }}
    where view = 'overall'
    qualify k = max(k) over (partition by league, season)
),

leaders as (
    select
        league,
        season,
        max(team_key) filter (where pos = 1) as first_key,
        coalesce(max(pts) filter (where pos = 1) = max(pts) filter (where pos = 2), false) as is_level
    from last_tables
    group by league, season
),

notes as (
    select * from {{ ref('league_notes') }}
)

select
    cast(s.league as bigint) as league,
    cast(s.season as bigint) as season,
    cast(s.is_over as boolean) as is_over,
    cast(
        case when s.is_over and not (l.is_level and r.league is not null) then l.first_key end as bigint
    ) as champion,
    cast(t.note as varchar) as table_note,
    cast(r.note as varchar) as ties_note,
    cast(e.rating_scale as bigint) as rating_scale
from {{ ref('int_seasons') }} as s
left join leaders as l on s.league = l.league and s.season = l.season
left join notes as t on s.league = t.league and s.season = t.season and t.kind = 'table'
left join notes as r on s.league = r.league and r.kind = 'ties'
left join {{ ref('int_elo_ratings') }} as e on s.league = e.league and s.season = e.season and e.kind = 'season'
order by s.league, s.season
