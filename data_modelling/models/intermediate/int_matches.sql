-- Every current fixture with its team keys, match state, round and stage, whether the
-- page shows it, and the scores the page shows. Ports match_state, round_number,
-- team_key and the regular-season filter from the old data/season.py.
with fixtures as (
    select * from {{ ref('fixtures_current') }}
),

keyed as (
    select
        f.*,
        coalesce(f.home_team_id, hk.team_key) as home_key,
        coalesce(f.away_team_id, ak.team_key) as away_key,
        case
            when f.status_short in ('1H', 'HT', '2H', 'ET', 'BT', 'P', 'SUSP', 'INT', 'LIVE') then 'live'
            when f.status_short in ('CANC', 'ABD') then 'cancelled'
            when
                f.goals_home is not null and f.goals_away is not null
                and (f.status_short in ('FT', 'AET', 'PEN', 'AWD', 'WO') or coalesce(f.status_short, '') = '')
                then 'played'
            else 'upcoming'
        end as state,
        try_cast(nullif(regexp_extract(coalesce(f.league_round, ''), '(\d+)\s*$', 1), '') as integer) as round_number,
        case
            when
                trim(coalesce(f.league_round, '')) = ''
                or lower(trim(f.league_round)) like 'regular season%' then 'regular'
            else 'playoff'
        end as stage
    from fixtures as f
    left join {{ ref('int_team_keys') }} as hk on f.home_team_id is null and f.home_team_name = hk.name
    left join {{ ref('int_team_keys') }} as ak on f.away_team_id is null and f.away_team_name = ak.name
),

paged as (
    select
        *,
        -- Playoff rounds are not part of the table; a league-season with no regular round (a cup) keeps everything.
        stage = 'regular' or not bool_or(stage = 'regular') over (partition by league, season) as in_page
    from keyed
)

select
    *,
    case when state in ('played', 'live') then goals_home end as shown_hg,
    case when state in ('played', 'live') then goals_away end as shown_ag,
    case when state = 'played' and halftime_home is not null and halftime_away is not null then halftime_home end
        as shown_hth,
    case when state = 'played' and halftime_home is not null and halftime_away is not null then halftime_away end
        as shown_hta
from paged
