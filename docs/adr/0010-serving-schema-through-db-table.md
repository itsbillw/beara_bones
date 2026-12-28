# ADR-0010: Address the serving schema through `db_table` quoting

**Status:** Accepted (Project D, December 2026; backfilled).

## Context

Django has no notion of a schema. The serving marts live in Postgres schema `serving`, owned by the pipeline.

## Decision

Each read model sets `db_table = 'serving"."<mart>'`. Django wraps `db_table` in double quotes, which yields `"serving"."<mart>"`. The models are `managed = False`, so Django never creates or migrates them.

## Consequences

- It relies on how Django quotes table names; a test covers it, so a Django change that broke it would fail loudly.
- Before the first publish the tables don't exist; code checks `published_version()` first.
