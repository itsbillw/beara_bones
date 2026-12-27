# Plan review: fixtures and results on the Overview

27 December 2026. The solution architect, QA engineer, security reviewer and platform engineer each reviewed the [plan](../../superpowers/plans/2026-12-26-fixtures-widget.md) as it stood at commit `5e33cbd`, without seeing each other's reports. The plan was then revised.

| Reviewer           | First verdict        | After the revision              |
| ------------------ | -------------------- | ------------------------------- |
| QA engineer        | BLOCK                | Pass with conditions, now added |
| Solution architect | Pass with conditions | Not asked again                 |
| Security reviewer  | Pass with conditions | Not asked again                 |
| Platform engineer  | Pass with conditions | Not asked again                 |

Only a reviewer who blocks the plan sees it again.

**Nothing in the approved design changed.** One of its sentences promises more than can be kept, though. It says the new facts "must never stop the nightly update". An odd fact doesn't. A fault in the new tables themselves still can, as with every table today. The site then keeps the old data and Telegram says so. The plan and its decision record now say this.

## What happened to each finding

"Added" means the plan now covers it.

| Finding                                                                                                                    | Result                                                                                                                                 |
| -------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------- |
| QA 1: no test of what a row shows on screen                                                                                | Added to Task 6: nine kinds of row, on a computer and a phone, and the full text of the drop-down                                      |
| QA 2: a game that never got a result isn't tested                                                                          | Added to Task 2, as two cases at the two-day limit and a game in the made-up story                                                     |
| QA 3: a half-loaded next season isn't tested                                                                               | Added to Tasks 2, 4 and 6                                                                                                              |
| QA 4 and architect 1: nobody would see the warnings                                                                        | Added to Tasks 1 and 3: both show in Dagster, with a test. **Rejected in part**, below                                                 |
| QA 5 and architect 4: date tests fail in New Zealand's time zone                                                           | Corrected in Task 5, with a test that a visitor there sees their own date                                                              |
| QA 6 and architect 6: tests that spoil each other or never finish                                                          | Corrected in Task 4                                                                                                                    |
| QA 7: a tile could name another matchweek                                                                                  | Added to Task 7: the tile uses the card's own number                                                                                   |
| QA 8: a season without matchweeks                                                                                          | Added to Tasks 2, 4 and 6                                                                                                              |
| QA 9 and architect 7: the new codes                                                                                        | Added: checked against real clubs in Task 3, and used on drawn badges in Task 1                                                        |
| QA 10: arrow names, outside clubs' names, 12 games                                                                         | Added to Task 6                                                                                                                        |
| QA, minor points                                                                                                           | All added but one. "Date TBC" stays, because the design asks for it, though the supplier's data can't hold a game without a date today |
| QA, second report: dates on each row, a test that the owner really gets the message, and when to look at the codes warning | Added to Tasks 4, 6 and 8, with both of its minor points                                                                               |
| Architect 2: the "How this works" diagram gets too wide                                                                    | A table has a shorter name, which keeps it within its limit. The limit isn't raised                                                    |
| Architect 3, security 3 and platform 4: the Pi can't go back by itself after this release                                  | Added to the release steps                                                                                                             |
| Architect 5: the jump hides the card's title                                                                               | Added to Tasks 6 and 7, with a test                                                                                                    |
| Architect 8, security 6 and platform 9: the check that needs a blocked site                                                | See "Where they disagreed"                                                                                                             |
| Architect 9: an existing test sends less data                                                                              | Added to Tasks 6 and 7                                                                                                                 |
| Security 1 and platform 1: a fault in the card breaks the page                                                             | Added to Tasks 4 and 6: the card hides, the page stays, and the owner gets a Telegram message for a fault on the server                |
| Security 2: the homepage's football table                                                                                  | Added to Task 4                                                                                                                        |
| Security 4: hostile text                                                                                                   | Added to Task 6                                                                                                                        |
| Security 5: a source beside each season note                                                                               | Added to Tasks 2 and 8                                                                                                                 |
| Platform 2: "never stops the update" isn't true, and only two leagues are tried                                            | Corrected, as above. Task 3 now tries every league, and a deliberately awkward season                                                  |
| Platform 3 and 7: release steps the owner can follow                                                                       | Replaced, and also in the pull request                                                                                                 |
| Platform 5: old facts after going back and releasing again                                                                 | Added to Task 4: the card stays hidden until the next update                                                                           |
| Platform 6: the size check comes last                                                                                      | Also run in Task 6                                                                                                                     |
| Platform 8: look at the "Went up" lines once a year                                                                        | Added to the guide in Task 8                                                                                                           |

## Where they disagreed

The check of the data project's structure downloads two packages from `hub.getdbt.com`, which the build environment blocks. Security called leaving it closed simpler. Platform wanted it open, so that the check doesn't run for the first time after approval. The architect found a third way: the makers publish the same versions on GitHub, which is allowed. The plan uses that, so the site stays closed and the check still runs during the build.

## Rejected

- **Warnings in the nightly update's summary line (part of QA 4).** These facts change about once a year, when a new season is loaded. The same line every night would soon be ignored. The guide for starting a new season says when to look, and where.

## Needs a human

