-- One row per league-season with fixtures: names, size, rounds, and the table zones as JSON.
{{ config(materialized='table') }}

with matches as (
    select * from {{ ref('int_matches') }}
    where in_page
),

teams as (
    select
        league,
        season,
        count(distinct team_key) as team_count
    from (
        select
            league,
            season,
            home_key as team_key
        from matches
        union all
        select
            league,
            season,
            away_key
        from matches
    )
    group by league, season
),

summary as (
    select
        league,
        season,
        arg_max(league_name, coalesce(date, timestamptz '1900-01-01')) as league_name,
        max(round_number) as total_rounds,
        max(date) as latest_fixture_date
    from matches
    group by league, season
),

-- A place's colour can change from one season to the next. An empty season_from or season_to means no limit.
seeded as (
    select
        s.league,
        s.season,
        to_json(list(
            { 'from': p.pos_from, 'to': p.pos_to, 'label': p.label, 'kind': p.kind } order by p.pos_from
        ))::varchar as zones
    from summary as s
    inner join {{ ref('table_places') }} as p
        on
            s.league = p.league
            and s.season >= coalesce(p.season_from, s.season)
            and s.season <= coalesce(p.season_to, s.season)
    group by s.league, s.season
)

select
    s.league,
    s.season,
    s.league_name,
    t.team_count,
    s.total_rounds,
    s.latest_fixture_date,
    coalesce(
        z.zones,
        case
            when t.team_count >= 8
                then
                    to_json([
                        { 'from': 1, 'to': 4, 'label': 'Top four', 'kind': 'ucl' },
                        { 'from': t.team_count - 2, 'to': t.team_count, 'label': 'Relegation', 'kind': 'rel' }
                    ])::varchar
            else '[]'
        end
    ) as zones
from summary as s
inner join teams as t using (league, season)
left join seeded as z on s.league = z.league and s.season = z.season
