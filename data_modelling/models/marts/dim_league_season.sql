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

seeded as (
    select
        league,
        to_json(list({ 'from': pos_from, 'to': pos_to, 'label': label, 'kind': kind } order by pos_from))::varchar
            as zones
    from {{ ref('league_zones') }}
    group by league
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
left join seeded as z on s.league = z.league
