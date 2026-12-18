# Pipeline gates (project A) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every path that loads football fixtures into the site's database runs through one stage function, where Soda and dbt are blocking gates, a failed pull never replaces the good raw file, and failures send a Telegram alert.

**Architecture:** `football/stages.py` runs one league-season: get the rows (API, raw or processed), stage them in DuckDB, run the Soda contract, then `dbt build`, all in-process, and only then promote the raw file, sync crests, call an injected loader and upload processed Parquet. Django's two management commands loop over league-seasons, record each in `PipelineRun`, alert once per failing run and exit non-zero. `football/` never imports Django.

**Tech Stack:** Python 3.14, Django 6.1, DuckDB, dbt-duckdb (`dbtRunner`), Soda Core 4 (`verify_contract_locally`), minio SDK, requests, pytest and Django tests, uv.

**Spec:** `docs/superpowers/specs/2026-12-19-pipeline-gates-design.md`. Read it first; this plan argues from it.

## Global Constraints

- Work in the worktree `/home/itsbillw/github/beara_bones/.claude/worktrees/pipeline-gates`, on branch `pipeline-gates`. Never touch the main checkout.
- Prerequisite: `uv self update`. uv 0.5.5 can't install Python 3.14; then run `uv python install 3.14 && uv sync`.
- `football/` must not import Django or `data.*`. Loading is passed in as a callable.
- The quality rules live in exactly one place: the Soda contract, or a dbt test where Soda can't express them. No Python copy.
- A Soda or dbt _crash_ is a failure, never a pass.
- `notify()` never raises, and never logs the bot token.
- Telemetry stays off: `SODA_CORE_TELEMETRY_ENABLED=false` is set in-process before Soda is imported. dbt's is already off in `dbt_project.yml`.
- API-Football statuses are TBD, NS, 1H, HT, 2H, ET, BT, P, SUSP, INT, FT, AET, PEN, PST, CANC, ABD, AWD, WO and LIVE. "Finished with a score" means FT, AET and PEN.
- Raw keys: real `raw/league_{league}_season_{season}.json`, pending `raw/_pending/league_{league}_season_{season}.json`.
- Settings: `FOOTBALL_DUCKDB_PATH` (default `data/football/football.duckdb` under the repo root), `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`.
- Run the Django tests as `uv run python beara_bones/manage.py test data` with `DJANGO_SETTINGS_MODULE=beara_bones.settings.dev TZ=UTC`, and the pipeline tests as `uv run pytest tests/ -q`.
- Commit messages end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Commit with explicit paths.

## Review Focus

1. **Soda can't resolve the contract** (a missing variable, a bad path, a DuckDB lock): Soda logs an error and returns a result with `has_errors()`. Expected: a `GateFailure("soda", "soda error", …)`, and no load. (Task 3.)
2. **dbt invoked several times in one long-lived process** (the `db_worker`): the second and later calls must still build and test, and not report stale results. (Task 4.)
3. **An empty API response** (a season not published yet) must fail the gate, leave the real raw key and the database untouched, and not crash on crest sync. (Task 6.)
4. **Many failures:** the Telegram text must stay under its 4096-character limit, truncated with "…and N more". (Task 7.)
5. **A requests exception text contains the URL, and so the bot token:** the token must never appear in the log. (Task 7.)

---

### Task 1: dbt and Soda back as normal dependencies

**Files:**

- Modify: `pyproject.toml` (move `dbt-duckdb`, `soda-core` and `soda-duckdb` into `[project].dependencies`, and delete the `analytics` group and its comment)
- Modify: `Makefile` (`soda-check` and `dbt-build` use `$(RUN)` with no `--group analytics`, and the comment above them now says the pipeline runs both as gates)
- Modify: `.github/workflows/ci.yml` (`uv sync --group analytics` → `uv sync`. Leave the `dbt-soda` job for now; Task 9 deletes it.)
- Modify: `.github/dependabot.yml` (the comment no longer mentions the optional group)
- Modify: `uv.lock` (via `uv lock`)

- [ ] **Step 1:** Edit `pyproject.toml`, then run `uv lock && uv sync`. Expected: it resolves with no version changes beyond the group move (`git diff uv.lock` shows only group or metadata lines).
- [ ] **Step 2:** Run `uv run --no-dev python -c "import dbt.cli.main, soda_core.contracts; print('ok')"`. Expected: `ok`.
- [ ] **Step 3:** Run `make soda-check` and `make dbt-build` after `uv run python scripts/ci_seed_football_duckdb.py`. Expected: both pass. (The seed script goes in Task 9.)
- [ ] **Step 4:** Commit: "Make dbt and Soda normal dependencies again".

