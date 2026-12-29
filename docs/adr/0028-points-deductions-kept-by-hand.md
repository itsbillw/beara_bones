# ADR-0028: Points deductions are a list kept by hand

**Status:** Accepted, 27 December 2026.

## Context

A league sometimes takes points off a club: for breaking its spending rules, say, or for going into administration. Our league table is worked out from results. The supplier's fixtures carry no deductions, so the table was wrong wherever there had been one. The Championship showed the wrong bottom three in six of its past seasons.

## Decision

- **A list in the repo,** `data_modelling/seeds/points_deductions.csv`. Each line is one ruling: the league, the season, the club, the points, the date, the reason in a few plain words, and a source. What each source says is in [the points deductions, line by line](../points-deductions.md). Points given back are a line of their own, with a minus.
- **Points come off from their date,** never from the start of a season that was already being played. `fct_points_deductions` works out the matchweek: the first that ends on or after the date. A ruling newer than every matchweek counts in the latest table at once.
- **Only the overall table changes.** The home, away, last-six and half-time tables stay as played. No published table gains or loses a column.
- **The form of the list is checked before a merge,** by `tests/test_lists.py`: real dates, whole points, a reason, a source, no line twice. The same tests pin the points taken off in finished seasons, so a slip in an old line is caught too.
- **The clubs are checked each night,** once the games are loaded. `warn_deductions_on_the_wrong_club` lists any line whose club didn't play in that season, or has another name there. It only warns ([ADR-0027](0027-fixtures-facts-warn-and-never-block.md)).
- **A list that gains a column gets a new name,** and the old name is never used again. The server's data file keeps each list as a table. dbt, the tool that builds our tables, refills that table without changing its columns, so a list with new columns under its old name stops the nightly update. A setting now makes dbt rebuild the table each time, but a version of the code from before that setting would still stop, and undoing a release brings such a version back.

## Consequences

- Somebody has to notice each new ruling and add a line. Until then the table is as wrong as it was before. No check can find a ruling in the current season that isn't in the list.
- The table is right after the first nightly update that follows the merge.
- The reason and the source are public. A reason is about the club and never about a person, and it uses the source's own words, made simpler.
- The points in a finished season can change if an old line is corrected. The test that pins them has to be changed in the same pull request, so it can't happen by accident.
- A line on the wrong club never touches another club without a warning. It never holds back the scores either.
