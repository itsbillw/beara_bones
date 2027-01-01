# Replace Soda with dbt tests: design

Status: **approved by the owner on 1 January 2027.** The owner chose the approach, "dbt only", on 1 January 2027, and the answers that came out of the [trio review](../../releases/replace-soda/trio-review.md). Lane: standard.

## Why

The owner wants the project to stay free and open-source. Soda Core isn't: version 4, which we use, is under the Elastic License 2.0. Anybody can read and use the code, but the licence limits what they may do with it, so it isn't open source.

The site promises otherwise. The About page says "Everything here runs on FOSS", and [STAKEHOLDERS.md](../../STAKEHOLDERS.md) lists it as a promise. Removing Soda keeps that promise for the data checks.

The owner also wants strong, modern data quality controls, not hand-written Python checks, and no overhaul.

## Goals

1. Soda is gone: its packages, its rules file, its code, its settings and its command.
2. **All 17 rules stay, each as strict as today.** dbt, which is under the Apache 2.0 licence and already runs on every pull, checks them.
3. A blocked run says why on the public page, in words that somebody who doesn't read code can follow.
4. A package that isn't open source can't come back in unnoticed.

**This doesn't make the checks stronger.** It keeps them level, with one tool instead of two. The stronger check, refusing a download that has lost games, is the no-lost-data work, already being built.

**Not part of this:** new rules, moving to DuckDB 2 or dbt 2, and any change to the football pages.

**It has failed if** bad data that is stopped today gets through, or good data that passes today is stopped.

## Approaches

- **dbt only. Chosen.** One tool fewer, no new package, and the rules sit beside the table they check. It gives up a second, separate tool looking at the same rows.
- **Data Contract CLI** (MIT). The closest swap: a rules file in an open standard. But it is young, changes quickly, and would hold DuckDB below 1.6.
- **Pointblank** (MIT). Good reports, but the rules become Python, which the owner doesn't want.

## Two releases

Merging is what puts code on the Pi, so real data can't be tried before a merge. So:

1. **Add the 15 missing rules to dbt and leave Soda running.** Both tools then check the same real data. For those days a blocked run can list a reason twice, once from each tool.
2. **Remove Soda,** once both of these are true:
   - The owner has run the rebuild command in its check-only mode on the Pi, and for every stored season the two tools agree.
   - At least three nightly updates have gone by without the tools disagreeing.

Check-only doesn't change the site or record a result. It does rewrite a working table and hold the pipeline's lock, so it must not overlap the 23:45 update. The deployment plan gives the exact command and what a good result looks like.

**This starts after the no-lost-data work is on main.** That work (branch `claude/funny-cerf-qu01zc`) changes the same pipeline step, tests and guides. Building on top of it avoids untangling the two later. Its own refusals, its messages and its tests must work exactly as before.

## What changes for people

| Where                                      | Now                                                                | After                                                                                                                                                                                                       | Release |
| ------------------------------------------ | ------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------- |
| "How this works", a blocked run            | "soda: goals_home is not negative"                                 | Under the label "Stopped by these checks:", "dbt: Home goals can't be negative"                                                                                                                             | 1       |
| "How this works", a rule that couldn't run | Not told apart for dbt                                             | "dbt: not checked: Home goals can't be negative", and only when nothing else explains the block                                                                                                             | 1       |
| "How this works", the steps                | **Test** (dbt), then **Check** (Soda)                              | One step, **Test** (dbt): "The pull is cleaned into a fixtures table, then checked against 17 rules: no missing teams, no negative scores, the right league and season. If one fails, the pull stops here." | 2       |
| "How this works", older runs               | "soda: ...", "check 2.2s"                                          | "soda: ..." stays, as that is what happened. The timing says "check (Soda) 2.2s". While such a run shows, a line says "Soda is a checking tool this site used until" and the month                          | 2       |
| About page, the data flow                  | Soda, "data contracts checked", then dbt, "models and marts"       | dbt, "cleans, checks and models". Five boxes fill the row, with no gap                                                                                                                                      | 2       |
| About page, the sentence under it          | "checks them against data contracts and models them with dbt"      | "then cleans, checks and models them with dbt"                                                                                                                                                              | 2       |
| The owner's refresh page                   | Names Soda twice                                                   | Names dbt only: "load it only if every check passes"                                                                                                                                                        | 2       |
| Dagster's page and the commands' help      | Name Soda                                                          | Name dbt only                                                                                                                                                                                               | 2       |
| The owner's Telegram alert                 | Soda's words, with how many rows failed and what share             | The new rule names, then dbt's shorter detail, such as "Got 1 result"                                                                                                                                       | 1 and 2 |
| The owner's command                        | `make soda-check PULL_ID=...`, whose dbt half is silent on success | `make check-pull PULL_ID=...`, which says "Passed: all 17 rules" or lists what failed                                                                                                                       | 2       |

### The 17 rules in new words

The rules don't change, only what they are called. This list is also how we show that none was dropped.

