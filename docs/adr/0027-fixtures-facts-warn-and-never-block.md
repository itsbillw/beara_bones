# ADR-0027: The fixtures card's facts have their own tables, and their checks only warn

**Status:** Accepted, 27 December 2026.

## Context

The fixtures card on the football page needs new facts: which matchweek to open, which games are rearranged or one leg of a play-off, and which clubs went up or down. The gates fail closed ([ADR-0004](0004-fail-closed-gates.md)), and all leagues are published together ([ADR-0007](0007-atomic-publish.md)). So one odd season in one league could hold back every league's scores, over a line on a card.

## Decision

- **Tables of their own:** `dim_season_fixtures`, `fct_fixture_labels` and `fct_team_moves`. No column is added to an existing table.
- **Their checks only warn.** Every new data test that could fail on real data has `severity: warn`.
- **An odd line is left off the page.** "Went up" must have exactly the number of clubs that go up, and "went down" one to four. `fct_team_moves` leaves out any other line, and `warn_odd_team_moves` lists it, a line of nobody included.

## Consequences

- An odd fact hides a line and warns. It never holds back the scores.
- A fault in the new tables themselves, such as a broken query or a null in a column that must not be null, can still stop an update, as for any table. The site keeps the old data and Telegram says so.
- The two warnings, `warn_shared_team_codes` and `warn_odd_team_moves`, show in Dagster, on `dim_team_season` and `int_team_moves`, because each check names its table there.
- Nobody is sent a message about them, so the guide for rolling a season over has to say when to look.
- A card that fails is hidden and reported, and the rest of the page still shows. A fault on the server is reported to the owner by Telegram; one in the page only in the browser's console.
