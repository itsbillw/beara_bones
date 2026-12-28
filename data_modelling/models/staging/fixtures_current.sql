-- The staged rows of the newest passed pull per (league, season): what the site serves.
{{ config(materialized='table') }}

{%- set outcomes_relation = load_relation(source('raw_api_football', 'pull_outcomes')) %}

with
{%- if outcomes_relation is not none %}
    latest_outcome as (
        select
            pull_id,
            status,
            -- On equal decided_at, failed outranks passed, so a tie never marks a pull good.
            row_number() over (
                partition by pull_id
                order by decided_at desc, case when status = 'passed' then 1 else 0 end
            ) as outcome_rank
        from {{ source('raw_api_football', 'pull_outcomes') }}
    ),

    passed as (
        select pull_id
        from latest_outcome
        where outcome_rank = 1 and status = 'passed'
    ),
{%- else %}
-- No outcome recorded yet in this warehouse, so no pull has passed.
    passed as (
        select cast(null as varchar) as pull_id
        where false
    ),
{%- endif %}

newest_passed as (
    select
        p.pull_id,
        row_number() over (
            partition by p.league, p.season order by p.pulled_at desc, p.pull_id desc
        ) as pull_rank
    from {{ source('raw_api_football', 'pulls') }} as p
    inner join passed on p.pull_id = passed.pull_id
)

select s.*
from {{ ref('stg_fixtures') }} as s
inner join newest_passed as n on s.pull_id = n.pull_id
where n.pull_rank = 1
