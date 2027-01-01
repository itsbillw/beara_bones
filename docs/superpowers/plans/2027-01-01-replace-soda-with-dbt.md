# Replace Soda with dbt tests: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** dbt checks all 17 rules on every football download, and Soda, which isn't open source, is gone.

**Architecture:** Two parts, two pull requests. Part A adds the missing 15 rules to dbt as tests on `fixtures_under_test`, each with a plain-English description that `football/gates.py` reports. Soda keeps running beside them. Part B removes Soda once both have agreed on the real data, and adds a check of every package's licence.

**Tech Stack:** Python 3.14, dbt-core 1.12 with dbt-duckdb, DuckDB 1.5, Django, pytest, Playwright. No new packages.

**Spec:** [the design](../specs/2027-01-01-replace-soda-with-dbt-design.md), approved by the owner on 1 January 2027. Criterion numbers below are its numbers, under "How we know that it works".

**Lane:** standard.

## Global Constraints

- **Start only after the no-lost-data work (`claude/funny-cerf-qu01zc`) is on `main`.** Merge `main` into this branch first, then re-read the files below: this plan was written from that branch at `bb5916e`, before its tasks B6 to B8 were built.
- **Part B starts only after the gate at the end of Part A,** on this branch restarted from `main`.
- No database change, no new setting, no new package. No change to the football pages, to DuckDB's or dbt's version, or to a refused download (ADR-0033).
- **No rule is dropped or loosened.** Empty values behave as in Soda: only the "Every fixture has/names" rules object to one.
- The 17 descriptions are word for word those of the design's table, "The 17 rules in new words".
- Test first. Never remove, skip or weaken a test. Never edit `tests/fixtures/marts/golden/` by hand.
- `uv` for everything, from the repo root. Plain British English.
- A failure's `detail` never reaches a public page (ADR-0016).
- Before each push: `make test`, `make typecheck`, `uv run pre-commit run --all-files`. Tests need `service postgresql start`. `make dbt-checks` needs `hub.getdbt.com`; where that is blocked, CI runs it, so read CI's result and say so.

## Review Focus

Five things that the design doesn't spell out and that could catch somebody out. Each has a test in the task named.

1. **A rule crashes while another really fails.** Both are listed, and only the crashed one says "not checked". (A2)
2. **A failing table with a long description.** The page shows the table's name, never its description. (A2)
3. **`make check-pull` on a pull that isn't in the data file.** It must not say "Passed", and must say what to do. (B1)
4. **An old run blocked by Soda in a season nobody updates.** It stays on the page for months, and must still read correctly and be explained. (B2)
5. **A package with two licences.** "MIT OR proprietary" is fine, because we may choose. "MIT AND proprietary" isn't. (B4)

## Files

| File                                                                                   | What it is for                                    | Task   |
| -------------------------------------------------------------------------------------- | ------------------------------------------------- | ------ |
| `data_modelling/tests/generic/never.sql`, `not_empty.sql` (new)                        | The two reusable tests                            | A1     |
| `data_modelling/models/staging/schema.yml`                                             | The 17 rules                                      | A1     |
| `tests/test_gate_rules.py` (new)                                                       | Each rule, in both tools                          | A1, B1 |
| `football/gates.py`                                                                    | How a failure is named; later, no Soda            | A2, B1 |
| `beara_bones/data/templates/data/_how_runs.html`                                       | The label above the reasons                       | A3     |
| `docs/adr/` (one new file, notes in two), `docs/releases/replace-soda/`                | Decision, evidence, release plans                 | A4, B5 |
| `football/stages.py`, `football/soda/`, `football/check_pull.py` (new), `Makefile`     | Soda out of the pipeline, and the owner's command | B1     |
| `how_it_works.py`, `about.html`, `about.css`, `pipeline_control.html`                  | The pages                                         | B2     |
| `pyproject.toml`, `football/pyproject.toml`, `uv.lock`, settings, CI, `dependabot.yml` | Packages and settings                             | B3     |
| `scripts/licences.py`, `tests/test_licences.py` (new)                                  | The licence check                                 | B4     |

