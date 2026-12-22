# beara_bones: a review of the testing

_21 December 2026, revision 2. Read-only review of `main` (commit `bd8e5fe`). Nothing in the repo was changed except this file._

Revision 2 follows a verification pass and your answers (MariaDB replaced by Postgres, Garage replaced MinIO, legacy import finished). The first version contained errors. They are listed in section 1 so you can see exactly what changed. Every number below was measured by running something, unless section 8 says otherwise.

You asked three things: why `make coverage` takes more than 15 minutes on the Pi, whether test quality is falling as volume grows, and what it would take to have an elite suite with no dead weight.

Section 1 lists the corrections. Section 2 is the summary. Section 3 explains the runtime. Section 4 covers quality. Section 5 lists what to retire. Section 6 is the proposal. Section 7 lists the decisions still open. Section 8 says what I did not verify. The appendices hold the method and raw numbers.

---

## 1. Corrections to the first version

| # | First version said | What is true | Effect |
|---|---|---|---|
| 1 | Production may run the 28 dbt unit tests on every league-season load, about 2.8s each time | The per-league-season gate (`+fixtures_under_test`) runs **6** unit tests and 2 data tests, costing about 0.2 to 0.4s. The post-load build runs 0 unit tests. Only the **publish at the end of a run** runs all 28 (plus 44 data tests), once per run, costing about 2.6s for the unit tests | Moving unit tests to CI-only saves about **2.6s per run on this machine**, not per league-season. Decision 4 is reopened with the true figure (section 7) |
| 2 | About 50 to 60 dbt builds per suite | Measured: **93 dbt invocations** (74 in pytest, 19 in Django) | Phase 2 estimates rebuilt on real counts |
| 3 | `test_dbt_staging.py` builds the marts | It builds the **whole project** (no `select`). So do about 10 `test_gates.py` tests, although production's gate selects only `+fixtures_under_test`. These are the 20 whole-project builds | New, cheaper fix: use the production selection |
| 4 | `test_serving.py` builds per test | Its two big warehouses are already module-scoped fixtures. Its slow part is the Postgres database created per test plus the publish | Removed from the "rebuild per test" list |
| 5 | A single Playwright test is a 24 to 27s outlier, cause unknown | The **first** test of the class pays a one-time 22s seed and publish; the test itself is fast. Confirmed by running a different test alone: 22.6s | Not a slow test; a one-time cost, now explained |
| 6 | The 0.4s Django test cluster is probably password hashing (unmeasured) | Measured: 113 tests took 30.4s with Django's default hasher and 3.1s with `MD5PasswordHasher`. The full Django suite dropped from 165s to 129s | Confirmed; now a sized, easy win |
| 7 | Deleting the legacy import and `MINIO_*` fallbacks was a simple list | Both have edges: the `legacy_import` flag must stay (existing data uses it), the `minio` Python package must stay (it is the S3 client for Garage), and the Pi's own `.env` must be checked first. See section 5.1 | Scope corrected |

I also removed `test_tests_never_use_the_real_lock_file` from the retire list before the first commit, because it is a useful guard.

---

## 2. Summary

1. **The slowness is structural, not a symptom of bad assertions.** The suite takes about **7m20s on the machine I used** (4-core x86 sandbox); a 2x slower Pi plausibly explains your 15 minutes. **93 dbt invocations** account for roughly **412s of the 560s** in an instrumented run: 74 in pytest (328s of 374s) and 19 in Django (84s of 188s). Of those, 64 are heavy (whole project or full marts build, about 5.5s each) and 29 are light (about 1.5s each).
2. **`make coverage` fails every time.** After the full run it exits with code 1 (`No source for code: '/tmp/tmp….py'`), because dbt-duckdb writes each Python model to a temp file that coverage cannot report on. The `fail_under = 70` gate has not been checked since the Python dbt models arrived. Coverage is **94%** when the error is ignored.
3. **Your concern about quality is partly right.** The suite is large (657 tests across three runners, about 10,700 lines) and mostly sound. Four kinds of rot:
   - **Weak assertions** that line coverage cannot see. A mutation check on 11 modules found tests missing real logic changes in 9 (`elo` was clean; `batch_report` missed one boundary).
   - **Tests for finished work**: the MariaDB cutover, the legacy raw import, the `MINIO_*` environment fallbacks, and a deprecated command alias. You have confirmed the preconditions for most of these.
   - **Copy-pasted coverage**: the same lock-refusal test five times, `ensure_bucket` tested twice.
   - **Two fragile or tautological tests**: a wall-clock assertion that will flake on a Pi, and a tuple-literal test that only fails when someone edits the list.
