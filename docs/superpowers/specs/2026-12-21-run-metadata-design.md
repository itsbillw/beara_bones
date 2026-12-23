# Run metadata

_Design, 21 December 2026. Tier 1, item 2 of the repo review of 2026-12-21, now only in git history (§5.1 "Run metadata is still thin", §7). Approved by the owner in conversation._

## Intent

Each league-season run computes its row count, step timings, gate failures and pull id, then throws them away: `PipelineRun` keeps only status, error text and times. A publish gets a random id, so it can't be joined to the runs that caused it. Keeping these makes a bad night debuggable from the record, not the logs, and is the data the later public "How this works" page (Project F) needs.

## Goals

1. `PipelineRun` keeps `pull_id`, `rows`, `timings` (step → seconds) and `failures` (tool, check, detail), on success and on gate failures as far as the run got.
2. Every run of one command invocation shares a `batch_id`, which is also the `serving.publish_log.run_id` of that invocation's publish.
3. The pipeline activity panel's recent runs show the row count and step timings; its batch progress uses `batch_id` instead of timestamps.
4. The unused `PARTIAL_SUCCESS` status goes.

## Non-goals

- A batch table, or a record of failed publishes (they stay in logs and Telegram). Owner accepted this cost.
- Check-only runs: still record nothing.
- Backfilling old runs: their new fields stay empty.

## Approaches

- **New columns on `PipelineRun` (chosen).** Small migration, no new model; `publish_log` already holds batch-level facts for good publishes.
- A `PipelineBatch` table with runs pointing at it: records failed publishes and batch summaries too, but more to build than this needs now.
- Keep metadata only in the raw pull manifests in S3: already partly there, but not queryable from the site.

## Design

- **Model:** `batch_id` (UUID, null, indexed), `pull_id` (text, blank), `rows` (int, null), `timings` (JSON, default `{}`), `failures` (JSON, default `[]`). `Status` loses `PARTIAL_SUCCESS` (choices only; no row has it).
- **Runner:** `run_with_pipeline_run(..., batch_id=None)` records the `StageResult` that `execute` returns. On `GatesFailed` it records `exc.result`; on `CurrentBuildFailed` (which gains `pull_id` and `failures` attributes) it records those. Any other error records only the error text, as today.
- **Commands:** `run_football_pipeline` and `rebuild_football_from_storage` make one `uuid4` per invocation, pass it to every run, write it to the lock info, and publish with it (`publish_at_end(stdout, batch_id)`). `publish_marts` alone keeps a fresh id.
- **Status panel:** serialized runs carry `batch_id`, `pull_id`, `rows`, `timings`. While a run holds the lock and its info has a `batch_id`, the batch is the runs with that id; otherwise the current timestamp logic stays (a worker on old code mid-deploy). Recent runs show "· N rows", with step timings in the line's tooltip.

## Left to the builder

Timing rounding and tooltip wording; test split.