---

# Part A: the rules in dbt, beside Soda (pull request 1)

### Task A1: The 17 rules as dbt tests

**Engineer:** data-engineer.

**Files:** Create `data_modelling/tests/generic/never.sql`, `data_modelling/tests/generic/not_empty.sql`, `tests/test_gate_rules.py`. Modify `data_modelling/models/staging/schema.yml`, `tests/test_gates.py`, `tests/test_stages.py`.

**Interfaces:**

- Produces: 17 dbt tests on `fixtures_under_test`, named below. **The prefix `gate_` marks a rule;** later tasks count on it.
- Produces: generic tests `never(model, condition)`, which returns the rows where `condition` is true, and `not_empty(model)`, which returns one row if the model is empty and the var `pull_id` is set, and none otherwise.
- Produces: in `tests/test_gate_rules.py`, `RULES: dict[str, str]`, from Soda's name to the new description, all 17.

| dbt test                                                                                                         | Kind                                                                                                        | Soda's name for it                                                                    |
| ---------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------- |
| `gate_not_empty`                                                                                                 | `not_empty`                                                                                                 | Fixtures table must not be empty                                                      |
| `gate_finished_has_scores`                                                                                       | `never`: `status_short in ('FT', 'AET', 'PEN') and (goals_home is null or goals_away is null)`              | Finished fixtures have both scores                                                    |
| `gate_half_time_scores`                                                                                          | `never`: `status_short not in ('AWD', 'WO') and (halftime_home > goals_home or halftime_away > goals_away)` | Half-time goals do not exceed full-time                                               |
| `gate_has_id`, `gate_has_date`, `gate_has_league`, `gate_has_season`, `gate_has_home_team`, `gate_has_away_team` | `not_null`                                                                                                  | No missing fixture_id, date, league_id, league_season, home_team_name, away_team_name |
| `gate_no_repeats`                                                                                                | `unique` on `fixture_id`                                                                                    | fixture_id must be unique                                                             |
| `gate_right_league`                                                                                              | `never`: `league_id <> cast(regexp_extract(pull_id, 'league=([0-9]+)', 1) as bigint)`                       | league_id is the league being loaded                                                  |
| `gate_right_season`                                                                                              | `never`: the same with `league_season` and `season=([0-9]+)`                                                | league_season is the season being loaded                                              |
| `gate_known_status`                                                                                              | `accepted_values`, the 19 codes in `football/soda/contracts/fixtures.yaml`                                  | status_short is a known API-Football status                                           |
| `gate_home_goals`, `gate_away_goals`, `gate_half_time_home_goals`, `gate_half_time_away_goals`                   | `never`: `goals_home < 0`, and so on                                                                        | goals_home, goals_away, halftime_home, halftime_away is not negative                  |

Keep the comment about Nantes v Bastia beside the half-time rule. `gate_has_id` and `gate_no_repeats` replace the unnamed `not_null` and `unique` that are there now.