4. **Two cheap, large wins:** a fast password hasher in the test settings (about 35s off the Django suite, measured) and using production's `+fixtures_under_test` selection in about 20 tests that build the whole project (about 4s each).
5. **There is no network guard.** While I broke `football/seasons.py` for the mutation check, tests tried to reach the real RapidAPI host five times.
6. **Pre-commit runs `make test-all` on every commit.** On the Pi that is many minutes per commit.
7. **The proposal** (section 6) is five phases you can stop after at any point. My estimate for Phases 1 to 2 is a drop from about 7m20s to about 3.5 to 4.5 minutes here. That is an estimate; I have not built it.

---

## 3. Why it takes so long

### 3.1 Measured runtimes

Machine: 4 cores, x86-64, Python 3.14.6, Postgres 16 local. The Pi was not available. **Run-to-run variation here was about 25%**, so read every figure as plus or minus a quarter.

| Suite | Tests | Runs measured | Notes |
|---|---|---|---|
| Django (`home data learning`) | 374 | 135s, 142s (coverage), 165s, 188s (instrumented) | 130s with a fast hasher |
| pytest (`tests/`) | 259 | 299s, 293s (coverage), 374s (instrumented) | |
| Playwright (`e2e`) | 24 (1 skipped) | 60s | not part of `make coverage` |
| **`make coverage` end to end** | 633 | **7m20s** | then exits 1 (section 3.5) |

Coverage adds almost nothing (`sys.monitoring` on Python 3.14), so it is not the cause.

### 3.2 Where the dbt time goes

I counted every `dbtRunner.invoke` call during one full run of each suite (instrumented, so slightly slower than a plain run):

| Suite | dbt invocations | Seconds in dbt | Share of run |
|---|---|---|---|
| pytest | 74 | 328s | 88% of 374s |
| Django | 19 | 84s | 45% of 188s |

By selection (this is what each test is building):

| Selection | pytest | Django | Source | Cost each |
|---|---|---|---|---|
| Marts (`+fixtures_current+ league_zones`) | 26 (157s) | 7 (40s) | `test_dbt_marts.py` 24 + `test_serving.py` 2 shared; Django publish tests | about 6s |
| **Whole project, no select** | **20 (113s)** | 0 | `test_dbt_staging.py` and `test_gates.py` | about 5.7s |
| `fixtures_current+ league_zones` (publish) | 3 (17s) | 8 (39s) | publish tests | about 5s |
| `+fixtures_under_test` (the production gate) | 15 (30s) | 1 (1.6s) | `test_stages.py` real-chain tests | about 2s |
| `fixtures_current fct_fixtures` (post-load) | 10 (10.5s) | 1 (0.4s) | `test_stages.py` | about 1s |
| `+fixtures_current` | 0 | 2 (2.7s) | `seed_demo_football` | about 1.4s |

The 20 whole-project builds are the finding that matters most. Production's gate builds `+fixtures_under_test` (about 1.5s). These tests build everything (about 5.7s), so they are slower than the production path **and** do not test it.

### 3.3 What one build is made of

Measured on the idle machine, marts selection, same warehouse (the machine was slower during this run than in my first measurements, which showed 4.5s for the full build):

