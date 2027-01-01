# Replace Soda with dbt tests: design

Status: **waiting for the owner's approval.** The owner chose the approach, "dbt only", on 1 January 2027. Lane: standard.

## Why

The owner wants the project to stay free and open-source. Soda Core isn't: version 4, which we use, is under the Elastic License 2.0. Anybody can read and use the code, but the licence limits what they may do with it, so it isn't open source.

The site promises otherwise. The About page says "Everything here runs on FOSS", and [STAKEHOLDERS.md](../../STAKEHOLDERS.md) lists it as a promise. Removing Soda makes that true of the data checks again.

The owner also wants strong, modern data quality controls, not hand-written Python checks, and no overhaul.

## Goals

1. Soda is gone: its packages, its rules file, its code, its settings and its command.
2. **All 17 rules stay, each as strict as today.** dbt, which is under the Apache 2.0 licence and already runs on every pull, checks them.
3. A blocked run still says why in plain English on the public page.

**Not part of this:** new rules, moving to DuckDB 2 or dbt 2, and any change to the football pages.

**It has failed if** bad data that is stopped today gets through, or good data that passes today is stopped.

## Approaches

- **dbt only. Chosen.** One tool fewer, no new package, and the rules sit beside the table they check. It gives up a second, separate tool looking at the same rows.
- **Data Contract CLI** (MIT). The closest swap: a rules file in an open standard. But it is young, changes quickly, and would hold DuckDB below 1.6.
- **Pointblank** (MIT). Good reports, but the rules become Python, which the owner doesn't want.

## What changes for people

| Where                                  | Now                                                          | After                                                                               |
| -------------------------------------- | ------------------------------------------------------------ | ----------------------------------------------------------------------------------- |
| "How this works", the steps            | **Test** (dbt), then **Check** (Soda)                        | One step, **Test** (dbt), which says that the pull is cleaned and its rules checked |
| "How this works", a blocked run        | "soda: goals_home is not negative"                           | "dbt: goals_home is not negative"                                                   |
| "How this works", two fixtures, one id | Listed twice, once for each tool                             | Listed once                                                                         |
| About page, the data flow              | Soda, "data contracts checked", then dbt, "models and marts" | dbt, "checks, models and marts"                                                     |
| Older runs                             | Say "soda"                                                   | Still say "soda". That is what happened, so the history isn't rewritten             |
| The owner's command                    | `make soda-check PULL_ID=...`                                | `make check-pull PULL_ID=...`                                                       |

## How it works

- **The rules are dbt tests on `fixtures_under_test`,** the table that holds only the pull being checked. Two of the 17 (no missing `fixture_id`, and no repeated one) are there already. The other 15 join them.
- **dbt's own tests are used where one fits** (`not_null`, `unique`, `accepted_values`). Two small reusable tests of our own cover the rest: "no row breaks this condition" and "the table isn't empty". No dbt package is added, so the pipeline's dbt project still needs no download (ADR-0018).
- **Names.** dbt doesn't allow spaces in a test's name. So each rule has a short name and a plain-English description, worded as today, and the page shows the description. A failing test without a description shows its name, as now. Only tests do this: a failing table still shows its name, not its long description.
- **The right league and season** come from the pull's own id, which each row carries. The rule compares them with what the supplier sent.
- **"Not empty" applies only when a pull is being checked.** In other builds the table is empty on purpose.
- **It still fails closed (ADR-0004).** A crash, an error or a build that ran nothing blocks the pull. A new safeguard: a rule that was skipped blocks it too, as Soda's side does today.

## Rules the build must keep

- **No rule is dropped or loosened.** Every existing Soda test becomes a dbt test of the same case, with the same good or bad data. A test also lists all 17 rules, so that one can't vanish or turn into a warning unnoticed.
- **Both tools agree before Soda goes.** While both are installed, the same made-up fixtures, at least one for each rule, go through both, and the results are kept in the release evidence.
- **Old runs still show correctly,** with their "soda" timing and name.
- **A new decision record** says why Soda went and what we give up. ADR-0004 points to it. The README, the guides and `AGENTS.md` stop naming Soda. Dated papers stay as they are.
- **The limits that Soda put on DuckDB and requests are lifted** in the update settings. The updates themselves come later, in pull requests of their own.

## How we know that it works

1. Each of the 17 rules blocks a pull that breaks it, and names itself in plain English.
2. A good pull passes, including unplayed games without scores and awarded results.
3. Several broken rules are all reported at once.
4. A crash, a skipped rule, an empty pull table and a missing table each block the pull.
5. Builds without a pull (the publish, the demo data, the public dbt docs) still pass.
6. The public page shows an old "soda" run and a new "dbt" one correctly, and never shows error details.
7. No Soda package is left in the lockfile, and nothing in the code imports it.
8. The full test suite, the coverage floor and the dbt structure checks pass.

## Risks

- **One tool instead of two.** A fault in dbt itself could now miss something Soda would have caught. The rules are the same and dlt still checks the data's shape first, so I think this is acceptable. The decision record says it plainly.
- **Real data hasn't been tried.** The trial used made-up fixtures. Before the release, the owner can run the rebuild command in its check-only mode on the Pi: it checks every stored season and changes nothing.

## Release and the way back

No database change, no new setting and nothing to do by hand. The deploy removes Soda's packages. To undo it, revert the pull request, and the next deploy installs Soda again.

## What was tried first

On 1 January 2027, in a throwaway copy with the same versions of dbt and DuckDB: four of the rules, written as above. Good data passed. Wrong league, negative goals, a half-time score above full time and a pull with no usable rows were each blocked, with the plain-English name. A build without a pull passed. A broken table blocked the pull, and its rules showed as skipped.