- [ ] **Step 1: Write the failing tests** in `tests/test_gate_rules.py`. Reuse `_row`, `_load` and `_write_under_test` by moving them from `tests/test_gates.py` to a new `tests/gate_helpers.py`, unchanged.
  - `test_dbt_has_exactly_the_seventeen_rules`: read `schema.yml`; the tests whose name starts with `gate_` have exactly the descriptions in `RULES.values()`, `len(RULES) == 17`, and none sets `severity`, `warn_if`, `error_if`, `where`, `limit` or `enabled`.
  - `test_soda_has_exactly_the_same_rules`: the names in the Soda contract are exactly `RULES.keys()`.
  - `test_both_tools_name_the_same_rules`, one case for each line below. Load the rows as a pull, build with `run_dbt(db, pull_id, select="+fixtures_under_test")`, then `run_soda(db, 39, 2025)`. Assert that Soda's checks equal the expected Soda names, and that the failing `gate_` tests in `last_build(...)` are the matching ones.

  | Case (changes to `_row()`)                                                                                      | Rules that object          |
  | --------------------------------------------------------------------------------------------------------------- | -------------------------- |
  | none; and unplayed: `NS` with no scores; and `AWD` 0–3 with 1–0 at half-time; and no status at all, with scores | none                       |
  | all rows with no id                                                                                             | not empty                  |
  | `goals_home=None`; `goals_away=None`, each for `FT`, `AET`, `PEN`                                               | finished has scores        |
  | `goals_home=1, halftime_home=2`; the same away                                                                  | half-time scores           |
  | the same id twice, with different scores                                                                        | no repeats                 |
  | `date`, `league_id`, `league_season`, `home_team_name`, `away_team_name` each `None`                            | its own "has" rule only    |
  | `league_id=140`; `league_season=2024`                                                                           | right league; right season |
  | `status_short="XX"`; `status_short="ft"`                                                                        | known status               |
  | each of the four goal columns at `-1`, the matching half-time or full-time value empty                          | its own goals rule         |
  | `league_id=140, status_short="XX", goals_away=-1, halftime_away=None`                                           | all three at once          |
  - `test_a_row_without_an_id_is_caught_in_the_table`: no download can break this rule, because staging drops such rows. Write one good row and one without an id straight into the table, then run `dbt test --select gate_has_id` through `gates._invoke_dbt`. It fails, and Soda names `No missing fixture_id`. Add `pull_id` to the columns that `_write_under_test` makes.
  - `test_a_build_without_a_pull_passes`: `run_dbt(db, None, select="+fixtures_under_test") == []` with the table empty.

- [ ] **Step 2: See them fail:** `uv run pytest tests/test_gate_rules.py -n auto`. Expected: the cases fail because dbt names no `gate_` test.
- [ ] **Step 3: Write the two generic tests and the 17 rules.** If a case differs between the tools, dbt's rule is wrong: mend the rule, never the case.
- [ ] **Step 4: Correct the tests that expect Soda alone to object.** In `tests/test_stages.py`, `test_finished_without_score_fails_soda_only` becomes `test_finished_without_score_fails_both`, asserting `{"soda", "dbt"}`. Run `uv run pytest tests/test_gate_rules.py tests/test_gates.py tests/test_stages.py tests/test_dbt_staging.py tests/test_dbt_marts.py tests/test_dbt_docs.py -n auto`. Expected: all pass. Then `make dbt-checks`.
- [ ] **Step 5: Commit** "Check all 17 fixture rules in dbt as well as Soda".

### Task A2: A failure says what happened in plain words

**Engineer:** backend-engineer.

**Files:** Modify `football/gates.py` (`run_dbt`). Test: `tests/test_gates.py`, `tests/test_gate_rules.py`.

**Interfaces:**

- Consumes: the `gate_` tests and their descriptions (A1).
- Produces: `run_dbt`'s signature doesn't change. `GateFailure.check` is now, for each dbt result:

| Result                                                 | `check`                                                                                                                  |
| ------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------ |
| A test (`resource_type == "test"`) that ran and failed | its description, or its name if it has none                                                                              |
| A test that crashed (status `error`)                   | `not checked: ` and the same                                                                                             |
| Anything else that failed or crashed                   | its name, as today                                                                                                       |
| Skipped, and nothing failed or crashed                 | `not checked: ` and the description or name, for tests only. If only other things were skipped, one `dbt error` as today |
| Skipped, and something else failed or crashed          | left out                                                                                                                 |

