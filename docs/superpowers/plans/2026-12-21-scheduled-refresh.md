# Scheduled refresh, heartbeat and freshness: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A nightly systemd timer runs the pipeline at 23:45 Spain time, pings an Uptime Kuma push monitor (up or down), and reports dbt source freshness.

**Architecture:** A never-raising `football/heartbeat.py` (shaped like `football/notify.py`), a `gates.run_freshness` that runs `dbt source freshness` in-process, and a `--scheduled` flag on `run_football_pipeline` that wires both in. The systemd units and Kuma setup live in `docs/deployment.md`.

**Tech Stack:** Django 6.1 management command, requests, dbt-duckdb 1.12.8 (`dbtRunner`), systemd, Uptime Kuma push monitors.

**Spec:** `docs/superpowers/specs/2026-12-21-scheduled-refresh-design.md`

## Global Constraints

- One run a night: `OnCalendar=*-*-* 23:45:00 Europe/Madrid`, `Persistent=true`.
- New setting `UPTIME_KUMA_PUSH_URL`, optional; unset means log only, no request.
- Never log the push URL or its token; heartbeat and freshness never raise and never fail a run.
- Freshness: `pull_outcomes.decided_at`, rows with `status = 'passed'`, warn after 36 hours. No `error_after`.
- Only `--scheduled` runs ping or check freshness; `--scheduled` with `--check-only` is a usage error.
- Kuma message at most 200 characters; HTTP timeout 10 s.

## Review Focus

1. Owner pastes Kuma's whole push URL, query included (`…/api/push/abc?status=up&msg=OK&ping=`): the query is replaced, not doubled. Test in Task 1.
2. The lock is held by a manual run at 23:45: the scheduled run pushes `down` with the reason, then fails as before. Test in Task 3.
3. An unexpected exception mid-run (e.g. Postgres down): pushes `down` and re-raises. Test in Task 3.
4. No passed pull at all (a fresh warehouse, or `pull_outcomes` missing): freshness reports a warning, never a crash. Test in Task 2.
5. Kuma unreachable or returning 404 (deleted monitor): logged warning without the token, run unaffected. Test in Task 1.

---

### Task 1: Heartbeat module

**Files:**

- Create: `football/heartbeat.py`
- Test: `tests/test_heartbeat.py`

**Interfaces:**

- Produces: `heartbeat.push(status: Literal["up", "down"], msg: str) -> None`; constants `TIMEOUT_SECONDS = 10`, `MAX_MESSAGE = 200`.

- [ ] **Step 1: Write the failing tests** (patch `football.heartbeat.requests.get`, as `test_notify.py` patches `post`)
  - `test_unset_url_only_logs`: env unset → `get` not called.
  - `test_pushes_status_and_message`: URL `https://kuma.example/api/push/TOKEN123` → called with that URL, `params == {"status": "up", "msg": "ok", "ping": ""}`, `timeout == 10`.
  - `test_query_in_the_configured_url_is_replaced`: URL ending `?status=up&msg=OK&ping=` → called URL has no `?`.
  - `test_long_message_is_cut`: a 500-char msg → `len(params["msg"]) == 200`.
  - `test_http_error_and_exception_do_not_raise_or_leak`: 404 response, then `requests.ConnectionError(f"... {url}")` → no raise; `"TOKEN123" not in caplog.text`; a warning was logged.
- [ ] **Step 2:** `uv run pytest tests/test_heartbeat.py -q` → fails (no module).
- [ ] **Step 3: Implement** `push` in `football/heartbeat.py`: read `UPTIME_KUMA_PUSH_URL` at call time, strip any query with `urllib.parse`, `requests.get(..., params=..., timeout=...)`; redact the URL from any logged text; install `notify._TokenScrubber`-style filter on urllib3 for the push path (`/api/push/<token>` → `/api/push/***`).
- [ ] **Step 4:** tests pass.
- [ ] **Step 5:** commit `football/heartbeat.py tests/test_heartbeat.py`.

### Task 2: dbt source freshness

**Files:**

- Modify: `data_modelling/models/sources.yml`, `football/gates.py`
- Test: `tests/test_gates.py`

**Interfaces:**

- Produces: `gates.Freshness(status: str, detail: str)` frozen dataclass, `status` one of `"pass" | "warn" | "error"`; `gates.run_freshness(db_path: Path) -> Freshness`; `Freshness.__str__` gives `"freshness ok (newest passed pull 2h old)"`, `"freshness warn: newest passed pull 40h old"`, or `"freshness unknown: <detail>"`.