| Build | Time |
|---|---|
| dlt load of one fixture page | 0.24s |
| `dbt parse` alone | 0.77s |
| Full build (models, data tests, unit tests) | 5.5 to 6.2s |
| Without unit tests | 3.2s |
| Without data tests | 4.6s |
| Models only | 2.3s |
| `+fixtures_under_test`, full | 1.5 to 1.6s |
| `+fixtures_under_test`, without unit tests | 1.2 to 1.8s (no measurable difference) |

So for the marts, **unit tests cost about 2.6s and data tests about 1.2s of a 5.5s build**. In the production gate, unit tests cost almost nothing.

What the production pipeline runs (from `dbt ls`):

| Step | Selection | Models | Data tests | Unit tests |
|---|---|---|---|---|
| Per-league-season gate | `+fixtures_under_test` | 2 (`stg_fixtures`, `fixtures_under_test`) plus sources | 2 | 6 |
| Post-load build | `fixtures_current fct_fixtures` | 2 | 3 | 0 |
| Publish, once per run | `fixtures_current+ league_zones` | 19 | 44 | 28 |

### 3.4 Other time sinks

- **Password hashing.** The settings define no `PASSWORD_HASHERS`, so tests use Django's default PBKDF2. Measured: 113 tests (`learning`, the login tests, `PipelineStatusApiTests`) took **30.4s with the default and 3.1s with `MD5PasswordHasher`**. The full Django suite went from 165s to 129s (about 35s, 21%), measured back to back.
- **Playwright.** The 24 tests take 60s. About 22s of that is a one-time seed and publish (`_seed_season` publishes the hand-made league-seasons through the real pipeline, once per class). It lands on whichever test runs first, which is alphabetically `test_a_season_switch_in_another_view_fetches_its_tables_once`. That test is not slow itself. The other 23 take 0.2 to 9s each.
- **Pre-commit.** `.pre-commit-config.yaml` has a local hook `test-all` that runs `make test-all`, with no `stages`, so it runs on every `git commit`. CI works around this with `SKIP=test-all`.
- **Log noise.** Expected 403 and 404 responses print full tracebacks, and INFO lines interleave with the progress dots.

### 3.5 `make coverage` fails at the end

```
uv run coverage report --omit='...'
No source for code: '/tmp/tmp0ct4laxc.py'
make: *** [Makefile:45: coverage] Error 1
```

The `.coverage` file has 30 `/tmp/tmp*.py` entries. dbt-duckdb writes each Python model (`int_elo_ratings.py`, `int_team_keys.py`) to a `tempfile.NamedTemporaryFile(suffix=".py")` and runs it. Coverage records the file, then cannot find the source when reporting.

Consequences:
- You wait 7+ minutes (15+ on the Pi) and get no report and a failing exit code.
- `fail_under = 70` has not been enforced since the Python models were added.
- The Python model code (`data_modelling/models/**/*.py`) is outside coverage `source`, so it is never measured.

Fix: `ignore_errors = true` under `[tool.coverage.report]`, or add `/tmp/*` to the report `--omit`. I got the figures in 4.1 by running the report with errors ignored and `/tmp/*` omitted.

---

## 4. Quality

### 4.1 Coverage is high, so volume has bought breadth

Line coverage is **94%** (4,554 statements, 283 missed). The weak spots are small:

| File | Coverage | Note |
|---|---|---|
| `data/management/commands/rebuild_football_from_minio.py` | 0% | deprecated three-line alias |
| `football/logging_config.py` | 0% | |
| `scripts/build_icon_sprite.py` | 59% | |
| `football/seasons.py` | 71% | |
| `football/ingest.py` | 77% | |
| `learning/views/uploads.py` | 79% | |

`football/testing.py` (test support) counts toward the 94% as if it were product code; it is 31 statements, so the effect is under one point.

### 4.2 Mutation check

I wrote a small mutator (comparison flips, arithmetic swaps, `and`/`or` swaps, `not`, constant changes, return-value removal) and ran each module's own tests against up to 70 random mutants, stopping at the first failing test. **Scores include harmless mutants** (log text, annotations and message strings survive by nature), so read them as a smell detector. I filtered obviously harmless survivors from the "real gaps" column.