- [ ] **Step 1: Write the failing tests** in `tests/test_gates.py`, with made-up results (`SimpleNamespace`) through a patched `dbtRunner.invoke`, as `test_dbt_that_ran_nothing_is_a_failure` does: one test for each row of the table. Plus:
  - `test_a_crash_and_a_broken_rule_are_told_apart`: checks are `["Home goals can't be negative", "not checked: Every fixture has a date"]`.
  - `test_a_failing_table_never_shows_its_description`.
  - With the real project, `test_a_broken_table_names_no_rule`: give `run_dbt` a warehouse with no raw tables; no `check` is in `RULES.values()`, with or without "not checked".
  - In `test_gate_rules.py`, `test_both_tools_name_the_same_rules` now also asserts that `run_dbt`'s checks are `RULES[name]` for each Soda name.
- [ ] **Step 2: See them fail:** `uv run pytest tests/test_gates.py tests/test_gate_rules.py -n auto`. Expected: names such as `gate_home_goals` where the description should be.
- [ ] **Step 3: Implement,** then see them pass. Run `uv run pytest tests/test_serving.py tests/test_stages.py beara_bones/orchestration beara_bones/data/tests -n auto` too: the publish uses `run_dbt` as well.
- [ ] **Step 4: Commit** "Name a broken rule in plain words, and one that didn't run as not checked".

### Task A3: The public page says that the list is of checks

**Engineer:** frontend-engineer.

**Files:** Modify `beara_bones/data/templates/data/_how_runs.html`, and its stylesheet only if the label needs it. Test: `beara_bones/data/tests/test_how_it_works.py`.

- [ ] **Step 1: Write the failing test** `test_a_blocked_run_is_introduced_by_a_label`: a run blocked by `dbt: Home goals can't be negative` shows `Stopped by these checks:` once, before the list; a passed run doesn't show it. The apostrophe is escaped once in the page, not twice. No detail is on the page.
- [ ] **Step 2: See it fail,** then put `<p class="how-checks-label">Stopped by these checks:</p>` above `<ul class="how-checks">`. Run `uv run pytest beara_bones/data/tests/test_how_it_works.py -n auto`. Expected: pass.
- [ ] **Step 3: Look at it** at 375 and 1200 pixels wide, light and dark, with a run blocked by two rules, and run `make test-e2e`. The longest description must be readable on a phone by scrolling the table sideways, as today.
- [ ] **Step 4: Commit** "Say that a blocked run was stopped by these checks".

### Task A4: The decision, and the first release

**Engineer:** platform-engineer.

**Files:** Create `docs/adr/<next free number>-dbt-checks-every-rule.md`, `docs/releases/replace-soda/deployment-plan-1-beside-soda.md`, `docs/releases/replace-soda/stakeholder-summary.md`, `docs/releases/replace-soda/decisions.md`. Modify `docs/adr/README.md`, `docs/adr/0004-fail-closed-gates.md`, `docs/adr/0016-public-run-history.md`, `docs/pipeline.md`.

