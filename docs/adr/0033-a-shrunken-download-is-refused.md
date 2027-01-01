# ADR-0033: A download that has lost games or results is refused

**Status:** Accepted, 29 December 2026. Design: `docs/superpowers/specs/2026-12-29-no-lost-data-design.md`.

## Context

The only size check on a download was "more than nothing". Tried with made-up data, 12 games replaced a season of 380. The full copy was over 90 days old, so it was deleted in the same run, and no message was sent. The supplier may not have a season for ever.

## Decision

Each new download from the API is compared with the copy in use, the newest `passed` pull of that league and season. It is refused if any of these is true:

- a game that had a result isn't in it
- it has over 5% fewer games (for 380 games, 361 pass and 360 don't)
- over 5% of the games that had a result no longer have one, and that is at least three games
- it is empty, and the copy in use has games
- the copy in use can't be read

A refusal is an ordinary gate failure ([ADR-0004](0004-fail-closed-gates.md)). The pull gets a `failed` outcome and the site keeps the copy in use. The rule is in `football/comparison.py`, and `football/stages.py`, the one path every download takes, asks it ([ADR-0002](0002-one-stage-function.md)). A rebuild from stored copies downloads nothing, so it is never compared.

**The comparison comes before anything is loaded,** and reads the copy in the file store, not the DuckDB data file. So a refused download never reaches the data file, and the check still works when that file is lost. If the file then lacks the copy in use, it is loaded from the store, so that the next publish doesn't take the league off the site. That is tried even if the copy couldn't be read a moment before. If the file is still without the league, the run records a second failure, "Our copy couldn't be put back".

**"A game with a result" is written a second time, in Python.** Football facts are dbt models ([ADR-0006](0006-football-logic-in-dbt-marts.md)), but this one is needed before dbt has seen the download, and from a copy that dbt may not hold. Tests in `tests/test_dbt_marts.py` (`test_the_comparison_and_the_marts_agree_on_a_game_with_a_result`, and `..._on_odd_values`) hold it to what `int_matches` calls `played`.

**A real drop is accepted by hand, with numbers.** The owner names the fewest games, and if results have gone the fewest games with a result, that they accept. There is no switch that turns the check off, and an empty answer is never accepted.

**Nothing new deletes.** Only the 90-day clean-up deletes pulls ([ADR-0003](0003-write-once-raw-layer.md)), refused ones included. As a backstop it never deletes the fullest `passed` copy of a season: the one with the most games with a result, then the most games, then the newer. It counts from the stored pages, so a copy that can no longer be read never stands in for one that can. A copy that can't be counted, or has no game to read, is kept, and if that is the newest, so is every `passed` copy of that season.

## Consequences

- If the supplier really drops or renumbers a game with a result, that league stands still until somebody accepts it.
- When the file store can't be read, downloads of seasons we may already have are refused. That is safer than guessing.
- **Small losses can add up,** because each download is compared with the copy in use, not with the fullest one: 380 games, then 361, then 343. Only unplayed games and a few withdrawn results can go that way.
- **The league can still leave the site** when the DuckDB data file is lost and:
  - our copy can't be read or loaded. The run says so.
  - the league fails another check, or its download doesn't come. This was already so before this decision.
- **Not covered:**
  - The first download of a season has nothing to be compared with. A cut-short one is accepted.
  - A changed score, or a few withdrawn results, is accepted, as it may be the supplier correcting a mistake.
  - There is no command to put an earlier download back.
  - After the DuckDB data file is lost, past seasons still leave the site at the next update, until somebody runs `make rebuild-football`.
  - An emptied file store leaves nothing to compare with.
  - A dead disk. Only a copy on another disk covers that.