| Module | Mutants | Killed | Score | Real gaps that survived |
|---|---|---|---|---|
| `football/elo.py` | 46 | 46 | 100% | none |
| `data/batch_report.py` | 36 | 32 | 88% | `verbosity >= 2` boundary |
| `football/raw_store.py` | 70 | 58 | 82% | `return "unchecked"` for a pull state; a `return False` branch |
| `football/retention.py` | 27 | 22 | 81% | `state != "passed"`; newest-pull tie-break order |
| `data/templatetags/pipeline_time.py` | 40 | 27 | 67% | every range boundary (`< 3600`, `< 86400`, `< 7 * 86400`, `< 10`, `< 60`); seconds rounding |
| `football/extract.py` | 70 | 47 | 67% | quota-warning thresholds |
| `learning/tree_utils.py` | 6 | 4 | 66% | `parent_id in by_id`; a `return set()` |
| `home/vitals.py` | 40 | 25 | 62% | the temperature-chart filter; the `0 < value < 150` range |
| `football/notify.py` | 52 | 31 | 59% | truncation arithmetic (`<= MAX_LENGTH`, the "N more lines" count, the packing sum); `not token or not chat_id` |
| `football/seasons.py` | 24 | 14 | 58% | |
| `learning/markdown_utils.py` | 40 | 14 | 35% | see caveat |

Caveats:
- For the Django modules I ran only the test classes I judged relevant. View tests may kill some `markdown_utils` survivors, so 35% is a lower bound.
- The sample is random with a fixed seed and capped, so each score is noisy.
- Mutation results cover 11 modules, not the whole codebase.

What is solid: notify proves the token is never logged, and Elo is pinned by frozen numbers. What is thin: **boundaries and arithmetic**. `test_long_text_truncated_under_limit` asserts `len(sent) <= MAX_LENGTH` plus the start and end of the text, so almost any truncation bug passes.

### 4.3 Isolation and hygiene

- **No network block.** During the `seasons.py` mutation run, `TestRunIngest` tests attempted five real connections to `api-football-v1.p.rapidapi.com` (the sandbox proxy refused them). If a key is present in `.env`, a changed code path could make real API calls from the suite.
- **Mock-only tests.** 25 tests assert only on mock calls. Many are fine, because the contract really is "prunes once after a successful run" or "never publishes in check-only mode". Some are not: the crest tests, `test_ensure_bucket_*`, and `test_delete_file_removes_remote_object` check that a `MagicMock` was called, not that anything worked.
- **Stage tests are monkeypatch-heavy.** `tests/test_stages.py` patches about 14 module attributes in one `Harness` and asserts on an ordered list of call strings. That order is a real contract (outcome before crests before `fixtures_current`), so I would keep these, but they break on internal refactors. The file also has real-chain tests, so both layers exist.
- **Temp dirs created at import time.** `override_settings(MEDIA_ROOT=tempfile.mkdtemp())` in decorators runs when the module is imported and is never cleaned up.
- **Parametrisation is under-used.** Five Django command test classes repeat `test_refuses_while_another_run_holds_the_lock`; two repeat `test_looks_up_the_lock_path_when_run` and `test_marks_runs_left_running_by_a_dead_run_as_failed`.
- **Fixed sleeps.** Three `wait_for_timeout` calls (100 to 300ms) in e2e. Minor.
- No shadowed test methods anywhere (checked with `ast` in every test file).

### 4.4 Layering overlap in the football data path

The same behaviour is checked at up to four levels:

1. dbt unit tests (28), which run in every build that selects their models.
2. `test_dbt_marts.py` and `test_dbt_staging.py` (35 pytest tests), each of which also re-runs those unit tests through its build.
3. Django `ServingPayloadTests` and golden-file tests (built once per class, which is good).
4. Playwright "golden values" tests.

Layers 3 and 4 test different boundaries (payload shape, rendering) and earn their place. The overlap worth trimming is between 1 and 2. I compared test names only, not assertions, so that trim needs its own pass.

