-- Staging: flatten raw fixture items to the typed fixture columns, one row per fixture per pull.
-- As the retired Python flatten did: rows with no fixture id are dropped and full
-- duplicates within a pull are collapsed.
with pulls as (
    select
        pull_id,
        pulled_at,
        league,
        season
    from {{ source('raw_api_football', 'pulls') }}
),

typed as (
    select
        try_cast(f.fixture__id as bigint) as fixture_id,
        try_cast(f.fixture__date as timestamptz) as date,
        try_cast(f.fixture__timestamp as bigint) as timestamp,
        try_cast(f.fixture__venue__id as bigint) as venue_id,
        f.fixture__venue__name as venue_name,
        f.fixture__status__short as status_short,
        f.fixture__status__long as status_long,
        try_cast(f.league__id as bigint) as league_id,
        f.league__name as league_name,
        try_cast(f.league__season as bigint) as league_season,
        f.league__round as league_round,
        try_cast(f.teams__home__id as bigint) as home_team_id,
        f.teams__home__name as home_team_name,
        try_cast(f.teams__away__id as bigint) as away_team_id,
        f.teams__away__name as away_team_name,
        try_cast(f.goals__home as bigint) as goals_home,
        try_cast(f.goals__away as bigint) as goals_away,
        try_cast(f.score__halftime__home as bigint) as halftime_home,
        try_cast(f.score__halftime__away as bigint) as halftime_away,
        f.fixture__referee as referee,
        p.pull_id,
        p.pulled_at,
        p.league,
        p.season
    from {{ source('raw_api_football', 'fixtures') }} as f
    inner join pulls as p on f._pull_id = p.pull_id
)

select distinct *
from typed
where fixture_id is not null
