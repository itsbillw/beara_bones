# ADR-0002: Every football load goes through one stage function

**Status:** Accepted (Project A, December 2026; backfilled).

## Context

The admin button, the management commands, the background task and the rebuild from storage each loaded league-seasons their own way, so a gate added to one path could be missing from another.

## Decision

`football/stages.py:run_league_season` is the only way a league-season is loaded. It is linear: get a raw pull (a new API pull, or the newest passed one) → dlt loads it → dbt builds staging and tests the pull under test → Soda checks it → decide. A new API pull is first compared with the copy in use ([ADR-0033](0033-a-shrunken-download-is-refused.md)). Every gate returns failures instead of raising; a crash counts as a failure. It returns a `StageResult` with the rows, timings, failures and pull id. Callers differ only in where the pull comes from and what they do with the result.

## Consequences

- A new gate or stage is added once and every path gets it.
- Run metadata (`PipelineRun.rows`, `timings`, `failures`, `pull_id`) is the `StageResult`, persisted.
- An orchestrator wraps this function; it is the seam. Dagster does since [ADR-0024](0024-dagster-runs-the-refresh.md).
