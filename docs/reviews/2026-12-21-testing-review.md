# beara_bones: a review of the testing

_21 December 2026. Read-only review of `main` (commit `bd8e5fe`). Nothing in the repo was changed except this file. Nothing is committed._

You asked three things: why `make coverage` takes more than 15 minutes on the Pi, whether test quality is falling as volume grows, and what it would take to have an elite suite with no dead weight. This report answers each with measurements, then proposes a plan to review before anything is changed.

Section 1 is the summary. Section 2 explains the runtime. Section 3 covers quality. Section 4 lists what to retire. Section 5 is the proposal. Section 6 lists decisions I need from you. Section 7 says what I did not verify. The appendix has the method and raw numbers.

---

## 1. Summary

1. **The slowness is structural, not a symptom of bad tests.** The suite runs about **7m20s on the machine I used** (a 4-core x86 sandbox), and a 2x slower Pi plausibly explains your 15 minutes. About **235s of the 299s pytest run** is the 40 slowest tests, nearly all of which run a **complete `dbt build` of the whole project** from scratch. The same 28 dbt unit tests and the dbt data tests re-run inside every one of those builds.
2. **`make coverage` fails every time.** After the full run it exits with code 1 (`No source for code: '/tmp/tmp….py'`), because dbt-duckdb writes each Python model to a temp file that coverage then cannot report on. The `fail_under = 70` gate has not been evaluated since the Python dbt models arrived. Coverage is **94%** when the error is ignored.
3. **Your concern about quality is partly right.** The suite is large (657 tests across three runners, about 10,700 lines) and mostly sound. But I found four kinds of rot:
   - **Weak assertions** that line coverage cannot see. A mutation check on 11 modules found tests missing real logic changes in 9 of them (`elo` was clean and `batch_report` missed one boundary). Examples: truncation arithmetic, time-formatting boundaries and retention tie-breaks.
   - **Tests for finished or one-off work**: the MariaDB-to-Postgres cutover, a back-migration, the legacy raw import, and a deprecated command alias.
   - **Copy-pasted coverage**: the same lock-refusal test is written five times, and `ensure_bucket` is tested twice.
   - **Two tests that are fragile or tautological.** A wall-clock performance assertion would be flaky on a Pi. A tuple-literal test only fails when someone edits the list.
4. **There is no network guard.** While I was breaking `football/seasons.py` for the mutation check, tests tried to reach the real RapidAPI host five times. Only mocks stand between the tests and the live API.
5. **Pre-commit runs `make test-all` on every commit** (the hook has no stage restriction). On the Pi that is minutes per commit.
6. **The proposal** (section 5) is five phases. Phase 1 is a one-line coverage fix. Phase 2 cuts the dbt cost, with an estimated drop from about 7 minutes to about 4 on this machine. Phases 3 to 5 retire dead tests, strengthen weak ones, and add guardrails so quality does not drift again.

---

## 2. Why it takes so long

### 2.1 Measured runtimes

Machine: 4 cores, x86-64, Python 3.14.6, Postgres 16 running locally. One run each. The Pi will be slower; I have not run anything on it.

| Phase | Tests | Time | Notes |
|---|---|---|---|
| Django (`home data learning`) | 374 | 135s | 142s under coverage |
| pytest (`tests/`) | 259 | 299s | 293s under coverage |
| Playwright (`e2e`) | 24 (1 skipped) | 60s | not part of `make coverage` |
| **`make coverage` end to end** | 633 | **7m20s** | then exits 1 (see 2.4) |

Coverage adds almost nothing (`sys.monitoring` on 3.14), so it is not the cause. The pytest run is the biggest piece, at about two thirds of the total.

### 2.2 What the slow tests are doing

The 40 slowest pytest tests all take at least 5.0s and together take about **235s of 299s**. They are almost all calls to `build_marts`, `run_dbt`, or `publish_pages`. Each one:

1. creates a new temp directory and a new DuckDB warehouse,
2. loads one fixture page with dlt (0.24s, cheap),
3. runs `dbt build` over the full marts DAG (about 93 nodes: models, data tests, unit tests, seeds, two Python models),
4. then asserts on a handful of rows.

A profile of one `build_marts` call, measured on the idle machine:

| Step | Time |
|---|---|
| dlt load of the fixture page | 0.24s |
| `dbt parse` alone | 0.77s |
| `dbt build`, models only (no unit or data tests) | 1.72s |
| `dbt build`, everything (what tests run today) | 3.8 to 4.5s |
| Whole `build_marts` call | 4.6s |

