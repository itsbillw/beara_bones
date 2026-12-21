# Run metadata: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `PipelineRun` keeps each league-season's pull id, rows, timings and failures, and every run of one invocation shares a `batch_id` that is also its publish's `publish_log.run_id`.

**Architecture:** New nullable columns on `PipelineRun`; `run_with_pipeline_run` records the `StageResult` its callable returns (or the one a `GatesFailed`/`CurrentBuildFailed` carries). The two loading commands mint one UUID per invocation and pass it to runs, lock info and publish. The status payload and the activity panel read the new fields.

**Tech Stack:** Django 6.1 models and migrations (Postgres), Django templates.

**Spec:** `docs/superpowers/specs/2026-12-21-run-metadata-design.md`

## Global Constraints

- New fields: `batch_id` UUIDField(null, db_index), `pull_id` CharField(max_length=100, blank), `rows` IntegerField(null), `timings` JSONField(default=dict), `failures` JSONField(default=list).
- `failures` items are `{"tool": str, "check": str, "detail": str}`; `timings` values are seconds rounded to 2 places.
- `PARTIAL_SUCCESS` removed from `PipelineRun.Status` (choices-only migration). The batch-level `batch_outcome = "partial"` in the status payload is unrelated and stays.
- Check-only runs still create no `PipelineRun`. `publish_marts` alone keeps `uuid4()` of its own.

## Review Focus

1. A run that fails with a non-gate error (S3 down, `KeyError`): `error_summary` set as today, metadata fields left empty, no crash while recording. Test in Task 1.
2. A pull that passes but whose post-load build fails (`CurrentBuildFailed`): the run is FAILED and still shows the pull id and the build's failures. Test in Task 1.
3. An empty league-season (API returned nothing): SUCCESS with `rows == 0`, no pull id. Test in Task 1.
4. A lock whose info has no `batch_id` (a worker still on old code during a deploy): the panel falls back to the timestamp batch. Test in Task 3.
5. Runs from before this change (all new fields empty): the panel renders without "None rows". Test in Task 3.

---

### Task 1: Store run metadata

**Files:**

- Modify: `beara_bones/data/models.py`, `football/stages.py` (`CurrentBuildFailed`), `beara_bones/data/pipeline_runner.py`
- Create: `beara_bones/data/migrations/0010_pipelinerun_metadata.py` (`makemigrations`)
- Test: `beara_bones/data/tests.py` (`PipelineRunnerTests`)

**Interfaces:**

- Produces: `run_with_pipeline_run(*, league_id, season_year, source, execute: Callable[[int], StageResult | None], batch_id: uuid.UUID | None = None) -> PipelineRun`; `CurrentBuildFailed.pull_id: str`, `CurrentBuildFailed.failures: list[GateFailure]`.

- [ ] **Step 1: Failing tests** (call `run_with_pipeline_run` directly with a `StageResult` built by the existing `_stage_result` helper or by hand)
  - `test_records_the_stage_result`: execute returns `StageResult(rows=380, pull_id="p1", timings={"pull": 1.234}, ...)` → run SUCCESS, `rows == 380`, `pull_id == "p1"`, `timings == {"pull": 1.23}`, `failures == []`, `batch_id` equals the one passed.
  - `test_records_gate_failures`: execute raises `GatesFailed` whose result has two failures and `pull_id="p2"` → raises; run FAILED with `failures == [{"tool": "soda", "check": ..., "detail": ...}, ...]`, `pull_id == "p2"`.
  - `test_records_a_failed_current_build`: raises `CurrentBuildFailed("p3", [GateFailure("dbt", "fct_fixtures", "boom")])` → FAILED, `pull_id == "p3"`, one failure.
  - `test_other_errors_record_only_the_message`: raises `RuntimeError("s3 down")` → FAILED, `error_summary == "s3 down"`, `rows is None`, `pull_id == ""`.
  - `test_empty_result_records_zero_rows`: `StageResult(rows=0, empty=True, pull_id=None)` → `rows == 0`, `pull_id == ""`.
- [ ] **Step 2:** `DJANGO_SETTINGS_MODULE=beara_bones.settings.dev uv run python beara_bones/manage.py test data.tests.PipelineRunnerTests` → fails.
- [ ] **Step 3: Implement.** Fields per Global Constraints; drop `PARTIAL_SUCCESS`; `makemigrations data -n pipelinerun_metadata`. `CurrentBuildFailed.__init__` stores `pull_id` and `failures`. In the runner, a private `_record(run, pull_id, rows, timings, failures)` sets the fields; on success use the returned result (if any); on exception use `exc.result` for `GatesFailed`, the attributes for `CurrentBuildFailed`.
- [ ] **Step 4:** tests pass; `manage.py makemigrations --check --dry-run` reports no changes.
- [ ] **Step 5:** commit.

