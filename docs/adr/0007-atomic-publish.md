# ADR-0007: Publish the marts with COPY and one swapping transaction

**Status:** Accepted (Project D, December 2026; backfilled). Reconstructs rulings R6 and R12 from the design, which is in git (`git show f9398f3:docs/superpowers/specs/2026-12-19-marts-design.md`), and commits 66a7648 and a1abb72.

## Context

The site must never show half a publish: some tables from the new build and some from the old.

## Decision

`football/serving.py` copies each serving mart from DuckDB into Postgres `serving.<table>_next` with `COPY`, analyzes it, and swaps every table in within one transaction, recording a `serving.publish_log` row. The swap waits at most 5 s (`lock_timeout`) for readers; past that the publish fails cleanly and the old set stays. The pipeline owns the `serving` schema; Django never migrates it. It publishes once at the end of a run, not per league-season.

DuckDB's Postgres extension could write the tables with less code. It was turned down because the Pi would have to download an extension tied to DuckDB's version, so an upgrade or a network fault could break a run.

- **R6:** the publish writes the 17 serving marts listed in `football.gates.SERVING_MARTS`; the rollout checks "published 17 tables".
- **R12:** the whole publish should finish within 90 s on the Pi (first set at 30 s). dbt is about 52 s of the measured 61 s, so a per-league publish fallback would not make it faster and was not built.

## Consequences

- A failed or killed publish leaves the old set serving and no `_next` tables behind.
- Readers see one publish at a time only if they read each table in one statement ([ADR-0008](0008-one-serving-table-per-statement.md)) and re-check the publish id ([ADR-0009](0009-read-consistency-by-retry.md)).
- `publish_log`'s newest id is the site's data version: cache keys and the API ETags use it.