- **The Southampton note.** The owner reads [the source](https://global.espn.com/football/story/_/id/48818048/southampton-expelled-championship-playoffs-spygate-middlesbrough) before the release.
- **When to merge.** In the morning, on a day when the owner can sign in to the Pi.

## What nobody could check

- The real Pi: how long an update takes with the new tables, and any going back.
- Real play-off games. The live site doesn't give them out, so the supplier's round names meet the new code for the first time at the first refresh.
- The card itself: its look, its keyboard use and its exact size.

## QA's second report, word for word

It was sent the revised plan. Its three conditions and two minor points were then added.

VERDICT: PASS WITH CONDITIONS

The three gaps that made me block are closed, and the fixes to my other findings hold where I could run them. Three small conditions remain. Each is a change to a test or a guide, not to the design.

#### FINDINGS (worst first)

##### 1. Condition: no screen test checks a row's date, and the time-zone setting cannot catch UTC

**Evidence.**

- `ROWS` (plan lines 859-869) checks names, middle text, label, extra and winner, but no date. The only date asserted on a row is "Date TBC". A card that drew no date, or the matchweek's date on a moved game, would pass.
- The browser tests use `timezone_id="Europe/London"` (line 841), which equals UTC in December. A card that showed times in UTC would pass, although the design says times are the visitor's own.
- The design's phone sketch shows "29 Dec" and the computer sketch "Sat 26 Dec". The plan names only `longDateFmt` (with the weekday) and never says phones drop it.

**Effect on users.** Wrong or missing dates and times could ship with every test passing.

**Fix.**

- Add a date to each `ROWS` entry. The moved matchweek 5 game (27 December, among games of 13 and 14 December) and the early matchweek 12 game (19 December) matter most.
- Use `Europe/Madrid`, so the expected times become 13:00 and 19:00.
- Say which date format the phone uses.

##### 2. Condition: the "tells the owner" test would pass with no Telegram message

**Evidence.** `page_failed()` returns without sending unless it is called while the error is being handled (`beara_bones/home/error_alerts.py:155-157`, `sys.exc_info()`). `test_a_fault_in_the_card_hides_the_card_and_tells_the_owner` (plan lines 532-538) replaces `page_failed` and only checks it was called. A call placed after the `except` block passes the test and sends nothing.

**Effect on users.** The card vanishes and the owner is never told. The "Go back at once" list relies on that message.

**Fix.** Leave `page_failed` real, turn `ERROR_ALERTS` on, replace `home.error_alerts._report` (the step that sends), and assert it received the `RuntimeError`.

##### 3. Condition: the guide never says when to check the shared-code warning

**You asked about leaving warnings out of the refresh summary.** I think that decision is sound. Dagster runs the nightly update (`docs/PROJECT_MAP.md:31`), and both checks now show there.

**The gap.** The new "Rolling seasons over" line (Task 8 Step 5) sends the owner to `int_team_moves` only, and only "if one is missing". A new pair of clubs sharing a code appears at the same time of year, and nothing tells the owner to look at `dim_team_season`.

**Fix.** Add to the same guide line: "and check there is no warning on `dim_team_season` (two clubs with one code)". Say too that with the simple timer in place of Dagster, neither warning shows.

##### Minor

- **Silent case.** `buildFixtures` returns null when `card.open` is no page (line 574). That hides the card without the `console.error` the Global Constraints promise. Log it.
- **Link to a hidden card.** The tiles are drawn before the card (`renderKpis` then `renderFixtures`). If drawing the card fails, the first tile can still link to a hidden section. It is a rare case and harmless.

#### Your first-round fixes, checked

| Finding                                | Result                                                                                                                                                                   |
| -------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| 1. Rows and drop-down on screen        | Closed, apart from dates (finding 1). I recomputed the story: the teams, scores, middle texts, row order, 14 matchweek date ranges and "Play-offs · 10 to 24 May" match. |
| 2. Two-day limit                       | Closed. The trial story passes (6 tests). With the limit applied only to games in play, it fails.                                                                        |
| 3. Half-loaded next season, own league | Closed. With a partial own-league season accepted, two story tests fail.                                                                                                 |
| Partial season in the league above     | The story does not catch it (6 passed). Unit case (40, 2011) covers it, judged by reading.                                                                               |
| 4. Warnings in Dagster                 | Closed. `dbt_specs()` on the trial models lists both checks on the named tables.                                                                                         |
| 5. Auckland                            | Closed. The four 10:00 UTC ranges match in UTC, Auckland and Los Angeles, and switching `TZ` inside Node works.                                                          |
| 6 to 10                                | Answered in the plan text. I read these and did not run them.                                                                                                            |

#### CRITERIA (planned tests; nothing is built)

| Criteria  | Result                                                                                  | How a non-engineer checks                                                                  |
| --------- | --------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------ |
| 1-7, 9-21 | Each has a planned test. 2, 3, 4 and 10 I also ran against trial models at story level. | As in my first table                                                                       |
| 8         | Has a planned test, weak on dates and times (finding 1)                                 | Compare each row's date and time with the official fixture list, on a phone and a computer |

#### NOT CHECKED

- **The dbt unit tests** (timing games 9 and 10, the new season cases). The trial copy has no unit-test files for them.
- **The new Python, JavaScript and browser tests.** The code they test does not exist, so I could not run or break them. That includes Playwright's fixed clock and the `aria_snapshot` line.
- **The date-format check** used my own stand-in for `dateRange`, not the real module.
- **The new release and go-back steps.** I did not check them against the self-deploy script or the live Pi.
- **The full test suite, `make dbt-checks`, the speed check, real season data, a real phone and a screen reader.**

I changed nothing in the repository; the only change there is the plan edit that was already present. My trial copy is in /tmp/claude-0/s/423336222043/scratchpad/plan-review/qa/r2.

## The first reports, word for word

Only the heading levels are changed. One section of the security report isn't about this plan and is left out at the reviewer's request.

### QA engineer

VERDICT: BLOCK

This is a review of the plan. Nothing is built. Three of the design's criteria have planned tests that would still pass with the feature broken. All three can be fixed by adding tests to the plan, without changing the design. The design choices held up.

Plan: /home/user/beara_bones/docs/superpowers/plans/2026-12-26-fixtures-widget.md
Design: /home/user/beara_bones/docs/superpowers/specs/2026-12-26-fixtures-widget-design.md

##### FINDINGS (worst first)

###### 1. BLOCK: no planned test checks what a game row shows on screen (criteria 8 and 6)

**Evidence.** In Task 6's browser tests (plan lines 720-824), the only assertions about row content are "Date TBC", "Final, decided on penalties", no winner on that final, and a club name. None looks for a score, kick-off time, half-time score, ground, "P"/"Postponed" or a bold winner. The `is-winner` class is only asserted to be absent, so never applying it passes. No test reads the drop-down's option text.

Task 5 tests the script that decides the words, not the script that draws them. A `fixtures.js` that draws no scores, or swaps home and away, would pass the planned tests.

**Effect on users.** Wrong or blank results could ship with every test passing.

**Fix.** Add browser tests at 1280 and 390 pixels that assert, row by row:

- a played game: home name, `2–0`, away name, "Half time 1–0", winner in bold;
- a game to come: the time (with the browser's time zone fixed) and the ground;
- a postponed and a suspended game: the middle text and the label, visible on the phone, with half time and ground hidden;
- the drop-down: the full list of option texts, for example "Matchweek 7 · … to …", with "Play-offs" last.

###### 2. BLOCK: the two-day "no result" rule is not tested for a game that simply never got a result (criterion 4)

**Evidence.** In Task 2 Step 1 (plan lines 175-187), the only old, unplayed, dated row that tests the limit is fixture 2, which is `SUSP` (state `live`). No row is `upcoming`/`NS` with a kick-off more than two days before the download. The story data marks every past game `FT` (line 162), and `dim_season_fixtures` is tested with "not to come" already mocked.

I ran a wrong rule (limit applied to games in play only) against the plan's 12 rows with expected values. It got no row wrong.

**Effect on users.** A result that never arrives holds the card on an old matchweek for weeks. The design names this as the reason for the limit.

**Fix.** Add two `upcoming`/`NS` rows, at 2 days plus 1 second (not to come) and exactly 2 days (to come). Add one story season with such a game and assert which matchweek opens.

###### 3. BLOCK: a half-loaded next season in the club's own league is not tested (criterion 10)

**Evidence.** In Task 3 and Task 2 Step 3 (plan line 209), the only partial next season is the league above (40, 2011). The club's own league is either complete or entirely missing.

I ran a wrong rule (own league: any next season counts; league above: must be full) against the four cases. All four passed. No page-level test has a partial season either.

**Effect on users.** With part of a Bundesliga or La Liga season loaded, clubs not yet listed would be named as "Went down". This is one of the design's four failure conditions. The "1 to 4 down" check catches only some of it.

**Fix.** Add a case where the own league's next season has 1 of 2 games, giving "not known". Add an end-to-end case with a partial next season, asserting no names and the "will show here" sentence.

###### 4. Condition: the two new oddity warnings would be seen by nobody

**Evidence.** I built `warn_shared_team_codes.sql` as the plan describes (a standalone SQL test reading several models) in a copy.

- dbt's results showed `WARN`.
- `orchestration.assets.dbt_specs()` returned 46 checks, none of them this one. Dagster (the tool that runs the nightly refresh) drops it, and `orchestration/runs.py:161` skips anything that is not a known check.
- `run_dbt` (`football/gates.py`) reports only `error` and `fail`, so a refresh run without Dagster prints nothing.

The ADR-0027 text in Task 3 Step 4 ("warnings show on Dagster's checks") would be false for these two.

**Effect on users.** A club line disappears, or two clubs share a code, and the owner is never told.

**Fix.** Write them as generic tests attached to one model each (or give them Dagster's asset reference in `meta`). Add a test that both appear in `dbt_specs()`. Include warnings in the refresh summary line, and say how the owner sees them.

###### 5. Condition: Task 5 Step 4 will fail as written

**Evidence.** The step requires `TZ=Pacific/Auckland` to pass. The date tests (plan lines 663-680) use 12:00Z, which is the next day in Auckland. I ran the same formatting in Node 22:

| Case | Expected                  | In Auckland               |
| ---- | ------------------------- | ------------------------- |
| 1    | 26 to 27 Dec              | 27 to 28 Dec              |
| 2    | 30 Apr to 2 May           | 1 to 3 May                |
| 3    | 30 Dec 2026 to 2 Jan 2027 | 31 Dec 2026 to 3 Jan 2027 |
| 4    | 26 Dec                    | 27 Dec                    |

**Fix.** Build the test dates as local times (`new Date(2026, 11, 26, 12)`), or pass a time zone to `dateRange`.

###### 6. Condition: one Task 4 test, as described, can hollow out another

**Evidence.** `test_an_opponent_without_an_id_shows_by_name` calls for "a second publish of 78/2023" in the class that publishes the whole story. Publishes persist between tests (`beara_bones/data/tests/helpers.py`, `_publish` docstring) and replace every table.

Tests run in name order, so `test_facts_about_unknown_games_and_clubs_are_ignored` runs next. It would compare no card with no card and pass, proving nothing. Later tests would fail.

**Fix.** Give the second publish its own test class. In the unknown-facts test, first assert that both cards are not empty.

###### 7. Condition: the top tile can name a different matchweek from the card (criterion 17)

**Evidence.** By reading the code, not run. The tile reads "Latest: <last snapshot>" (`kpis.js:24-31`). `fct_matchweeks.sql` makes a snapshot for every round with any played game. The card's "results" deliberately ignores rearranged games.

**Effect on users.** If one matchweek 30 game is played early, the tile says "Latest: Matchweek 30" and jumps to a card on matchweek 18. No planned test or story season covers this.

**Fix.** Decide the wording (ask ux-expert), for example by using the card's `results` number. Add a game played early to the test data.

###### 8. Condition: a season with no matchweek numbers is not tested

**Evidence.** The design says it shows no card. No story season, unit case or browser test is a cup or an unnumbered season. Task 2 calls `dim_season_fixtures` "one row per league-season" but the status model it follows has rows only for seasons with matchweek games.

**Effect on users.** A wrong reading gives a card with no page to open (`open: null`), which could break the page script.

**Fix.** Add a cup to the unit tests (no row), the payload test (`fixtures` is null) and one browser load.

###### 9. Condition: the new club codes are only checked against themselves (criterion 15)

**Evidence.** `test_the_code_list_is_the_designs` compares the seed with the same list typed into the test. A wrong club id would do nothing, and per finding 4 nobody would see the warning. Also, `views.py:187` builds the fallback badge initials with the old Python `short_name`, so a listed club without a stored crest still shows the old letters.

**Fix.** In Task 3 Step 6 (real seasons), also check that each of the eight ids matches its club name and that no season has two clubs on one code. Use the stored code for the fallback badge, or record it as a known gap.

###### 10. Condition: other promises with no screen test (criteria 7 and 18)

- No test checks the names a screen reader hears on the arrows ("Previous: matchweek 16", "No earlier matchweek").
- A play-off club with no link is "plain text with its badge". The plan does not say screen readers get its full name on a phone.
- The 12-game matchweek is tested only in the logic script, so a ten-row limit in the drawing script would pass.

**Fix.** Add one assertion for each.

###### Minor

- **Undated games cannot happen in live data.** The data contract rejects a missing date (`football/soda/contracts/fixtures.yaml`, "No missing date"). The "Date TBC" work is harmless but guards an unreachable case.
- **Rearranged rule incomplete.** The unit table expects postponed and cancelled games not to be "rearranged", but the written rules never say so. Add it.
- **Test data incomplete.** The story gives no dates for the play-off games, yet the tests depend on their order.
- **Re-releasing after a Revert.** The three tables stay with old contents, so new code would read stale facts until the next refresh. Add "press Refresh pipeline" to the going-back guide.
- **Old-data test.** It omits `/data/api/h2h`, although criterion 20 says every data feed.
- **Task 2 file list.** It adds two seeds to `CURRENT_SELECT` but does not list `test_serving.py`, `test_stages.py` or `test_assets.py`. The full run in Step 8 would catch it.

##### CRITERIA (nothing is built, so "proof" means the planned test)

| #   | Criterion                           | Result                                         | Planned proof                              | How a non-engineer checks it                            |
| --- | ----------------------------------- | ---------------------------------------------- | ------------------------------------------ | ------------------------------------------------------- |
| 1   | Card position, Overview only        | Covered for order                              | Task 6 heading order                       | Look between table and projection, then on the Team tab |
| 2   | Opens on the right matchweek        | Covered                                        | Tasks 2, 4, 6                              | Compare the card with this week's games                 |
| 3   | Next matchweek opens, with link     | Covered                                        | Task 2 case 2, Task 6                      | Check the morning after a matchweek ends                |
| 4   | Stuck games do not hold the card    | **Gap (2)**                                    | Unit rows                                  | Find a game with no result two days on                  |
| 5   | Arrows move, stop, stay put         | Covered                                        | Task 6 at four widths                      | Tap through on a phone                                  |
| 6   | Drop-down lists weeks and dates     | **Gap (1)**                                    | Selecting only                             | Open the list and read it                               |
| 7   | 12 games show                       | Partial (10)                                   | Task 5 only                                | Count a Championship week                               |
| 8   | Every row right, both screens       | **Gap (1)**                                    | Logic only                                 | Compare rows with the design's table                    |
| 9   | Clubs up and down                   | Covered, plus a manual check                   | Task 3                                     | Compare with published lists                            |
| 10  | No or part next season names nobody | **Gap (3)**                                    | Missing season only                        | Open the newest finished season                         |
| 11  | Finished seasons open correctly     | Covered                                        | Tasks 2, 6                                 | Open a Championship and a Bundesliga season             |
| 12  | No play-offs, no page               | Covered                                        | Task 5                                     | Arrow to the end of a Premier League season             |
| 13  | Outsider has no link                | Covered                                        | Task 6                                     | Open Bundesliga 2022/23 play-offs                       |
| 14  | Club opens Team tab, card waits     | Covered                                        | Task 6                                     | Tap a club, press Back                                  |
| 15  | Codes unique and in full            | Partial (9)                                    | Task 1, Task 6                             | Read codes on a narrow phone                            |
| 16  | "Also coming up"                    | Covered                                        | Tasks 5, 6                                 | Look for the line when a game is moved                  |
| 17  | Tile jumps, no tile contradicts     | Partial (7)                                    | Task 7                                     | Compare the tiles with the card                         |
| 18  | Keyboard and accessibility          | Partial (10)                                   | Task 6                                     | Use Tab and Enter only                                  |
| 19  | Rest unchanged, size and speed      | Covered                                        | Saved-output files, size test, speed check | The page looks and loads as before                      |
| 20  | New code on old data works          | Covered, one feed missing                      | Task 4                                     | Open the pages before pressing Refresh                  |
| 21  | Oddity does not stop the update     | Covered for not stopping, not for noticing (4) | Tasks 1, 3                                 | The update finishes and a warning is visible            |

**Criteria to reword so they can be tested:**

- **17:** "The first tile jumps to the card. The matchweek it names equals the matchweek of the card's last results. No tile says a game is live when the card says it is suspended, or that the season is complete while the card shows games to come."
- **18:** "After each keyboard action, focus is on the control used, or on the drop-down if that control has gone."
- **19:** "The saved data files differ only by the new key and the new codes, and the size and speed limits pass."

**Existing behaviour at risk:** the payload size and saved output files (caught by existing tests), the top tiles (Task 7), page jumping while loading (existing test, though it does not hold the new lines under the games to a reserved space), and the speed budget (Task 8 and CI).

##### NOT CHECKED

- **Full test suite.** Not run, since no feature code exists.
- **dbt structure checks.** `hub.getdbt.com` is blocked here. One of my probes tried to reach it and was refused; I did not retry. The plan already handles this.
- **The planned SQL, payload and screens.** They do not exist. I checked the story's expected values by reading, not by building them.
- **Real season data,** including club ids, shared codes, play-off round names and the up and down counts. I sent one header-only request to the public About page (it answered 200), so Task 3 Step 6 looks possible from here. I fetched no season data.
- **Speed check, a real phone, a real screen reader and the Raspberry Pi.**

I did not change the repository; `git status` was clean. My copy and probes are in /tmp/claude-0/s/423336222043/scratchpad/plan-review/qa. I started Postgres and left it running.

### Solution architect

VERDICT: PASS WITH CONDITIONS

The plan fits how the project works, and every acceptance criterion has a task. I built a trial version of Tasks 1 to 4 in a scratch copy. The data rules gave every answer the plan expects. Five things should be fixed in the plan before building. Each is small, and none changes the design.

##### FINDINGS, worst first

###### 1. Condition: the warnings would appear nowhere, so a missing "Went up" line goes unnoticed

- **Where:** Task 1 Step 4; Task 3 Steps 3 and 4 (ADR-0027 says "warnings show on Dagster's checks").
- **What is wrong:** Dagster (the tool that runs the nightly update) shows a hand-written dbt check only if it reads exactly one table, or names the table it belongs to. In my build, both new checks read more than one.
- **What I saw:** Dagster listed neither `warn_shared_team_codes` nor `warn_odd_team_moves`. The rule is in `get_asset_check_key_for_test`, in the installed `dagster_dbt/asset_utils.py`. The nightly build also runs dbt with `--quiet`, and the plan sends no message.
- **For users:** a season's "Went up" or "Went down" line could vanish, and the owner would have no sign of it. The decision record would also say something untrue.
- **Smallest fix:**
  - Name the table in each check: `config(severity='warn', meta={'dagster': {'ref': {'name': 'int_team_moves'}}})`. I tried this one and it then appeared.
  - It must be a table that the check itself reads. `fct_team_moves` didn't work.
  - Use `dim_team_season` for the codes check (not tried).
  - Add a line to `beara_bones/orchestration/tests/test_assets.py` that both checks are listed.

###### 2. Condition: the new tables make the public "How this works" diagram too wide, and an existing test fails

- **Where:** Task 2 Step 8 and Task 3 Step 7, which both say "all pass"; `beara_bones/data/tests/test_how_it_works.py:49-50`.
- **What I saw:** that test allows 1,150 pixels. The diagram is 831 today, 1,161 after Task 2 and 1,221 after Task 3. The plan doesn't mention this page. Apart from the golden files that Task 4 updates, it was the only real failure when I ran the pipeline, football and Dagster tests.
- **Why it matters now:** the quick way out is to raise the limit, which `CLAUDE.md` forbids.
- **For users:** the diagram would scroll sideways on a computer.
- **Smallest fix:** rename `int_league_season_status` to `int_seasons`. That gives 1,134 after both tasks. Add this page to Task 2's file list.
- **Alternative:** keep the game labels as JSON text in `dim_season_fixtures`, as `zones` already is in `dim_league_season`. That also gives 1,134, with one table and one Django model fewer. I'd take the rename.

###### 3. Condition: this release switches off the Pi's automatic way back, and the plan doesn't say so

- **Where:** "Releasing and going back"; Task 8 Step 5; `scripts/self_deploy.py:323-330`.
- **What is wrong:** the Pi goes back to the old version by itself only if no migration (a recorded database change) ran. The plan adds two. They change no table, but the script only compares the list of names. It would leave the broken version in place and send "It needs you".
- **For users:** if the new version fails to start, the site stays down until the owner acts by hand.
- **Smallest fix:** say this in the release steps, and link to part 4 of "When the site is down". By reading, that guide accepts these migrations, because they only contain `CreateModel`. Suggest merging when the owner is free for the next hour.

###### 4. Condition: Task 5's date tests fail in the time zone that Task 5 asks for

- **Where:** Task 5 Step 1 ("date ranges") and Step 4 (`TZ=Pacific/Auckland`, "both pass").
- **What I saw:** 12:00 UTC is already the next day in Auckland in December. With a correct function, all five date tests failed there ("27 to 28 Dec" instead of "26 to 27 Dec"). They passed in UTC, London and Los Angeles.
- **For users:** a builder might fix it by forcing UTC. Every listed date test would then pass, but some visitors would see the wrong day. The design promises their own time zone.
- **Smallest fix:** use 10:00 UTC in those tests, and 10:30 for the last one. All five then passed in all four zones. Add one test that an evening UTC game shows as the next day in Auckland.

###### 5. Condition: the first tile's jump hides the card's title, and the planned test can't see it

- **Where:** Task 7, `test_the_first_tile_jumps_to_the_card`; criterion 17.
- **What I saw:** the site's header stays on screen and ends at 65 pixels. I tried the jump in a real browser, with a neighbouring card standing in. At 390 and 1,280 pixels wide, the title landed at 21 to 47 pixels, fully behind the header. `to_be_in_viewport()` still passed.
- **For users:** they tap the tile and land on a card with no visible title. On a phone, the arrows sit just under it.
- **Smallest fix:** give `#fd-fixtures` the same `scroll-margin-top` that `.fd-tabs` has (`season.css:213`). Test that the title's top is below the header's bottom.

###### 6. Minor: one planned test can hang for ever

- **Where:** Task 4 Step 1, the second class (`test_the_card_comes_with_the_next_publish`).
- **What I saw:** written as an ordinary `TestCase` that reads the page and then publishes, it never finished. The read held a lock on `publish_log` that the publish waits for with no time limit. As a `TransactionTestCase` it passed.
- **Fix:** name that class type in the plan.

###### 7. Minor: badge initials keep the old codes

- **Where:** `beara_bones/data/views.py:187`. I read this but didn't try it.
- **What is wrong:** when a badge can't be loaded, the site draws the club's initials from its name, not from the code tables. Blackpool would show "BLA" beside "BPL". The design says new codes apply "everywhere codes are used".
- **Fix:** read `ServingTeam.short_name` there, and add the file to Task 1.

###### 8. Minor: the dbt structure check can run here

- **Where:** "Before starting", second bullet.
- **Why it matters:** the plan's fallback leaves this check to the pull request, which comes after `/release-check`. A failure would show up late.
- **What I did:** `hub.getdbt.com` is blocked, but the same two packages are on their makers' GitHub pages. I used those in my copy. The plan's structure passed all 78 checks once the three intermediate tables had descriptions and uniqueness tests.
- **Fix:** do the same in a scratch copy during Tasks 2 and 3, without committing the changed `packages.yml`.

###### 9. Minor: an existing test feeds the page less data than the new code expects

- **Where:** `beara_bones/data/tests/test_views.py`, "keeps a box for each key figure".
- **What is wrong:** its made-up games have no `status`, and its payload has no `fixtures`. Tasks 6 and 7 read both.
- **Fix:** read them with `.get()`, or extend that test's data on purpose.

##### Your seven questions

1. **Criteria:** all 21 have a task. Finding 5 weakens the proof of number 17.
2. **Fit:** good. It follows the existing pattern for tables, models, payload and scripts.
3. **Simpler approach:** only the JSON option in finding 2. The clubs that moved deserve their own table, because step 2 needs it.
4. **Outside services:** nothing new is called. If the football supplier fails, last night's tables stay.
5. **Ten times the data:** no concern.
   - The nightly build went from 88 to 109 steps, and from 9.2 to 10.1 seconds here on 40,928 games.
   - The test season with five play-off games came to 10,310 bytes, against a limit of 11,176.
6. **Order and undo:** the tasks work in the order given, and each only adds things. Findings 2 and 4 would stop a task at its last step.
7. **Unchecked assumptions:** findings 1 to 5 are the ones that didn't hold.

##### CHECKED

- **Read:** the design, plan, project map, both rule files, the earlier trio review, the decision records involved, and the code and tests that the plan touches.
- **Ran, in my copy:**
  - Trial data models with the plan's story and expected answers for Tasks 1 to 3: all matched.
  - Task 4's payload tests on a trial version: all passed once finding 6 was fixed. New code on old data worked for the football page, its data feeds, the homepage and the admin list.
  - The going-up-and-down rule on 109 seasons copied earlier from the live site. All 15 Championship seasons gave three up and three down, with Huddersfield, Luton and Wigan right. Nothing warned.
  - The existing pipeline, football and Dagster tests, except the self-deploy ones.
- **State:** the repository is unchanged, and Postgres is still running. Some of my runs used the shared test database `test_beara`, and I stopped one stuck test of my own. If another reviewer saw an odd database error around then, that may be why.
- **Trial files:** `/tmp/claude-0/s/423336222043/scratchpad/plan-review/architect/`

##### NOT CHECKED

- **The card itself** (Tasks 5 to 8). I tried only the date function and the jump. Layout, keyboard use and the demo league are unproven.
- **The dbt unit tests written out in Tasks 2 and 3.** I ran the end-to-end versions, not the row-by-row tables.
- **The speed check.** Its tools aren't installed here, so I can't say how close `/data` gets to its limits.
- **The real Pi:** how long a refresh takes there, and how a release behaves.
- **Real play-off games.** The live copies hold none, so the supplier's round names and the "won the play-offs" marks are proven only on made-up seasons.
- **Exact diagram widths in the final build.** They depend on which tables the builder's models read. Mine follow the plan's interfaces.

### Security reviewer

#### Security review of the fixtures card plan

**VERDICT: PASS WITH CONDITIONS**

The plan adds no login, form, public address, personal data or outside package. I found no way for one person to see or change another's data through it. The risk is availability: a mistake in this one card can take down the football page, and the automatic release check wouldn't notice. Three conditions, all small edits to the plan.

I reviewed commit `5e33cbd` and changed nothing in the repository. "Tried" means I ran it on a private copy with made-up data. The card doesn't exist yet, so I used small stand-ins for it. "Read" means it comes from the code or documents.

##### FINDINGS

###### 1. Condition: a fault in the card takes the football page down with it

**What could happen.** Visitors get an error page, or a page that is empty below the league table. The release would still count as a success, because `/healthz` only checks the database. The design lists "takes the football page down" as a failure.

**Evidence, on the server (tried).** Task 4 builds the card inside `_season_payload` (`beara_bones/data/serving_payload.py`). I made that step fail:

| Address                                                 | Answer                 |
| ------------------------------------------------------- | ---------------------- |
| `/data`                                                 | 500 (error page)       |
| `/data/api/season`                                      | 500                    |
| `/_landing/football` (the league table on the homepage) | 500                    |
| `/healthz`                                              | 200 (says all is well) |

**A realistic way to get there (tried).** The plan says that after a Revert "the three extra tables stay, unused". They do: I published again with today's code, and the extra table was still there. `_card_tables_exist()` only asks whether `dim_season_fixtures` exists. Suppose the card is reverted, then merged again with one more column. The table is found, the column isn't, and all three addresses above answer 500 until the next update. The release steps then send the owner to the **Refresh pipeline** button on the page that is down. Step 2 of the design would meet the same problem if it adds a column to these tables.

**Evidence, in the browser (tried).** Task 6 calls `renderFixtures()` in the middle of `init()` in `start.js`, after `renderZones()`. I put in a stand-in that fails when the page to open isn't in the list. The league table stayed. The projection, Elo list, records, results grid and team list were all empty.

**How sure:** certain about the effect. How likely a fault is depends on code not yet written.

**Fix:**

- **Task 4:** catch any error from `_fixtures_card`, log it in full, and send `fixtures: null`. With the errors caught, all the addresses answered 200 in the leftover-table case. Don't wrap the card in `transaction.atomic()`: that would hold locks on several published tables at once, which ADR-0008 forbids.
- **Task 4:** a caught error no longer triggers the owner's Telegram message, which is sent only when a page fails. Send one through `home/error_alerts.py`, or say in ADR-0027 that the card can vanish with only a log entry.
- **Task 6:** catch errors around `renderFixtures()`, hide the card, and write the error to the browser console so that `assertNoBrowserErrors()` still fails.
- **Tests:** add one for each: the card's code fails, a leftover table lacks a column, and `open` names a page that isn't there. The leftover-table test needs `TransactionTestCase`, because a database error spoils an ordinary `TestCase`.
- **Release steps:** give the second place to start a refresh, `/admin/data/pipeline/`.

###### 2. Condition: the test for "new code on old data" misses the homepage's football table

**What could happen.** Criterion 20 promises that the homepage works before the new data arrives. The test could pass while the homepage's league table is broken.

**Evidence (tried).** `test_new_code_on_old_data` in Task 4 visits `/`. That page doesn't read the season's data. The homepage fetches its table separately from `/_landing/football`, which does. With the fault from finding 1, `/` answered 200 and `/_landing/football` answered 500.

**How sure:** certain.

**Fix:** add `/_landing/football` to the list of addresses in that test.

###### 3. Condition: the automatic way back is off for this release, and the plan doesn't say so

**What could happen.** If the site doesn't start after the merge, it stays down until the owner signs in to the Pi.

**Evidence (read).** The plan says "The two migrations change no table". That is true, but `scripts/self_deploy.py` (lines 323 to 332 and 391) only compares the list of migrations that have run. Two new ones count as "the database changed". So the Pi leaves the new version in place and sends "It needs you". `docs/deployment.md` line 742 says the same.

**How sure:** high, from reading. I didn't rehearse it.

**Fix:** add to "Releasing and going back":

- The Pi won't go back by itself this time, so merge when you can sign in to it.
- If it fails, follow part 4 of "When the site is down". Its check should list only `migrations.CreateModel` and `migrations.Migration`, which that guide treats as safe to go back from.
- Have the implementer confirm that in both migration files.

###### 4. Minor: nothing tests that hostile text stays harmless

**What could happen.** The card shows three kinds of text that this page hasn't shown before: the supplier's names for play-off rounds, clubs from other divisions, and our own notes. If someone later draws one of them as HTML, a bad name could run code in visitors' browsers.

**Evidence (tried).** The page is safe today. I gave a club a name containing an image tag and a script. It showed as plain text and nothing ran. The plan keeps the same rule (`textContent`, never `innerHTML`), and the site's Content Security Policy (browser rules on which scripts may run) is a second barrier. But I found no such test in `data/tests`, `e2e` or `js_tests`.

**How sure:** high that it is safe now.

**Fix:** in Task 6, add one browser test with a hostile round name, outside club and note. Check that they show as text and that nothing runs.

###### 5. Minor: the Southampton note needs its source beside it

**What could happen.** The site would state that a named club was expelled. If the wording were wrong, it would be a false public claim about a real organisation.

**Evidence (read).** The source link is only in the design. `season_notes` has columns for league, season and note, and Task 8 will explain how to add more notes.

**Fix:** keep a source link for each note, in the list or its description. In `docs/pipeline.md`, say that a note needs a source and should name clubs, not people.

###### 6. Minor: opening `hub.getdbt.com` is optional

**What could happen.** Possible, not traced: `make dbt-checks` downloads outside code and runs it where the build has push access to this repository.

**Evidence (read).** The two packages are fixed to exact versions in `dbt_checks/packages.yml`, but I found no lock file or checksum for them. GitHub runs the same check on every pull request (`.github/workflows/ci.yml`, line 105).

**Fix:** leaving the address closed is the simpler choice. If the owner opens it, close it again after the build.

##### Checked and fine

- **Permissions:** no new address or action. **Refresh pipeline** is still for staff only, checked on the server.
- **Input:** I tried huge, negative and non-numeric league, season and team numbers. None caused a server error. The plan's new database check uses fixed text, not visitor input.
- **Badges:** a club without an id gets no badge address, and the plan tests that. The badge page still serves only clubs the site knows.
- **Secrets:** a search of the three documents added on this branch found none.
- **Personal data:** none is added. Kick-off times are converted in the visitor's browser and sent nowhere. The referee's name isn't in the new data.
- **Dependencies:** nothing new is installed.
- **Real match data:** Task 3 reads about 30 public pages of the live site, one at a time, and commits none of it. That fits ADR-0017, which says the paid data isn't republished in bulk. Avoid 23:45 and 04:00, when the update and a backup run.
- **Saved copies:** tying them to the release is right, and stops new page code from meeting old data.

##### NEEDS A HUMAN

- **The owner:** read the source for the Southampton sentence and confirm the wording before release.
- **The owner:** choose a time to merge when signing in to the Pi is possible (finding 3).
- Nothing here needs a specialist in payments, logins or data protection.

##### NOT CHECKED

- The card itself, as it isn't built. The final code needs its own security look at `/release-check`.
- The live site, the Pi and its real web server settings.
- Whether the Southampton facts are right. I didn't open the source.
- Known faults in the packages already installed. I didn't run `make audit`; the plan adds none.
- The supplier's real names for play-off rounds.
- The contents of any `.env` file. One of my commands named such a path and was refused; I didn't need it.

### Platform engineer

#### Platform review: fixtures and results card (plan)

**VERDICT: PASS WITH CONDITIONS**

The plan can go live on its own and can be undone with **Revert**, losing nothing. It only adds things. It needs no new live settings, keys, services or running costs. It weakens no existing check.

There are four conditions. All are small, and none changes the approved design.

I tried things on a private copy of commit `5e33cbd`, with my own scratch database, since removed. Nothing in the repository changed.

##### The five questions

| Question                             | Answer                                                                                                                          |
| ------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------- |
| Live on its own?                     | Yes. The old code runs normally beside the new migrations and tables.                                                           |
| Undoable?                            | Yes, with Revert: about 15 to 35 minutes plus the Pi's own time, 07:00 to 22:45 only (PROJECT_MAP, section 4). Nothing is lost. |
| Add first, remove later?             | Yes. Three new tables; no existing table changes.                                                                               |
| New settings, keys, services, costs? | None live. The build environment needs `hub.getdbt.com` allowed. I confirmed that it is blocked here.                           |
| Known before a user says so?         | Only partly. See conditions 1 to 3.                                                                                             |

##### FINDINGS, worst first

###### 1. CONDITION: one mistake in the card can take the football page down, and the Pi would call the release a success

The design lists "takes the football page down" as a failure (design, line 36). The plan guards only against unknown ids (plan, line 444). Nothing catches any other error.

**On the server.** I made the card's part of the data fail on purpose:

| Address                                                | Card error not caught | Card error caught |
| ------------------------------------------------------ | --------------------- | ----------------- |
| `/data`                                                | 500 (error page)      | 200 (works)       |
| `/data/api/season`                                     | 500                   | 200               |
| The homepage's football box                            | 500                   | 200               |
| `/healthz`, the only thing the Pi asks after a release | **200**               | 200               |

The homepage is affected because it reads the same data (`home/views.py:75`).

**In the browser.** The plan draws the card straight after `renderZones()` (`start.js:62`). I made the script fail there. The race and the league table stayed. The other seven sections were left all but empty: Projected finish, Game state, Elo, Attack vs defence, Season records, Results grid and Team spotlight. I found nothing that reports a browser error to the owner.

**Fix:**

- **Task 4:** wrap the call to `_fixtures_card` so that any error gives `fixtures: None`, and call `page_failed()` from `home/error_alerts.py`. That function exists for this (line 153) and sends the owner a Telegram message. It is safe with the re-read logic, because `_read` checks the publish number again afterwards.
- **Task 6:** wrap `renderFixtures()` so that an error hides the card, is logged, and lets the rest of the page draw.
- Add one test for each that breaks the card on purpose, and see each fail without the guard.

###### 2. CONDITION: "the new facts never stop the nightly update" isn't true as planned

The plan makes the new checks "warning only" (line 17). That covers a check that finds bad rows. It doesn't cover a table or check that breaks while running. I tried three cases in the real build:

| What went wrong                                       | Nightly build          |
| ----------------------------------------------------- | ---------------------- |
| A warning-only check found rows                       | Passed, with a warning |
| A warning-only check whose own query broke            | **Failed**             |
| One empty value in a "not null" column of a new table | **Failed**             |

A failed build publishes nothing, so every league's scores stop updating. The site keeps the old data and the owner gets a Telegram message. That is safe, but it isn't "never".

The rehearsal is also narrow. Task 3, Step 6 tries only leagues 40 and 39. The public address it uses leaves play-off games out (`_page_matches` keeps `in_page=True`). So **the first refresh on the Pi will be the first time this code meets real play-off games.**

**Fix:**

- **Task 3, Step 6:** use every league and season the site has, not two leagues. Expect the build to pass, and list the warnings.
- **Task 2 or 3:** add one deliberately awkward made-up season and check that the build passes. Include clubs without ids, games without a round number, a matchweek with every game postponed or cancelled, and two clubs meeting three times in a play-off round.
- **ADR-0027 and the plan's constraint:** say what is true: "An odd fact only warns. A fault in the new tables can still stop the update; the site then keeps the old data and Telegram says so."
- Use the rollback trigger in condition 3.

I don't recommend changing the publisher to skip broken tables. It is the riskiest part of the system, and Revert covers this.

###### 3. CONDITION: the release steps don't let the owner tell success from failure

Task 8, Step 5 copies the design's four steps. Someone following them alone would get stuck in three places:

- **"Open `/data` to see that it still works."** Before the refresh, the new version is meant to look the same as the old one. The owner can't tell whether the release has landed. If they press Refresh too early, the old code runs and no card comes.
- **"Wait for it to finish. The card then appears."** It doesn't appear by itself. After a finished run, the status feed gave `batch_outcome: None` (`pipeline_status.py:156`). So after a run of normal length the page shows no "finished" message and doesn't redraw. The owner must reload.
- **A failed publish looks like success there.** The panel lists each league's download, not the publish. Every league can say "Success" while nothing was published.

**Fix:** use these steps in Task 8. I will turn them into the full deployment plan at `/release-check`.

| #   | Do this                                                                               | You should see                                                              | If you don't                                                    |
| --- | ------------------------------------------------------------------------------------- | --------------------------------------------------------------------------- | --------------------------------------------------------------- |
| 1   | Merge in the morning, on a day when you can sign in to the Pi                         | A green tick on the merge in GitHub's list, usually within 10 minutes       | Red cross: nothing has gone live. Tell Claude                   |
| 2   | Reload `itsbillw.eu/data` every few minutes                                           | The league table, and at the very bottom the **Version** code of your merge | Old code after an hour: check Telegram. Don't press Refresh yet |
| 3   | Sign in and press **Refresh pipeline**. When "Running" goes away, **reload the page** | The card                                                                    | Go to step 4                                                    |
| 4   | Open `itsbillw.eu/data/how-it-works`, "Recent publishes", top row                     | Published just now, **Tables: 15**                                          | 12, or an old time: it wasn't published. Roll back              |
| 5   | Open this season, a finished Championship season and a finished Bundesliga season     | The card on each                                                            | Roll back                                                       |

**Roll back, without weighing it up, if any of these happens:**

- the football page doesn't open;
- a section below the league table stays empty;
- Telegram says "Football publish failed" or "a page of the site failed" with `/data` in it;
- step 4 doesn't say 15.

After a revert, press **Refresh pipeline** once the footer shows the new code. That brings back the old club codes and restarts updates if the publish had failed.

###### 4. CONDITION: the two migrations switch off the Pi's automatic way back

The plan says "The two migrations change no table" (line 925). That is true, but the Pi doesn't look at that. It compares the list of migrations before and after (`self_deploy.py:323`).

I made the first migration as planned. Its SQL was "no-op", yet it joined that list. So if the new version doesn't start, the Pi leaves it in place and sends "It needs you". The site stays down until the owner signs in to the Pi.

The way out works:

- The guide's part 4 recognises this kind of change. Its filter printed only `CreateModel` and `Migration`, which means "go on".
- Going back to the old code left nothing to repair. `check` and `migrate` both passed.

**Fix:**

- Say this in the plan's release section and in Task 8, with a link to "When the site is down", part 4. That part mustn't be started between 23:30 and 05:00.
- Keep both migrations exactly as `makemigrations` writes them. A hand-written kind would make part 4 say "stop".

###### 5. Minor: after a revert and a second merge, the card would show old facts at once

The three tables stay after a revert, and the old code never updates them (`serving.py:221` swaps only its own list). If the change is merged again weeks later, the card opens on a matchweek from weeks ago until the next refresh. Review Focus 4 makes sure this doesn't crash, not that it is right.

**Fix:** show the card only if the latest row of `serving.publish_log` lists `dim_season_fixtures`. Its `rows` column already holds the table names.

###### 6. Minor: the size check comes last

`/data` passes today with 81.6 KB of scripts (limit 95) and 225.5 KB in total (limit 260). That leaves about 13 KB for two new scripts. For scale, the largest page script, `team.js`, is about 5 KB compressed. It should fit, but Task 8 is late to find out.

**Fix:** also run `make lighthouse` at the end of Task 6.

###### 7. Minor: reverting removes the instructions for reverting

The steps go into `docs/deployment.md`, which the revert undoes.

**Fix:** put the release and rollback steps in the pull request's description too. It stays.

###### 8. Minor: the "went up / went down" lines next change when nobody is looking

They fill in when a new season is loaded, months after this release. The plan says nobody is messaged about a warning.

**Fix:** add a line to "Rolling seasons over" (`docs/deployment.md:1208`): once both English leagues have their new fixtures, open last season and check both lines.

###### 9. Minor: the dbt structure check may run for the first time after approval

If the owner doesn't allow `hub.getdbt.com`, `make dbt-checks` first runs on the pull request. A failure there means changing a version that is already approved.

**Fix:** recommend a yes when asking, and give this reason.

##### THE WAY BACK

On GitHub, open the pull request, press **Revert**, and merge the new pull request when its checks are green; within about an hour, in the daytime, the card is gone and the page is as it was. Then press **Refresh pipeline** to bring back the old club codes; nothing anyone saved is lost.

If the site doesn't open at all, follow part 4 of "When the site is down" instead.

**Point of no return:** none.

##### NOT CHECKED

- **The live server and site.** I didn't open them. How long a release or refresh takes on the Pi is unknown. Note the "Modelling" seconds on "How this works" before and after: this adds tables and checks to every nightly run.
- **Any rollback on the real Pi.** None has been rehearsed, and there is no staging copy. Those boxes will stay blank in the deployment plan.
- **The new code on real play-off games.** They aren't in the public data I would need.
- **The browser half of "no finished message".** I ran the server half and read the script.
- **The dbt structure rules,** because the site they need is blocked here.
- **Whether the football rules, wording and layout are right.** That is for the other reviewers.
