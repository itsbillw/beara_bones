# beara_bones: a review for "elite"

_18 December 2026. Read-only review of `main` plus the `projection-uncertainty` branch. Nothing has been changed._

This is written to be read slowly. Section 1 is the one thing to take away. Sections 2–4 back it up. Section 5 is a tool-by-tool look at what to keep, change or add. Section 6 offers three end states, and section 7 a running order. Section 8 is a set of questions for you to think about before we pick a direction.

---

## 1. The one-paragraph version

The web side of this repo is already modern and well made: Django 6.1 with the built-in Tasks framework, Granian, uv, a strict CSP, no frontend framework, Playwright tests, and pre-commit with ruff, mypy and bandit. Little there needs to change. **The data pipeline is the weak spot, and the problem isn't the choice of tools. It's how they're wired.** The pipeline the README draws (API → raw S3 → DuckDB → Soda → dbt → database) is not what runs in production. The production path skips DuckDB, Soda and dbt entirely. The dev path runs them, but nothing waits on their verdict, and the database is loaded from Python rows that never pass through dbt. The real modelling (league tables, form, Elo, projections) happens in Django Python and about 4,200 lines of browser JavaScript, outside the modelling layer. To make the pipeline something to show off, the main work is **making the stages real and load-bearing**: one orchestrator, an immutable raw layer, dbt as the place where football logic lives, and quality checks that actually stop a bad load. Tool swaps come second, and the case for most of them is weaker than it first looks.

---

## 2. What's already good (keep it)

Worth saying first, because some of these are things to protect while making changes.

- **uv, a single `pyproject.toml` and `uv.lock`.** This is current best practice.
- **Django 6.1 Tasks with `django-tasks-db`.** Background jobs with no Redis or Celery is the right call for a Pi.
- **Granian over WSGI, NGINX for static files and headers.** Lean and modern.
- **No-framework frontend:** native `<dialog>`, popovers, view transitions, HTMX, self-hosted assets and a strict CSP with nonces. This is a strong showcase in its own right.
- **Test breadth:** about 4,700 lines of tests across Django, pytest and Playwright, with console errors failing e2e tests. Coverage has a floor of 70%.
- **`fixtures_table.COLUMNS`** is a single typed schema for the flat table, and Parquet read-back is careful about schema drift in old files (`from_parquet_bytes` uses `TRY_CAST` and fills missing columns).
- **The ingest adapter abstraction** (`IngestAdapter`, with RapidAPI and "replay from storage") is the right shape, and so is `rebuild_football_from_storage`: you can reload without calling the API.
- **`PipelineRun`** records every run. That's the start of run metadata.
- **CI runs dbt and Soda.** Most hobby repos don't get this far.

---

## 3. The pipeline as drawn vs the pipeline as run

### 3.1 There are two orchestrators, and they disagree

| Path                                                                                    | Entry point                                                                                      | Ingest | Transform | DuckDB | Soda         | dbt          | Load DB          | Processed Parquet |
| --------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------ | ------ | --------- | ------ | ------------ | ------------ | ---------------- | ----------------- |
| **Dev / one-off:** `make pipeline`                                                      | `football/pipeline.py`                                                                           | ✅     | ✅        | ✅     | ⚠️ warn only | ⚠️ warn only | ✅ (from Python) | ✅                |
| **Production:** `make pipeline-all`, admin button, page refresh button, background task | `run_football_pipeline` management command (`data/management/commands/run_football_pipeline.py`) | ✅     | ✅        | ❌     | ❌           | ❌           | ✅ (from Python) | ✅                |

So the path that feeds the live site has **no quality gate and no modelling step**. The docstring at the top of `run_football_pipeline.py` says so itself: "ingest → transform → load to MariaDB → upload processed Parquet".

### 3.2 Even where dbt and Soda run, nothing waits on them

In `football/pipeline.py`:

