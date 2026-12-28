# ADR-0020: The web service runs without the pipeline's packages

**Status:** Accepted (December 2026).

## Context

The site and the pipeline shared one list of dependencies, so the process that answers the internet had dbt, Soda, dlt, DuckDB and everything they bring installed beside it: about 130 packages, where the site needs 36. Nothing stopped a view from importing one of them.

## Decision

- `football/` is a package of its own in a uv workspace, with its own `pyproject.toml`. The site depends on its light parts: seasons, the lock, object storage, crests and alerts. What loads and checks data is in its `pipeline` extra.
- The root project installs that extra through a `pipeline` dependency group, which is on by default. `uv sync` still installs everything, and `--no-dev` still leaves out only the tools.
- The server has two environments. `.venv` has everything, and the worker, the timers and every command use it. `.venv-web` has neither group, and only the web service uses it.
- `make test-site` runs the site's tests in an environment like `.venv-web`, and CI runs it.

## Consequences

- A site module that imports one of these packages fails a test, even when the import is inside a function. The test does not follow calls: a view that called a `football` function which imports dbt when it runs would get past it.
- `make deploy` also runs Django's checks with `.venv-web` before it restarts anything, which finds a missing package that a module imports at the top.
- Management commands need `.venv`. When no task worker is running, the refresh buttons start the pipeline with `.venv`'s Python, not their own.
- A web service still pointed at `.venv` works as before, so the systemd unit can move at any time after the deploy. Going back to a version from before this one needs the unit pointed at `.venv` first, because the older `make deploy` doesn't update `.venv-web`.
- One lockfile covers both, so Soda's limits on `duckdb` and `requests` still apply to everything. Getting out from under them would take a second lockfile.
