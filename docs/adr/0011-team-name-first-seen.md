# ADR-0011: A team's name is the first one seen on the page

**Status:** Accepted (Project D, December 2026; backfilled). Reconstructs ruling R4, cited in `dim_team_season.sql` and `fct_season_records.sql`.

## Context

API-Football sometimes names the same team id differently across fixtures (renames, sponsors). The old season payload took the name the team first appeared with; the marts had to reproduce the page exactly.

## Decision

Within a league-season, a team's name is the first one seen among the page's fixtures in `date, fixture_id` order. In `dim_team_season` and `fct_season_records`, teams sort by that name in code-point order (Python's `sorted`, not locale order), with exact ties in first-appearance order (a stable sort). `fct_standings_by_round` breaks its ties by name in `en_us` collation first, then code-point order, then first appearance (`fct_standings_by_round.sql`).

## Consequences

- The marts and the golden files agree byte for byte with the old payloads.
- The crest monogram's letters are the club's published code in `serving.dim_team`: made from its most recent name, unless the club is listed in `seeds/team_codes.csv`. Its colour, and the letters of a club without a row there, still follow a separate, older rule: the first home name, else the first away name, in Fixture's ordering.
