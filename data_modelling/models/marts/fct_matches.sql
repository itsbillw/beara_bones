-- Every current fixture (every stage) with the fixtures-table columns, the derived columns of
-- int_matches, and k: the matchweek that first counts it (the first snapshot whose cutoff is at
-- or after its date), for played, dated games on the page; otherwise null. match_key is the grain
-- (league, season, fixture_id) as one column: the site's Fixture model needs a single primary key.
{{ config(materialized='table') }}

with matches as (
    select * from {{ ref('int_matches') }}
),

weeks as (
    select
        league,
        season,
        k,
        cutoff
    from {{ ref('fct_matchweeks') }}
    where k >= 1
),

first_k as (
    select
        m.league,
        m.season,
        m.fixture_id,
        min(w.k) as k
    from matches as m
    inner join weeks as w
        on m.league = w.league and m.season = w.season and m.date <= w.cutoff
    where m.in_page and m.state = 'played' and m.date is not null
    group by m.league, m.season, m.fixture_id
)

select
    m.league,
    m.season,
    m.fixture_id,
    m.date,
    m.timestamp,
    m.venue_id,
    m.venue_name,
    m.status_short,
    m.status_long,
    m.league_id,
    m.league_name,
    m.league_season,
    m.league_round,
    m.home_team_id,
    m.home_team_name,
    m.away_team_id,
    m.away_team_name,
    m.goals_home,
    m.goals_away,
    m.halftime_home,
    m.halftime_away,
    m.referee,
    m.stage,
    m.home_key,
    m.away_key,
    m.state,
    m.round_number,
    m.in_page,
    m.shown_hg,
    m.shown_ag,
    m.shown_hth,
    m.shown_hta,
    f.k,
    m.league || '-' || m.season || '-' || m.fixture_id as match_key
from matches as m
left join first_k as f using (league, season, fixture_id)