So **about 2.8s of every 4.5s build is the dbt unit tests and data tests**. They verify the dbt code, not the fixture a given test built, and they re-run about 50 to 60 times per suite (my estimate: 40 tests at 5s or more, plus smaller callers in `test_serving`, `test_stages`, and the Django suite).

Specific waste:

| Where | What | Cost |
|---|---|---|
| `tests/test_dbt_marts.py` (25 tests) | each builds the marts again. Most use distinct league ids (39, 995 to 999), so one combined build could serve them | about 5s x 25 |
| `test_every_serving_mart_has_enforced_contract`, `test_exposure_depends_on_every_serving_mart` | build the whole project only to read `manifest.json` | 5s each; `dbt parse` is 0.8s |
| `tests/test_dbt_staging.py` (9 tests) | each does a full marts build to test only the `fixtures_current` selection | about 5s x 9 |
| `tests/test_gates.py` | `test_dbt_runs_twice_in_one_process` (15s), `test_dbt_restores_the_environment` (11s) | these may be legitimately two or three builds each; worth keeping as a pair |
| `tests/test_serving.py` | `pg_conninfo` creates and drops a Postgres database per test, plus `publish_pages` | 5 to 9s each |
| Django `seed_demo_football`, `publish_marts`, `PublishWhileReadingTests` | real dbt builds inside Django tests | 12s, 9s, 7s |

**dbt unit tests may also be running in production.** The same `run_dbt` is used by the pipeline, so each league-season load may be paying about 2.8s for 28 unit tests on fixed inputs that cannot change between runs. I measured this only for the marts selection used by the tests. I have not checked what `+fixtures_under_test` and `POST_LOAD_SELECT` run in production. If they include unit tests, they belong in CI, not on the Pi.

### 2.3 Other time sinks

- **Django password hashing.** About 40 Django tests take 0.4s each (login, search, invite, isolation). The settings define no `PASSWORD_HASHERS`, so the tests use Django's default PBKDF2, which is slow by design. That is consistent with the 0.4s pattern, but I did not measure it.
- **Playwright outlier.** `test_a_season_switch_in_another_view_fetches_its_tables_once` takes **24 to 27s** on its own; the other 23 e2e tests take 0.2 to 9s. I did not find out why. A server-side payload build on the first request for league 39 is my guess, nothing more. It is half of the e2e runtime.
- **Pre-commit.** `.pre-commit-config.yaml` has a local hook `test-all` running `make test-all` with no `stages`, so it runs on every `git commit`. CI works around this with `SKIP=test-all`.
- **Log noise.** Expected 403 and 404 responses print full tracebacks, and INFO log lines interleave with the progress dots. It adds nothing to runtime, but a real failure is easy to miss in the output.

### 2.4 `make coverage` fails at the end

```
uv run coverage report --omit='...'
No source for code: '/tmp/tmp0ct4laxc.py'
make: *** [Makefile:45: coverage] Error 1
```

The `.coverage` file contains 30 `/tmp/tmp*.py` entries. They come from dbt-duckdb, which writes each Python model (`int_elo_ratings.py`, `int_team_keys.py`) to a `tempfile.NamedTemporaryFile(suffix=".py")` and runs it. Coverage records those files, then cannot find the source when reporting.

Consequences:
- You wait 7+ minutes (15+ on the Pi) and get no report and a failing exit code.
- `fail_under = 70` in `pyproject.toml` has not been enforced since the Python models were added.
- The Python model code itself (`data_modelling/models/**/*.py`) is outside coverage `source`, so it is never measured.

Fix: `ignore_errors = true` under `[tool.coverage.report]`, or add `/tmp/*` to the report `--omit`. I ran the report with errors ignored and `/tmp/*` omitted to get the figures in 3.1.

---

## 3. Quality

### 3.1 Coverage is high, so volume has bought breadth

Line coverage is **94%** (4,554 statements, 283 missed). The weak spots are small:

| File | Coverage | Note |
|---|---|---|
| `beara_bones/data/management/commands/rebuild_football_from_minio.py` | 0% | deprecated three-line alias |
| `football/logging_config.py` | 0% | |
| `scripts/build_icon_sprite.py` | 59% | |
| `football/seasons.py` | 71% | |
| `learning/views/uploads.py` | 79% | |
| `football/ingest.py` | 77% | |

