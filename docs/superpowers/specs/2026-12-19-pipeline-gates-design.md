# Project A: one pipeline path, with Soda and dbt as real gates

_Design, 19 December 2026. Branch `pipeline-gates`, cut from `main` at `5d7d653`. Background: `docs/reviews/2026-12-18-repo-review.md`, sections 3, 5 and 9._

## Intent

The football pipeline is meant to show a robust data pipeline: API → raw storage → DuckDB → Soda → dbt → database. On `main` today, nothing that loads the live site runs Soda or dbt. Commit `ec82414` moved them to an optional `analytics` dependency group, and `football/quality.py` checks the same rules in plain Python instead.

Project A makes the drawn pipeline the real one. Every way data reaches the site's database goes through one stage function. Soda and dbt run inside it, and a failed check stops that league-season from loading and sends an alert. It's the foundation for the later projects (C: raw layer, D: dbt marts, E: Dagster), so the stage function must be easy for Dagster to wrap later.

The audience is everyone: a README reader, a data engineer reading the code, and a site visitor, who must never see an empty or broken season because of a bad pull.

## Goals

1. **One stage function** runs one league and one season, and every load path uses it:
   - `run_football_pipeline` (the admin button, the page's refresh button, the background task and `make pipeline-all`)
   - `rebuild_football_from_storage` (from processed Parquet and from raw JSON)
   - `make pipeline`
2. **Soda is the quality gate**, run in-process. `football/quality.py` is deleted, so the rules live in one place: the Soda contract.
3. **dbt runs in-process as a second gate.** `dbt build` builds the models and runs their tests. A failure blocks the load.
4. **Each league-season passes or fails on its own.** A failed pair loads nothing and keeps its old data. The other pairs carry on, and the command exits non-zero if any pair failed.
5. **A stronger contract** that catches real API faults (see "Checks").
6. **Check-only mode:** run every gate over every stored season without loading, so the new checks can be proven against real history before they go live.
7. **Alert on failure:** one Telegram message per command run that had failures. With no bot configured, it only writes to the log.
8. **No silent stale data:** a missing `RAPIDAPI_KEY` fails the run, rather than quietly re-reading the stored raw file.
9. **CI tests the real chain:** real DuckDB, Soda and dbt, on data with the real columns. The hand-made one-row seed is deleted.

## Non-goals (later projects)

- An immutable, append-only raw layer, and dlt (project C).
- Moving the flattening into dbt staging, dbt marts, or having the site read from dbt (project D). In A, dbt is a gate only, and the site still loads from the transformed rows.
- Dagster, schedules, a heartbeat monitor, or deploy on merge (project E).
- Splitting the project into a uv workspace to get out from under Soda's pins (`duckdb<2`, `requests<2.34`). That's noted as a cost, and is left for E.
- Postgres (project B).

## Anti-goals: these would make A a failure even if it "works"

- New checks knock good historical seasons off the site. (That's what the check-only rollout is for.)
- A broken notifier, or Telegram being down, fails or slows a pipeline run.
- Any path that still writes to `Fixture` without going through the gates.
- The gate rules written twice (in Soda and in Python).
- A run where Soda or dbt *crashes* (as opposed to reporting failed checks) gets treated as a pass.

## Approaches considered

1. **Shared stage function (chosen by the user).** One function in the `football` package does one league-season end to end, and every entry point calls it. Database loading is passed in as a callable, so `football` never imports Django. Dagster can wrap it later.
2. **Smallest change:** add the Soda and dbt calls to each existing path where it stands. Quicker, but the three paths drift apart again, which is today's problem, and project E would have to untangle them.
3. **Dagster now.** Ruled out by the agreed order (A, then B, C, D, E).

## The design

### Shape

A new module, `football/stages.py` (the name is the builder's call), holds:

```python
class Source(StrEnum):
    API = "api"              # ingest from API-Football, then transform the raw JSON
    RAW = "raw"              # transform the raw JSON already in the object store
    PROCESSED = "processed"  # read the processed Parquet already in the object store

@dataclass
class GateFailure:
    tool: str                # "soda" or "dbt"
    check: str               # the check's or test's name
    detail: str              # e.g. "3 rows failed", or the error text

@dataclass
class StageResult:
    league: int
    season: int
    rows: int
    loaded: bool
    failures: list[GateFailure]
    timings: dict[str, float]   # seconds per stage

def run_league_season(
    league: int,
    season: int,
    *,
    source: Source,
    load: Callable[[Rows, int, int], int] | None,  # None = check only
    upload_processed: bool = True,
) -> StageResult: ...
```

Its steps, in order:

1. **Get the rows.**
   - `API`: run `run_ingest`, then `run_transform(write_files=False)`.
   - `RAW`: run `run_transform(write_files=False)` on the stored raw JSON.
   - `PROCESSED`: run `load_processed_parquet`.
2. **Stage them in DuckDB.** Write the rows to the working DuckDB file's `fixtures` table, using `fixtures_table.COLUMNS` for the types. Drop the CSV step: `fixtures.csv` and `load_csv_to_duckdb` go.
3. **Soda.** Run `verify_contract_locally` with the contract and the DuckDB data source. Pass the requested league and season as contract variables (see "Checks"). Every failed check becomes a `GateFailure`. If Soda itself errors (`has_errors()`), that is a failure too, never a pass.
4. **dbt.** Run `dbtRunner().invoke(["build", …])` against the same DuckDB file. Every failed or errored model or test becomes a `GateFailure`. If `invoke` raises, or reports `success=False` without any node results, that's a failure too.
5. **Load**, only if there were no failures and `load` is not None: call `load(rows, league, season)`, which is Django's `load_fixtures`, unchanged apart from losing its quality check (see below). Then, if the source isn't `PROCESSED` and `upload_processed` is true, upload the processed Parquet.

**A failed pull must not overwrite the good raw file (my call, from the review).** Today `run_ingest` writes over `raw/league_X_season_Y.json` before any gate runs, and that file is the only raw copy. In A:
- `Source.API` ingests to a pending key, `raw/_pending/league_X_season_Y.json`.
- Steps 2–4 read the rows transformed from that pending key.
- The pending file is copied over the real raw key only after the gates pass, just before step 5. In check-only mode it is never copied, and on a failure it stays where it is, for diagnosis. The next run overwrites it.
- Crests are synced only after the gates pass.

Project C replaces this with an append-only raw layer.

Steps 1, 3 and 4 do not catch exceptions to hide them. An exception in step 1 or step 5 propagates. Soda and dbt *check failures* are returned in `StageResult.failures` rather than raised, because a failed check is an expected outcome, not a crash.

### Entry points

- **`run_football_pipeline`** keeps its flags (`--league`, `--season`, `--all-seasons`, `--source`) and its lock, and calls `run_league_season(source=Source.API, load=load_fixtures)` for each pair. It adds:
  - `--check-only` (`load=None`): checks only, with nothing loaded or uploaded.
  - `--from-storage` (`Source.RAW`): re-run without calling the API, replacing `python -m football.pipeline --skip-ingest`.
- **`rebuild_football_from_storage`** keeps its flags and adds `--check-only`. For each pair it tries `Source.PROCESSED`, then `Source.RAW`, as it does today. **Rebuilding from processed Parquet goes through the gates too**, because an old file could hold bad data.
- **A processed Parquet file that fails the gates falls back to raw (my call),** just as a missing one does. Old Parquet files can lack the newer columns, so this repairs them automatically. Each attempt is recorded, and the pair fails only if the raw attempt fails too.
- **Check-only runs (my call)** take the pipeline lock, because they use the working DuckDB file, but write no `PipelineRun` rows, so the status panel and history aren't flooded. They print one line per pair (pass, or its failures) and exit non-zero if any pair failed. `run_football_pipeline --check-only` without `--from-storage` checks a fresh API pull, but never promotes it (see above).
- **`--source` keeps its meaning:** the trigger label written to `PipelineRun` (for example "web" or "task"). The `Source` enum isn't exposed as a CLI value, only through `--from-storage`. Alerts name the trigger.
- **`seed_demo_football` is exempt (my call):** it writes fictional demo data for development only, and never runs in production.
- **`make pipeline`** runs `manage.py run_football_pipeline --league … --season …`.
- **Removed:** `football/pipeline.py` (the second orchestrator) and `football/django_bridge.py`, if nothing else needs it.
- `make soda-check` and `make dbt-build` stay as developer tools against the working DuckDB file.

### Recording, exit codes, alerts

- Each pair still runs inside `run_with_pipeline_run`. A pair with gate failures is recorded as `FAILED`, and its `error_summary` lists each failure, one per line, as `tool: check: detail`. `PARTIAL_SUCCESS` is never set; delete it (with a migration) or leave it alone (the builder's call).
- At the end, if any pair failed (whether through gate failures or exceptions), the command raises `CommandError` with a count, so the background task and systemd see a failure.
- **`football/notify.py`** provides `notify(text: str) -> None`. It uses `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` and makes one HTTPS POST to the Bot API (`sendMessage`) with a 10 s timeout. It never raises: errors are logged. With either setting unset, it logs at WARNING and returns.
- The commands call `notify` once per run that had any failure. The message lists the source and each failed pair with its first few failures. Check-only runs don't alert. They print a report instead.
- Add both settings to `.env.example`, and a short "Alerts" section to `docs/deployment.md` (create the bot with BotFather, find the chat id).

### Checks

**Soda contract** (`football/soda/contracts/fixtures.yaml`), on the staged `fixtures` table. It keeps today's checks:
- The table isn't empty.
- `fixture_id` is present and unique.
- `date`, `league_id`, `league_season` and both team names are present.

And adds:
- `league_id` equals the requested league, and `league_season` equals the requested season (via contract variables). This catches a response for the wrong competition.
- `status_short` is one of API-Football's documented statuses: TBD, NS, 1H, HT, 2H, ET, BT, P, SUSP, INT, FT, AET, PEN, PST, CANC, ABD, AWD, WO, LIVE.
- `goals_home`, `goals_away`, `halftime_home` and `halftime_away` are ≥ 0 when present.
- Finished fixtures (FT, AET, PEN) have both full-time scores.
- Half-time goals don't exceed full-time goals when both are present.

Where Soda 4's contract language can't express a rule cleanly, it goes in as a dbt test instead. The builder decides which, and the rule is then written in exactly one place.

**dbt tests** (in `data_modelling/models/**/schema.yml`):
- `stg_fixtures.fixture_id` is unique and not null.
- `fct_fixtures.result` is one of `H`, `D`, `A`.
- Anything moved over from the Soda list above.

`stg_fixtures` should also gain `halftime_home`, `halftime_away` and `referee`, to match the table. dbt models stay views. The marts come in project D.

**Python:** `football/quality.py` and its tests are deleted. `load_fixtures` keeps one guard: it refuses an empty row list. That's an invariant of a replacing load, not a quality rule. (My call: it stops a programming error from wiping a season, and it isn't a second copy of the contract.)

### Where things live

- **Working DuckDB file:** `data/football/football.duckdb`, as now. Only one run holds the pipeline lock at a time, so a single file is safe. `profiles.yml` and `ds_config.yml` read its path from an environment variable, defaulting to today's path, so tests can point them at a temporary file.
- **dbt output:** dbt writes `target/` and `logs/` under `data/football/dbt/` (`--target-path` and `--log-path`), not inside `data_modelling/`.
- **Telemetry stays off:** set `SODA_CORE_TELEMETRY_ENABLED=false` in-process before Soda is imported. dbt's is already off in `dbt_project.yml`.

### Dependencies

- Move `dbt-duckdb`, `soda-core` and `soda-duckdb` back into `[project].dependencies`, delete the `analytics` group, drop `--group analytics` from the Makefile and CI, and update the Dependabot comment.
- The Pi gains about 60 packages. That costs disk, not memory, because the web server never imports them. Soda's pins already applied through the shared lockfile, so nothing changes there.
- Local note: uv 0.5.5 on the development machine can't install Python 3.14. Run `uv self update` before building.

### Ingest fallback

`get_ingest_adapter("auto")` with no `RAPIDAPI_KEY` raises a clear error instead of returning `ManualUploadIngest`. Reading stored raw data becomes explicit: `Source.RAW`, or `FOOTBALL_INGEST_SOURCE=storage`.

### Testing

Write the tests first.
- **Unit tests** for `run_league_season`, with Soda, dbt and the loader faked:
  - A failure on any gate means `load` is never called.
  - `load=None` never loads or uploads.
  - The `PROCESSED` source never uploads.
  - A Soda or dbt crash counts as a failure.
  - Timings and row counts are recorded.
- **Integration test, with no fakes for DuckDB, Soda or dbt:**
  - A small API-shaped raw JSON fixture, built in the test or committed under `tests/fixtures/`, with real column shapes including the half-time scores and referee, goes through `Source.RAW` with an in-memory object store fake and a recording loader. It must pass and load.
  - The same data with a duplicated fixture id, and again with a finished match missing its score, must each fail with the right `GateFailure` and must not load. The missing-score case is caught by Soda (`tool="soda"`): `fct_fixtures` filters those rows out, so dbt can't see them.
  - A failed run leaves the real raw key untouched.
- **Command tests** (Django tests):
  - A failed pair is recorded as `FAILED` with the failures in `error_summary`, the other pairs still load, and the command raises `CommandError`.
  - `--check-only` loads nothing and sends no alert.
  - `notify` is called once per run that had failures.
- **Notifier tests:** unset settings only log; an HTTP error or timeout doesn't raise.
- **CI:** the `dbt-soda` job and `scripts/ci_seed_football_duckdb.py` are deleted. The integration test runs in the main `check` job, since the tools are now normal dependencies.

### Rollout on the Pi

1. Deploy (`git pull && make deploy`). `uv sync` installs dbt and Soda.
2. Run `manage.py rebuild_football_from_storage --check-only`. Every stored league-season must pass. If real history fails a check, change the rule in a follow-up commit, with the failing data in view (for example, exclude awarded matches, AWD and WO, from a score rule). There is no allowlist mechanism. A rule that real data breaks is the wrong rule. (My call.)
3. Set `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` in `.env`, and restart the worker.
4. Trigger one refresh from the admin, and confirm it succeeds and the site is unchanged.

The PR description must include these steps.

### Performance

dbt parses the project on every `invoke`. On a Pi 4 that's probably a few seconds per pair, so a full backfill (`--all-seasons` over several leagues) might take a few minutes longer. That's acceptable. The builder should time one pair locally and note it in the PR. If it's much slower, use dbt's partial parsing (the default) and keep `target/` between runs.

## Left to the builder

- Module and function names.
- How to express each new check in Soda 4's contract syntax, or whether it becomes a dbt test instead.
- Whether to delete `PARTIAL_SUCCESS`.
- The exact Telegram message format, kept short.
- How to quiet dbt's console logging inside the commands.
- Test fixture layout.

## Done means

- Every path that writes to `Fixture` goes through `run_league_season`, and a test proves a failed gate blocks the load on each command.
- `football/quality.py`, `football/pipeline.py`, the CSV step, the `analytics` group and the CI seed script are gone.
- `make check` and CI pass, including the real-chain integration test.
- README (the pipeline section and commands table), `docs/deployment.md` (alerts and the rollout) and `.env.example` describe the new behaviour.
