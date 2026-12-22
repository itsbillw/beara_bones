# beara_bones

[![CI](https://github.com/itsbillw/beara_bones/actions/workflows/ci.yml/badge.svg)](https://github.com/itsbillw/beara_bones/actions/workflows/ci.yml)
![Python 3.14](https://img.shields.io/badge/python-3.14-3776ab)
![Django 6.1](https://img.shields.io/badge/django-6.1-0c4b33)
[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/itsbillw/beara_bones/badge)](https://scorecard.dev/viewer/?uri=github.com/itsbillw/beara_bones)
[![MIT licence](https://img.shields.io/badge/licence-MIT-blue)](LICENSE)

The source for [itsbillw.eu](https://itsbillw.eu): a personal site and Django playground, self-hosted on a Raspberry Pi. It has an interactive football data section fed by its own data pipeline, a private notes and PDF library, and a landing page with live status for the services running alongside it.

![The homepage, in the light theme](docs/images/home.jpg)

![The football page, in the dark theme](docs/images/football.jpg)

## Features

- **Football data (`/data`):**
  - An animated race of each team's points or league position, which you can play or scrub matchweek by matchweek.
  - A league table that travels through the season with the race.
  - A spotlight on any team: form, fixtures with difficulty ratings, and head-to-head records across every stored season.
  - A results grid, an attack-vs-defence chart and season records.
  - The server sends the whole season in one compact payload, and the browser does the rest, so scrubbing never waits on a request.
- **Data pipeline:** fetches results from API-Football, saves every pull's raw responses in S3 storage, loads them into a DuckDB warehouse with dlt, flattens them with dbt and loads the database. A Soda contract and dbt models gate every load, a failed run is alerted on Telegram, and it runs on demand or as a background job.
- **How this works (`/data/how-it-works`):** a public page showing the pipeline itself: its steps, the dbt lineage, the latest run of each season, what the quality gates caught and the recent publishes.
- **Learning vault (`/learning`):** an invite-only library of markdown notes and PDFs.
  - Notes support wikilinks with backlinks and hover previews.
  - The PDF reader remembers your page and can show a note alongside the document.
  - Full-text search, and zip import and export.
- **Landing page:** live up/down status for each self-hosted service, read from a public Uptime Kuma status page.
- **Built on the platform:**
  - No frontend framework and no CDN: native HTML (`<dialog>`, popovers, `<details>`), plain CSS and a little JavaScript.
  - HTMX for partial page updates, and SVG charts that follow the light and dark themes.
  - View transitions between pages.
  - A strict Content Security Policy.

## Tech stack

| Area        | Choices                                                                                                                                                                                                                              |
| ----------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Web         | Django 6.1, Python 3.14, HTMX, Granian (WSGI) behind NGINX                                                                                                                                                                           |
| Data        | Postgres 17 everywhere (Docker locally, apt on the server); Django Tasks for background jobs                                                                                                                                         |
| Pipeline    | API-Football (via RapidAPI), DuckDB; S3 storage (Garage in production); dbt-duckdb, Soda Core                                                                                                                                        |
| Quality     | pytest (with Hypothesis), Playwright browser tests, ruff, mypy, bandit, pre-commit, GitHub CI; Biome, TypeScript (checking only) and `node --test` for the JavaScript; CodeQL and a daily dependency audit; Lighthouse speed budgets |
| Environment | uv for Python and dependencies                                                                                                                                                                                                       |

## Getting started

You need [uv](https://docs.astral.sh/uv/), which installs Python 3.14 itself if you don't have it, and Docker (or a local Postgres 17) for the database.

```bash
git clone https://github.com/itsbillw/beara_bones.git
cd beara_bones
uv sync
cp .env.example .env
```

Set `DJANGO_SECRET_KEY` in `.env`; any value will do for development. The `DB_*` defaults in `.env.example` match `compose.yaml`, so nothing else is needed. Start Postgres, create the tables, load a demo league and start the server:

```bash
make db-up
uv run python beara_bones/manage.py migrate
uv run python beara_bones/manage.py seed_demo_football
make run-dev
```

If port 5432 is already taken on your machine (a native Postgres, say), set `DB_PORT` in `.env` to a free one, such as 5433. Both `compose.yaml` and Django read it. Without Docker, point the `DB_*` variables at any Postgres 17 you can create a `beara` role and database in.

Open http://127.0.0.1:8000. The demo league is fictional: 20 teams, with this season part-played and last season complete. Run `createsuperuser` with `manage.py` to reach the admin and the vault.

To have lint run on every commit and the full test suite on every push, install the git hooks:

```bash
make install-hooks
```

## Development

Run `make help` for every target. The common ones:

| Command              | What it does                                                                                        |
| -------------------- | --------------------------------------------------------------------------------------------------- |
| `make db-up`         | Start local Postgres 17 (Docker) and wait until it is healthy                                       |
| `make db-down`       | Stop it; the data stays in the `pgdata` volume                                                      |
| `make run-dev`       | Development server (needs `make db-up`, `DEBUG=True`)                                               |
| `make serve-granian` | The production web server, Granian, with development settings                                       |
| `make test`          | All tests but the browser ones, in parallel (need `make db-up`)                                     |
| `make test-e2e`      | Browser tests in headless Chromium                                                                  |
| `make test-site`     | The site's tests without dbt, Soda, dlt or DuckDB installed                                         |
| `make test-store`    | Test against a real S3 store: a throwaway Garage (needs Docker and rclone)                          |
| `make test-js`       | Lint, type-check and test the JavaScript (needs Node 22.19 or later)                                |
| `make lighthouse`    | Check the pages against their speed budgets (needs Chrome, Node and Postgres)                       |
| `make typecheck`     | mypy: strict for the site, pipeline and scripts, relaxed for tests                                  |
| `make coverage`      | All tests with a combined coverage report                                                           |
| `make lint`          | pre-commit checks: ruff, mypy, bandit, prettier, detect-secrets                                     |
| `make audit`         | Check the locked packages for known vulnerabilities ([ADR-0021](docs/adr/0021-dependency-audit.md)) |
| `make check`         | Lint, `make test` and `make test-js`; run before pushing                                            |

pytest runs everything. To run some of the tests, name a file, a class or a word: `uv run pytest beara_bones/data/tests/test_admin.py`, or `uv run pytest -k standings`.

`make lighthouse` serves the site as production does, with the demo league in a database of its own, and loads `/`, `/data` and `/about` as a mid-range phone would. It fails when a page outgrows its budget in `lighthouserc.cjs` ([ADR-0022](docs/adr/0022-speed-budgets.md)). The full reports are left in `.lighthouseci/`. If it can't find Chrome, set `CHROME_PATH`.

The browser tests need Chromium once, with `uv run playwright install chromium`. They load each page, then exercise:

- the theme toggle, menus and dialogs, including where focus lands;
- the mobile navigation;
- wikilink previews and HTMX saves.

They also check the pages, except the admin, against the WCAG 2.2 A and AA rules in both themes, with axe-core. It can't measure contrast where elements overlap, so check the football page's colours by eye.

Any console error fails a test, which catches broken scripts and Content Security Policy violations. They run in their own CI job.

### Frontend conventions

- **JavaScript:** the football page's script is ES modules, served as written: there is no build step, and the server needs no Node ([ADR-0019](docs/adr/0019-javascript-modules-without-a-build.md)). `make test-js` checks it all; `js_tests/` holds its unit tests. Modules never import each other in a circle.
- **Self-hosted assets:** every script, style and icon is served from the site; the only vendored library is pdf.js.
- **Icons:** an SVG sprite of the Bootstrap Icons in use. Write `{% icon "name" %}` in templates or `UI.icon("name")` in JavaScript, then rebuild the sprite with `uv run python scripts/build_icon_sprite.py <bootstrap-icons>/icons`. A test fails if an icon is missing.
- **CSP:** no inline event handlers or `eval`. An inline `<script>` needs `nonce="{{ csp_nonce }}"`.
- **Themes:** light and dark are set on `<html data-theme>` before first paint, from the visitor's saved choice or their system setting. Styles and charts use CSS variables, so they follow the theme without re-rendering.

## Football data pipeline

```
API-Football ─▶ extractor ─▶ raw pulls (S3, immutable) ─▶ dlt ─▶ DuckDB warehouse ─▶ dbt staging ─▶ Soda + dbt tests ─▶ outcome
                                                                                                                       │
                          post-load build of fixtures_current ◀────────────────────────────────────────────────────────┘
                                                │
                                                └─▶ (end of run) dbt marts ─▶ publish ─▶ Postgres serving.* ─▶ site
```

An extractor (`football/extract.py`) saves each API pull once, as the exact pages plus a manifest, under its own prefix: `raw/api_football/fixtures/league=<L>/season=<S>/pulled_at=<UTC time>/`. Nothing under a pull is ever rewritten, and `football/raw_store.py` is the only module that knows the layout. dlt appends the pull's fixtures to a persistent DuckDB warehouse (`data/football/football.duckdb`), and dbt staging in `data_modelling/` flattens them. The gates check only the rows of the pull under test: the Soda contract (`football/soda/`) and the dbt tests are both blocking, and a crash in either counts as a failure.

Every load goes through one stage function (`football/stages.py`). Only after both gates pass does it write a `passed` outcome next to the pull, then sync crests. It then runs a second dbt build (`fixtures_current` and `fct_fixtures`, with their tests) so the warehouse's current view is up to date; if that fails the run fails and alerts. This build never touches the marts: they are built once, by the publish at the end of the run, so a failing mart stops only the publish, never a league-season. The flow is: pull, dlt, dbt staging and gates, outcome, post-load build of `fixtures_current`, then at the end of the run the publish of the marts; the site reads `serving.*`, and there is no separate site table to load. A failed league-season gets a `failed` outcome with the reason, sends one Telegram alert (`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`) and makes the command exit non-zero. The failed pull stays in S3, and the site keeps serving the marts of the last publish.

Retention keeps 90 days of pulls (`FOOTBALL_RAW_RETENTION_DAYS`) plus the newest passed pull of every league-season. Every run that is not check-only applies it at the end; `make prune-raw` is the manual form, and `make prune-raw DRY_RUN=1` only counts what it would delete. `make ingest` (`ingest_football`) is a diagnostic pull: it takes the lock, writes no outcome, nothing loads it, and retention removes it. Use `make pipeline` or `run_football_pipeline` to load. A league-season takes about 3 s on a dev machine, including dlt and both dbt builds; the publish at the end of the run adds one marts build and the copy.

**Marts and publishing.** On top of `fixtures_current`, dbt builds the football facts once: matchweeks, the table at every matchweek in five views, form, streaks, records, half-time game state, Elo and head-to-head (`data_modelling/models/marts/`, each with an enforced contract). At the end of every run that loaded something, `football/serving.py` copies the 12 contracted marts into Postgres `serving.*` and swaps them in, all in one transaction, so the site sees the whole old set or the whole new set. Every publish is logged in `serving.publish_log`. `make publish-marts` (`publish_marts`) rebuilds and publishes on demand and prints `published 12 tables, N rows in Xs (dbt Ys, copy Zs)`; at the end of a run that line joins the run's summary line. The site reads them: the football page, its JSON endpoints (`/data/api/season`, `/data/api/season/tables`, `/data/api/h2h`, `/data/api/elo`), the landing page's teaser and the read-only Fixture admin, which sits on `serving.fct_matches`. A passed pull reaches the site at that publish. The [dbt docs](https://itsbillw.github.io/beara_bones/) describe every model, and every column of the tables the site reads; they are rebuilt from made-up fixtures when `main` changes ([ADR-0017](docs/adr/0017-dbt-docs-from-made-up-fixtures.md)).

Only one run happens at a time. A run holds a lock that the system releases if it crashes or is killed, and the next run marks any rows a dead run left as running as failed.

| Command                 | What it does                                                       |
| ----------------------- | ------------------------------------------------------------------ |
| `make pipeline`         | The whole pipeline for one league and season (default 39)          |
| `make pipeline-all`     | The pipeline for every league in the admin, current season         |
| `make ingest`           | Diagnostic pull saved as a raw pull; nothing loads it              |
| `make soda-check`       | `PULL_ID=...`: build and check that pull's rows in the warehouse   |
| `make dbt-build`        | Build and test the dbt models in `data_modelling/`                 |
| `make rebuild-football` | Rebuild the warehouse and the site from raw pulls, without the API |
| `make prune-raw`        | Delete raw pulls past retention (`DRY_RUN=1` counts only)          |
| `make dbt-docs`         | Build the dbt docs into `build/dbt-docs/index.html`                |
| `make dbt-checks`       | Check the dbt project's structure with dbt-project-evaluator       |
| `make publish-marts`    | Rebuild the dbt marts and publish them into Postgres `serving.*`   |

`LEAGUE` and `SEASON` take API-Football ids. A season is its starting year, so `2026` is 2026/27. They default to the Premier League (39) and the current season, which rolls over in July.

```bash
make pipeline                          # Premier League, current season
make pipeline LEAGUE=140 SEASON=2025   # La Liga 2025/26
```

`make pipeline-all` works from the leagues and seasons added in the admin. By default it runs every league for its current season. `LEAGUE` and `SEASON` narrow it, and both take comma-separated lists. `SEASON=all` means every season, for backfilling:

```bash
make pipeline-all SEASON=2016              # every league, 2016/17
make pipeline-all LEAGUE=357 SEASON=all    # one new league, every season
make pipeline-all LEAGUE=39,140 SEASON=2016,2017
```

**Current seasons.** Each league in the admin follows a calendar: **August–May** (the default) or **calendar year** (the League of Ireland). Each calendar has one current season, which routine refreshes fetch for its leagues; every other season counts as finished. Labels follow the calendar too: `2026/27` for August–May leagues, `2026` for calendar-year ones. To roll a group over, select the new season under Data → Seasons and run **Make current for August–May leagues** (each summer, once the new fixtures are out) or **Make current for calendar-year leagues** (each winter). If the new season isn't listed yet, add it first (it then appears in every league's season list). A league's calendar is set in the Leagues list.

Some management commands take extra flags, run from `beara_bones/`:

```bash
python manage.py run_football_pipeline --league 39 --season 2025 --check-only    # pull and gate, load nothing
python manage.py run_football_pipeline --league 39 --season 2025 --from-storage  # use the latest passed raw pull, no API
python manage.py rebuild_football_from_storage --check-only                      # gate the latest passed pull of every league-season
python manage.py import_legacy_raw                                               # one-off: import the old raw JSON files as pulls
```

In production Dagster runs the refresh once a night at 23:45 Spain time and shows every run, table and test on a page of its own; a systemd timer running `run_football_pipeline --scheduled` can do it instead. That run also checks source freshness and reports to an Uptime Kuma push monitor ([Nightly refresh](docs/deployment.md#nightly-refresh)).

A check-only run compares what it would load with the database. It prints a line, `league=<L> season=<S>: ok db=… new=… added=… removed=… changed=…`, only for a league-season that differs, plus any failures, then a summary such as `102 league-season(s): 93 identical, 0 differ, 9 empty, 0 skipped (no passed pull), 0 failed`. `rebuild_football_from_storage` refills the warehouse from the latest passed pull of each league-season and loads the database. Both commands list, grouped by league, the league-seasons that are empty (the API has no fixtures for them, e.g. before a league's coverage starts) and those skipped because they have no passed pull. An empty pull is saved with an `empty` outcome; it is not checked, loaded or alerted on. These commands, `import_legacy_raw` and `prune_raw` all print counts by default; add `-v 2` to see every league-season or pull.

The football page offers only the leagues and seasons added in the admin, under **Data → Leagues / Seasons**. Staff can also start a refresh from the page; it runs as a background task. Working files go to `data/football/`, which git ignores.

## Configuration

Settings come from environment variables, read from `.env` in the repo root. `.env.example` documents each one. The main ones:

| Variable                                                  | Purpose                                                                                                                        |
| --------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------ |
| `DJANGO_SETTINGS_MODULE`                                  | `beara_bones.settings.dev` or `beara_bones.settings.prod`                                                                      |
| `DJANGO_SECRET_KEY`                                       | Required everywhere                                                                                                            |
| `ALLOWED_HOSTS`                                           | Comma-separated host names (production)                                                                                        |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | Postgres connection; defaults `beara`, `beara`, `beara`, `127.0.0.1`, `5432` (production must set the name, user and password) |
| `RAPIDAPI_KEY`                                            | API-Football access for the pipeline                                                                                           |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`                  | Telegram alerts for failed pipeline runs (unset = log only)                                                                    |
| `S3_ENDPOINT`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`           | S3 object store; leave the endpoint empty to use local files                                                                   |
| `S3_REGION`, `S3_SECURE`                                  | Signing region and HTTPS for the object store                                                                                  |
| `TASK_WORKER`                                             | `true` once a `db_worker` process runs background jobs                                                                         |
| `DAGSTER_HOME`                                            | Where Dagster keeps its history; set = every refresh is recorded there (`scripts/dagster.sh` sets it)                          |
| `UPTIME_KUMA_URL`, `UPTIME_KUMA_STATUS_SLUG`              | Status page for the landing page's service dots                                                                                |
| `UPTIME_KUMA_PUSH_URL`                                    | Uptime Kuma push monitor the nightly refresh reports to (unset = log only)                                                     |
| `BACKUP_REMOTE`                                           | rclone remote the nightly off-site backup copies dumps and buckets to                                                          |
| `BACKUP_PUSH_URL`, `RESTORE_TEST_PUSH_URL`                | Uptime Kuma push monitors for the off-site backup and the twice-monthly restore test (unset = log only)                        |
| `RESTORE_TEST_DB_NAME`                                    | Scratch database the restore test loads into (default `<DB_NAME>_restore_test`)                                                |
| `RELEASE_ID`                                              | Name of the running version (unset = `git rev-parse HEAD`). Leave unset if the server deploys itself                           |
| `DEPLOY_HEALTH_URL`                                       | Where a self-deploy asks for the running version (default `http://127.0.0.1:8001/healthz`)                                     |
| `DEPLOY_PUSH_URL`                                         | Uptime Kuma push monitor the self-deploy script reports to (unset = log only)                                                  |
| `NETDATA_URL`                                             | Local Netdata agent for the About page's live vitals                                                                           |
| `CSP_REPORT_ONLY`                                         | `true` to log CSP violations instead of blocking them                                                                          |

## Project structure

```
beara_bones/              Django project (manage.py lives here)
  beara_bones/            Settings (base, dev, prod), URLs, WSGI/ASGI
  home/                   Landing and about pages, base template, shared CSS and JS
  data/                   Football page, season API, pipeline admin, demo data command
  learning/               Learning vault: models, storage, markdown and PDF views
  orchestration/          Dagster: the nightly refresh, and the record of every run
  e2e/                    Playwright browser and accessibility tests
football/                 The data pipeline (a plain Python package, not a Django app)
data_modelling/           dbt-duckdb models of the fixtures data (Soda/dbt gates)
dbt_checks/               dbt-project-evaluator checks of data_modelling/
scripts/                  Self-deploy, the switch to Dagster, speed budgets, test store, and icon and image generators
tests/                    The pipeline's tests; each Django app has its own `tests/`
js_tests/                 Unit tests of the JavaScript (`node --test`)
deploy/                   Dagster's settings and systemd services
docs/                     Deployment guide, decision records (adr/), archived runbooks, README images
AGENTS.md                 Conventions for changing the repo: commands, rules, commit style
```

## Deployment

In production, NGINX terminates HTTPS and serves static files. It passes everything else to Granian, which runs Django over WSGI. Data lives in Postgres and an S3 store, and a `db_worker` process runs background jobs. [docs/deployment.md](docs/deployment.md) covers the complete setup: configuration, object storage, systemd units, the NGINX site and how to check it.

Why it is built this way, decision by decision, is in [docs/adr/](docs/adr/README.md).

After pulling changes on the server:

```bash
make deploy
```

This installs dependencies, runs migrations, collects static files and restarts the services. The server can also do it by itself, whenever a commit on `main` has passed its checks ([Self-deploying](docs/deployment.md#self-deploying)).

## Licence

[MIT](LICENSE). The team crests and football data come from API-Football and belong to their owners; they aren't covered by this licence.
