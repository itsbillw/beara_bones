-- One row per unordered pair of API team ids over every played fixture (any league, stage and
-- season). team_a < team_b; a_goals/b_goals/a_wins/b_wins are from that orientation. Sides with
-- no API id never match, so they are left out.
{{ config(materialized='table', contract={'enforced': true}) }}

with played as (
    select
        least(home_team_id, away_team_id) as team_a,
        greatest(home_team_id, away_team_id) as team_b,
        home_team_id < away_team_id as a_is_home,
        goals_home,
        goals_away
    from {{ ref('fct_matches') }}
    where
        state = 'played' and home_team_id is not null and away_team_id is not null
        and home_team_id <> away_team_id
),

oriented as (
    select
        team_a,
        team_b,
        case when a_is_home then goals_home else goals_away end as a_goals,
        case when a_is_home then goals_away else goals_home end as b_goals
    from played
)

select
    cast(team_a as bigint) as team_a,
    cast(team_b as bigint) as team_b,
    cast(count(*) as bigint) as played,
    cast(count(*) filter (where a_goals > b_goals) as bigint) as a_wins,
    cast(count(*) filter (where b_goals > a_goals) as bigint) as b_wins,
    cast(count(*) filter (where a_goals = b_goals) as bigint) as draws,
    cast(sum(a_goals) as bigint) as a_goals,
    cast(sum(b_goals) as bigint) as b_goals
from oriented
group by team_a, team_b
order by team_a, team_b