- A Soda failure logs `"Soda contract verify had failures"` and carries on.
- A dbt failure logs a warning and carries on.
- `_load_to_mariadb_and_storage(rows, …)` loads the `rows` list returned by `run_transform()`. That's the Python output of the transform. **dbt's `fct_fixtures` is built and then never read by anything.** It's a dead end on the lineage graph.

### 3.3 The dbt workaround is now dead code

`football/build_views.py` hand-writes the same two views as the dbt models, "avoids dbt-duckdb segfault on Python 3.13". I copied `data_modelling/` to a scratch folder, seeded it with the CI script and ran `dbt build` with the locked versions (dbt-core 1.12.8, dbt-duckdb 1.11.1, duckdb 1.5.6, Python 3.13). It passed cleanly in 0.46 s. The segfault is gone, so `build_views.py` and its tests are now a second copy of the dbt models that can drift from them.

### 3.4 dbt is very thin

- Two models (`stg_fixtures`, `fct_fixtures`), both views.
- **No tests at all.** `dbt build` reports `PASS=2`: those are the two models, with zero tests.
- No column docs, no model contracts, no source freshness, no exposures, no unit tests.
- `stg_fixtures` drops `halftime_home`, `halftime_away` and `referee`, which the site now uses (the game-state work).
- `profiles.yml` points at `../data/football/football.duckdb`, a local file that holds **one league-season at a time**: `load_csv_to_duckdb` does `CREATE OR REPLACE TABLE fixtures` from a single `fixtures.csv`. So the warehouse can never hold more than the last run.
- `data_modelling/.user.yml` (dbt's anonymous user id) is committed. It belongs in `.gitignore`.

### 3.5 The football logic lives outside the modelling layer

| Logic                                                                    | Where it lives today                                                            |
| ------------------------------------------------------------------------ | ------------------------------------------------------------------------------- |
| Match state (played, live, cancelled), team identity, regular vs playoff | `data/season.py`, `football/rounds.py`, `data/loading.py`                       |
| League table and tie-breaks                                              | `data/season.py` (`standings`) **and** `season.js` (`tableAt`, `compareTotals`) |
| Table at every matchweek, form, streaks                                  | `season.js` (`buildSnapshots`, `currentStreak`, …)                              |
| Elo across seasons                                                       | `data/elo.py`                                                                   |
| Half-time game state, attack and defence model, Monte Carlo projection   | `football_models.js`                                                            |
| Head-to-head                                                             | `data/season.py`                                                                |

Some of this belongs in the browser: the Monte Carlo projection and anything interactive. But tables by matchweek, form, Elo and head-to-head are **deterministic facts about the data**. In a showcase pipeline those are the marts. Today the table logic is written twice, once in Python and once in JavaScript.

### 3.6 Soda checks the wrong thing, in the wrong place

- The contract (`football/soda/contracts/fixtures.yaml`) runs against the single-league CSV table. It checks for non-empty, `fixture_id` present and unique, and a few non-null columns. That's a good start but shallow.
- The CI job seeds DuckDB with **one row, using a schema that differs from production**: `date` is `DATE` where the real table has `TIMESTAMPTZ`, and `halftime_*` and `referee` are missing. CI is checking a table shaped differently from the real one.
- Missing checks that would catch real API problems:
  - Row count against the expected count (a 20-team league has 380 fixtures).
  - Finished matches (`FT`, `AET`, `PEN`) must have both scores.
  - Goals must be ≥ 0, and half-time goals ≤ full-time goals.
  - `status_short` must be in the known set.
  - Each team must play every other team home and away.
  - Freshness: for the current season, the newest finished fixture is recent.

### 3.7 The raw layer isn't immutable

- `raw/league_{league}_season_{season}.json` is **overwritten on every run**. There's no history, so you can't replay "what did the API say last Tuesday?", diff two pulls, or audit a correction the API made.
- No metadata is stored with it: no ingest time, request parameters, page count, HTTP status, quota headers or pipeline run id.
- Pages are merged in memory before saving, so the stored object isn't exactly what the API returned.
- `FOOTBALL_INGEST_SOURCE=auto` falls back silently to re-reading the stored raw file when `RAPIDAPI_KEY` is missing. A production box with a lost key would report SUCCESS on stale data.

### 3.8 Reliability gaps

- **Non-atomic load.** `load_fixtures` deletes a league-season and then bulk-inserts, without `transaction.atomic()`. If the insert fails, that league-season is empty on the live site. Readers can also catch it half-way.
- **No retries or backoff** on API calls, and no handling of rate limits (HTTP 429) or quota.
- **Side effects in transform.** `run_transform` calls `sync_crests_from_response`, so "transform" also downloads images. Ingest does the same.
- **Lock races.** `pipeline_service` checks `lock_file.exists()` and then enqueues. Two clicks can queue two tasks; the second then fails on the lock instead of being deduplicated. Stale locks (after a crash or kill -9) are never reclaimed; `is_stale_lock` exists but nothing acts on it.
- **`PipelineRun`** has no row counts, durations per stage, check results or data version. `PARTIAL_SUCCESS` is defined but never set.
- **Errors are swallowed** with `except Exception: pass` around cache invalidation.

### 3.9 Layering

- `football/` is meant to be a plain Python package, but it imports the Django app (`django_bridge.ensure_django()`, then `data.loading`, `data.models`). The pipeline depends on the web app, which is the wrong way round.
- Every module calls `load_dotenv()` at import time.
- The production web server's virtualenv installs dbt, Soda, DuckDB and Pillow because there is one dependency set for everything.

---

## 4. A picture of it

**Today (production path):**

```
API-Football ──▶ raw JSON (S3, overwritten) ──▶ Python flatten ──▶ MariaDB ──▶ Django + 4k lines of JS do the modelling
                                                    └──▶ processed Parquet (S3)
```

**Today (dev path):** the same, plus a CSV → DuckDB → Soda (warn) → dbt (warn) branch that nothing downstream reads.

**What "elite" would look like (tool choices open, see section 5):**

```
                    ┌──────────────────── one orchestrator, one run id, partitions = league × season ───────────────────┐
API-Football ──▶ RAW (S3, immutable, append-only, + manifest)
                   │
                   ▼
               DuckDB reads raw JSON straight from S3
                   │
                   ▼
   dbt  staging ──▶ intermediate ──▶ marts (fixtures, team-match, standings by round, form, Elo, h2h)
          ▲  contracts / unit tests / data tests        │
          │                                             ▼
   Soda: contract gate on raw→staging          Soda/dbt: gate on marts ──✗──▶ stop, keep yesterday's data
                                                        │ ✓
                                                        ▼
                                        Serving tables (atomic swap) ──▶ Django (thin) ──▶ browser (interactive only)
                                                        │
                                                        ▼
                                  Run metadata, check results, lineage ──▶ a public "How this works" page
```

---

## 5. Tool by tool

For each layer: what's there, whether to change it, and the options. Each **Pick** is my recommendation. Take them as starting points for the questions in section 8.

### 5.1 Orchestration (Make, `football/pipeline.py` and the management command)

The biggest gap. Two hand-rolled orchestrators that disagree, with a file lock and a Django model for state.

| Option                                                                | What it gives you                                                                                                                                                                                                                                                                              | Costs                                                                                                                                                                                      |
| --------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **A. One plain-Python orchestrator** (keep the stack, fix the wiring) | A single `run(league, season)` used by Make, the admin and the task. dbt called in-process with `dbtRunner`. Stages return results, and a failed check stops the run.                                                                                                                          | You still own retries, partitions, lineage and a UI. Not much to show beyond "it's correct".                                                                                               |
| **B. Dagster** (asset-based)                                          | Assets map one-to-one to the stages. **Partitions** fit league × season exactly. `dagster-dbt` turns each dbt model into an asset. **Asset checks** are a first-class quality gate (Soda or dbt tests can feed them). Lineage UI, run history, schedules, sensors and backfills come built in. | A webserver and daemon to run, and a few hundred MB of RAM. It's fine on a Pi 4 or 5 with 4 GB or more, but it's another service. Adds a second "run state" store alongside `PipelineRun`. |
| **C. Prefect**                                                        | Lighter, Pythonic flows and tasks, decent UI.                                                                                                                                                                                                                                                  | Task-centric rather than data-centric. Weaker dbt integration and lineage than Dagster.                                                                                                    |
| **D. Airflow**                                                        | Industry-recognised.                                                                                                                                                                                                                                                                           | Heavy and dated for this size. Not recommended.                                                                                                                                            |

**Pick: Dagster**, if the goal is to _show_ a data platform. Its asset graph _is_ the diagram in the README, made live, and partitions plus asset checks are exactly the two things this pipeline lacks. If running another service on the Pi is a hard no, do **A** now and keep the stage functions pure, so moving to Dagster later is a thin wrapper.

### 5.2 Ingestion (`requests` and a hand-written paginator)

| Option                   | Notes                                                                                                                                                                                                                                                                        |
| ------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Keep it, harden it**   | `httpx` with `tenacity` retries, 429 and quota handling, store each page as-is, write a manifest. Fine, and shows that you understand the problems.                                                                                                                          |
| **dlt (data load tool)** | A declarative REST API source with pagination, retries, incremental loading and schema inference and evolution. Loads to S3 (filesystem) and DuckDB, and adds load metadata (`_dlt_load_id`) for lineage. Strong "modern data stack" signal, and it plays well with Dagster. |
| Airbyte, Meltano, Singer | Too heavy for one endpoint.                                                                                                                                                                                                                                                  |

**Pick: dlt, _or_ hardened hand-rolled code.** This is a real fork in the road, about what you want to demonstrate (question 3). Either way, the **raw layer changes**:

```
s3://football/raw/api_football/fixtures/
    league=39/season=2025/ingested_at=2026-12-18T06:00:00Z/
        page-001.json      ← byte-for-byte API response
        _manifest.json     ← request params, status, headers (quota), run_id, sha256
```

It's append-only, with a lifecycle rule if space matters. "Latest" becomes a query, not a key that gets overwritten.

Also move crest syncing into its own asset or step, out of ingest and transform.

### 5.3 Storage and the "warehouse" (DuckDB file, CSV hop)

DuckDB is the right engine here: in-process, fast, ARM-friendly and fashionable for good reasons. **Keep it.** Change how it's used:

- **Drop the CSV hop.** DuckDB's `httpfs` extension can read `read_json('s3://football/raw/…/*.json')` straight from Garage. dbt's staging model then _is_ the flatten step, and `football/transform.py`'s Python flattening moves into SQL. That makes the lineage honest: raw → dbt → marts.
- **Hold every league and season in the warehouse**, not just the last one run. Incremental models or a partition column handle that.
- **Consider DuckLake** (DuckDB's lakehouse format, with Parquet data in S3, a catalog in SQLite, Postgres or DuckDB, plus snapshots and time travel). It's the most current "lakehouse on a Pi" story and pairs naturally with Garage. Apache Iceberg would be the heavier, more enterprise-recognised alternative. Either is optional. A DuckDB file kept on disk, plus Parquet exports in S3, is already respectable.

### 5.4 Modelling (dbt-core)

The tool is fine. The usage is where all the opportunity is.

**Stay on dbt-core vs move to SQLMesh?** SQLMesh has real technical merits: virtual environments, column-level lineage, built-in unit tests and plan/apply. The modelling-tool market went through consolidation in 2025 (Fivetran acquired Tobiko, which makes SQLMesh, and Fivetran and dbt Labs agreed to merge), so check where both stand before betting on either. For a portfolio piece, dbt is still the tool most readers will recognise and value. **Pick: stay on dbt-core**, and use it the way a strong team would:

- **Layers:** `staging` (one model per source, rename and cast only) → `intermediate` (for example `int_team_matches`: one row per team per match, the "long" shape that makes everything else easy) → `marts`.
- **Marts worth building:** `fct_fixtures`, `fct_team_match`, `fct_standings_by_round` (the table after every matchweek, which today `season.js` computes on every page load), `fct_form`, `fct_elo_ratings`, `fct_head_to_head`, `dim_team`, `dim_league_season`.
- **Elo as a dbt Python model.** dbt-duckdb supports Python models, and Elo is iterative, so it's a natural fit and a nice thing to show.
- **Tests:** generic tests (unique, not_null, accepted_values, relationships), **unit tests** (dbt 1.8+) for the table tie-breaks and Elo with hand-made fixtures, and **model contracts** (`contract: enforced: true`) on the marts Django reads.
- **Source freshness** on raw.
- **Exposures** declaring the Django football page as a consumer.
- **Docs:** `dbt docs generate`, published (see 5.8).
- **SQL linting:** `sqlfluff` with the dbt templater, in pre-commit.
- Delete `build_views.py`.

### 5.5 Data quality (Soda Core 4)

| Option                              | Notes                                                                                                                                                                                                              |
| ----------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **Keep Soda, make it a real gate**  | Soda contracts at the _boundary_ (raw → staging: "is the data the API sent fit to use?"), dbt tests for the _transformation_ ("is my logic right?"). That's a clean, explainable split. Store the results per run. |
| dbt tests only, plus **Elementary** | One tool fewer. Elementary adds anomaly detection (volume, freshness) and a nice HTML report. Elementary is a dbt package, so it all lives in the dbt project.                                                     |
| Great Expectations                  | Heavier, and its popularity has faded. Not recommended.                                                                                                                                                            |
| Pandera                             | Good for Python dataframes; less relevant once flattening moves to SQL.                                                                                                                                            |

**Pick: keep Soda, as a blocking gate at the source boundary, with richer checks (see 3.6), plus dbt tests on the models.** Showing that you know _where_ each kind of check belongs is more impressive than any single tool. If you find two quality tools awkward to explain, dbt tests with Elementary is the honest simplification.

### 5.6 Serving layer (MariaDB and `Fixture`)

Today the pipeline writes into Django's own `Fixture` table, through Django's ORM, from the pipeline package.

| Option                                         | Notes                                                                                                                                                                                                                                                                               |
| ---------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Load marts into serving tables, atomically** | Write into `*_next` tables, then swap in a transaction (or the delete and insert inside `transaction.atomic()`, at minimum). DuckDB can `ATTACH` MySQL/MariaDB or Postgres and write directly, so no ORM row loop. Django models become `managed = False` read models of the marts. |
| Django reads DuckDB or Parquet directly        | Simplest, and cuts out a copy. But DuckDB allows one writer, so a refresh would block or break readers unless you swap files. Fine for read-mostly, awkward otherwise.                                                                                                              |
| **Switch MariaDB to Postgres**                 | Postgres is the default pick for Django and for data work (better JSON, window functions, a mature DuckDB extension). Worth doing at some point; not urgent, and it isn't a data-pipeline change.                                                                                   |

**Pick: marts → serving tables with an atomic swap**, with the pipeline owning those tables and Django only reading them. That fixes the layering inversion (3.9) too: the pipeline no longer needs to import Django. Postgres as a separate, later decision.

### 5.7 The web app (Django)

Already modern. Small things:

- `django-stubs` for mypy, and turn on `strict` gradually.
- More ruff rules: `S` (security, so bandit could go), `SIM`, `PTH`, `RUF`, `DJ`, `PERF`.
- Deduplicate pipeline tasks properly, with a database row or advisory lock instead of `lock_file.exists()`, and reclaim stale locks.
- Tidy-ups: `settings_dev.py` shim vs `settings/dev.py` (CI uses one, Make uses the other); the deprecated `rebuild_football_from_minio` command and `MINIO_*` fallbacks; `get_client` compatibility aliases; `__import__("io")` in `ingest_adapters.py`; `load_dotenv()` at import time.
- **Split the dependencies** with a **uv workspace**: `packages/pipeline` (dlt or ingest, dbt, Soda, DuckDB) and the web app as separate members with separate dependency sets. The web server then doesn't install dbt and Soda, and the boundary is enforced by packaging rather than by convention.

### 5.8 Frontend analytics and reporting

`season.js` is a 3,756-line IIFE, and `football_models.js` is "checked by hand" under Node.

- Move the deterministic maths to marts (5.4). The payload then carries precomputed standings by round and Elo, and `season.js` shrinks to drawing and interaction.
- Keep the Monte Carlo projection client-side; it's genuinely interactive. Make `football_models.js` an **ES module** with **`node --test` unit tests** in CI, type-checked with JSDoc and `tsc --checkJs`. That's no build step, so it fits the no-framework ethos.
- **Biome** for JS and CSS lint and formatting (one fast tool, alongside or replacing prettier).
- **A "How this works" page** on the site: the live lineage graph, the last run per league-season with row counts and durations, check results with pass, warn or fail, and data freshness. This is the single most visible thing you could add for the "showcase a robust pipeline" goal: visitors _see_ the pipeline working rather than reading about it. Feed it from run metadata (5.9), and link to the published dbt docs.
- Optional: **Evidence.dev** or **Observable Framework** for a separate, static "data notebook" built from the marts. Nice, but it overlaps with what the site already does well. I'd skip it.

### 5.9 Observability and run metadata

- One **run id** across every stage, stored in the raw manifest, in each table (`_run_id`, `_loaded_at`) and in `PipelineRun`.
- Extend `PipelineRun` (or use Dagster's run storage) with per-stage timings, rows in and out, check results and API quota remaining.
- **Structured JSON logs.** With Dagster or dbt, **OpenLineage** events come almost for free if you ever want a lineage backend.
- Alerting on failure: Uptime Kuma is already running. A push monitor ("heartbeat") from the pipeline would catch a pipeline that silently stops.

### 5.10 CI/CD and testing

- **Make CI run the real pipeline end to end on recorded data:** commit a few real API responses (trimmed) as fixtures, replay them through ingest (the storage adapter already exists) with a local S3 (Garage or MinIO in a service container, or `moto`), then run dbt build, Soda and the load. Delete `ci_seed_football_duckdb.py` and its drifted schema.
- **dbt "slim CI"** (`--select state:modified+`) once there are enough models to matter.
- The `test-all` pre-commit hook runs the whole suite on every commit; consider moving it to `pre-push`.
- **Deployment:** `make deploy` over SSH by hand works. A GitHub Actions deploy job (self-hosted runner on the Pi, or over Tailscale) on merge to `main` would close the loop. It's optional, but it's what "elite" usually means.
- Python 3.14 is out; bump once dbt and Soda support it.

---

## 6. Three end states

### Option 1: "Make it true" (same tools, wired correctly)

One orchestrator in plain Python, immutable raw, DuckDB reading raw directly, dbt with real layers and tests and contracts, Soda as a blocking gate, atomic serving load, run metadata, a "How this works" page, end-to-end CI on recorded data.

- **Pros:** No new services on the Pi. Every claim in the README becomes true. Smallest learning curve.
- **Cons:** Retries, partitions, backfills and lineage UI are hand-built. Less "modern data platform" signal.
- **Size:** A few focused weeks of evenings.

### Option 2: "Modern lakehouse-lite" (my recommendation)

Option 1, plus **Dagster** as the orchestrator (league × season partitions, `dagster-dbt`, asset checks fed by Soda and dbt tests), **dlt** for ingestion into an immutable S3 raw layer, optionally **DuckLake** for the warehouse, and a **uv workspace** splitting pipeline from web.

- **Pros:** Every tool is current and widely recognised. The asset graph _is_ the README diagram. Partitions and backfills replace `--all-seasons` loops. A very strong portfolio story: ingestion, storage, modelling, quality, orchestration and serving each done properly with a named, modern tool.
- **Cons:** One more always-on service (Dagster) on the Pi. More moving parts to keep current. Some of your hand-written code (adapters, locking, `PipelineRun`) is replaced rather than improved.
- **Size:** Option 1 plus roughly as much again. It can be staged so the site never breaks.

### Option 3: "Swap the stack"

SQLMesh instead of dbt, Postgres instead of MariaDB, Elementary instead of Soda, Prefect or Dagster.

- **Pros:** Arguably the technically nicest tools in places.
- **Cons:** Lots of churn for less recognition. dbt remains the lingua franca. I'd only do this for a specific reason (for example, wanting to learn SQLMesh).

---

## 7. Suggested running order (whichever option)

Each step is shippable on its own, and the early steps are needed by every option.

1. **Quick fixes, no design needed:** wrap `load_fixtures` in `transaction.atomic()`; delete `build_views.py` and its tests; `.gitignore` `.user.yml`; fail the run when Soda or dbt fail; stop the silent `auto` ingest fallback in production.
2. **One orchestrator:** the management command and `make pipeline` call the same stage functions, so production runs Soda and dbt.
3. **Immutable raw layer** with a manifest and run id.
4. **dbt takes over flattening:** DuckDB reads raw JSON from S3; staging replaces `transform.py`; the warehouse holds all leagues and seasons.
5. **dbt marts and tests:** `int_team_matches`, standings by round, form, Elo (Python model), h2h; unit tests, contracts, freshness, exposures.
6. **Serving from marts:** atomic swap into read-only Django models; slim the season payload; delete duplicated table logic from Python and JS.
7. **Quality as a gate,** with richer Soda contracts, results stored per run.
8. **CI end to end** on recorded API data.
9. **"How this works" page** with lineage, runs and checks.
10. _(Option 2)_ Dagster, dlt, uv workspace, DuckLake.
11. **Frontend tidy:** `football_models.js` as an ES module with `node --test`, Biome.

---

## 8. Questions to reflect on

These are the decisions that change what gets built. No need to answer them all at once.

1. **Who is the audience for the showcase?** A hiring manager skimming the README, a data engineer reading the code, or a visitor to itsbillw.eu? The first wants recognisable tool names and a clear diagram, the second wants correctness and tests, and the third wants the "How this works" page.
2. **Is one more always-on service on the Pi acceptable?** This decides Option 1 vs Option 2 more than anything else. (Which Pi model and how much RAM?)
3. **What do you want to demonstrate about ingestion:** that you can _build_ a robust API client (hardened hand-rolled code), or that you know the modern _tools_ (dlt)?
4. **Where should football logic live?** I've argued for dbt marts with the browser doing only interactive work. Do you agree, or do you like that the browser does the maths, since it's part of the frontend showcase?
5. **How much history do you want to keep?** Append-only raw means every pull is kept forever, which is cheap at this size, but it's a policy choice.
6. **Should the quality gate block a load, or load with a warning shown on the page?** "Keep yesterday's good data and show a banner" is the grown-up answer for a live site, but it's your call.
7. **MariaDB → Postgres:** worth doing as part of this, or a separate project?
8. **How far should automation go:** automatic deploy on merge to `main`, and a scheduled refresh (Dagster schedule, systemd timer or Django task)? Right now nothing seems to schedule the refresh; it's started by hand or by the buttons. Is that deliberate?

---

## 9. Decisions so far (18 December 2026)

- **Audience:** all three. That means a clean, readable README, solid code that follows data best practices, and a site that works for an ordinary visitor.
- **Direction:** Option 2. The Pi is a Pi 4 with 8 GB, so one more service is fine.
- **Ingestion:** both. A hand-built, hardened extractor lands byte-exact raw pages in S3. dlt loads raw into DuckDB, handling schema evolution and load metadata.
- **Football logic:** moves to dbt marts. The browser keeps only interactive work, such as the Monte Carlo projection.
- **History:** keep some (proposed retention: every pull for 90 days, plus a final snapshot of each finished season forever).
- **Quality gate:** blocks the load and sends an alert (Telegram proposed).
- **Database:** move off MariaDB if nothing else on the Pi uses it (to be checked).
- **Automation:** more is welcome: scheduled refreshes and deploy on merge.
