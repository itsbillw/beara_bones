# ADR-0006: The football logic lives in dbt marts, once

**Status:** Accepted (Project D, December 2026; backfilled). The design is in git: `git show f9398f3:docs/superpowers/specs/2026-12-19-marts-design.md`.

## Context

Standings, tie-breaks, matchweeks, streaks, records, Elo and head-to-head were computed in Python, in the page's JavaScript, or both, outside the modelling layer and largely untested there.

## Decision

Every deterministic football fact is a dbt model: staging → intermediate → marts, with unit tests for the logic (tie-breaks, cutoffs, streaks, Elo), generic tests on keys, and enforced contracts on every mart the site reads (tagged `serving`). Elo is computed in a dbt Python model (`int_elo_ratings`). The browser keeps only interactive work: the attack-and-defence fit, the Monte Carlo projection, drawing and interaction. The duplicated Python and JavaScript were deleted.

A matchweek ends at midnight in London, for everybody. The page used to work it out in each visitor's own time zone, so two people could see different tables. London's time zone also handles the clock changes. Where too few games have a round number, weeks of seven days are used instead, and after a clock change those end an hour earlier or later.

## Consequences

- The site reads marts through `managed = False` Django models whose fields a test keeps in step with the contracts.
- Golden JSON files pin the payloads byte for byte; regenerate them with the script, never by hand.
- Ordering rules the old code had implicitly became explicit decisions ([ADR-0011](0011-team-name-first-seen.md), [ADR-0012](0012-head-to-head-order.md)).
