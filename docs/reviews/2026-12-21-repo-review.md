---
title: "beara_bones: deep repo review (21 Dec 2026)"
date: 2026-12-21
type: review
repo: itsbillw/beara_bones
commit: bd8e5fe
previous: "[[2026-12-18-repo-review]]"
tags:
  - review
  - beara_bones
  - data-engineering
  - django
  - dbt
  - ci-cd
  - testing
aliases:
  - beara_bones review 2026-12-21
---

# beara_bones: a deep review, and the road to "elite"

> [!info] Scope and method
> I reviewed `main` at `bd8e5fe` (Merge PR #64, 20 Dec 2026), the **full history** (292 commits, unshallowed), the pull requests, and the previous review ([[2026-12-18-repo-review]], `docs/reviews/2026-12-18-repo-review.md`). This was not just a reading: I **ran everything** (lint, the Django, pytest and browser tests, coverage), measured stricter lint and type settings, and queried GitHub for CI history, branch protection and PR reviews. The repo is unchanged; this report is the only new file. Commands and raw results are in [[#Appendix A — What I ran]].

---

## 1. The verdict in one paragraph

In three days this repo went from "the pipeline as drawn isn't the pipeline as run" to a **genuinely well-engineered small data platform**. There is one stage function, an immutable raw layer with manifests, dlt into DuckDB, layered dbt with enforced contracts and unit tests, blocking Soda and dbt gates that fail closed, an atomic Postgres publish, and a thin Django read side. The code is careful, consistently documented and heavily tested: **633 automated tests plus 23 browser tests, all green, with 94% line coverage**. What stands between this and *elite* is no longer the design. It is **enforcement, automation and operations**. Nothing runs on a schedule. CI doesn't enforce the lockfile, coverage or branch protection. The pre-commit hook makes every commit wait about 8 minutes. Backups never leave the Pi. Key decisions are cited in code ("ruling R7") but never written down anywhere in the repo. These are mostly an evening or a weekend each, not a redesign.

> [!success] Headline numbers
> | Metric | Value |
> |---|---|
> | Python (non-test, non-migration) | ≈ 9,500 lines (`football/` 2,415; three Django apps; scripts) |
> | dbt | 3 layers, 20 models, **28 unit tests**, ≈39 generic tests, **12 contract-enforced serving marts**, 1 exposure |
> | Tests | **374 Django + 259 pytest + 23 Playwright**, all passing |
> | Coverage (lines) | **94%** (floor in config: 70%, enforced nowhere) |
> | Lint | ruff, ruff-format, mypy, bandit, prettier and detect-secrets: **all pass** |
> | History | 292 commits, 68 merges, 64 PRs; 209 commits in December 2026 alone |
> | CI | green on every recent `main` push, ~7–8 min |

---

## 2. Scorecard

| Area | Score | One-line reason |
|---|:-:|---|
| Architecture and layering | ★★★★½ | The stage function, raw → warehouse → marts → serving, and the read side are all clean. `football` no longer imports Django. |
| Data correctness and pipeline safety | ★★★★½ | Write-once raw, fail-closed gates, atomic swap, flock lock, golden files. One modelling gap (a single global "current season"). |
| dbt modelling | ★★★★ | Real layers, contracts, unit tests and an exposure. Missing: freshness, docs site, SQL lint, full rebuild every publish. |
| Django web app | ★★★★ | Modern (Django 6.1 Tasks, CSP nonces, Granian). Some leftover shims and long command handlers. |
| Security | ★★★½ | Strong CSP, sanitised markdown, safe zip import, no secrets in history. Gaps: no login throttling, unpinned CI actions, unprotected `main`. |
| Testing | ★★★★ | Impressive breadth and intent. Weak on infrastructure (coverage gate broken, two runners, slow, noisy) and missing JS, accessibility and property tests. |
| CI/CD | ★★½ | Lint and tests run, but no `--locked`, no coverage, no permissions block, no SHA pins, no deploy, no required checks. |
| Operations and observability | ★★½ | Telegram alerts and a run log exist. No schedule, heartbeat, health endpoint, error tracking or off-box backup. |
| Documentation | ★★★★ | The README is excellent. `deployment.md` is overloaded with one-off runbooks, and decisions are missing (no ADRs). |
| Commit and PR hygiene | ★★★½ | The December commits are exemplary. Early history is weak, and PRs are huge and unreviewed. |

---

## 3. What changed since the 18 December review

The previous review set out an 11-step running order, and the owner chose "Option 2". Here is where each recommendation stands today.

| # | Recommendation (18 Dec) | Status | Evidence |
|---|---|:-:|---|
| 1 | Quick fixes: atomic load, delete `build_views.py`, ignore `.user.yml`, fail on Soda or dbt failures, no silent `auto` fallback | ✅ | `football/serving.py` publishes in one transaction; `build_views.py` and `football/pipeline.py` are gone; `.gitignore:172`; `gates.py` fails closed; commit `363d164` |
| 2 | One orchestrator | ✅ | `football/stages.py::run_league_season`, used by every entry point |
| 3 | Immutable raw layer + manifest + run id | ✅ | `football/raw_store.py` (write-once, `_manifest.json`, `_outcome.json`) |
| 4 | dbt takes over flattening; warehouse holds every league-season | ✅ | dlt appends to `raw_api_football.*`; `stg_fixtures.sql`, `fixtures_current.sql` |
| 5 | dbt marts, unit tests, contracts, exposures | ✅ (freshness deferred) | `models/marts/*`, `unit_tests.yml`, `exposures.yml` |
| 6 | Serve from marts; delete duplicated Python and JS logic | ✅ | `serving.*` plus `managed=False` models; `data/season.py`, `data/elo.py`, `season_facts.js` deleted |
| 7 | Quality as a gate, results stored per run | 🟡 Partial | Outcomes go to S3 and DuckDB; **not** to `PipelineRun`, and not shown anywhere |
| 8 | CI end to end on recorded data | 🟡 Partial | The real dlt → dbt → Soda chain runs in pytest, but against `FakeMinio`, not a real S3 server |
| 9 | Public "How this works" page | ❌ | Not started |
| 10 | Dagster, dlt, uv workspace, DuckLake | 🟡 dlt only | Dagster is deferred to "Project E"; the web server still installs dbt, Soda and dlt |
| 11 | Frontend tidy: ES module, `node --test`, Biome | ❌ | `football_models.js` is still an IIFE with **no automated tests**; `season.js` is 3,828 lines |
| — | `django-stubs`, wider ruff rules, task dedupe, remove shims, `test-all` to pre-push | ❌ | All still open (see §5) |
| — | Postgres, Python 3.14, Telegram, retention | ✅ | Done |
| — | **Scheduled refresh, deploy on merge** | ❌ | Agreed on 18 Dec but never built. **This is now the biggest functional gap.** |

> [!note] Takeaway
> Projects A–D landed almost exactly as designed. That is rare, and the specs and plans in `docs/superpowers/` clearly helped. What's left is everything the specs labelled "Project E" plus hygiene items that never made it into any project.

---

## 4. Architecture as built

```mermaid
flowchart LR
  API[API-Football via RapidAPI] -->|httpx, retries, 429, quota| EX[extract.py]
  EX -->|write-once pages + manifest| RAW[(S3 / Garage<br/>raw pulls)]
  RAW --> DLT[dlt append<br/>schema contract]
  DLT --> DUCK[(DuckDB warehouse)]
  DUCK --> STG[dbt staging<br/>+fixtures_under_test]
  STG --> G{Soda + dbt<br/>gates}
  G -- fail --> ALERT[_outcome failed<br/>Telegram]
  G -- pass --> CUR[fixtures_current]
  CUR --> MARTS[dbt intermediate + 12 marts<br/>contracts, unit tests]
  MARTS -->|COPY to *_next, swap in 1 txn| PG[(Postgres serving.*)]
  PG --> DJ[Django read models<br/>managed=False]
  DJ --> WEB[Football page + JSON APIs]
  WEB --> JS[season.js draws<br/>football_models.js projects]
  TRIG[Admin button / make / task] -.->|manual only| EX
```

The one dashed arrow is the theme of this review: **everything is triggered by hand**.

---

## 5. Findings

Severity: 🔴 high (fix soon: correctness, safety or a broken guarantee) · 🟠 medium (worth a planned change) · 🟡 low (polish).

### 5.1 Pipeline and data engineering

**What's excellent**
- `stages.run_league_season` (`football/stages.py:92`) is a model stage function. It is linear, every gate returns failures instead of raising, a crash counts as a failure, and timings are captured per stage.
- `raw_store.write_once` with strict "not found" handling (`raw_store.py:_key_exists`) fails closed on ambiguous S3 errors.
- The extractor (`extract.py`) has bounded retries with jitter, honours `Retry-After`, warns on low quota, checks `paging.current`, and **never logs headers**.
- The publish (`serving.py`) is textbook: COPY into `_next` tables, ANALYZE, swap under `lock_timeout`, all in one transaction, with a `publish_log` row.
- `notify.py` scrubs the bot token from urllib3 debug logs. That shows real attention to detail.

**Findings**

| Sev | Finding | Where | Suggested change |
|:-:|---|---|---|
| 🔴 | **Nothing runs on a schedule.** The site's data only changes when someone clicks a button or runs `make`, and nothing notices if no run happens for a week. For a live football page this is the largest functional gap. | Repo-wide; specs defer it to "E" | A `systemd` timer (e.g. 06:15 and 23:15 daily) running `run_football_pipeline`, plus an **Uptime Kuma push monitor** (heartbeat) pinged at the end of a successful run. Add dbt **source freshness** once a schedule exists. Dagster can come later; it isn't needed to close this gap. |
| 🟠 | **One global "current season".** `Season.is_current` is site-wide (`data/models.py:40`), and `football/seasons.py` assumes August–May. A calendar-year league (the fixtures include league 357, which API-Football uses for a calendar-year league) is refreshed for the wrong season part of the year, and its label (`season_label`: "2025/26") is wrong. | `data/models.py`, `football/seasons.py`, `run_football_pipeline._seasons` | Make "current season" **per league**: a `LeagueSeason` through-model with `is_current`, or read `seasons[].current` from API-Football's `/leagues` endpoint. Label by league calendar type. |
| 🟠 | **Run metadata is still thin.** `StageResult.timings`, row counts and the pull id are computed, then thrown away. `PipelineRun` has none of them; `PARTIAL_SUCCESS` is never set; and a batch's publish gets a **fresh UUID** (`publishing.py:64`), so a publish can't be joined to the runs that caused it. | `data/models.py:67`, `publishing.py`, `pipeline_runner.py` | Add `pull_id`, `rows`, `timings` (JSON), `failures` (JSON) and a `batch_id` to `PipelineRun`; pass the batch id to `publish_log.run_id`. This is also the data a "How this works" page needs. |
| 🟠 | **Refresh dedupe is check-then-act.** `is_locked()` then `enqueue()` (`pipeline_service.py:17,39,64,78`): two quick clicks can queue two tasks; the second fails with `CommandError` and shows as a failed task. | `data/pipeline_service.py` | Deduplicate at enqueue: a unique "pending refresh" row, a `select_for_update` on a singleton, or let the task wait on the lock (`PipelineLock(wait=…)`) and exit quietly as "superseded". |
| 🟠 | **The command handlers are the most complex code in the repo.** `run_football_pipeline.handle` has complexity 23 and 74 statements; `rebuild_football_from_storage.handle` has 19 and 57. There is a lambda with default-argument binding (`execute=lambda run_id, lid=lid, …: results.append(…)`) and the check-only and load branches are interleaved. | `run_football_pipeline.py:112`, `rebuild_football_from_storage.py:64` | Pull a `BatchRunner` service out of the commands (plain Python, tested directly). The commands become argument parsing plus printing. This is also the seam Dagster would wrap. |
| 🟠 | **Redundant, swallowed cache invalidation.** After loading, both commands bump the dashboard cache inside `except Exception: pass` (`run_football_pipeline.py:182-187`, `rebuild_football_from_storage.py:114`). Serving reads only change at publish, and `publishing.publish` already bumps it, so this one does nothing except hide errors. | Both commands | Delete it. |
| 🟡 | `run_dbt` mutates `os.environ["FOOTBALL_DUCKDB_PATH"]` for the call (`gates.py:129`). That's fine in a single-threaded worker, but it is process-global state. | `football/gates.py` | Pass the path through `--vars` or a generated `profiles.yml` in the target dir, as `run_soda` already does with its data-source file. |
| 🟡 | `list_pulls` makes one GET per manifest and per outcome, and `latest_passed_pull` lists *every* pull of a league-season to find one. That's fine at 90 days × a handful of leagues, but O(n). | `raw_store.py` | Keep an index (the warehouse's `pulls` + `pull_outcomes` already *are* one), or write a tiny `latest_passed.json` pointer per league-season. |
| 🟡 | `write_once` is check-then-put; the comment rightly says the lock is the real guarantee. | `raw_store.py` | If Garage supports conditional writes (`If-None-Match: *`), use them and make immutability a property of the store, not of the lock. |
| 🟡 | Leftovers: `load_dotenv()` at import (`object_store.py:38`, `ingest.py:19`), the `MINIO_*` fallbacks, two `get_client` aliases (`ingest.py:24`, `crests.py:66`), the deprecated `rebuild_football_from_minio` command (0% covered), `football/logging_config.py` (0% covered), a stale "Plotly" comment in the CSP settings (`settings/base.py:190`), and redundant local imports in `publishing.publish_at_end` (`publishing.py:57-60`). | various | Delete them in one "remove shims" PR. |
| 🟡 | `crests.py` downloads `logo_url` straight from API data (a URL from a third party). | `football/crests.py:88` | Allow-list the media host. |

