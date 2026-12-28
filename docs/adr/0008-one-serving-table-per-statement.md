# ADR-0008: Read one serving table per SQL statement

**Status:** Accepted (Project D, December 2026; backfilled). Reconstructs ruling R7, cited in `data/serving_models.py` and `data/serving_payload.py`.

## Context

The publish swaps every serving table in one transaction, taking a lock on each. A reader that joined two serving tables would hold locks on both, possibly in an order that deadlocks with the swap.

## Decision

Django code reads one serving table per SQL statement: no joins and no `select_related` across serving tables. Results are combined in Python. League names and season labels, which are Django configuration, are joined in Python too, never in the marts.

## Consequences

- A reader never holds locks on two serving tables at once, so it cannot deadlock with a publish.
- Builders make several small queries; caching (keyed by the publish id) makes that cheap.
- Consistency across those queries is handled by [ADR-0009](0009-read-consistency-by-retry.md).
