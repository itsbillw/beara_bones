{# The three-letter code of a team name (the old data/season.py short_name): the first letters of the
   first two words, or the first three of a single word, ignoring fc, afc, cf, the and de. #}
{% macro short_name(name) %}
(
    select
        case
            when len(ws) = 0 then upper(left({{ name }}, 3))
            when len(ws) = 1 then upper(left(ws[1], 3))
            else upper(left(ws[1], 1) || left(ws[2], 2))
        end
    from (
        select list_filter(
            regexp_split_to_array({{ name }}, '[^\p{L}\p{N}_]+'),
            w -> w <> '' and lower(w) not in ('fc', 'afc', 'cf', 'the', 'de')
        ) as ws
    )
)
{% endmacro %}