### Task 2: Working DuckDB, staging rows, dbt models and tests

**Files:**

- Create: `football/warehouse.py`
- Modify: `data_modelling/profiles.yml` (`path: "{{ env_var('FOOTBALL_DUCKDB_PATH', '../data/football/football.duckdb') }}"`)
- Modify: `football/soda/ds_config.yml` (the DuckDB path is replaced at runtime: Task 3 builds the data source in code; the file stays for `make soda-check`)
- Modify: `data_modelling/models/staging/stg_fixtures.sql` (add `halftime_home::int`, `halftime_away::int` and `referee`)
- Modify: `data_modelling/models/staging/schema.yml` and `data_modelling/models/marts/schema.yml` (tests below)
- Test: `tests/test_warehouse.py`

**Interfaces:**

- Produces: `duckdb_path() -> Path` (reads `FOOTBALL_DUCKDB_PATH`, an absolute path or one relative to the repo root, with a default; creates the parent directory). `stage_rows(rows: Rows, path: Path) -> None` replaces table `main.fixtures` in the file at `path` with `rows`, typed by `fixtures_table.COLUMNS` (reuse `fixtures_table._load`'s schema; make a public helper there if needed), with `TimeZone` set to UTC.
- dbt tests:
  - `stg_fixtures.fixture_id`: `unique`, `not_null`.
  - `fct_fixtures.result`: `accepted_values` `['H', 'D', 'A']`.
  - `fct_fixtures.fixture_id`: `unique`.

- [ ] **Step 1: Failing tests** in `tests/test_warehouse.py`:
  - `test_stage_rows_creates_typed_table`: stage two rows into `tmp_path / "f.duckdb"`. `DESCRIBE fixtures` gives `COLUMNS` in order with their types, and there are 2 rows.
  - `test_stage_rows_replaces_previous_rows`: stage 2 rows, then 1. Expect 1.
  - `test_stage_rows_empty_creates_empty_table`: expect 0 rows, and the table exists.
  - `test_duckdb_path_env_override` and `test_duckdb_path_default`.
- [ ] **Step 2:** Run `uv run pytest tests/test_warehouse.py -q`. Expected: fails on the import.
- [ ] **Step 3:** Implement `football/warehouse.py`.
- [ ] **Step 4:** Run the tests. Expected: pass.
- [ ] **Step 5:** Update the dbt models and schema files. Run `FOOTBALL_DUCKDB_PATH=$PWD/data/football/football.duckdb make dbt-build` on the seed. Expected: PASS, with at least 4 tests now.
- [ ] **Step 6:** Commit: "Stage fixture rows in DuckDB and test the dbt models".

### Task 3: The Soda gate and the stronger contract

**Files:**

- Create: `football/gates.py`
- Modify: `football/soda/contracts/fixtures.yaml`
- Test: `tests/test_gates.py`

**Interfaces:**

- Consumes: `stage_rows`, `duckdb_path` (Task 2).
- Produces: `@dataclass(frozen=True) class GateFailure: tool: str; check: str; detail: str`, with `__str__` → `"tool: check: detail"`. `run_soda(db_path: Path, league: int, season: int) -> list[GateFailure]`: an empty list means passed. It builds the DuckDB data source for `db_path` in code, so it doesn't depend on the working directory, and passes `variables={"league": str(league), "season": str(season)}`.
- Contract additions. Declare `variables: league` and `season`, referenced as `${var.league}` and `${var.season}` (confirm the namespace against Soda's `yaml.py` while writing the test):
  - `league_id` has a `invalid` check with `valid_values: [${var.league}]`. If variables can't be typed as numbers, use a `failed_rows` `expression: league_id <> ${var.league}`. The same goes for `league_season`.
  - `status_short`: `invalid` with `valid_values` set to the 19 statuses in Global Constraints.
  - `goals_home`, `goals_away`, `halftime_home` and `halftime_away`: `invalid` with `valid_min: 0`.
  - `failed_rows`, named "Finished fixtures have both scores", with expression `status_short IN ('FT','AET','PEN') AND (goals_home IS NULL OR goals_away IS NULL)`.
  - `failed_rows`, named "Half-time goals do not exceed full-time", with expression `halftime_home > goals_home OR halftime_away > goals_away`.
  - Check whether Soda's `failed_rows` expression is the failing condition or the passing one, and write the expressions to match.

- [ ] **Step 1: Failing tests** in `tests/test_gates.py`. These use real DuckDB and Soda, with a helper `_row(**overrides)` giving a valid finished fixture for league 39, season 2025:
  - `test_soda_passes_valid_rows` → `[]`.
  - `test_soda_flags_duplicate_fixture_id`: one failure, with `tool == "soda"` and "unique" in `check`.
  - `test_soda_flags_finished_without_score`: a failure named "Finished fixtures have both scores".
  - `test_soda_allows_unplayed_without_score` (status NS, null goals) → `[]`.
  - `test_soda_flags_wrong_league` (`league_id=140` when 39 was asked for).
  - `test_soda_flags_unknown_status` ("XX").
  - `test_soda_flags_negative_goals`.
  - `test_soda_flags_halftime_above_fulltime`.
  - `test_soda_flags_empty_table` (row count).
  - `test_soda_error_is_a_failure`: point `db_path` at a file with no `fixtures` table. Expect a failure with `check == "soda error"`. (Review Focus 1.)
- [ ] **Step 2:** Run `uv run pytest tests/test_gates.py -q -k soda`. Expected: fails on the import.
- [ ] **Step 3:** Implement `run_soda` and the contract. Set `os.environ.setdefault("SODA_CORE_TELEMETRY_ENABLED", "false")` at module top, before importing Soda (import it inside the function). Map each failed check result to `GateFailure("soda", <check name>, <diagnostic, e.g. failed row count>)`, and `has_errors()` to `GateFailure("soda", "soda error", <errors, first 500 chars>)`.
- [ ] **Step 4:** Run the tests. Expected: all pass.
- [ ] **Step 5:** Commit: "Run the Soda contract in-process as a gate, with stronger checks".

### Task 4: The dbt gate

**Files:**

- Modify: `football/gates.py`
- Test: `tests/test_gates.py`

**Interfaces:**

- Produces: `run_dbt(db_path: Path) -> list[GateFailure]`. It calls `dbtRunner().invoke(["build", "--project-dir", <repo>/data_modelling, "--profiles-dir", <repo>/data_modelling, "--target-path", <db_path.parent>/dbt/target, "--log-path", <db_path.parent>/dbt/logs, "--quiet"])` with `FOOTBALL_DUCKDB_PATH` set to `db_path` for the call (restore the previous value afterwards).
  - Every node result with status `error` or `fail` becomes `GateFailure("dbt", <node name>, <message>)`.
  - `res.success is False` with no failing nodes, or an exception, becomes `GateFailure("dbt", "dbt error", <text>)`.

- [ ] **Step 1: Failing tests:**
  - `test_dbt_passes_valid_rows` → `[]`.
  - `test_dbt_flags_duplicate_fixture_id`: a failure whose `check` contains "unique".
  - `test_dbt_error_is_a_failure` (no `fixtures` table) → a failure.
  - `test_dbt_runs_twice_in_one_process`: pass, then fail on duplicate data, then pass again, all in one test. (Review Focus 2.)
  - `test_dbt_writes_nothing_under_data_modelling`: no new `target/` or `logs/` in `data_modelling/`.
- [ ] **Step 2:** Run `uv run pytest tests/test_gates.py -q -k dbt`. Expected: fail.
- [ ] **Step 3:** Implement `run_dbt`.
- [ ] **Step 4:** Run the tests. Expected: pass. Note the wall time of one `run_dbt` call; it goes in the PR description.
- [ ] **Step 5:** Commit: "Run dbt build in-process as a gate".

### Task 5: Raw pulls go to a pending key; crest sync moves out of ingest and transform; no silent fallback

**Files:**

- Modify: `football/ingest_adapters.py`, `football/ingest.py`, `football/transform.py`
- Modify: `beara_bones/data/management/commands/ingest_football.py` and its tests, if they assert the real key
- Test: `tests/test_football.py` (`TestIngest`, `TestRunTransform`)

**Interfaces:**

- Produces, in `football/ingest_adapters.py`:
  - `raw_key(league: int, season: int, *, pending: bool = False) -> str`
  - `fetch_raw(league: int, season: int, source: str | None = None) -> dict[str, Any]`: calls the adapter only. No storage, no crests.
  - `put_raw(client: Minio, bucket: str, data: dict, key: str) -> str`: replaces `upload_raw`.
  - `run_ingest(...)` keeps its signature, but writes the **pending** key, doesn't sync crests, and returns the key.
  - `get_ingest_adapter("auto")` with no `RAPIDAPI_KEY` raises `ValueError("RAPIDAPI_KEY is not set; set it, or set FOOTBALL_INGEST_SOURCE=storage to reuse stored raw data")`.
- Produces, in `football/transform.py`:
  - `transform_raw(raw: dict) -> Rows` (= `clean(flatten_fixtures(raw))`).
  - `run_transform(...)` no longer syncs crests and no longer writes CSV. It keeps `write_parquet`, and `write_files` now controls only Parquet.

- [ ] **Step 1: Failing tests:**
  - `test_run_ingest_writes_pending_key_only`
  - `test_run_ingest_does_not_sync_crests`
  - `test_auto_without_key_raises` (replaces the test at `tests/test_football.py` around line 347 that expected `ManualUploadIngest`)
  - `test_transform_raw_flattens_and_cleans`
  - `test_run_transform_writes_no_csv`
  - `test_run_transform_does_not_sync_crests`
- [ ] **Step 2:** Run `uv run pytest tests/test_football.py -q`. Expected: the new tests fail.
- [ ] **Step 3:** Implement the changes, and update existing tests that relied on the old behaviour.
- [ ] **Step 4:** Run `uv run pytest tests/ -q` and the Django `data` tests. Expected: pass.
- [ ] **Step 5:** Commit: "Write raw pulls to a pending key and stop the silent storage fallback".

### Task 6: The stage function

**Files:**

- Create: `football/stages.py`
- Test: `tests/test_stages.py`

**Interfaces:**

- Consumes: `stage_rows` and `duckdb_path` (Task 2); `GateFailure`, `run_soda` and `run_dbt` (Tasks 3 and 4); `raw_key`, `fetch_raw` and `put_raw` (Task 5); `transform_raw` (Task 5); `load_processed_parquet` and `upload_processed_parquet` (existing); `sync_crests_from_response` (existing); `get_s3_client`, `football_bucket`, `ensure_bucket` and `get_json_object` (existing).
- Produces:
  - `class Source(StrEnum)` with `API = "api"`, `RAW = "raw"` and `PROCESSED = "processed"`.
  - `@dataclass class StageResult` with `league: int; season: int; source: Source; rows: int; loaded: bool; failures: list[GateFailure]; timings: dict[str, float]`, plus a `passed` property (`not failures`).
  - `class GatesFailed(RuntimeError)` carrying `.result: StageResult`. Its message is one `str(failure)` per line.
  - `Loader = Callable[[Rows, int, int], int]`.
  - `run_league_season(league: int, season: int, *, source: Source, load: Loader | None, upload_processed: bool = True) -> StageResult`. It never raises for gate failures (it returns them) and lets other exceptions propagate.
  - `run_or_raise(...) -> StageResult`: the same arguments. It raises `GatesFailed` when `failures` is non-empty, for use inside `run_with_pipeline_run`.
- Order (from the spec):
  1. Get rows:
     - `API`: `fetch_raw` → `put_raw` (pending key) → `transform_raw`.
     - `RAW`: `get_json_object` (real key) → `transform_raw`.
     - `PROCESSED`: `load_processed_parquet`. `None` there means "missing": raise `FileNotFoundError`.
  2. `stage_rows`.
  3. `run_soda`.
  4. `run_dbt`, run even if Soda failed, so the report is complete.
  5. If any failures, or `load is None`, return without promoting the raw file or loading.
  6. `API`: `put_raw` the same dict to the real key.
  7. `API` and `RAW`: `sync_crests_from_response(raw)`.
  8. `load(rows, league, season)`.
  9. Unless the source is `PROCESSED` or `upload_processed` is false: `upload_processed_parquet`.

  Record `timings` for `rows`, `soda`, `dbt` and `load`.

- [ ] **Step 1: Failing unit tests** (patch `football.stages.run_soda`, `run_dbt`, the object-store helpers and the crest sync; use a recording loader):
  - `test_passing_gates_load_promote_and_upload`: the order of calls is pending put, real put, crests, load, upload.
  - `test_soda_failure_blocks_load_and_promotion`: no real put, no crests, no load, no upload; `failures` contains the Soda failure.
  - `test_dbt_failure_blocks_load`
  - `test_both_gates_run_even_if_soda_fails`
  - `test_check_only_never_loads_or_promotes` (`load=None`)
  - `test_processed_source_never_uploads_or_syncs_crests`
  - `test_processed_missing_raises_file_not_found`
  - `test_run_or_raise_raises_gates_failed_with_lines`
  - `test_empty_api_response_is_blocked`: real `run_soda` and `run_dbt` against a temporary DuckDB via `FOOTBALL_DUCKDB_PATH`, with the store patched. The real key is never written. (Review Focus 3.)
- [ ] **Step 2: Failing integration test** `test_raw_source_end_to_end` (real DuckDB, Soda and dbt; the object store patched with an in-memory dict). An API-shaped JSON with 4 fixtures (2 FT with half-time scores and a referee, 1 NS, 1 PST) loads 4 rows. Variants:
  - Duplicate fixture id: tools `{"soda", "dbt"}` in the failures; no load.
  - An FT fixture without a score: only a Soda failure; no load.
- [ ] **Step 3:** Run `uv run pytest tests/test_stages.py -q`. Expected: fail.
- [ ] **Step 4:** Implement `football/stages.py`.
- [ ] **Step 5:** Run the tests. Expected: pass.
- [ ] **Step 6:** Commit: "Add the shared stage function with Soda and dbt gates".

### Task 7: The notifier

**Files:**

- Create: `football/notify.py`
- Modify: `.env.example` (`TELEGRAM_BOT_TOKEN=` and `TELEGRAM_CHAT_ID=`, with a one-line comment)
- Test: `tests/test_notify.py`

**Interfaces:**

- Produces: `notify(text: str) -> None`. It POSTs to `https://api.telegram.org/bot{token}/sendMessage` with `{"chat_id": ..., "text": ...}` and `timeout=10`. It truncates `text` to 4096 characters, ending with `"\n…and N more lines"`. It never raises. On error it logs a WARNING with the token replaced by `***`. With either setting unset, it logs a WARNING with the text and returns.
- `MAX_LENGTH = 4096`.

- [ ] **Step 1: Failing tests** (patch `football.notify.requests.post`):
  - `test_unset_settings_only_log` (no POST)
  - `test_posts_text_to_chat`
  - `test_http_error_does_not_raise`
  - `test_timeout_does_not_raise`
  - `test_token_never_logged`: make `post` raise an exception whose text contains the URL, then assert the token is absent from `caplog.text`. (Review Focus 5.)
  - `test_long_text_truncated_under_limit`: 500 lines of 40 characters each → the sent text is ≤ 4096 and ends with "more lines". (Review Focus 4.)
- [ ] **Step 2:** Run `uv run pytest tests/test_notify.py -q`. Expected: fail.
- [ ] **Step 3:** Implement it.
- [ ] **Step 4:** Run the tests. Expected: pass.
- [ ] **Step 5:** Commit: "Add a Telegram notifier for pipeline failures".

### Task 8: The commands use the stage function; the Python quality copy and the second orchestrator go

**Files:**

- Modify: `beara_bones/data/management/commands/run_football_pipeline.py`
- Modify: `beara_bones/data/management/commands/rebuild_football_from_storage.py`
- Modify: `beara_bones/data/loading.py` (remove `require_fixtures_ok`; raise `ValueError("Refusing to replace fixtures with no rows")` on empty `rows`, before any delete)
- Delete: `football/quality.py`, `football/pipeline.py`, `football/django_bridge.py`, and their tests (`TestQuality`, `TestPipeline` and `TestDjangoBridge` in `tests/test_football.py`)
- Modify: `Makefile` (`pipeline:` → `cd beara_bones && $(RUN) python manage.py run_football_pipeline $(FOOTBALL_ARGS)`, where `FOOTBALL_ARGS` already produces `--league`/`--season`)
- Test: `beara_bones/data/tests.py` (`RunFootballPipelineCommandTests`, `RebuildFootballFromStorageCommandTests`, `LoadingTests` and `PipelineLoadTests`)

**Interfaces:**

- Consumes: `Source`, `run_league_season`, `run_or_raise`, `GatesFailed` and `StageResult` (Task 6); `notify` (Task 7); `run_with_pipeline_run` and `fail_interrupted_runs` (existing).
- `run_football_pipeline` gains `--check-only` and `--from-storage`. `--source` stays the trigger label. Per pair:
  - Normal runs: `run_with_pipeline_run(..., execute=lambda: run_or_raise(lid, sy, source=Source.RAW if from_storage else Source.API, load=load_fixtures))`. `GatesFailed`'s message is the `error_summary`.
  - `--check-only`: `run_league_season(..., load=None)` with no `PipelineRun` rows, printing `league=… season=…: ok` or each failure line.
- `rebuild_football_from_storage` gains `--check-only`. Per pair: try `Source.PROCESSED` (unless `--from-raw`). On `FileNotFoundError` **or** `GatesFailed`, try `Source.RAW` if the raw key exists. Each attempt is its own `PipelineRun` (sources `mgmt_cmd_rebuild_processed` and `mgmt_cmd_rebuild_raw`, as today).
- Both commands keep the lock and `fail_interrupted_runs()`. After the loop, if any pair failed (by `GatesFailed` or any other exception) and it's not a check-only run, they call `notify()` once. The text has the first line `Football pipeline failed ({trigger}): N of M league-seasons`, then up to 3 failure lines per failed pair. Then they raise `CommandError(f"{n} league-season(s) failed")`. Check-only runs with failures raise `CommandError` but don't notify. Cache invalidation still runs when any pair loaded.

- [ ] **Step 1: Failing tests** (patch `football.stages.run_league_season` / `run_or_raise` and `football.notify.notify` where the command imports them):
  - `test_gate_failure_records_failed_run_with_summary`: `error_summary` contains "soda: ".
  - `test_other_pairs_still_load_after_a_failure`
  - `test_any_failure_raises_command_error_and_notifies_once`
  - `test_check_only_writes_no_runs_and_no_alert`
  - `test_from_storage_uses_raw_source`
  - `test_rebuild_falls_back_to_raw_when_processed_fails_gates`
  - `test_rebuild_falls_back_to_raw_when_processed_missing`
  - `test_rebuild_check_only_loads_nothing`
  - `test_load_fixtures_refuses_empty_rows` (the existing fixtures are kept)
  - `test_source_label_recorded` (`--source web` → `PipelineRun.source == "web"`)
- [ ] **Step 2:** Run the Django `data` tests. Expected: the new tests fail.
- [ ] **Step 3:** Implement the commands, `loading.py`, the deletions and the Makefile change. Update or remove existing tests that patch `football.ingest.run_ingest` or `data.loading.load_fixtures` inside the commands.
- [ ] **Step 4:** Run `grep -rn "football.quality\|football.pipeline\|django_bridge\|require_fixtures_ok" --include=*.py .`. Expected: no hits outside `docs/`.
- [ ] **Step 5:** Run `make test-all`. Expected: pass.
- [ ] **Step 6:** Commit: "Route every load through the gated stage function".

### Task 9: CI, docs and the full check

**Files:**

- Delete: `scripts/ci_seed_football_duckdb.py`
- Modify: `.github/workflows/ci.yml` (delete the `dbt-soda` job; the `check` job runs `uv run pytest tests/ -q`, so the integration tests run there. Keep `SODA_CORE_TELEMETRY_ENABLED: "false"` in its env.)
- Modify: `Makefile` (`test-football` → `uv run pytest tests/ -v`)
- Modify: `README.md`:
  - The "Data pipeline" feature bullet and the "Football data pipeline" section say Soda and dbt gate every load and failures alert.
  - The commands table gains `--check-only` and `--from-storage` usage, and loses "(analytics group)".
  - Remove the paragraph about the optional group.
- Modify: `docs/deployment.md`:
  - New "Alerts" section: create a bot with BotFather, get the chat id from `https://api.telegram.org/bot<token>/getUpdates` after messaging the bot, set both in `.env`, restart `beara-worker`.
  - New "First deploy of the pipeline gates" section with the spec's four rollout steps.

- [ ] **Step 1:** Make the edits.
- [ ] **Step 2:** Run `make check`. Expected: lint and all tests pass.
- [ ] **Step 3:** Run `uv run pytest tests/test_stages.py -q -k end_to_end --durations=5`. Expected: pass. Record the time for the PR.
- [ ] **Step 4:** Commit: "Test the real pipeline chain in CI and document gates and alerts".
- [ ] **Step 5:** Hand over for the whole-branch review. The PR description must include the rollout steps from the spec and the per-pair dbt and Soda timing.