### Task 2: One batch id per invocation, shared with the publish

**Files:**

- Modify: `beara_bones/data/publishing.py`, `beara_bones/data/management/commands/run_football_pipeline.py`, `beara_bones/data/management/commands/rebuild_football_from_storage.py`
- Test: `beara_bones/data/tests.py` (`RunFootballPipelineCommandTests`, `RebuildFootballFromStorageCommandTests`, `PublishAtEndOfRunTests`)

**Interfaces:**

- Consumes: Task 1's `run_with_pipeline_run(..., batch_id=)`; the per-pair callable now _returns_ the `StageResult` (keep the `results` list or read `run.rows`, builder's choice).
- Produces: `publishing.publish_at_end(command_stdout, batch_id: uuid.UUID) -> PublishResult | None` (publishes with `str(batch_id)`); lock info key `batch_id` (string).

- [ ] **Step 1: Failing tests**
  - `test_runs_of_one_invocation_share_a_batch_id` (pipeline command, two leagues): both runs have the same non-null `batch_id`; a second `call_command` gives a different one.
  - `test_publish_uses_the_batch_id`: `self.publish` called with `str(run.batch_id)`.
  - `test_rebuild_runs_share_a_batch_id_with_the_publish` (storage command): same assertions.
  - `test_runs_record_rows_from_the_stage`: stage mock returns a `StageResult` with `rows=380` → `PipelineRun.objects.get().rows == 380`.
  - `test_lock_info_carries_the_batch_id`: patch `football.stages.run_or_raise` with a side effect that reads `football.locking.lock_info()["batch_id"]` and compare with the run's `batch_id`.
- [ ] **Step 2:** run those test classes → new tests fail.
- [ ] **Step 3: Implement.** `batch_id = uuid.uuid4()` once in each command's handle after taking the lock; `lock.update_info(batch_id=str(batch_id), ...)`; pass to every run and to `publish_at_end`. Update `publish_at_end`'s comment. Existing `PublishAtEndOfRunTests` calls get a `batch_id`.
- [ ] **Step 4:** all `data.tests` pass.
- [ ] **Step 5:** commit.

### Task 3: Show it on the activity panel

**Files:**

- Modify: `beara_bones/data/pipeline_status.py`, `beara_bones/data/templates/data/_pipeline_activity.html`
- Test: `beara_bones/data/tests.py` (`PipelineStatusApiTests`, and the panel's template test class if one exists)

**Interfaces:**

- Consumes: Task 1 fields; Task 2 lock info key `batch_id`.
- Produces: serialized runs gain `batch_id` (str or None), `pull_id`, `rows`, `timings`.

- [ ] **Step 1: Failing tests**
  - `test_runs_carry_their_metadata`: a run with rows/timings/pull_id → `recent_runs[0]` has them, `batch_id` as a string.
  - `test_batch_is_the_lock_batch_id`: while the lock info has `batch_id=B`, a run with `batch_id=B` and an _older-started_ run of a different batch that is still after the lock's `started_at`... simplest: two SUCCESS runs started after the lock start, one with `B`, one with another id → batch counts only the `B` run (`completed == 1`).
  - `test_batch_without_a_batch_id_in_the_lock_uses_timestamps`: lock info without `batch_id` → both counted, as today.
  - `test_recent_runs_show_rows_and_step_timings`: render the panel (or GET the page that includes it) → contains `380 rows` and a `title` with `pull 1.2s`.
  - `test_old_runs_render_without_rows`: run with `rows=None` → no `rows` text, no `None`.
- [ ] **Step 2:** run → new tests fail.
- [ ] **Step 3: Implement.** `_serialize_run` adds the fields. Batch: if `info` has `batch_id`, `batch_runs = PipelineRun.objects.filter(batch_id=...)`, else the current timestamp query. Template: after the scope, `{% if run.rows is not None %} · {{ run.rows }} rows{% endif %}`; the `<li>` gets `title` listing timings as `pull 1.2s · dlt 0.4s · …` (format in Python as `timings_text`, one decimal, in step order pull, dlt, dbt, soda, decide, current).
- [ ] **Step 4:** all `data.tests` pass.
- [ ] **Step 5:** commit.

### Finish

- [ ] `make coverage` and `uv run pre-commit run --all-files` pass; push `claude/loving-euler-9gyxac`.
- [ ] README/deployment: mention the new run fields only if a doc describes `PipelineRun` columns (grep first).