### 5.2 dbt project

**What's excellent:** proper staging → intermediate → marts layers; `fixtures_under_test` scoped to the pull being tested; `failed` outranks `passed` on ties; Elo as a dbt Python model that reuses tested pure Python; contracts on every served mart; a test that the `serving` tag set equals `SERVING_MARTS` and the exposure's `depends_on`.

| Sev | Finding | Suggested change |
|:-:|---|---|
| 🟠 | **No SQL linting.** 25 models and no `sqlfluff`. | Add `sqlfluff` (dbt templater, DuckDB dialect) to pre-commit and CI. Consider `dbt-project-evaluator` for structure rules. |
| 🟠 | **No published docs or lineage.** The exposure and contracts exist, but nobody can *see* them. | A CI job runs `dbt docs generate` on the recorded fixtures and publishes to GitHub Pages. Link it from the README. That's a strong "elite" signal for very little work. |
| 🟡 | **Every publish rebuilds every mart** (`CURRENT_SELECT = "fixtures_current+ league_zones"`). The spec measured dbt at 52 of the Pi's 61 s. | That's acceptable now. If history grows, partition marts by league-season (incremental with `delete+insert` on `(league, season)`) and publish only the changed partitions. |
| 🟡 | `stg_fixtures` uses `select distinct *` to collapse duplicates. | Use an explicit `qualify row_number() over (partition by pull_id, fixture_id …) = 1`, plus a `unique` test on `(pull_id, fixture_id)`, so duplicates are *visible* rather than silently merged. |
| 🟡 | The list of served marts lives in four places: `gates.SERVING_MARTS`, `serving.SERVING_INDEXES`, `exposures.yml` and `serving_models.py`. Tests keep them in step. | Derive `SERVING_MARTS` (and possibly the indexes, via `meta:`) from `manifest.json` / `tag:serving`, so the dbt project is the single source of truth. |
| 🟡 | The dbt Python model imports `football.elo`, which works only because the project is installed into the venv. | Document this in `data_modelling/README.md`, which doesn't exist yet: say what the project is, how to run it and its variables (`pull_id`). |

