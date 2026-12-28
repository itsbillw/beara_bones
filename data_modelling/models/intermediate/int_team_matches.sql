-- Two rows (one per side) for every played match the page shows, in season order.
with played as (
    select
        *,
        row_number() over (partition by league, season order by date, fixture_id) as seq
    from {{ ref('int_matches') }}
    where in_page and state = 'played' and date is not null
),

sides as (
    select
        league,
        season,
        fixture_id,
        date,
        seq,
        home_key as team_key,
        away_key as opponent_key,
        true as is_home,
        goals_home as gf,
        goals_away as ga,
        shown_hth as ht_gf,
        shown_hta as ht_ga
    from played
    union all
    select
        league,
        season,
        fixture_id,
        date,
        seq,
        away_key,
        home_key,
        false,
        goals_away,
        goals_home,
        shown_hta,
        shown_hth
    from played
)

select
    *,
    case when gf > ga then 'W' when gf = ga then 'D' else 'L' end as result,
    case when gf > ga then 3 when gf = ga then 1 else 0 end as points,
    case
        when ht_gf is null or ht_ga is null then null
        when ht_gf > ht_ga then 'lead'
        when ht_gf = ht_ga then 'level'
        else 'behind'
    end as ht_state
from sides
