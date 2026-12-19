# Project B: the site database moves to Postgres

Date: 19 December 2026. Status: draft for approval.
Context: project B of the pipeline modernisation plan (`docs/reviews/2026-12-18-repo-review.md`, section 9). Project A (the gated pipeline, PR #54) is merged and deployed.

## Intent

The Django site moves its database from MariaDB to Postgres. Afterwards, every environment runs the same Postgres major version: the laptop, CI and the Pi.

Why:

- **No surprises on deploy.** Today development and CI run on SQLite while production runs MariaDB. The MariaDB-only code (full-text search, view migrations, backups) first meets its real engine in production. The user asked for local and production to match, so that a deploy holds no surprises.
- **Postgres is the default for Django and for data work.** Readers of the repo expect it, and it has better full-text search, JSON and window functions.
- **Project D needs it.** DuckDB's Postgres extension can write the dbt marts straight into serving tables, with no ORM row loop.

## Goals

1. Postgres is the only database engine the code supports. SQLite and MariaDB code paths and dependencies are removed.
2. Development, CI (Django tests and e2e) and production all run the same Postgres major version, pinned in one place per environment.
3. The live data on the Pi reaches Postgres intact, with row counts checked.
4. Every feature that was MariaDB-specific works on Postgres and is tested there:
   - learning search;
   - the football views;
   - `backup_db`, and with it the backup `make deploy` takes before migrating.
5. The cutover can be rolled back by editing `.env`, until MariaDB is removed in a separate, later step.

## Non-goals

- Project D work: DuckDB writing into Postgres, serving tables, `managed = False` read models.
- Connection pooling, read replicas, PgBouncer or tuning beyond sane defaults for a Pi 4.
- Changing models or adding features, apart from what the search port and the case-sensitivity audit (below) need.
- Removing MariaDB from the Pi. That is a documented manual step, done when the user decides; this branch does not do it.
- Containerising the production site.

## Anti-goals (failure even if it "works")

- Live data lost or silently changed in the move: users, learning documents, tags, directories, invites, activity or pipeline history.
- A Postgres schema that differs from what the project's own migrations produce (which is why pgloader was rejected).
- Local setup that silently falls back to another engine.
- Postgres reachable from outside the Pi. MariaDB listens on `*:3306` today; Postgres must listen on localhost only.

## Constraints

- Pi 4, 8 GB, aarch64, DietPi (Debian). Postgres from apt, run by systemd like MariaDB is now.
- Python 3.14, Django 6.1, uv. The driver must ship aarch64 wheels: `psycopg[binary]` (psycopg 3) does.
- django-tasks-db (the database task backend) keeps working.
- `make deploy` keeps its order: locked install, `check --deploy`, backup, migrate, collectstatic, restart.
- No secret may appear in the process list. The backup gets its password through a private temporary file, as it does today.
- The learning documents' files live in S3 (`storage_key`). Only their metadata is in the database.

## Approaches considered

1. **Django `dumpdata` / `loaddata` (chosen).** Export through the models to engine-neutral JSON on the Pi. Build the empty Postgres schema with `migrate`, then load the JSON.
   - Pros: the schema is exactly what the migrations make, and a rehearsal on a laptop is easy.
   - Cons: slow on large data (the data here is small), and it needs a few exclusions.
2. **pgloader.**
   - Pros: fast copying and automatic type mapping.
   - Rejected: it creates its own schema rather than the migrations', so it would need faked migrations, and its schema drifts from the project's.
3. **Start fresh.**
   - Rejected: it loses the learning metadata, pipeline history and any other data that isn't in S3.

The user picked approach 1.

The user's other decision: **Postgres everywhere**, including local development, rather than SQLite locally and Postgres in CI. The user's reason was fewer surprises on deploy, accepting one extra setup step.

## Design

### Versions

- **One Postgres major version (17)** everywhere.
- **On the Pi:** installed from the PostgreSQL project's apt repository (PGDG, `apt.postgresql.org`, which publishes arm64 for bookworm).
  - Checked on the Pi (19 December 2026): it runs Debian 12 (bookworm), whose own packages offer only Postgres 15 and no `postgresql-17`. So PGDG is required, and the runbook adds its signing key and source list before `apt install postgresql-17 postgresql-client-17`.
- **Locally and in CI:** the `postgres:17` image.
- **The driver** is `psycopg[binary]`; `psycopg-binary` 3.3.10 ships cp314 aarch64 manylinux wheels, so nothing compiles on the Pi.
- **Connection:** TCP to `127.0.0.1` with a password (scram-sha-256) in every environment, not a Unix socket with peer auth. That is my call, which keeps one code path for the settings and the backup.
- **The pin lives in** `compose.yaml` and the CI service definition, and `docs/deployment.md` names the version for the Pi.

### Settings

- `base.py` defines `DATABASES` once with the `django.db.backends.postgresql` engine.
  - It reads `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST` and `DB_PORT`; these names are unchanged, and `.env.example` gets Postgres values. <!-- pragma: allowlist secret -->
  - Defaults match the local compose service: database, user and password `beara`, host `127.0.0.1`, port `5432`.
  - `prod.py` refuses to start with an unset `DB_NAME`, `DB_USER` or `DB_PASSWORD`, with a clear error, the same way it already treats `DJANGO_SECRET_KEY`.
- `CONN_MAX_AGE` is set to a modest value with `CONN_HEALTH_CHECKS = True` (builder's call on the value).
- The `dev.py` and `prod.py` docstrings and every "MariaDB" or "SQLite" comment in code and templates are updated.
- `beara_bones/__init__.py` loses the PyMySQL shim.
- `pyproject.toml` drops `PyMySQL` and `types-PyMySQL` (including the mypy `additional_dependencies` in `.pre-commit-config.yaml`) and adds `psycopg[binary]`.

### Local development

- A `compose.yaml` at the repo root holds one `db` service:
  - the `postgres:17` image;
  - a named volume;
  - port `127.0.0.1:5432` only;
  - user, password and database `beara`;
  - a healthcheck.
- `make db-up` starts it and waits until it is healthy; `make db-down` stops it.
- `make run-dev` and the README quick start gain this one step, and the README states that Docker (or a local Postgres 17) is needed.
- Django's test runner creates `test_beara`, so the role needs `CREATEDB`. The image's superuser has it.
- The `.gitignore` entries for `db.sqlite3` go.

### CI

- The `check` and `e2e` jobs get a `postgres:17` service container with a health check, and the job's environment points `DB_*` at it.
- The Django tests run on it. Pipeline tests (`pytest tests/`) don't touch Django's database and are unchanged.

### Migrations

All migrations now run on Postgres, fresh, both in CI and on the Pi during the cutover.

- **Views:** `0004`, `0006` and `0007` keep their behaviour. Their SQLite branches become dead code.
  - The builder may simplify them to the Postgres path (`CREATE OR REPLACE VIEW`, or drop and recreate where columns change). This is safe, because no Postgres database has run them yet, and MariaDB is being retired.
  - The views must exist after a fresh `migrate`, with the same columns and results as today. A test asserts this.
- **Learning full text:** `learning/0003` (the MariaDB FULLTEXT index) becomes a no-op on Postgres. Its code may be reduced to an empty migration; it must not be deleted, because the migration graph has to stay intact.
- **A new learning migration** adds a GIN expression index for the Postgres search below.

### Case sensitivity (my call, from the builder check)

MariaDB's default collation compares text case-insensitively; Postgres does not. Behaviour a user would notice must not change, so the builder audits every place that relies on text equality or text uniqueness:

- sign-in by username or email (`authenticate`, password reset);
- invite tokens and emails;
- the learning uniqueness rules: directory names (`name_taken` already uses `iexact`) and tag name and slug per owner;
- any `filter(field=...)` on user-typed text.

Where today's behaviour is case-insensitive and a user would notice the difference, the builder keeps it that way, using `iexact`, `Lower()` unique constraints or a functional index, with a migration where needed. Tests run on Postgres for each fix. Before the cutover, the rehearsal checks that the live data has no rows that would collide under the new rules, because `loaddata` would fail on them.

### Learning search on Postgres

- `search_documents` uses Postgres full-text search over `title` and `original_filename`.
  - The vector is built with the `simple` configuration, so filenames and code-ish words aren't stemmed away.
  - Results are ordered by title, as they are today.
  - Owner filtering and the limit are unchanged.
- **The query is parsed as a web-search query.** Today a user can type MariaDB boolean syntax; Postgres's equivalent is `websearch_to_tsquery`.
- **Prefix matching:** typing the start of a word should still find the document ("pyth" finds "Python Basics"). The builder decides how, for example prefix tsquery terms, or an `icontains` fallback OR-ed in.
- The GIN index matches the expression the query uses, so it is actually used.
- Tests run on Postgres and cover:
  - a whole-word match;
  - a prefix match;
  - a filename match;
  - another user's documents never being returned;
  - empty and punctuation-only queries returning nothing without error.

### Backups

- `home/backup.py` switches to `pg_dump`. The output stays a plain SQL file, gzipped, at `backups/<db>-<UTC time>.sql.gz`, with mode 0600, and the newest 10 are kept.
- The password reaches `pg_dump` through a temporary `PGPASSFILE` that only its owner can read, never the command line or the environment of other processes.
- A non-Postgres engine, or a missing `pg_dump`, is a clear `BackupFailed`.
- So is a `pg_dump` whose major version is older than the server's (read via `SHOW server_version_num`). This protects the backup that `make deploy` takes before every migrate if apt upgrades the server and not the client (my call).
- The restore instructions become: stop the services, then `gunzip -c … | psql`.
- On the Pi, `pg_dump` must be the same or a newer major version than the server; the docs say so.
- Tests mirror today's. The live-database test runs against the CI or local Postgres when `pg_dump` is present, and is skipped with a reason otherwise.

### e2e tests

- The SQLite-only workaround in `e2e/test_smoke.py` (`_OneRequestAtATime`) exists because in-memory SQLite can't be shared across threads.
- On Postgres the live server can use Django's default threaded server. The builder removes the workaround if the browser tests pass without it, and otherwise keeps it with an updated reason.

### Row-count check (new, small)

- `manage.py db_counts` prints a JSON object mapping each installed model's label to its row count, sorted by label. It covers every model in every installed app, including auth, sessions, admin and django-tasks-db.
- **Purpose:** the cutover runs it against MariaDB before the dump and against Postgres after the load. The two outputs must match for every model that was copied.
- The command is tested.

### The cutover on the Pi (runbook in `docs/deployment.md`)

1. **Install and prepare Postgres 17.**
   - Install it from apt and configure it to listen on localhost only.
   - Create a role and database for the site, with a strong password.
   - Install the client tools (`pg_dump`, `psql`) at the same major version.
2. **Freeze writes.** Stop `beara-worker` and `beara-web`, so the dump can't miss a write and no task is mid-run.
3. **Take a final MariaDB backup** with the old code: `make backup-db`, on the commit before this branch.
4. **Record MariaDB's counts and export.** Still on the old code and MariaDB settings, run `db_counts` against MariaDB, then:
   - `dumpdata --natural-foreign --natural-primary --exclude contenttypes --exclude auth.permission --exclude sessions --exclude django_tasks_db -o cutover.json`
   - Sessions are dropped, so users sign in again.
   - Fixtures are copied with everything else (my call, from the builder check). That keeps the downtime short; rebuilding them from storage would put an S3 fetch and the gates inside the window.
   - Task-queue rows (django-tasks-db) are not copied. They are transient: finished tasks are history the admin doesn't show, and the pipeline's own history lives in `PipelineRun`, which is copied. Before stopping the worker in step 2, the runbook checks that no task is queued or running; if one is, wait for it.
   - `db_counts` is part of this branch, so to run it here, check out this branch's version of just that command, or run its single query by hand. The builder settles the exact mechanics and writes them into the runbook.
5. **Switch.** Check out the new code, `uv sync --locked --no-dev`, point `.env` at Postgres, then run `migrate`.
6. **Load.** Run `loaddata cutover.json`. On Postgres, `loaddata` resets the sequences; the runbook verifies this by creating and deleting a throwaway row, or by checking `sqlsequencereset` output.
7. **Verify.**
   - Run `db_counts` on Postgres and diff it against step 4; it must match for every model except sessions, content types, permissions and the task queue, which were not copied.
   - Run `make backup-db`, which must now write a Postgres dump.
8. **Start the services** and smoke-check:
   - the home page;
   - a football page;
   - signing in;
   - a learning search;
   - the admin pipeline page.
9. **Rollback**, if any step up to and including step 8's smoke check fails: put the MariaDB values back in `.env`, check out the previous commit, `uv sync`, and restart. MariaDB has not been touched since step 2.
   - Rollback covers the cutover window only (my call). Once the site is live on Postgres and taking writes, MariaDB is stale; going back would lose them. After go-live, problems are fixed forward, or Postgres is restored from its own `backup_db` dumps. The runbook says so plainly.
   - The downtime target is a few minutes, from step 2 to step 8, with no maintenance page; the rehearsal measures the real time and the runbook records it.
10. **Later, as a separate decision:** remove MariaDB.
    - Run a final dump, then `apt purge`, and delete the ufw rule if one remains.
    - Delete the leftover Nextcloud database and users.
    - Update the systemd units' `After=` lines from `mariadb.service` to `postgresql.service`. This line change does ship in this branch's docs and unit examples.

A rehearsal of steps 4 to 7 on the laptop is part of this project:

- Copy the latest MariaDB backup down, load it into a throwaway local MariaDB container, and run the same dump.
- Load that into local Postgres, then compare counts.

The builder writes this as a short `docs/` section or a script; it is the same procedure as on the Pi. Real user data never leaves the Pi or the laptop, and nothing about it is committed.

### Docs

- `README.md`:
  - the stack table (Postgres everywhere);
  - the quick start (`make db-up`, Docker);
  - the commands table (`db-up`, `db-down`);
  - the configuration table (`DB_*` now means Postgres, with the defaults);
  - "MariaDB" in the production overview.
- `docs/deployment.md`:
  - requirements (Postgres 17, client tools, localhost-only);
  - the systemd `After=` lines;
  - backups and restore;
  - the cutover runbook above;
  - a "Removing MariaDB" section.
- Text that says MariaDB in templates (the admin pipeline page) and in code docstrings changes to Postgres or "the database".

## Done means

- Nothing in the code, migrations, tests, CI or docs mentions MariaDB, MySQL, PyMySQL or SQLite, except:
  - historical migration file names;
  - the MariaDB rollback and removal sections of `docs/deployment.md`;
  - `docs/reviews` and `docs/superpowers`.
- `make check` passes locally against `make db-up`'s Postgres.
- CI passes with both jobs on Postgres.
- The search, view, backup and `db_counts` tests run on Postgres.
- The cutover has been rehearsed locally, with the counts matched.

## Left to the builder

- `CONN_MAX_AGE` value.
- Whether to simplify the view migrations.
- How prefix search works.
- Whether the e2e threading workaround can go.
- The mechanics of running `db_counts` against MariaDB in step 4.
- The shape of the rehearsal (docs or a script).
- Exact Makefile wording.