### 5.3 Django: serving reads and the data app

| Sev | Finding | Where | Suggested change |
|:-:|---|---|---|
| 🟠 | **The crest endpoint is a cache-eviction lever.** `/data/crest/<any int>/` does an S3 lookup, a DB lookup and a cache write per unseen id. The file cache is **shared with the season payloads** and capped at 1,000 entries, so a loop over ids evicts the expensive payloads. | `data/views.py:159`, `settings/base.py` `CACHES` | Return 404 for ids not in `serving.dim_team`; give crests their own cache alias; add an NGINX `limit_req` for `/data/`. |
| 🟠 | **The JSON APIs send no HTTP caching headers**, although the data only changes at publish. | `data/views.py` | `ETag` = `publish_log.max(id)` + params, via `django.views.decorators.http.condition`, and `Cache-Control: public, max-age=300`. Returning visitors get free 304s. |
| 🟡 | **Read consistency by retry loop.** `_read` re-reads when a publish lands mid-build (`serving_payload.py:182`). It's correct and tested, but clever. | `data/serving_payload.py` | A simpler alternative: run each builder in `transaction.atomic()` and start with `LOCK TABLE serving.a, serving.b … IN ACCESS SHARE MODE`. The swap then waits for the read (it already has a 5 s `lock_timeout`), and every statement sees one publish. This trades the retry loop for slightly longer publish waits. Keep the current design if you prefer readers never to block the publish, but write the trade-off down (see §5.9, ADRs). |
| 🟡 | `db_table = 'serving"."<mart>'` relies on how Django quotes names. | `serving_models.py` | It's tested, so keep it, but note it in an ADR. Django has no schema support. |
| 🟡 | `PipelineRun.started_at` is `auto_now_add` *and* set explicitly in `run_with_pipeline_run`. | `data/models.py`, `pipeline_runner.py` | Pick one (`default=timezone.now`). |

