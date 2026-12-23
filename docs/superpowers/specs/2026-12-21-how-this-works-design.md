# "How this works" page: design

**Status:** Approved in conversation (Tier 2, item 1 of the repo review of 2026-12-21 §7, now only in git history). The user approved the scope; the details below are my calls.

## Why

The football pipeline is the most interesting engineering on the site, and nothing shows it. Recruiters, other engineers and the curious should see what runs, in what order, how it is checked, and that it actually ran last night. Tier 1's run metadata (rows, timings, gate failures, `batch_id` shared with `publish_log`) was kept for this page.

## Goals

- A public page at `/data/how-it-works`, linked from the football page, the About page and the sitemap.
- **The steps:** pull → keep the raw pull → load → dbt build and tests → Soda → decide → publish → serve, each with one line on what it does, its ADR, and its time in the latest runs.
- **Lineage:** every dbt source, seed and model with its dependencies, drawn as a top-to-bottom graph, serving marts marked. Read from the dbt project's files, so it can't drift from the code; a pytest test checks it against `dbt parse`.
- **Latest run per league-season** (current seasons in view, others folded away): status, when, fixtures, step timings, and which gate blocked it (tool and check).
- **Gate record:** the last 30 days of runs: passed, blocked by each gate, failed for another reason, or empty (the API had no fixtures). A run killed or left over from before results were kept says so.
- **Freshness:** whether publishing is on schedule: the age of the latest publish against the 36 hours `sources.yml` warns at.
- **Publish history:** the last 10 publishes: when, how long (dbt and copy), rows, and how many league-seasons the batch ran.

## Non-goals

- No live progress (the staff panel on the football page has that).
- No new data: everything shown is already recorded.
- No Mermaid or other JavaScript: the graph is a server-drawn SVG.

## Anti-goals

- Leaking anything private. `error_summary` and gate failure _details_ can hold exception text, paths or response bodies, so the public page shows only the gate's tool and check name. See ADR-0016.
- Breaking ADR-0008: `serving.publish_log` is read on its own; run counts come from a separate query on `data_pipelinerun`.

## Approaches considered

1. **Lineage from `target/manifest.json`.** Exact, but the file exists only after dbt has run on that machine; tests and fresh checkouts don't have it.
2. **Lineage parsed from the model files (chosen).** `ref()` and `source()` calls in the SQL and Python models, with comments stripped. Always available, fast, and a pytest test compares it with `dbt parse` so a parsing mistake fails CI.
3. **Mermaid in the browser.** Less code, but a third-party script (CSP, weight) and no control of the look. Rejected.

## Design

- `football/lineage.py`: `read_lineage(project_dir) -> Lineage` (nodes with kind, language and whether they're served; parent→child edges). No Django.
- `data/lineage_layout.py`: rows by longest path, barycentre ordering, and SVG coordinates. Edges that skip rows get their own lane, so no line runs behind an unrelated box. (Drawn left to right first: nine levels were too wide for a laptop.)
- `data/how_it_works.py`: the page's figures (latest runs, gate record, freshness, publishes).
- `data/views.how_it_works` + `data/how_it_works.html` + `data/css/how.css`.
- The page is a plain public GET; no caching beyond the lineage (parsed once per process).
