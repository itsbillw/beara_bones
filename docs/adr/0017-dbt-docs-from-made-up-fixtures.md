# ADR-0017: The public dbt docs are built from made-up fixtures

**Status:** Accepted, 21 December 2026.

## Context

dbt can generate a site describing every model: its columns, tests, SQL and lineage. The column types come from built tables, so generating it needs a warehouse. The real one is on the Pi, and holds data we pay for and don't republish in bulk.

## Decision

`football/dbt_docs.py` builds the project in a throwaway warehouse from a small made-up season, then writes the docs as one page. A GitHub Actions workflow publishes that page to GitHub Pages whenever `main` changes the models. The script removes the build machine's folder paths from the page.

## Consequences

- The docs always match `main`, and publishing them needs no secret and nothing from the Pi.
- The page holds no real rows, and dbt's row counts and sizes would mean nothing, so nothing should quote them.
- Descriptions are public. Write them for a stranger.
- CI also builds the docs on every pull request, so a change that breaks them fails there and not after the merge.