### 5.4 Security

**What's excellent:** an enforced CSP with nonces and no `unsafe-eval`; `frame-ancestors 'none'` plus `X_FRAME_OPTIONS = "DENY"`; production settings refuse to start without a secret key, hosts or DB credentials; bleach-sanitised markdown; a zip import that rejects absolute or `..` paths and caps members and uncompressed bytes; `secrets.token_urlsafe(32)` invites; case-insensitive unique usernames; no secrets in the history (I checked the first commit's `settings.py`: it reads `DJANGO_SECRET_KEY` from the environment); `detect-secrets` and `bandit` in pre-commit.

| Sev | Finding | Suggested change |
|:-:|---|---|
| 🔴 | **`main` is not protected** (`GET /branches/main` → `"protected": false`), and **none of the sampled PRs (#47, #54, #55, #62, #63, #64) had a review**. Combined with "deploy is `git pull` on the Pi", anything pushed to `main` goes live on the next deploy. | Turn on branch protection (or a ruleset): require the `check` and `e2e` jobs, block force-pushes, require linear history or PRs. Even solo, *required checks* are the point. |
| 🟠 | **No brute-force protection** on `/learning/login/` or `/admin/login/`. | Add `django-axes`, or a small rate limit in NGINX (`limit_req_zone` on the login paths). Consider moving the admin off `/admin/`. |
| 🟠 | **CI supply chain:** actions are pinned by tag, not SHA (`actions/checkout@v7`, `astral-sh/setup-uv@v10.4.2`); there's no `permissions:` block, so the `GITHUB_TOKEN` gets the repo default. | Pin by SHA (Dependabot keeps SHAs current), add `permissions: contents: read` at the top level, and add `pip-audit`/`osv-scanner`. CodeQL is free for public repos. |
| 🟡 | The invite `join` view checks `invite.is_valid` and then saves without a lock, so two simultaneous POSTs can both use one invite. The zip import isn't atomic: a failure on file 50 keeps files 1–49 and their folders. | `select_for_update()` on the invite inside `transaction.atomic()`; wrap the zip import's DB writes in a transaction (and clean up stored objects on failure). |
| 🟡 | `deployment.md:395` names the real SSH user and host and a different path (`~/website/beara_bones`), while the rest of the guide uses `deploy@example.com:/srv/beara_bones`. | Use the placeholders throughout. |
| 🟡 | `style-src 'unsafe-inline'` remains, and its stated reason (Plotly) is gone. | Check whether only htmx needs it now (`htmx.config.includeIndicatorStyles = false`); if so, move to nonces or hashes. |

### 5.5 Frontend

**What's excellent:** no framework and no CDN; an SVG icon sprite with a test for missing icons; text set only via `textContent` in `season.js`; reduced-motion support; view transitions and speculation rules; a payload-size budget test (gzip ≤ 2× the D1 baseline).

| Sev | Finding | Suggested change |
|:-:|---|---|
| 🟠 | **The Monte Carlo projection has no automated tests.** `football_models.js` (fit, Poisson, simulation; seeded RNG) is "checked by hand" under Node. It's deterministic, so it's easy to test. | Convert it to an ES module; add `node --test` with fixed seeds (expected points sum, probabilities sum to 1, a reproducible percentile table); run it in CI. |
| 🟠 | **`season.js` is 3,828 lines in one IIFE**, and it *grew* during Project D (3,785 → 3,828) even though the logic moved to dbt. The removed facts were replaced by payload-decoding code. It has 17 clear sections (race, table, spotlight, scatter, records, projection, Elo, grid…). | Split it into native ES modules (`<script type="module">`, no bundler needed). Add JSDoc types and `tsc --checkJs --noEmit` in CI, and Biome for JS and CSS lint and format. |
| 🟡 | **No automated accessibility checks** (165 `aria-*` attributes across the templates, but nothing verifies them). | Add `axe-core` to the Playwright smoke tests (one `checkA11y` per page), and optionally Lighthouse CI on the three public pages. |
| 🟡 | Templates are excluded from prettier (`.prettierignore`) and have no other formatter. | `djLint` (lint and format for Django templates). |

### 5.6 Testing: objectives, quality and gaps

#### What the tests are trying to prove (and do)

| Objective | How it's tested | Verdict |
|---|---|---|
| Football facts are right (tables, tie-breaks, streaks, Elo, h2h) | dbt **unit tests** (28), **golden files** for 11 fixture league-seasons, the Elo maths pinned to the retired implementation, and a former parity check against the old Python and JS | Excellent |
| Bad data never reaches the site | Gate tests: Soda and dbt **crash = fail**, exact check names asserted, dlt contract refusal, empty pulls | Excellent |
| Raw is immutable; retention is safe | `write_once`, fail-closed `stat`, `plan_prune` keeps each league-season's newest passed pull | Very good |
| Readers see one publish, never half of one | `PublishWhileReadingTests`; swap under lock timeout; rollback leaves no `_next` tables | Very good |
| The page works in a browser with the CSP on | Playwright smoke tests, where **any console error fails** the test | Very good |
| Deploy safety | `check --deploy`, `backup_db` round-trip, MariaDB→Postgres cutover proof | Good (the cutover tests are now historical) |
| The projection maths | — | **Missing** |
| Real S3 behaviour (Garage) | `FakeMinio` only | **Missing** |
| Accessibility and performance | Payload size guard only | **Thin** |
| Invariants over *any* input | Example-based tests only | **Missing** |

#### Test infrastructure findings

| Sev | Finding | Evidence | Suggested change |
|:-:|---|---|---|
| 🔴 | **The coverage floor is enforced nowhere.** CI never runs coverage. Locally, `make coverage` **fails** at the report step (`No source for code: '/tmp/tmp….py'`), because the Django step runs from `beara_bones/` and so **reads no config** (`coverage debug config` → `config_files_read: -none-`). `source`, `omit` and `fail_under` are silently ignored for 374 of the tests. | Appendix A | Run coverage from the repo root with `--rcfile=../pyproject.toml` (or set `COVERAGE_RCFILE`); add `branch = true` and `omit = ["/tmp/*"]`; **raise `fail_under` to 90** (you're at 94); run it in CI and upload `coverage.xml`. |
| 🔴 | **The `test-all` pre-commit hook runs the full suite on every commit**: about **8½ minutes** here (165 s Django + 344 s pytest). That pushes people to `--no-verify`, which defeats the hook. The history has fix-up commits ("Satisfy mypy…", "Format files with prettier", "Fix mypy no-any-return…") that suggest hooks are being skipped. | `.pre-commit-config.yaml:63` | Move it to `stages: [pre-push]`, or drop it and rely on required CI checks. Keep pre-commit under 10 s. |
| 🟠 | **Two test runners, two styles.** Django's `manage.py test` for the apps (unittest classes) and pytest for `tests/`. Coverage has to be stitched together, and the fixtures can't be shared. | Makefile `coverage` target | Move to **pytest + pytest-django** for everything (the unittest-style tests still run unchanged), then add **pytest-xdist** (`-n auto`) and markers (`slow`, `dbt`, `e2e`). The dbt and Soda tests dominate the runtime and parallelise well. |
| 🟠 | **Monolithic test files.** `data/tests.py` is 2,879 lines and 188 tests; `learning/tests.py` 1,863; `home/tests.py` 1,206. Class names like `DataViewsExtendedTests` and `LearningStorageExtendedTests` were named for coverage, not behaviour. | | Make each app's tests a package (`tests/test_views.py`, `test_publishing.py`…) and name classes after the behaviour under test. |
| 🟠 | **Noisy output.** Expected errors and warnings are printed during the run ("Raw-pull retention failed", "Telegram not configured", 4xx request warnings), which hides real problems. | Appendix A | Capture logs in tests (`assertLogs` / `caplog`) and assert on them; set the test log level to `WARNING`, and silence `django.request` 4xx in the test settings. |
| 🟡 | Real-S3 behaviour is untested: error codes, listing and `stat` semantics differ between servers. | `tests/fakes.py` | One CI job with a MinIO (or Garage) **service container**, running the stage end to end. Keep `FakeMinio` for the fast tests. |
| 🟡 | No property-based tests. | | Add **Hypothesis** for invariants over random seasons: `pts = 3W + D`; ΣGF = ΣGA; positions are a permutation of 1..n; within a season Elo is zero-sum (Σ rating change = 0); `plan_prune` never deletes a league-season's newest passed pull. |
| 🟡 | Historical tests still run: `CutoverRoundTripTests` and `DbCountsTests` test a one-time MariaDB cutover that's finished. | `home/tests.py` | Retire them with the cutover runbook (§5.9). |

### 5.7 CI/CD and tooling

Current CI (`.github/workflows/ci.yml`) has two jobs. `check` runs lint plus the Django and pytest suites with Postgres 17; `e2e` runs Playwright. Both are green on every recent `main` push.

| Sev | Finding | Suggested change |
|:-:|---|---|
| 🔴 | **CI runs `uv sync` without `--locked`** (`ci.yml:42,99`). If `pyproject.toml` and `uv.lock` disagree, CI re-locks in its own container and passes, and then `make deploy` (`uv sync --locked`) **fails on the Pi**. The drift is only caught in production. | `uv sync --locked` (or `--frozen`) in both jobs. |
| 🟠 | No `concurrency:` group (superseded pushes keep running), no `timeout-minutes`, and a stale `modernization/**` branch filter. | `concurrency: { group: ${{ github.workflow }}-${{ github.ref }}, cancel-in-progress: true }`; `timeout-minutes: 20`. |
| 🟠 | **mypy in pre-commit runs in an isolated environment** with only `types-requests`, so Django, DuckDB, psycopg and dlt are all `Any` there. Untyped function bodies aren't checked (`annotation-unchecked` notes). `football/` is close to strict already: **8 errors** under `--strict`. | Run mypy in CI via `uv run mypy` (with the project's dependencies) and add `django-stubs`. Turn on `check_untyped_defs`, and `strict = true` for `football.*` through a per-module override. |
| 🟠 | **No deployment automation.** "Deploy on merge" was agreed on 18 Dec. | Simplest safe version: a `systemd` timer on the Pi that fast-forwards to the latest **green** `main` commit (it queries the Actions API) and runs `make deploy`. That's pull-based, so no inbound SSH and no self-hosted runner. Show the deployed SHA in the footer and in `/healthz`. |
| 🟡 | Ruff rules are minimal (`E,F,I,UP,B`). Outside tests, stricter sets find **15 blind `except Exception`**, 2 `try/except/pass`, **5 functions over complexity 10** and 47 local imports. | Add `SIM`, `RUF`, `PERF`, `DJ`, `C90` (max 12), `BLE`, `PTH` gradually; `S` can replace bandit. |
| 🟡 | No release markers: `version = "0.1.0"` forever, no tags, no CHANGELOG. | Tag each deploy (`deploy-2026-12-21.1`) from the deploy step; generate release notes from PR titles. |
| 🟡 | The web server installs dbt, Soda and dlt, because there is one dependency set for everything. | A **uv workspace**: `packages/pipeline` and `packages/site`. The worker installs both; the web server installs only the site. |

### 5.8 Operations and observability

| Sev | Finding | Suggested change |
|:-:|---|---|
| 🔴 | **Backups never leave the Pi** (the docs say "copy them elsewhere too", but nothing does). Restores are documented but never rehearsed automatically. One SD-card or SSD failure loses the vault (user uploads) *and* every backup. | A nightly `restic` or `rclone` copy of `backups/` and the Garage buckets to off-site storage (B2, R2 or another box), plus a monthly CI or cron job that restores the latest dump into a throwaway Postgres and runs `db_counts`. |
| 🟠 | No health endpoint for Uptime Kuma or a deploy check. | `/healthz`: a DB ping, the age of the latest `publish_log`, the deployed SHA, and whether the worker is alive. |
| 🟠 | No error tracking: a production 500 shows up only in `journalctl`. | Self-hosted GlitchTip, or Sentry's free tier, with `sentry-sdk`. The Telegram channel could receive its alerts too. |
| 🟡 | Plain-text logs. | Structured JSON logs (with `run_id` and `pull_id` as fields) make the journal searchable and feed a future lineage page. |

### 5.9 Documentation and knowledge management

**What's excellent:** the README is one of the best I've seen on a personal repo. It is accurate (I checked its claims against the code), shows real commands and real output, and is honest about scope. Docstrings explain *why*. The specs and plans are detailed and dated.

| Sev | Finding | Suggested change |
|:-:|---|---|
| 🟠 | **Decisions are cited but not recorded.** Code and specs cite rulings R4, R6, R7, R9, R10 and R12: 6 times in code and many more in the specs (e.g. `serving_models.py`: "Ruling R7: query one serving table per SQL statement"), but **no file in the repo defines any of them**. They came from a chat session, and a future reader, human or AI, can't look them up. | Add `docs/adr/` with one short ADR per decision (context → decision → consequences), and replace "ruling R7" with "ADR-0007". Backfill the important ones: the single stage function, write-once raw, fail-closed gates, the atomic swap, the one-table-per-statement reads, marts in dbt, Postgres. |
| 🟠 | **`deployment.md` is 773 lines**, and about half of it is one-off rollout runbooks (Project C, Project D parts 1 and 2, the MariaDB cutover) mixed in with the permanent guide. | Move the one-off runbooks to `docs/runbooks/archive/`; keep `deployment.md` to "set up from nothing" and "update". |
| 🟡 | No `AGENTS.md` / `CLAUDE.md`, although **145 of the 224 non-merge commits (65%) carry a Claude co-author trailer** and the house style is very consistent (plain British English, imperative commit subjects, why-focused bodies). | Write those conventions down once: the test commands, the commit style, "never edit the golden files by hand", "every served mart needs a contract and the `serving` tag". It makes every future agent session better. |
| 🟡 | No `CONTRIBUTING.md`, `SECURITY.md`, PR template or `CODEOWNERS`. | Add short ones. The PR bodies are already good; a template just makes that standard. |
| 🟡 | `docs/superpowers/` names the tool rather than the content. | Rename it to `docs/design/` (specs and plans), next to `docs/adr/`. |
| 🟡 | `data_modelling/` has no README. | Explain the layers, how to run it alone, the `pull_id` variable and the Python-model import. |

---

## 6. Commit history and PR review

### 6.1 The shape of the history

| Era | Commits | Character |
|---|---:|---|
| Oct–Dec 2024 (bootstrap) | 26 | Lowercase, vague, duplicated subjects ("Updating main site styling" ×2, "adding security settings" ×2, "switch to uv and add logo" ×2); web-UI edits ("Update base_style.css") |
| Sep 2025 – May 2026 | 57 | Big-bang commits: "Complete multitask modernization streams A–E on pi-foss-htmx" (36 files, ±272k lines including vendored assets), "Football data pipeline: ingest, transform, Soda Core, dbt-duckdb, Plotly dashboard" |
| Dec 2026 | 209 | **Exemplary**: imperative, specific subjects (median 57 characters), bodies that explain *why*, one concern per commit, PR descriptions of 3–4k characters |

Overall, **64% of non-merge commits have a real body** once co-author trailers are stripped (143 of 224). That's far above the norm.

### 6.2 Examples of excellent messages

- `7e490b2 Make write_once fail closed on non-NotFound stat errors`: the safety property *is* the subject.
- `016f304 Re-raise a KeyError from a serving read when no publish landed`, whose body is "Only a publish between a builder's statements is a reason to read again; any other KeyError is a bug and must surface, not serve the empty page."
- `924fbd0 Scrub the bot token from urllib3 debug logs and tighten truncation`

### 6.3 What to improve

| Issue | Example | Suggestion |
|---|---|---|
| **Private jargon in subjects** | `66a7648 Spec: part 1 published 12 tables (ruling R6)`; "D2 review", "Project C rollout" | Say what changed for a reader who never saw the spec: "Record the measured publish size (12 tables) in the marts spec". |
| **Several concerns per commit**, joined with semicolons | `d1dc5cf Fix data page refresh; current season flag; hide playoff rounds`; `a1abb72 Fix the D2 review: rollout block, admin index, payload guard, unstarted season` | Split them. A body with a bullet list is a sign that it's 3–5 commits. |
| **Fix-up commits for tooling** | `f8a0304 Satisfy mypy in the real-dump test`, `86c364c Format files with prettier`, `156f463 Fix mypy no-any-return in test_warehouse` | Fast pre-commit hooks (see §5.6) stop these at source; otherwise `git commit --fixup` + `rebase --autosquash` before merge. |
| **Huge PRs with no review** | #63: **96 files, +31,950 lines**, 0 reviews; #54: 42 files, 0 reviews | Merge each project in phases (the plans already have them). For AI-authored PRs, run a review pass (`/code-review`, or a second agent) and require it as a check. |
| **Merges of `main` into feature branches** | `812df68 Merge main into claude/focused-babbage-oz9b97` | Rebase short-lived branches, or squash-merge them. Choose one merge policy and enforce it in the ruleset. |
| **Inconsistent trailing full stops** | 30 subjects end with "." | Never end a subject with a full stop: a two-line rule in `AGENTS.md`. |

Conventional Commits aren't used, and **I wouldn't switch**: the current prose style reads better. If you want automatic changelogs, take them from PR titles instead.

---

## 7. The road to "elite": a prioritised plan

> [!tip] How to read this
> Each tier is independent and shippable. The effort estimates assume your current pace of evening and weekend sessions with an AI pair.

### Tier 0: an evening, all hygiene (do first)

- [ ] **CI:** `uv sync --locked`; `permissions: contents: read`; SHA-pinned actions; `concurrency` + `timeout-minutes`; drop the `modernization/**` filter.
- [ ] **Branch protection / ruleset on `main`**: required checks `check` and `e2e`; no force-pushes.
- [ ] **Fix coverage:** rcfile path, `branch = true`, `/tmp/*` omitted, `fail_under = 90`, run in CI.
- [ ] **Move the `test-all` hook to `pre-push`** (or delete it).
- [ ] **Remove shims and dead code:** `settings_dev.py` (and point the Makefile at `settings.dev`, as CI already does), `rebuild_football_from_minio`, the `get_client` aliases, `MINIO_*` fallbacks, `load_dotenv()` at import, `logging_config.py` if unused, the stale Plotly comment, the redundant cache bump plus `except: pass`, and the duplicate imports in `publishing.py`.
- [ ] Placeholders in `deployment.md:395`.

### Tier 1: a weekend, closing the functional gaps

- [ ] **Scheduled refresh** (`systemd` timer) + **Uptime Kuma heartbeat** + dbt **source freshness**.
- [ ] **Off-box backups** + a monthly **automated restore test**.
- [ ] **Login throttling** (`django-axes` or NGINX `limit_req`).
- [ ] **Per-league current season** (and season labels).
- [ ] **Run metadata:** persist `StageResult` (rows, timings, failures, `pull_id`) and a `batch_id` shared with `publish_log`.
- [ ] Crest 404s for unknown teams + a separate cache; **ETags** on the JSON APIs.
- [ ] `docs/adr/` with the R-rulings backfilled; `AGENTS.md`; runbooks moved to an archive.

### Tier 2: "Project E", the showcase layer

- [ ] **"How this works" page**: the lineage graph (Mermaid or the dbt manifest), the last run per league-season with rows and timings, gate results, freshness and the publish history. That's the single most visible thing for all three audiences.
- [ ] **dbt docs on GitHub Pages** + `sqlfluff` + `dbt-project-evaluator`.
- [ ] **One test runner:** pytest + pytest-django + xdist; split the test monoliths; quiet logs; Hypothesis invariants.
- [ ] **Frontend:** split `season.js` into ES modules; `node --test` for `football_models.js`; `tsc --checkJs`; Biome; axe-core in Playwright.
- [ ] **Typing:** mypy in CI with `django-stubs`; strict for `football.*`.
- [ ] **uv workspace** to split the pipeline and site dependencies.
- [ ] Refactor the command `handle()` methods into a tested `BatchRunner`.

### Tier 3: stretch goals that make it stand out

- [ ] **Pull-based deploy on green `main`**, with the deployed SHA in the footer and `/healthz`; tag each deploy.
- [ ] **Dagster** over `stages.py`, if you still want the asset-graph UI. The stage function is already the right seam, and partitions map to league × season. After Tier 1, though, the *need* is much smaller: this is now a portfolio choice, not a fix.
- [ ] A **MinIO/Garage service container** job for real-S3 end-to-end runs.
- [ ] **OpenSSF Scorecard** badge, CodeQL, `pip-audit` in CI.
- [ ] Lighthouse CI budgets on `/`, `/data`, `/about`.
- [ ] DuckLake for the warehouse (time travel over the raw pulls), only if it's fun.

```mermaid
gantt
  dateFormat  YYYY-MM-DD
  title Suggested order
  section Tier 0
  CI + protection + coverage + hooks + shims :t0, 2026-12-22, 2d
  section Tier 1
  Schedule + heartbeat + freshness :t1a, after t0, 2d
  Backups + restore test :t1b, after t0, 2d
  Security + per-league season + run metadata :t1c, after t1a, 3d
  ADRs + AGENTS.md :t1d, after t0, 1d
  section Tier 2
  How this works page + dbt docs :t2a, after t1c, 4d
  Test runner + frontend modules + typing :t2b, after t1c, 5d
  section Tier 3
  Deploy on green + tags :t3a, after t2a, 2d
  Dagster (optional) :t3b, after t3a, 5d
```

---

## 8. Questions worth deciding

1. **Schedule:** how fresh must the page be on a match day? Twice daily, or every 30 minutes during match windows? This decides between a timer and a sensor/Dagster, and it sets your API quota budget.
2. **Review policy for AI-authored PRs:** do you want a mandatory automated review pass as a required check, or human review for anything over N files?
3. **Read consistency:** do you prefer the current "readers never block a publish" retry loop, or "a publish waits up to 5 s for readers" with plain transactions? Either is defensible; write the choice down as an ADR.
4. **Per-league seasons:** are calendar-year leagues staying? If so, Tier 1's season fix matters; if not, document the August–May assumption and drop them.
5. **Dagster:** once a timer and heartbeat exist, is the asset UI still worth a service on the Pi, or does the "How this works" page tell the story better?

---

## Appendix A — What I ran

All on a cloud container, Python 3.14.6 (from `.python-version`), with the dependencies from `uv.lock`. Postgres was **16** locally (CI and production use 17); no test failed because of that.

| Command | Result |
|---|---|
| `SKIP=test-all pre-commit run --all-files` | **All hooks passed** (ruff, ruff-format, detect-secrets, prettier, bandit, mypy, YAML, whitespace) |
| `manage.py test` (via `make coverage`) | **Ran 374 tests in 165 s: OK** |
| `pytest tests/` (via `make coverage`) | **259 passed in 344 s** |
| `manage.py test e2e` (Playwright, headless Chromium) | **Ran 24 tests in 56 s: OK (1 skipped, the opt-in page dump)** |
| `make coverage` report step | **Failed:** `No source for code: '/tmp/tmp….py'` (exit 2) |
| `coverage report -i` (omitting `/tmp/*`) | **94% total**; lowest: `rebuild_football_from_minio.py` 0%, `logging_config.py` 0%, `scripts/build_icon_sprite.py` 59%, `seasons.py` 71%, `ingest.py` 77%, `learning/views/uploads.py` 79% |
| `coverage debug config` from `beara_bones/` | `config_files_read: -none-` (the pyproject config isn't used in that step) |
| `mypy beara_bones football` | Success, with `annotation-unchecked` notes on untyped command handlers |
| `mypy football --strict` | 8 errors in 4 files |
| `ruff --select C901,BLE001,S110,…` (outside tests) | 5 × C901, 3 × PLR0912, 3 × PLR0915, 15 × BLE001, 2 × S110, 47 × PLC0415 |
| `gh api …/branches/main` | `"protected": false` |
| `gh api …/actions/runs?branch=main` | Last 15 runs: all `success`; recent `check`+`e2e` take ~7–8 min |
| `gh api …/pulls/{47,54,55,62,63,64}/reviews` | 0 reviews each; #63 changed 96 files (+31,950/−410) |
| History secret scan (first commit and `SECRET_KEY` / password literals) | Nothing real found: the settings read from the environment, and the test and compose credentials are marked `allowlist` |

## Appendix B — Inventory

| Path | What | Size |
|---|---|---|
| `football/` | Pipeline package: extract, raw store, warehouse (dlt), gates (dbt/Soda), stages, serving publish, retention, lock, notify, Elo | 21 modules, 2,415 lines |
| `data_modelling/` | dbt-duckdb: staging (3), intermediate (4 incl. 2 Python models), marts (13), seed, exposure | 28 unit tests, 39 generic tests |
| `beara_bones/data/` | Football page, JSON APIs, serving read models and payload, pipeline admin, commands | `serving_payload.py` 631 lines; `season.js` 3,828; `football_models.js` 374 |
| `beara_bones/learning/` | Invite-only vault: markdown with wikilinks, PDFs, full-text search, zip import/export | 4,426 lines incl. tests |
| `beara_bones/home/` | Landing, about, Uptime Kuma status, Netdata vitals, backups, case-insensitive auth | |
| `tests/` | pytest for the pipeline + recorded API page + 11 golden league-seasons | 259 tests |
| `docs/` | README images, deployment guide (773 lines), 18 Dec review, 4 specs + 4 plans | |
| CI | `ci.yml` (check, e2e), Dependabot (uv + actions, grouped) | |

## Appendix C — File references used in this report

`football/stages.py:92` · `football/gates.py:129` · `football/serving.py` · `football/raw_store.py` · `football/extract.py` · `football/object_store.py:38` · `football/ingest.py:19,24` · `football/crests.py:66,88` · `football/seasons.py` · `beara_bones/data/models.py:40,67` · `beara_bones/data/views.py:159` · `beara_bones/data/serving_payload.py:182` · `beara_bones/data/publishing.py:57-64` · `beara_bones/data/pipeline_service.py:17,39,64,78` · `beara_bones/data/management/commands/run_football_pipeline.py:112,182-187` · `beara_bones/data/management/commands/rebuild_football_from_storage.py:64,114` · `beara_bones/learning/views/auth.py:42` · `beara_bones/learning/zip_utils.py:34` · `beara_bones/beara_bones/settings/base.py:190` · `.github/workflows/ci.yml:42,99` · `.pre-commit-config.yaml:63` · `pyproject.toml:63-69` · `docs/deployment.md:395`
