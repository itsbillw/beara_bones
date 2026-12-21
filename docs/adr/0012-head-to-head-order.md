# ADR-0012: Head-to-head meetings: newest first, same kick-off unordered

**Status:** Accepted (Project D, December 2026; backfilled). Reconstructs ruling R8 from commit e484caa.

## Context

The parity check compared the old head-to-head with the mart's. Two meetings can share a kick-off time, and neither implementation defined an order for them.

## Decision

Meetings are listed newest first (`-date, -fixture_id` in `head_to_head`). Comparisons treat meetings with the same kick-off as unordered; any other difference in order counts as a difference.

## Consequences

- Tests and the parity check don't fail on an order nobody defined.
- The page shows a stable order (by fixture id) for same-kick-off meetings, but nothing relies on it.