`football/testing.py` (test support) counts toward the 94% as if it were product code; it is 31 statements, so the effect is under 1 point.

Coverage cannot tell you whether the tests would notice a bug, so I checked that directly.

### 3.2 Mutation check

I wrote a small mutator (comparison flips, arithmetic swaps, `and`/`or` swaps, constant changes, return-value removal) and ran each module's own tests against up to 70 random mutants, failing fast on the first test failure. **The scores include harmless mutants** (changes to log text, type annotations and message strings survive by nature), so read them as a smell detector, not a grade. I removed obviously harmless survivors when listing what matters.

| Module | Mutants | Killed | Score | Real gaps that survived |
|---|---|---|---|---|
| `football/elo.py` | 46 | 46 | 100% | none |
| `data/batch_report.py` | 36 | 32 | 88% | `verbosity >= 2` boundary |
| `football/raw_store.py` | 70 | 58 | 82% | `return "unchecked"` for a pull state; a `return False` branch |
| `football/retention.py` | 27 | 22 | 81% | `state != "passed"` check; newest-pull tie-break order |
| `data/templatetags/pipeline_time.py` | 40 | 27 | 67% | every boundary (`< 3600`, `< 86400`, `< 7 * 86400`, `< 10`, `< 60`); seconds rounding |
| `football/extract.py` | 70 | 47 | 67% | the quota-warning thresholds (`remaining is None and limit is None`; `remaining / limit < LOW_QUOTA_FRACTION`) |
| `home/vitals.py` | 40 | 25 | 62% | the temperature-chart filter; the `0 < value < 150` sanity range |
| `football/notify.py` | 52 | 31 | 59% | truncation arithmetic: `<= MAX_LENGTH`, the "N more lines" count, the `used + cost + len(footer)` packing; `not token or not chat_id` |
| `football/seasons.py` | 24 | 14 | 58% | |
| `learning/markdown_utils.py` | 40 | 14 | 35% | see caveat below |
| `learning/tree_utils.py` | 6 | 4 | 66% | `parent_id in by_id`; a `return set()` |

Caveats:
- For the Django modules I ran only the test classes I judged relevant, not the whole suite. Other classes (view tests) may kill some of the `markdown_utils` survivors, so 35% is a lower bound.
- The sample is random with a fixed seed and capped, so each score has real noise.

What is solid: the notify tests prove the token is never logged (a real, valuable invariant) and the Elo module is pinned by frozen numbers. What is thin: **boundaries and arithmetic**. `test_long_text_truncated_under_limit` asserts `len(sent) <= MAX_LENGTH` and the start and end of the text, so almost any truncation bug passes. The time-ago formatter's tests exercise values but not the edges between the ranges.

### 3.3 Test isolation and hygiene

- **No network block.** During the `seasons.py` mutation run, `TestRunIngest` tests attempted five real connections to `api-football-v1.p.rapidapi.com` (the sandbox proxy refused them). If an API key is present in `.env`, a mutated or changed code path could make real API calls from the test suite. A socket guard in `conftest.py` and the Django runner would close this.
- **Mock-only tests.** 25 tests assert only on mock calls (`assert_called*`). Many are fine, because the contract really is "prunes once after a successful run" or "never publishes in check-only mode". Some are not: the crest tests (`test_ensure_crest_downloads_and_uploads_when_missing`), `test_ensure_bucket_*`, and `test_delete_file_removes_remote_object` check that a MagicMock was called, not that anything worked.
- **Stage tests are heavy on monkeypatch.** `tests/test_stages.py` patches about 14 module attributes in one `Harness` and asserts on an ordered list of call strings. That ordering is a real contract (the outcome is written before crests and before `fixtures_current`), so I would keep these, but they break on any refactor of `stages.py` internals. The file also has real-dbt tests, so the unit and integration layers are both present.
- **Time and temp-dir hygiene.** `override_settings(MEDIA_ROOT=tempfile.mkdtemp())` in decorators runs at import time, so temp directories are created whenever the test module is imported and never cleaned up. Wall-clock use is limited (7 `timezone.now`/`datetime.now` calls) and the season tests use explicit dates, which is good. Three fixed `wait_for_timeout` calls (100 to 300ms) exist in e2e.
- **Parametrisation is under-used.** Five Django command test classes each repeat `test_refuses_while_another_run_holds_the_lock`; two repeat `test_looks_up_the_lock_path_when_run` and `test_marks_runs_left_running_by_a_dead_run_as_failed`. There are no shadowed test methods (I checked every file), which is good.

