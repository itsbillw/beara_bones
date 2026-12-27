-- Per game, for the fixtures card: whether it is still to come, whether it was rearranged away from its
-- matchweek, and which leg of a two-game play-off round it is.
with matches as (
    -- A side with no id and no name has no key; such a game says nothing about a club.
    select * from {{ ref('int_matches') }}
    where home_key is not null and away_key is not null
),

kinds as (
    -- A cup has neither kind: nothing in it is regular, so all of it is on the page.
    select
        *,
        coalesce(in_page and stage = 'regular' and round_number is not null, false) as is_matchweek_game,
        coalesce(stage = 'playoff' and not in_page, false) as is_playoff_game,
        coalesce(state = 'cancelled' or status_short = 'PST', false) as is_off
    from matches
),

matchweek_dates as (
    select
        league,
        season,
        round_number,
        list(date order by date) as dates
    from kinds
    where is_matchweek_game and not is_off and date is not null
    group by league, season, round_number
),

-- The middle game's kick-off, picked as fct_matchweeks picks it.
middles as (
    select
        league,
        season,
        round_number,
        dates[len(dates) // 2 + 1] as middle_at
    from matchweek_dates
),

pairs as (
    select
        league,
        season,
        fixture_id,
        count(*) over (
            partition by league, season, league_round, least(home_key, away_key), greatest(home_key, away_key)
        ) as meetings,
        row_number() over (
            partition by league, season, league_round, least(home_key, away_key), greatest(home_key, away_key)
            order by date nulls last, fixture_id
        ) as meeting
    from kinds
    where is_playoff_game
)

select
    k.league,
    k.season,
    k.fixture_id,
    k.round_number,
    k.state,
    k.date,
    k.home_key,
    k.away_key,
    m.middle_at,
    k.is_matchweek_game,
    k.is_playoff_game,
    -- "No result" is judged from the last download, never from today: two days after kick-off.
    coalesce(
        k.state in ('upcoming', 'live') and not k.is_off
        and (k.date is null or k.date >= k.pulled_at - interval 2 day),
        false
    ) as is_to_come,
    -- Rearranged: more than five days either side of its matchweek's middle game.
    coalesce(not k.is_off and abs(epoch_ms(k.date) - epoch_ms(m.middle_at)) > 5 * 86400000, false) as is_rearranged,
    case when p.meetings = 2 then p.meeting::integer end as leg
from kinds as k
left join middles as m
    on
        k.is_matchweek_game and k.league = m.league and k.season = m.season
        and k.round_number = m.round_number
left join pairs as p on k.league = p.league and k.season = p.season and k.fixture_id = p.fixture_id
