-- The staged rows of the pull the gates are checking (var `pull_id`); empty when it is unset.
{{ config(materialized='table') }}

{%- set pull_id = var('pull_id', none) %}

select *
from {{ ref('stg_fixtures') }}
{%- if pull_id is not none %}
    where pull_id = '{{ pull_id | replace("'", "''") }}'
{%- else %}
    where false
{%- endif %}