### 3.4 Layering overlap in the football data path

The same behaviour is checked at up to four levels:

1. dbt unit tests (28, in `unit_tests.yml`), which run on every `dbt build`.
2. `tests/test_dbt_marts.py` and `test_dbt_staging.py` (35 pytest tests), each re-running those same unit tests as part of its build.
3. Django `ServingPayloadTests` and golden-file tests, which build marts again and compare JSON.
4. Playwright "golden values" tests, which check the same numbers in the browser.

Layers 3 and 4 add value because they test different boundaries (payload shape, rendering). The overlap I would trim is between 1 and 2: a pytest marts test that asserts what a dbt unit test already asserts. I did not compare them test by test, so that trim needs a pass of its own.

### 3.5 What is genuinely good

- `test_notify.py`: behaviour-focused, covers secret leakage, and every failure mode returns quietly.
- `test_elo.py`: frozen oracle numbers plus a seeded random multi-season comparison.
- Auth boundary tests in `learning` (user B cannot read user A's document or raw file). The "weak-looking" ones that assert only a status code are legitimate security checks.
- `NothingPublishedTests`, `PublishWhileReadingTests`: they test real concurrency and state-machine behaviour.
- The e2e suite fails on any console error, which catches CSP violations. All 23 run tests pass, and 60s is cheap for what it covers.
- No empty assertions, no skipped or xfail tests in the unit suites (only the e2e opt-in skip), no shadowed tests, and no sleeps in test bodies (one test spawns a subprocess that sleeps to hold the lock).

---

## 4. What to retire or rewrite

I would not delete anything without your say-so. Candidates, grouped by confidence:

### 4.1 Delete after a condition is met

| Test | Why | Cost | Condition |
|---|---|---|---|
| `home.tests.CutoverRoundTripTests` (93-line test) | proves the one-time `dumpdata`/`loaddata` move from MariaDB; `docs/deployment.md` calls it "done once" | 7.7s | the live cutover has happened |
| `home.tests.DbCountsTests` and `db_counts` command | exists to compare counts for the cutover | under 0.5s | same |
| `data.tests.FixtureMigrationTests` (migrates the shared test DB back to 0008 and forward) | guards one already-applied migration, and it mutates the shared schema inside a test | small, but risky | migration 0009 is deployed |
| `tests/test_legacy_import.py`, `ImportLegacyRawCommandTests`, `import_legacy_raw` | a one-off import of legacy raw files | small | the import has been run on the Pi |
| `rebuild_football_from_minio` alias (0% covered) | "kept so existing cron jobs keep working" | none | cron jobs updated |

### 4.2 Delete or merge now

| Test | Why |
|---|---|
| `TestIngest.test_ensure_bucket_*` vs `TestObjectStore.test_ensure_bucket_*` | the same behaviour tested twice, both with `MagicMock` |
| `test_get_client_returns_s3_client`, `test_real_client_construction` | assert only `is not None` |
| `test_serving_marts_are_in_publish_order` | asserts a literal tuple's first four elements and its length of 12; fails only when someone edits the list, and does not check the order is *correct* |
| `test_every_serving_mart_has_enforced_contract` | dbt already fails the build if a contract is broken; keep the "every serving mart has a `data_type` per column" check but run it from `dbt parse` |
| `test_module_has_no_django` | a structural assertion about imports; a lint rule (or an import-linter contract) says it better |

### 4.3 Rewrite rather than delete

| Test | Problem | Fix |
|---|---|---|
| `test_elo_model_builds_twenty_thousand_points_in_seconds` | asserts `< 5` wall-clock seconds, which is a flake risk on a Pi under load | count statements issued or assert a bulk-build code path instead of timing |
| `test_matches_legacy_elo_*`, `test_short_names_match_python` | names refer to deleted code ("legacy", "python") | keep the frozen numbers and rename for what they pin |
| `test_long_text_truncated_under_limit` (notify) | too loose, see 3.2 | assert exact output for small `MAX_LENGTH` cases |
| pipeline-time tests | no boundary values | parametrise on both sides of every threshold |
| Five copies of the lock-refusal test | copy-paste | one mixin or parametrised contract over the commands |
| Crest and bucket tests that only assert a mock call | verify wiring, not behaviour | use the existing `FakeMinio` (in `tests/fakes.py`) and assert the object really exists afterwards |

---

## 5. Proposal

Each phase is separate: you can stop after any of them. Times are estimates on the machine I used; the Pi will scale roughly 2x.

### Phase 1: make `make coverage` work (about 15 minutes of work)
- Add `ignore_errors = true` under `[tool.coverage.report]` in `pyproject.toml`, or omit `/tmp/*`.
- Add the Python dbt models to coverage `source` if you want them measured (needs checking against the temp-file trick).
- Verify: `make coverage` exits 0 and `fail_under` is actually enforced.

### Phase 2: cut the dbt cost (about half a day)
1. Add a fixture-build helper that runs the marts with `--exclude resource_type:unit_test resource_type:test`. Models-only builds are 1.7s instead of 4.5s. The gate path (`run_dbt` as production calls it) stays unchanged and stays covered by `test_gates.py`.
2. Add **one** test that runs `dbt build` with everything on (models, data tests, unit tests). That is where the 28 unit tests and the data tests run once, not 50 times.
3. Turn the marts tests into module-scoped fixtures: one combined build for the tests that use distinct league ids, and a separate empty-warehouse build for the "no games" cases.
4. Make the manifest tests use `dbt parse` (0.8s).
5. Group `test_dbt_staging.py` tests so they share a warehouse where the data allows it.
6. **Check what production runs.** If `+fixtures_under_test` includes the unit tests, move them to CI (`--exclude resource_type:unit_test` in `run_dbt` for production, a separate CI step with them on). That saves about 2.8s per league-season on the Pi, per run.

Expected result: about 50 to 60 full builds become about 8 to 10 and a few cheap ones. My estimate is roughly **235s to 40s on pytest**, so about 7m20s to about 4 minutes here. I have not built this, so treat it as a target, not a promise.

### Phase 3: retire and rewrite (about half a day)
- Work through section 4.2 and 4.3 now. Work through 4.1 as each condition is met (I would add a dated `# remove after:` comment on each so it does not rot).
- Replace the five copies of the lock-refusal test with one parametrised contract.
- Result: roughly 25 to 35 fewer tests, lower noise, no behaviour left unprotected (I would check each deletion against the mutation results and coverage).

### Phase 4: strengthen what is weak (about one day)
- `notify`: exact truncation outputs and the `token`/`chat_id` combinations.
- `pipeline_time`: boundary parametrisation.
- `retention`, `raw_store`, `extract`, `vitals`, `markdown_utils`: tests for each survivor in 3.2, one by one.
- Add `conftest.py` (and runner) socket guard so tests cannot reach the network.
- Silence expected request logs in Django tests (`logging.disable` in the runner, `assertLogs` where the log is the point).
- Set a fast password hasher (`MD5PasswordHasher`) in the test settings, if it removes the 0.4s cluster (to confirm).

### Phase 5: guardrails so it does not drift back (about half a day)
- **Tiers.** Mark the dbt-integration tests `slow`. Pre-commit runs the fast set only; `make check` and CI run everything. Today a commit costs a full run.
- **Parallelism.** `pytest-xdist` for `tests/` (tmp paths and database names are already unique per test, and the lock file is per test), and `manage.py test --parallel` on the Django side. Both need a try on the Pi's real memory and core count before committing.
- **Mutation testing on a schedule.** A monthly run of my mutator, or `mutmut`, on the pure `football/` modules. The report would list survivors, so new tests have to catch something.
- **Test-quality rules in `CONTRIBUTING`/CLAUDE.md:** no wall-clock assertions, no mock-only tests when a fake exists, parametrise boundaries, and every deleted feature takes its tests with it.
- **A per-test time budget.** Fail or warn in CI for a unit test over 2s unless marked `slow`.

### What I would not do
- Do not chase a coverage number. At 94%, more coverage is not the problem.
- Do not delete the dbt unit tests. They are the fast, precise layer and the most valuable ones in the data path; the point is to run them once, not 50 times.
- Do not mock dbt or Soda in the pipeline tests. The "real chain" tests are a feature of this repo.
- Do not remove the e2e suite. It is cheap for what it covers; look into the 24s outlier instead.

---

## 6. Decisions I need from you

1. **Has the MariaDB cutover happened on the Pi?** If yes, 4.1 can be deleted in Phase 3. If not, I will leave those and add the dated reminders.
2. **Is the legacy raw import finished?** Same question for `test_legacy_import.py` and `import_legacy_raw`.
3. **Are any cron jobs still calling `rebuild_football_from_minio`?** If not, remove the alias and its 0%-covered file.
4. **Should dbt unit tests run in production** (on the Pi, every league-season)? My recommendation is no: run them in CI only. This is a behaviour change to `run_dbt`, not only to tests.
5. **Pre-commit policy.** Fast tests only on commit, full suite on push and CI? Or keep it as it is?
6. **Phase order.** I would do 1, then 2, then 3, with 4 and 5 afterwards. Say if you want a different order or a subset.

---

## 7. What I did not verify

Stated so you do not rely on it:

- **Everything was measured on a sandbox, not the Pi.** The 2x factor is inferred from your 15-minute figure against my 7m20s. Memory or I/O pressure on the Pi could change the shape.
- **The 24 to 27s Playwright outlier** is not diagnosed.
- **Password-hashing** as the cause of the 0.4s cluster is an inference; I found no custom `PASSWORD_HASHERS` but did not time a change.
- **Whether production dbt runs include unit tests** (section 2.2) is unchecked.
- **Phase 2 savings** are estimated from profiled single builds, not from a working change.
- **Mutation results** cover 11 modules, with at most 40 to 70 mutants each, a few of them judged against only part of the relevant tests. Most of the Django app (views, models, admin, forms, storage) and the dbt unit-test YAML were not mutated.
- **I read test code selectively.** I scanned all test files with scripts (assertion counts, mock-only tests, shadowed names, identical bodies) and read about a third of the code by hand. The `learning` and `home` suites got the lightest manual read. A line-by-line audit would surely find more.
- **Overlap between dbt unit tests and `test_dbt_marts.py`** (3.4) is a reading of the test names, not a comparison of assertions.
- **No git history analysis of "growth vs quality"**: I looked at what exists, not at how it got there.

---

## Appendix A: method

- Environment: `uv sync`, then a local Postgres 16 cluster with a `beara` superuser, matching the DB settings in `tests/conftest.py`. CI uses Postgres 17; I did not test against 17.
- Runtimes: `uv run pytest tests/ -q --durations=40`; `manage.py test home data learning --durations=40 --timing`; the full `make coverage`; `manage.py test e2e` with `E2E=1` and a Chromium path override because the preinstalled browser build did not match the Playwright version pinned in `uv.lock`.
- dbt profile: a script that calls `build_marts` repeatedly and times `load_pull`, `run_dbt` with and without unit and data tests, and `dbt parse`.
- Static scans: Python `ast` over all test files for assertion counts, mock-only tests, shadowed or duplicated names and identical bodies.
- Mutation: a 100-line script (comparison, arithmetic, boolean, `not`, constant and return mutations; it restores the file afterwards; `git status` was clean after every run).

## Appendix B: test inventory

| Suite | Runner | Tests | Lines |
|---|---|---|---|
| `tests/` (football pipeline, dbt, Soda) | pytest | 259 | about 3,800 |
| `beara_bones/data/tests.py` | Django | 188 | 2,879 |
| `beara_bones/home/tests.py` | Django | 86 | 1,206 |
| `beara_bones/learning/tests.py` | Django | 100 | 1,863 |
| `beara_bones/e2e/` | Django + Playwright | 24 | about 960 |
| dbt unit tests | dbt | 28 | 917 (YAML) |

The Django count here is the method count from static scanning (374 collected by the runner).

Per-file mock density (patch or Mock mentions): `data/tests.py` 196, `stages` 82, `learning` 77, `football` 51, `home` 43. These are counts, not defects.

## Appendix C: slowest pytest tests

| Seconds | Test |
|---|---|
| 15.5 | `test_gates::test_dbt_runs_twice_in_one_process` |
| 10.7 | `test_gates::test_dbt_restores_the_environment` |
| 10.5 | `test_dbt_marts::test_short_names_match_python` |
| 9.2 | `test_serving::test_publish_is_repeatable` |
| 6.4 | `test_stages::test_failed_api_pull_never_becomes_latest_passed` |
| 5.9 | `test_serving::test_publish_creates_tables_and_log` (setup) |
| 5.0 to 5.9 | 33 more, nearly all `test_dbt_marts`, `test_dbt_staging`, `test_gates`, `test_serving` |

The first run of the day is slower (8 to 9s for the first build) while dbt and DuckDB warm up.