| Today                                       | New words                                           |
| ------------------------------------------- | --------------------------------------------------- |
| Fixtures table must not be empty            | The download has at least one usable fixture        |
| Finished fixtures have both scores          | Every finished game has both scores                 |
| Half-time goals do not exceed full-time     | No half-time score is higher than the full-time one |
| No missing fixture_id                       | Every fixture has an id                             |
| fixture_id must be unique                   | No fixture appears twice                            |
| No missing date                             | Every fixture has a date                            |
| No missing league_id                        | Every fixture names its league                      |
| league_id is the league being loaded        | Every fixture is from the league being loaded       |
| No missing league_season                    | Every fixture names its season                      |
| league_season is the season being loaded    | Every fixture is from the season being loaded       |
| No missing home_team_name                   | Every fixture has a home team                       |
| No missing away_team_name                   | Every fixture has an away team                      |
| status_short is a known API-Football status | Every match status is one we know                   |
| goals_home is not negative                  | Home goals can't be negative                        |
| goals_away is not negative                  | Away goals can't be negative                        |
| halftime_home is not negative               | Half-time home goals can't be negative              |
| halftime_away is not negative               | Half-time away goals can't be negative              |

As today, awarded results are left out of the half-time rule.

## How it works

- **The rules are dbt tests on `fixtures_under_test`,** the table that holds only the pull being checked. Two of the 17 (no missing `fixture_id`, and no repeated one) are there already. The other 15 join them.
- **dbt's own tests are used where one fits** (`not_null`, `unique`, `accepted_values`). Two small reusable tests of our own cover the rest: "no row breaks this condition" and "the table isn't empty". No dbt package is added, so the pipeline's dbt project still needs no download (ADR-0018).
- **Names.** dbt doesn't allow spaces in a test's name. So each rule has a short name and a plain-English description, and the page shows the description. A failing test without a description shows its name, as now. Only tests do this: a failing table still shows its name, not its long description.
- **The right league and season** come from the pull's own id, which each row carries. The rule compares them with what the supplier sent.
- **"Not empty" applies only when a pull is being checked.** In other builds the table is empty on purpose.
- **It still fails closed (ADR-0004).** A crash, an error, a skipped rule or a build that ran nothing blocks the pull, as today.
- **A rule that wasn't checked never looks broken.** If a table or dbt itself fails, the page shows only that. If a rule crashes, or is skipped and nothing else failed, it says "not checked" and the rule.

## Rules the build must keep

- **No rule is dropped or loosened.** Every existing Soda test becomes a dbt test of the same case, with the same good or bad data. A test also lists all 17 rules, so that one can't vanish or turn into a warning unnoticed, and keeps the "17" on the page true.
- **Both tools agree before Soda goes.** In the first release, the same made-up fixtures, at least one for each rule, go through both tools in the tests. The second release keeps the fixtures and drops Soda's half.
- **Old runs still show correctly,** with their "soda" timing and name.
- **Packages must be open source.** From the second release, an automatic check fails if a package we install declares a licence that isn't open source, or declares none and hasn't been looked at. It uses no paid service. Exceptions are a short list with reasons.
- **dbt has the same trap.** We use `dbt-core` 1.12, which is Apache 2.0. Version 2 comes as `dbt`, which is proprietary, and `dbt-oss`, which is Apache 2.0. The decision record says that only an open-source one may be used.
- **A new decision record** says why Soda goes and what we give up: a second tool, and the row counts in the owner's alert. It comes with the first release and takes the next free number. ADR-0004 points to it at the very top, and ADR-0016, whose example names Soda, has a note. The README, the guides and `AGENTS.md` stop naming Soda. Dated papers stay as they are.
- **The limits that Soda put on DuckDB and requests are lifted** in the update settings, in the second release. The updates themselves come later, in pull requests of their own.

## How we know that it works

1. Each of the 17 rules blocks data that breaks it, and names itself in the new words. "Every fixture has an id" is tested by putting a bad row straight into the checked table. **No real download can break it,** because the cleaning step drops rows without an id first, without saying so. That is how it works today, and it stays.
2. A good pull passes, including unplayed games without scores and awarded results.
3. Several broken rules are all reported at once.
4. A crash, a skipped rule and a missing table each block the pull, and none of them names a rule as broken. An empty table blocks it too, and names "The download has at least one usable fixture".
5. Builds without a pull (the publish, the demo data, the public dbt docs) still pass.
6. The public page shows an old "soda" run and a new "dbt" one correctly, and never shows error details.
7. On the Pi, both tools agree on every stored season before Soda is removed.
8. After the second release, no Soda package is left in the lockfile, nothing in the code imports it, and the licence check passes. Given a made-up proprietary package, the check fails.
9. A refused download (ADR-0033) behaves and reads as before.
10. The full test suite, the coverage floor and the dbt structure checks pass, for each release.

## Risks

- **One tool instead of two.** A fault in dbt itself could now miss something Soda would have caught. The rules are the same and dlt still checks the data's shape first, so I think this is acceptable. The decision record says it plainly.
- **Real data hasn't been tried.** The trials used made-up fixtures. The first release tries it with Soda still there, so a dbt rule that is too strict shows up at once. Until it is mended or the release is undone, the league it blocks keeps its last good data.

## Release and the way back

Neither release changes the database or adds a setting. The only thing to do by hand is the check-only run between them. To undo either, revert its pull request. Undoing the second installs Soda again at the next deploy.

## What was tried first

On 1 January 2027, in a throwaway copy with the same versions of dbt and DuckDB: four of the rules, written as above. Good data passed. Wrong league, negative goals, a half-time score above full time and a pull with no usable rows were each blocked, with the plain-English name. A build without a pull passed. A broken table blocked the pull, and its rules showed as skipped.

In the trio review, the architect built all 17 rules in another throwaway copy and ran 33 made-up cases through both tools. They named the same failed rules every time. The extra rules added about 0.3 seconds for each league and season there. The Pi will be slower, and hasn't been measured.
