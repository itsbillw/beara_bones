# ADR-0009: Readers never block a publish: re-read when one lands

**Status:** Accepted (Project D, December 2026; backfilled). The repo review of 21 December 2026 (§5.3 and question 3) asked for this trade-off to be written down.

## Context

A payload is built from several statements ([ADR-0008](0008-one-serving-table-per-statement.md)). If a publish lands between two of them, the rows may not fit together.

## Decision

`data/serving_payload.py:_read` notes the publish id, builds, and checks the id again. If it changed (or the build hit a `KeyError` and the id changed), it reads again, up to three times; then it serves the empty payload and logs a warning. A `KeyError` with an unchanged id is a bug and propagates.

The alternative was to run each builder in one transaction that first takes `ACCESS SHARE` locks on every table it reads: the swap would wait for the reader (up to its 5 s timeout), and every statement would see one publish. That makes publishes wait on readers; this design makes readers occasionally re-read instead.

## Consequences

- A publish is never held up by page views.
- A read that straddles a publish costs one extra build, at most three.
- The retry logic is subtle; its tests plant a publish mid-build.
