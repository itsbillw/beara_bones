# Architecture decision records

One short file per decision that shapes the code: the context, what was decided, and what follows from it. Write a new one when a decision would surprise a reader of the code, or when code needs to cite one; supersede an old one rather than editing its decision.

Format: `NNNN-short-title.md` with **Status** (Accepted, Superseded by ADR-NNNN), **Context**, **Decision** and **Consequences**. Cite an ADR in code as `ADR-0008`.

| ADR                                                     | Decision                                                               |
| ------------------------------------------------------- | ---------------------------------------------------------------------- |
| [0001](0001-record-architecture-decisions.md)           | Record decisions as ADRs                                               |
| [0002](0002-one-stage-function.md)                      | Every football load goes through one stage function                    |
| [0003](0003-write-once-raw-layer.md)                    | Raw API pulls are written once and never changed                       |
| [0004](0004-fail-closed-gates.md)                       | dlt, dbt and Soda are blocking gates that fail closed                  |
| [0005](0005-postgres-everywhere.md)                     | Postgres in every environment, at one major version                    |
| [0006](0006-football-logic-in-dbt-marts.md)             | The football logic lives in dbt marts, once                            |
| [0007](0007-atomic-publish.md)                          | Publish the marts with COPY and one swapping transaction               |
| [0008](0008-one-serving-table-per-statement.md)         | Read one serving table per SQL statement                               |
| [0009](0009-read-consistency-by-retry.md)               | Readers never block a publish: re-read when one lands                  |
| [0010](0010-serving-schema-through-db-table.md)         | Address the serving schema through `db_table` quoting                  |
| [0011](0011-team-name-first-seen.md)                    | A team's name is the first one seen on the page                        |
| [0012](0012-head-to-head-order.md)                      | Head-to-head meetings: newest first, same kick-off unordered           |
| [0013](0013-season-payload-layout-and-budget.md)        | What the season payload embeds, and its size budget                    |
| [0014](0014-per-league-calendar-seasons.md)             | Each league follows an August–May or a calendar-year season            |
| [0015](0015-offsite-backups-copy-never-sync.md)         | Off-site backups copy, never sync, and are test-restored twice a month |
| [0016](0016-public-run-history.md)                      | The run history is public, its error text is not                       |
| [0017](0017-dbt-docs-from-made-up-fixtures.md)          | The public dbt docs are built from made-up fixtures                    |
| [0018](0018-dbt-checks-in-their-own-project.md)         | dbt-project-evaluator runs from its own dbt project                    |
| [0019](0019-javascript-modules-without-a-build.md)      | JavaScript modules, checked by tools but never built                   |
| [0020](0020-web-service-without-the-pipeline.md)        | The web service runs without the pipeline's packages                   |
| [0021](0021-dependency-audit.md)                        | The dependency audit waits only for faults with no fix                 |
| [0022](0022-speed-budgets.md)                           | Speed budgets count bytes strictly and seconds loosely                 |
| [0023](0023-self-deploying.md)                          | The server deploys itself from green main                              |
| [0024](0024-dagster-runs-the-refresh.md)                | Dagster runs the nightly refresh and shows every run                   |
| [0025](0025-alerts-for-site-errors.md)                  | A failed page sends a Telegram message, without its details            |
| [0026](0026-the-site-gives-up-on-the-file-store.md)     | The site gives up on the file store in seconds, then leaves it alone   |
| [0027](0027-fixtures-facts-warn-and-never-block.md)     | The fixtures card's facts have their own tables, and only warn         |
| [0028](0028-points-deductions-kept-by-hand.md)          | Points deductions are a list kept by hand, dated and with sources      |
| [0029](0029-one-rating-scale-for-two-leagues.md)        | The Premier League and the Championship share one rating scale         |
| [0030](0030-the-learning-vault-is-removed.md)           | The learning vault is removed, and the owner signs in at the admin     |
| [0031](0031-the-owners-details-live-in-the-database.md) | The owner's details live in the database                               |
| [0033](0033-a-shrunken-download-is-refused.md)          | A download that has lost games or results is refused                   |

## The R-rulings

Code and the Project D specs used to cite "ruling R4", "ruling R7" and so on. Those rulings were made in a chat session that isn't in the repo. The ones the repo cites are recorded here, reconstructed from the code, the specs and the commits that cite them; R1–R3, R5 and R11 are cited nowhere and are not reconstructed.

| Ruling  | Now                                                               |
| ------- | ----------------------------------------------------------------- |
| R4      | [ADR-0011](0011-team-name-first-seen.md)                          |
| R6      | [ADR-0007](0007-atomic-publish.md) (the publish writes 17 tables) |
| R7      | [ADR-0008](0008-one-serving-table-per-statement.md)               |
| R8      | [ADR-0012](0012-head-to-head-order.md)                            |
| R9, R10 | [ADR-0013](0013-season-payload-layout-and-budget.md)              |
| R12     | [ADR-0007](0007-atomic-publish.md) (the 90 s budget)              |