- [ ] **Step 1: Write the failing tests** (build a DuckDB with `football.warehouse` helpers or plain DDL for `raw_api_football.pull_outcomes`)
  - `test_freshness_passes_with_a_recent_passed_pull`: one `passed` outcome 2 h ago → `status == "pass"`, `"2h" in detail`.
  - `test_freshness_warns_after_36_hours`: `passed` 40 h ago and `failed` 1 h ago → `status == "warn"` (the filter ignores failed).
  - `test_freshness_with_no_passed_pull_warns`: only `failed` rows → `status == "warn"`, no exception.
  - `test_freshness_crash_is_an_error`: monkeypatch `dbtRunner.invoke` to raise → `status == "error"`.
- [ ] **Step 2:** `uv run pytest tests/test_gates.py -q -k freshness` → fails.
- [ ] **Step 3: Implement.** In `sources.yml`, give `pull_outcomes` `loaded_at_field: decided_at` and `freshness: {warn_after: {count: 36, period: hour}, filter: "status = 'passed'"}`, under `config:` if dbt 1.12 warns about the top-level form. `run_freshness` shares `run_dbt`'s args, env and `_close_dbt_duckdb` (factor a `_invoke_dbt(db_path, args)` helper), runs `source freshness --select source:raw_api_football.pull_outcomes`, and maps the one result: `pass`→pass, `warn`→warn, `error`/`runtime error`→warn when there are no rows to measure, else error. Age from `result.age` seconds, rounded to hours.
- [ ] **Step 4:** freshness tests and the existing `test_gates.py` pass.
- [ ] **Step 5:** commit.

### Task 3: `--scheduled` on `run_football_pipeline`

**Files:**

- Modify: `beara_bones/data/management/commands/run_football_pipeline.py`
- Test: `beara_bones/data/tests.py` (new `ScheduledRunTests`, setUp as `RunFootballPipelineCommandTests`, also patching `football.heartbeat.push` and `football.gates.run_freshness`)

**Interfaces:**

- Consumes: `heartbeat.push`, `gates.run_freshness`, `gates.Freshness`, `football.warehouse.duckdb_path()`.

- [ ] **Step 1: Write the failing tests**
  - `test_scheduled_success_pushes_up_with_the_summary`: push called once with `"up"`, msg contains `"freshness ok"`.
  - `test_unscheduled_run_never_pushes_or_checks_freshness`.
  - `test_scheduled_with_check_only_is_refused`: `CommandError`, push not called.
  - `test_scheduled_failed_pair_pushes_down`: stage raises gates failure → `CommandError`; push `"down"`.
  - `test_scheduled_failed_publish_pushes_down`.
  - `test_scheduled_run_refused_by_the_lock_pushes_down`.
  - `test_scheduled_unexpected_error_pushes_down_and_reraises`: `fail_interrupted_runs` patched to raise `RuntimeError` → raises; push `"down"`.
  - `test_stale_freshness_alerts_once_and_still_pushes_up`: freshness `warn` → `notify` called once with the freshness text; push `"up"`.
- [ ] **Step 2:** `cd beara_bones && uv run python manage.py test data.tests.ScheduledRunTests --settings=beara_bones.settings.dev` → fails.
- [ ] **Step 3: Implement.** Add `--scheduled`; reject it with `--check-only` before taking the lock. Move the current body to `_run(options) -> str` (returns the summary line, raises `CommandError` as today); `handle` calls it and, when scheduled, pushes `up` with the summary or catches any exception, pushes `down` with `str(exc)` and re-raises. Inside `_run`, after publish and when scheduled: `freshness = gates.run_freshness(duckdb_path())`, append `"; " + str(freshness)` to the summary line, and `notify.notify("Football pipeline: " + str(freshness))` when not `pass`.
- [ ] **Step 4:** all `data.tests` pass.
- [ ] **Step 5:** commit.

### Task 4: Timer, settings and docs

**Files:**

- Modify: `docs/deployment.md`, `.env.example`, `README.md`

- [ ] **Step 1:** In `docs/deployment.md`, after "Background worker", a "Nightly refresh" section with `beara-refresh.service` (`Type=oneshot`, `User=deploy`, `WorkingDirectory=/srv/beara_bones/beara_bones`, `Environment=DJANGO_SETTINGS_MODULE=beara_bones.settings.prod`, `EnvironmentFile` as the worker uses, `ExecStart=/srv/beara_bones/.venv/bin/python manage.py run_football_pipeline --source timer --scheduled`) and `beara-refresh.timer` (the constraint values), enable commands, `systemctl list-timers` and `journalctl -u beara-refresh` checks, and the Kuma push monitor: type Push, heartbeat interval 26 h (93600 s), retries 0, URL into `UPTIME_KUMA_PUSH_URL`.
- [ ] **Step 2:** `.env.example` gets a commented `UPTIME_KUMA_PUSH_URL=`; the README settings table gets a row.
- [ ] **Step 3:** `uv run pre-commit run --all-files` passes (prettier formats the docs).
- [ ] **Step 4:** commit.

### Finish

- [ ] `make coverage` passes (90% floor); push `claude/loving-euler-9gyxac`.
