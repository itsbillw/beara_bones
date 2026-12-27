# ADR-0013: What the season payload embeds, and its size budget

**Status:** Accepted (Project D, December 2026; backfilled). Reconstructs rulings R9 and R10 from commit e8afc94, `data/serving_payload.py` and the budget test in `data/tests/test_serving_payload.py`.

## Context

Moving the table at every matchweek from the browser into the marts made the season payload much larger: a full season's tables at every k, for five views.

## Decision

- **R10:** the page embeds only the last matchweek's overall table and the race series. Every view's table at every matchweek comes from `/data/api/season/tables`, which the page fetches once after its first render.
- **R9:** the embedded payload must stay under twice the old payload's gzipped size, measured on seasons of 100 or more games (smaller seasons are dominated by fixed overhead). A test pins the 380-game synthetic season: 5,588 bytes before, 10,215 bytes now (1.83×). The newer figure includes the fixtures card's facts ([ADR-0027](0027-fixtures-facts-warn-and-never-block.md)) for a season with no play-offs, and the league table's facts (`table_facts`); before either it was 10,065 bytes (1.80×).

## Consequences

- First paint stays fast; the other tables arrive a moment later.
- A change that grows the payload past the budget fails a test, not a user's phone.