- [ ] **Step 1: Write the decision record.** It says: Soda Core 4 is under the Elastic License 2.0; both run until the gate below is met, then Soda goes; what we give up (a second tool, and the row counts in the owner's alert); the alternatives in the design; that the checks are level, not stronger; that a row without an id is dropped without a word before any rule sees it; and **that only an open-source dbt may be used: `dbt-core` 1.x, or `dbt-oss` for version 2, never the package named `dbt`.**
- [ ] **Step 2: Add a note at the very top of ADR-0004 and ADR-0016** that points to it. Nothing else in them changes. `docs/pipeline.md` says that for now both tools check the 17 rules.
- [ ] **Step 3: Write the deployment plan** from `docs/templates/deployment-plan.md`, with the gate below as steps that the owner can follow from a phone. Way back: revert the pull request.
- [ ] **Step 4: Run everything,** read the output, and commit "Record why the rules are moving to dbt". Push, then ask the owner to run `/release-check`.

## The gate between the two parts (the owner, on the Pi)

1. The day after the release, not between 23:30 and 00:30: `make rebuild-football CHECK_ONLY=1`. It changes nothing on the site. **Good:** the summary counts no failure, and no line starts with `soda:` or `dbt:`. Every stored season passed once under Soda, so any such line means that the tools disagree or that the data changed.
2. At least three nightly updates have run. On "How this works", no run is blocked by only one of the two tools.
3. Paste the summary into the conversation. It is saved in `docs/releases/replace-soda/evidence.md`.

**If a line names only one tool,** stop. Soda stays, and the difference becomes a new case in `test_both_tools_name_the_same_rules`.

---

# Part B: Soda goes (pull request 2)

### Task B1: The pipeline runs without Soda

**Engineer:** backend-engineer.

**Files:** Modify `football/gates.py`, `football/stages.py`, `football/__init__.py`, `Makefile`, `tests/test_gates.py`, `tests/test_gate_rules.py`, `tests/test_stages.py`, `beara_bones/data/tests/test_refused_download.py`. Create `football/check_pull.py`, `tests/test_check_pull.py`. Delete `football/soda/`.

**Interfaces:**

- Removes: `run_soda`, `_soda_failure`, `_detail`, `CONTRACT_PATH`, and `timings["soda"]`.
- Produces: `football.check_pull.main(argv: list[str]) -> int`, run as `python -m football.check_pull <pull id>`. Exit 0 if it passed, 1 if not, 2 for a pull id that isn't one.

- [ ] **Step 1: Write the failing tests.**
  - `tests/test_check_pull.py`, on a real warehouse. A good pull prints `Passed: all 17 rules` and returns 0. The 17 is the number of `gate_` tests that `last_build` says passed, never typed in. A bad one prints one failure to a line and returns 1. A pull that isn't in the data file returns 1 and prints `That pull isn't in the data file. Load it first.`, and never "Passed".
  - `tests/test_makefile.py`: `make check-pull PULL_ID=x` runs the module, without a `PULL_ID` it stops with an example, and there is no `soda-check`.
  - `tests/test_stages.py`: the timings are exactly `{"pull", "dlt", "dbt", "decide", "current"}`; nothing calls Soda.
- [ ] **Step 2: See them fail,** then implement and delete `football/soda/`.
- [ ] **Step 3: Turn each Soda test into a dbt one. Don't just delete it.** In `test_gate_rules.py` the cases stay and Soda's half goes; `RULES` stays as the list of old and new names. `decisions.md` gets a table: every removed `test_soda_*`, and the test that now covers it. In `test_stages.py` and `test_refused_download.py`, the made-up failures come from `run_dbt`, and each test keeps what it asserts. Keep "soda" wherever a test is about an **old** run.
- [ ] **Step 4: Run** `uv run pytest tests beara_bones/data/tests beara_bones/orchestration -n auto`. Expected: all pass. Commit "Take Soda out of the pipeline".

### Task B2: The pages describe what runs

**Engineer:** frontend-engineer.

**Files:** Modify `beara_bones/data/how_it_works.py`, `beara_bones/data/views.py` if the page's context is made there, `beara_bones/data/templates/data/how_it_works.html`, `beara_bones/home/templates/home/about.html`, `beara_bones/home/static/home/css/about.css`, `beara_bones/data/templates/admin/data/pipeline_control.html`, `beara_bones/data/pipeline_status.py` (comment only). Test: `test_how_it_works.py`, the home app's page tests.

**Exact words:**

- Step **Test**, tool `dbt`, timing `dbt`, linked to the new decision record: `The pull is cleaned into a fixtures table, then checked against 17 rules: no missing teams, no negative scores, the right league and season. If one fails, the pull stops here.` The step **Check** goes.
- `STEP_LABELS["soda"]` is `check (Soda)`. It and `STEP_ORDER`'s `soda` stay, for old runs.
- While any run shown, or the thirty-day count, mentions Soda: `Soda is a checking tool this site used until <month and year of this release>.`
- About, the flow: Soda's box goes, and dbt's says `cleans, checks and models`. About, the sentence: `Each run pulls fixtures from API-Football, stores the raw responses, then cleans, checks and models them with dbt before loading the results into Postgres for the football page.`
- Refresh page: `warehouse → dbt checks →`, and `check the latest passed raw pull with dbt, and load it only if every check passes.`

- [ ] **Step 1: Write the failing tests.** The steps have no "Soda" and no "Check". The number in the Test step equals the number of `gate_` tests in `schema.yml`. An old run blocked by Soda still says `soda: fixture_id must be unique` and `check (Soda) 2.2s`, with the line that explains Soda; a page with only new runs has no "Soda" anywhere. `test_a_blocked_run_names_the_gate_and_check` and the thirty-day count keep their "soda" cases. About and the refresh page don't contain "Soda" or "data contracts".
- [ ] **Step 2: See them fail,** then implement. In `about.css`, `repeat(6, 1fr)` becomes `repeat(5, 1fr)`.
- [ ] **Step 3: Look at all three pages** at 375 and 1200 pixels wide, light and dark: no gap in the About row. Run `make test-e2e` and `make lighthouse`.
- [ ] **Step 4: Commit** "Describe the checks without Soda, and keep old runs readable".

### Task B3: The packages and every other mention go

**Engineer:** platform-engineer.

**Files:** Modify `football/pyproject.toml`, `pyproject.toml`, `uv.lock`, `beara_bones/beara_bones/settings/base.py`, `.github/workflows/ci.yml`, `.github/dependabot.yml`, `beara_bones/orchestration/assets.py` and `runs.py`, `beara_bones/data/tasks.py`, `pipeline_service.py`, both management commands, `test_site_environment.py`, `test_run_command.py`, `Makefile`, `README.md`, `AGENTS.md`, `docs/pipeline.md`, `docs/deployment.md`.

- [ ] **Step 1: Write the failing test** `tests/test_gates.py::test_soda_is_gone`: no package in `uv.lock` has a name that starts with `soda`, and no `.py` file outside the tests contains `soda_core`.
- [ ] **Step 2: See it fail,** then run `uv remove --package football --optional pipeline soda-core soda-duckdb`. **Read the diff of `uv.lock`: packages may only go. None may change version.** If one does, stop and say so.
- [ ] **Step 3: Remove what was there for Soda:** the warning filter and mypy's `soda_core.*` in `pyproject.toml`; the `soda` logger, and `soda` in the tests about logging; `SODA_CORE_TELEMETRY_ENABLED` in CI; `soda_core` in `PIPELINE_ONLY`; the `duckdb` and `requests` limits in `dependabot.yml`, with their comment. Dagster's pulls become `kinds={"duckdb", "dbt"}` and "every dbt check".
- [ ] **Step 4: Correct the guides.** `git grep -i soda` may then find only: dated papers in `docs/superpowers/` and `docs/releases/`, decision records, the code and tests for old runs (B2), `RULES` in `test_gate_rules.py`, and this task's test. ADR-0020 and ADR-0024 get a one-line note.
- [ ] **Step 5: Run** `make coverage`, `make test-site`, `make typecheck`, `make dbt-checks`, `uv run pre-commit run --all-files`. Commit "Remove Soda's packages and settings".

### Task B4: Refuse a package that isn't open source

**Engineer:** platform-engineer.

**Files:** Create `scripts/licences.py`, `tests/test_licences.py`. Modify `Makefile` (`make licences`), `.github/workflows/ci.yml` (in the job `check`, after the install), `docs/development.md`, the new decision record.

**Interfaces:**

- Produces: `declared(metadata: email.message.Message) -> str | None`. The first of: `License-Expression`; the licence classifiers, joined with `AND` (the bare `OSI Approved` doesn't count); the first line of `License`. None if there is nothing.
- Produces: `is_open(licence: str | None) -> bool`. A name is open if it is in `OPEN`. `OR` needs one open side, `AND` needs all, and brackets work. Anything else, None included, isn't open.
- Produces: `problems() -> list[str]`, one line for each package that isn't open and isn't in `LOOKED_AT: dict[str, str]` (name to reason), and one for each `LOOKED_AT` entry that is no longer installed. It reads the installed Python packages and `package-lock.json`.

`OPEN` starts with what is declared today: `Apache-2.0`, `MIT`, `MIT-0`, `MIT-CMU`, `BSD-2-Clause`, `BSD-3-Clause`, `0BSD`, `ISC`, `PSF-2.0`, `MPL-2.0`, `LGPL-3.0-only`, `Unlicense`, `AFL-2.1`, `BlueOak-1.0.0`, and the older spellings found in `License` and in the classifiers. On 1 January 2027 only four of 192 Python packages needed a look: the two Soda ones (proprietary), our own `football` (MIT, as the repository), and `axe-playwright-python`, which declares nothing.

- [ ] **Step 1: Write the failing tests.** `is_open`: true for `MIT`, `MIT OR Proprietary`, `MPL-2.0 AND (Apache-2.0 OR MIT)`; false for `Proprietary`, `Elastic-2.0`, `BUSL-1.1`, `MIT AND Proprietary`, `""`, `None`. `declared`: one test for each source, in that order. `problems`: a made-up package declaring `Proprietary` gives one line with its name and licence; one in `LOOKED_AT` gives none; a stale entry gives a line.
- [ ] **Step 2: See them fail,** then implement with the standard library only.
- [ ] **Step 3: Read `axe-playwright-python`'s own licence file** and write what it says as its reason. If it isn't open source, stop and tell the owner.
- [ ] **Step 4: Prove it.** `make licences` passes here. On a scratch checkout of Part A's commit it must fail and name exactly `soda-core` and `soda-duckdb`. Save both outputs in `evidence.md`. Commit "Refuse a package that isn't open source".

It sees what packages declare about themselves, on Linux. It can't tell if a package declares wrongly, and it doesn't look at programs that aren't packages. The decision record says so.

### Task B5: The second release

**Engineer:** platform-engineer.

**Files:** Create `docs/releases/replace-soda/deployment-plan-2-without-soda.md`. Modify the decision record, `stakeholder-summary.md`, `decisions.md`, `evidence.md`.

- [ ] **Step 1: Check the gate.** `evidence.md` holds the owner's check-only summary and the three nights. If not, stop.
- [ ] **Step 2: Write the deployment plan.** After the release, run `make check-pull` on the newest pull, and the next morning look at "How this works": the run passed, and its steps have no "check". Way back: revert the pull request, and the next deploy installs Soda again.
- [ ] **Step 3: The summary for stakeholders claims only that the data checks are open source,** and that the checks are level, not stronger.
- [ ] **Step 4: Run everything again on the final version,** read the output, commit "Plan the release without Soda", push, and ask the owner to run `/release-check`.

---

## Where each criterion is proven

| Criterion                                     | Task                                                     |
| --------------------------------------------- | -------------------------------------------------------- |
| 1: each rule blocks and names itself          | A1, A2; kept in B1                                       |
| 2: good pulls pass                            | A1                                                       |
| 3: several rules at once                      | A1                                                       |
| 4: crash, skipped, missing table, empty table | A1, A2                                                   |
| 5: builds without a pull                      | A1, and the marts and docs tests                         |
| 6: old and new runs, no error details         | A3, B2                                                   |
| 7: both agree on the Pi                       | The gate. By hand, because only the Pi has the real data |
| 8: no Soda, and the licence check             | B3, B4                                                   |
| 9: a refused download is unchanged            | The no-lost-data tests, in A2 and B1                     |
| 10: the whole suite                           | A4, B5                                                   |