### 4.5 What is genuinely good

- `test_notify.py`: behaviour-focused, covers secret leakage, every failure mode returns quietly.
- `test_elo.py`: frozen oracle numbers plus a seeded random multi-season comparison.
- Auth-boundary tests in `learning` (user B cannot read user A's document or raw file); the ones that assert only a status code are legitimate security checks.
- `NothingPublishedTests` and `PublishWhileReadingTests` test real concurrency and state behaviour.
- The e2e suite fails on any console error, which catches CSP violations. All 23 tests that run pass.
- `ServingPayloadTests` and the `test_serving.py` warehouses already share one build each.
- No assertion-free tests, no skipped or xfail tests in the unit suites (only the e2e opt-in skip), and no sleeps in test bodies (one test spawns a subprocess that sleeps to hold the lock).

---

## 5. What to retire or rewrite

I have not deleted anything. You confirmed that MariaDB is gone, Garage replaced MinIO and the legacy import finished. That makes section 5.1 deletable.

### 5.1 Delete now (preconditions confirmed by you)

**A. The MariaDB cutover**

| What | Where | Notes |
|---|---|---|
| `CutoverRoundTripTests` (1 test, 93 lines, 7.7s) | `home/tests.py` | uses `CUTOVER_EXCLUDES` |
| `DbCountsTests` (2 tests) | `home/tests.py` | |
| `db_counts` command and `home/db_counts.py` (`model_counts`, `CUTOVER_EXCLUDES`) | `home/` | only the cutover and its docs use them |
| the `CUTOVER_EXCLUDES, model_counts` import | `home/tests.py:33` | |
| docs: "Moving from MariaDB to Postgres (one-time)" and the two `db_counts` references | `docs/deployment.md` (from line 456; references at 537 and 594) | your call; "Removing MariaDB (later)" at line 742 is a separate to-do for you |

**B. The legacy raw import** (3 test places, 8 tests)

| What | Where |
|---|---|
| `football/legacy_import.py` (126 lines) | |
| `import_legacy_raw` command | `data/management/commands/` |
| `tests/test_legacy_import.py` (5 tests) | |
| `ImportLegacyRawCommandTests` (2 tests) | `data/tests.py:1736` |
| `test_import_prints_counts_not_every_pull` (1 test, inside `CommandSummaryOutputTests`) | `data/tests.py:1885` |
| docs: README line 158; `docs/deployment.md` around lines 400 and 408 | |

**Keep** the `legacy_import` flag itself (manifest in `extract.py`, the `pulls` column in `warehouse.py`, `stages.py` reading it, `data_modelling/models/sources.yml`, and the tests that assert it). Pulls that were imported earlier carry `legacy_import = true`; removing the field is a data-schema change, not a test cleanup.

**C. The `MINIO_*` environment fallbacks**

| What | Where |
|---|---|
| the `MINIO_*` to `S3_*` mapping and fallback helper, plus docstring | `football/object_store.py` (lines 20 to 24, 44 to 50, and the helper at 62) |
| `test_legacy_minio_names_still_work`, `test_s3_names_win_over_legacy` | `tests/test_football.py` |
| the seven `MINIO_*` names cleared in the `s3_env` fixture | `tests/test_football.py:409 to 415` |
| the three `MINIO_*` keys in `_NO_OBJECT_STORE` | `e2e/test_smoke.py:41 to 43` |
| the `.env.example` comment about old names | `.env.example:20` |

**Keep:** the `minio` Python package, the `Minio` type annotations and `FakeMinio`. The SDK speaks plain S3 and is the client Garage uses (`pyproject.toml` pins it). Renaming `FakeMinio` to something neutral is optional.

**Before C, a safety check:** the fallback exists so an old `.env` keeps working, and it logs a deprecation warning. If the Pi's `.env` still uses any `MINIO_*` name, removing the fallback would break production. `docs/deployment.md` already documents `S3_*`, but I cannot see the Pi.

**D. The deprecated alias** `rebuild_football_from_minio` (0% covered). Nothing in the repo calls it (I searched code, Makefile, docs and README). Only the Pi's crontab or systemd units could. I cannot see them.

### 5.2 Delete or merge now (no precondition)

| Test | Why |
|---|---|
| `TestIngest.test_ensure_bucket_*` vs `TestObjectStore.test_ensure_bucket_*` | same behaviour tested twice, both with `MagicMock` |
| `test_get_client_returns_s3_client`, `test_real_client_construction` | assert only `is not None` |
| `test_serving_marts_are_in_publish_order` | asserts a literal tuple's first four elements and its length of 12; fails only when someone edits the list, and does not check that the order is correct |
| `test_every_serving_mart_has_enforced_contract` | dbt fails the build if a contract is broken; keep the "every column has a `data_type`" check, but run it from `dbt parse` |
| `test_module_has_no_django` | a structural assertion about imports; a lint rule says it better |

### 5.3 Needs a decision from you

| Test | Question |
|---|---|
| `FixtureMigrationTests` (migrates the shared test database back to 0008 and forward) | Is migration 0009 (which drops `data_fixture`) already applied on the Pi? If yes, this guards only reversibility of a finished step and mutates the shared schema inside a test |

### 5.4 Rewrite rather than delete

| Test | Problem | Fix |
|---|---|---|
| `test_elo_model_builds_twenty_thousand_points_in_seconds` | asserts `< 5` wall-clock seconds; flaky on a loaded Pi | assert the bulk-build code path, not time |
| `test_matches_legacy_elo_*`, `test_short_names_match_python` | names refer to deleted code ("legacy", "python") | keep the frozen numbers, rename for what they pin |
| `test_long_text_truncated_under_limit` (notify) | too loose | assert exact output for small limits |
| pipeline-time tests | no boundary values | parametrise on both sides of each threshold |
| five copies of the lock-refusal test | copy-paste | one parametrised contract over the commands |
| crest and bucket tests that assert only a mock call | verify wiring, not behaviour | use the existing `FakeMinio` and assert the object exists afterwards |

---

## 6. Proposal

Each phase stands alone; stop after any of them. Times are estimates for the sandbox. The Pi scales roughly 2x.

### Phase 1: make `make coverage` work (about 15 minutes)
- Add `ignore_errors = true` under `[tool.coverage.report]` in `pyproject.toml`, or omit `/tmp/*`.
- Decide whether to add the Python dbt models to coverage `source` (needs a check against the temp-file behaviour).
- Verify: `make coverage` exits 0 and `fail_under` is actually enforced.

### Phase 2: cut the dbt and hashing cost (about one day)

| # | Change | Measured basis | Estimated saving (pytest/Django, sandbox) |
|---|---|---|---|
| 1 | The 20 whole-project builds in `test_dbt_staging.py` and `test_gates.py` use `+fixtures_under_test` or `+fixtures_current`, as production does. Keep one full-project build | 5.7s now, about 1.5s on production's selection | pytest about 80s |
| 2 | Marts fixtures in `test_dbt_marts.py` become a few shared module-scoped builds (distinct league ids; a separate one for the empty cases), built models-only (no unit or data tests) | 24 builds at about 6s now; models-only is 2.3s | pytest about 120s |
| 3 | One test runs the full `dbt build` (models, data tests, unit tests); CI runs it, so those tests still run on every change | | |
| 4 | Manifest tests (contract, exposure) use `dbt parse` | 0.8s vs 5.5s, twice | pytest about 10s |
| 5 | `MD5PasswordHasher` in the test settings | 165s to 129s measured | Django about 35s |
| 6 | Django tests that build the marts (15 builds) share a build or use the models-only helper | about 6s each | Django about 30s, to be confirmed |
| 7 | Production runs dbt without unit tests (see decision 4) | about 2.6s per publish | Pi, per run |

Estimate: pytest from about 300s to about 140s, Django from about 135s to about 75 to 100s, so **about 7m20s to about 3.5 to 4.5 minutes here**. This is derived from the counts above, not from a built change.

### Phase 3: retire and rewrite (about half a day)
- Sections 5.1, 5.2 and 5.4 now; 5.3 once you decide.
- Replace the five lock-refusal copies with one parametrised contract.
- Result: roughly 25 to 35 fewer tests, with each deletion checked against coverage and the mutation results so no behaviour goes unprotected.
- Delete the legacy and MinIO items in separate commits (they touch production code), so each is easy to revert.

### Phase 4: strengthen the weak tests (about one day)
- `notify`: exact truncation outputs and the `token` and `chat_id` combinations.
- `pipeline_time`: boundary parametrisation.
- `retention`, `raw_store`, `extract`, `vitals`, `markdown_utils`: one test per survivor in section 4.2.
- A socket guard in `conftest.py` and the Django runner so tests cannot reach the network.
- Quiet expected request logs (`logging.disable` in the runner, `assertLogs` where the log is the point).

### Phase 5: guardrails so it does not drift back (about half a day)
- **Tiers.** Mark the dbt-integration tests `slow`. Pre-commit runs the fast set; `make check` and CI run everything.
- **Parallelism.** `pytest-xdist` for `tests/` (tmp paths and database names are unique per test; the lock file is per test) and `manage.py test --parallel`. Both need trying on the Pi's real memory first.
- **Mutation testing on a schedule.** Monthly, on the pure `football/` modules, so new tests must catch something.
- **Test-quality rules** in CLAUDE.md or CONTRIBUTING: no wall-clock assertions, no mock-only tests when a fake exists, parametrise boundaries, and a removed feature takes its tests with it.
- **A per-test time budget.** Warn in CI above 2s unless marked `slow`.

### What I would not do
- Do not chase a coverage number. At 94% more coverage is not the problem.
- Do not delete the dbt unit tests. They are the fast, precise layer in the data path. The point is to run them once in CI, not 90 times.
- Do not mock dbt or Soda in the pipeline tests. The real-chain tests are a feature of this repo.
- Do not remove the e2e suite. It is cheap for what it covers.

---

## 7. Decisions still open

Answered by you: MariaDB is gone (section 5.1 A), Garage replaced MinIO (5.1 C), the legacy import is finished (5.1 B).

1. **Is the Pi's `.env` fully on `S3_*` names?** Required before removing the `MINIO_*` fallback (5.1 C). A quick check: `grep MINIO_ .env` on the Pi.
2. **Does anything on the Pi call `rebuild_football_from_minio`?** For example `grep -r rebuild_football_from_minio /etc/systemd /etc/cron* ; crontab -l`. If nothing does, delete the alias.
3. **Is migration 0009 applied on the Pi?** Decides `FixtureMigrationTests` (5.3).
4. **Should dbt unit tests run in production?** You agreed to CI-only, based on my first version, which overstated the saving. With the corrected numbers: the per-league-season gate runs only 6 unit tests (about 0.2 to 0.4s, not measurable), and the publish runs all 28 once per run (about 2.6s here, so roughly 5s on the Pi). The principle (unit tests check the code, not the data) still holds, and CI would still run them before deploy. But the saving is small, and removing them changes production behaviour, so please reconfirm. My recommendation: do it, but as a separate small change after Phase 2, since Phase 2 gets its savings without it.
5. **Pre-commit policy.** CI-only unit tests is a separate matter from the commit hook, which runs the whole suite. My recommendation: fast tests on commit, full suite on push and CI. Your call.
6. **Docs.** Do you want me to trim the MariaDB cutover and legacy import sections in `docs/deployment.md` and README, or leave docs to you?
7. **Phase order.** I would do 1, 2, 3, then 4 and 5. Say if you want a different order or a subset.

---

## 8. What I did not verify

- **Everything was measured on a sandbox, not the Pi.** The 2x factor is inferred from your 15 minutes against my 7m20s. Memory or I/O pressure on the Pi could change the shape. CI uses Postgres 17; I used 16.
- **Run-to-run variation is about 25%.** The Phase 2 savings are derived from per-build costs and counts, not from a working change.
- **Whether the Pi's `.env`, crontab or systemd units reference `MINIO_*` or the old alias.** I can only see the repository.
- **Whether migration 0009 is applied on the Pi.**
- **Mutation results** cover 11 modules, 6 to 70 mutants each, several judged against only part of the relevant tests. Most of the Django app (views, models, admin, forms, storage) and the dbt unit-test YAML were not mutated.
- **I read test code selectively.** I scanned all test files with scripts (assertion counts, mock-only tests, shadowed names, identical bodies) and read perhaps a third of the code by hand. `learning` and `home` got the lightest manual read. A line-by-line audit would find more.
- **Overlap between dbt unit tests and `test_dbt_marts.py`** (4.4) is a comparison of test names, not of assertions.
- **How each of the 20 whole-project builds splits between `test_dbt_staging.py` and `test_gates.py`.** I confirmed those are the only two files that call `run_dbt` without a select, but did not attribute each call.
- **No git-history analysis** of "growth versus quality": I looked at what exists, not how it got there.

---

## Appendix A: method

- Environment: `uv sync`, then a local Postgres 16 cluster with a `beara` superuser, matching `tests/conftest.py`.
- Runtimes: `uv run pytest tests/ -q --durations=40`; `manage.py test home data learning --durations=40 --timing`; the full `make coverage`; `manage.py test e2e` with `E2E=1` and a Chromium path override, because the preinstalled browser build did not match the Playwright version in `uv.lock`.
- dbt invocation counts: a `sitecustomize` shim that wraps `dbtRunner.invoke` and writes the selection and duration of every call. Run once over each full suite.
- dbt build costs: a script that loads one fixture and times `dbt build` with and without `--exclude-resource-type unit_test` and `test`, and `dbt parse`.
- Production selections: `dbt ls --select <selection> --output json --output-keys resource_type`.
- Hasher: the same Django test labels under the default settings and under a settings module that sets `PASSWORD_HASHERS` to `MD5PasswordHasher`.
- Mutation: a 100-line script (comparison, arithmetic, boolean, `not`, constant and return mutations; it restores each file afterwards; `git status` was clean after every run).
- Static scans: Python `ast` over all test files.

## Appendix B: test inventory

| Suite | Runner | Tests | Lines |
|---|---|---|---|
| `tests/` (football pipeline, dbt, Soda) | pytest | 259 | about 3,800 |
| `beara_bones/data/tests.py` | Django | 188 | 2,879 |
| `beara_bones/home/tests.py` | Django | 86 | 1,206 |
| `beara_bones/learning/tests.py` | Django | 100 | 1,863 |
| `beara_bones/e2e/` | Django + Playwright | 24 | about 960 |
| dbt unit tests | dbt | 28 | 917 (YAML) |

Mock density (patch or Mock mentions): `data/tests.py` 196, `test_stages.py` 82, `learning/tests.py` 77, `test_football.py` 51, `home/tests.py` 43. These are counts, not defects.

## Appendix C: slowest pytest tests (first measured run)

| Seconds | Test |
|---|---|
| 15.5 | `test_gates::test_dbt_runs_twice_in_one_process` |
| 10.7 | `test_gates::test_dbt_restores_the_environment` |
| 10.5 | `test_dbt_marts::test_short_names_match_python` (first build in the process, cold) |
| 9.2 | `test_serving::test_publish_is_repeatable` |
| 6.4 | `test_stages::test_failed_api_pull_never_becomes_latest_passed` |
| 5.9 | `test_serving::test_publish_creates_tables_and_log` (setup) |
| 5.0 to 5.9 | the other 34 of the 40 listed, nearly all from `test_dbt_marts`, `test_dbt_staging`, `test_gates`, `test_serving` and `test_stages` |

The 40 listed tests (all at least 5.0s) total about 235s of that run's 299s.
