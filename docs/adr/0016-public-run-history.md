# ADR-0016: The run history is public, its error text is not

**Status:** Accepted (December 2026).

## Context

The "How this works" page shows the pipeline's latest runs, gate record and publishes to anyone. Until now run history was staff-only: the activity panel and `/data/pipeline/status` answer 403 to everyone else. A run's `error_summary` and a gate failure's `detail` hold whatever the failing tool said: exception messages, file paths, fragments of API responses.

## Decision

The public page shows a run's league, season, status, times, fixture count and step timings, and for a blocked run the gate's tool and check name (for example "soda: fixture_id must be unique"). It never shows `error_summary`, a failure's `detail`, the pull id or the trigger source. Staff keep the full view on the football page.

## Consequences

- Visitors see that the pipeline runs, how long it takes and that the gates catch things, without the site publishing error text it hasn't vetted.
- A check's name must be fit to show; Soda and dbt names come from our own contract and tests, so they are.
- A new field on `PipelineRun` is private until someone adds it to the page on purpose.
