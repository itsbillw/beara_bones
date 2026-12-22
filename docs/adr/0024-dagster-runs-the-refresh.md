# ADR-0024: Dagster runs the nightly refresh and shows every run

**Status:** Accepted, 22 December 2026.

## Context

A systemd timer started the nightly refresh. When one failed, finding out what had happened meant reading the journal and the pipeline runs page, and nothing showed the whole path from API-Football to the site. [ADR-0002](0002-one-stage-function.md) left a place for an orchestrator. A trial on the Pi took 586 MB when idle and 2.4 GB at its peak, against 1.5 GB for the same build without it.

## Decision

- **Dagster wraps the refresh; it does not replace it.** `beara_bones/orchestration/` calls the same `BatchRunner` steps as the commands: load each league-season, build and publish once, report. The gates, the one lock, the Telegram messages and the Uptime Kuma push are the same code.
- **One process.** A run's steps share the pipeline's lock and its open warehouse, so they run in one process, not one each.
- **What the page shows is recorded, not run.** Each league-season's pull, each dbt model and each served table is an asset. Each dbt test of the published tables is a check, and one more says whether every pull passed its own dbt and Soda checks, with the reasons if not. They are marked after the work is done. Nothing can be run by itself from the page: a table built alone would break the one atomic publish ([ADR-0007](0007-atomic-publish.md)).
- **`DAGSTER_HOME` is the switch.** With it set, the commands and the admin's buttons record their runs too. Without it they work as before, and Dagster isn't even imported. If Dagster can't start, the refresh runs without it and one Telegram message says so.
- **The page is view-only and for the home network.** Open-source Dagster has no login. `--read-only` refuses changes, and systemd drops connections from any other network. From elsewhere it is reached by SSH or through NGINX, which asks for a password. NGINX remembers a login with a cookie, because some browsers don't send the password with Dagster's live updates and would ask for it every few seconds.
- **Its history is in SQLite files,** in `data/dagster`, not in Postgres, which stops for the 04:00 backup.
- **The systemd timer stays in the repo** as the way back: `scripts/dagster.sh on` proves Dagster with one real refresh before it turns the timer off, and `off` undoes it. Cut off anywhere, it leaves one of them on. If both ever are, Dagster's schedule leaves the night to the timer.
- **DuckLake is left for another day.** One writer and one warehouse file don't need it yet.

## Consequences

- About 500 MB of the Pi's memory is in use all day. A full refresh, download and checks included, takes about 1.5 GB more at its peak and left 2.7 GB free when it was first switched on. If it runs out, the kernel stops Dagster before the site or the database.
- Three more services to keep up. A deploy restarts them, and counts as failed if the code or the scheduler doesn't stay up. The page may be down: nothing depends on it.
- 43 more packages to audit, in the `pipeline` group only, so the web service doesn't have them ([ADR-0020](0020-web-service-without-the-pipeline.md)).
- Dagster takes over Ctrl-C and SIGTERM during a run, which would kill an admin's refresh when a deploy restarts the worker. `run_in_dagster` stops that by replacing one of Dagster's private functions; a test fails if an upgrade moves it.
- If the scheduler dies, no refresh runs and Uptime Kuma alerts after 26 hours, as with a dead timer.
- A new dbt model or served table appears on the page by itself.
