# beara_bones

[![CI](https://github.com/itsbillw/beara_bones/actions/workflows/ci.yml/badge.svg)](https://github.com/itsbillw/beara_bones/actions/workflows/ci.yml)
![Python 3.14](https://img.shields.io/badge/python-3.14-3776ab)
![Django 6.1](https://img.shields.io/badge/django-6.1-0c4b33)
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
- **Data pipeline:** fetches results from API-Football, keeps the raw responses in S3 storage, transforms them with DuckDB and loads them into the database. A Soda contract and dbt models gate every load, a failed run is alerted on Telegram, and it runs on demand or as a background job.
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

| Area        | Choices                                                                                       |
| ----------- | --------------------------------------------------------------------------------------------- |
| Web         | Django 6.1, Python 3.14, HTMX, Granian (WSGI) behind NGINX                                    |
| Data        | Postgres 17 everywhere (Docker locally, apt on the server); Django Tasks for background jobs  |
| Pipeline    | API-Football (via RapidAPI), DuckDB; S3 storage (Garage in production); dbt-duckdb, Soda Core |
| Quality     | pytest and Django tests, Playwright browser tests, ruff, mypy, bandit, pre-commit, GitHub CI  |
| Environment | uv for Python and dependencies                                                                |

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

To have lint and tests run on every commit, install the pre-commit hooks:

```bash
make install-hooks
```

## Development

Run `make help` for every target. The common ones:

| Command              | What it does                                                    |
| -------------------- | --------------------------------------------------------------- |
| `make db-up`         | Start local Postgres 17 (Docker) and wait until it is healthy   |
| `make db-down`       | Stop it; the data stays in the `pgdata` volume                  |
| `make run-dev`       | Development server (needs `make db-up`, `DEBUG=True`)           |
| `make serve-granian` | The production web server, Granian, with development settings   |
| `make test`          | Django tests (home, data, learning; need `make db-up`)          |
| `make test-football` | pytest for the pipeline, including the real Soda and dbt chain  |
| `make test-e2e`      | Browser tests in headless Chromium                              |
| `make coverage`      | All tests with a combined coverage report                       |
| `make lint`          | pre-commit checks: ruff, mypy, bandit, prettier, detect-secrets |
| `make check`         | Lint and all tests; run before pushing                          |

The browser tests need Chromium once, with `uv run playwright install chromium`. They load each page, then exercise:

- the theme toggle, menus and dialogs, including where focus lands;
- the mobile navigation;
- wikilink previews and HTMX saves.

Any console error fails a test, which catches broken scripts and Content Security Policy violations. They run in their own CI job.

### Frontend conventions

- **Self-hosted assets:** every script, style and icon is served from the site; the only vendored library is pdf.js.
- **Icons:** an SVG sprite of the Bootstrap Icons in use. Write `{% icon "name" %}` in templates or `UI.icon("name")` in JavaScript, then rebuild the sprite with `uv run python scripts/build_icon_sprite.py <bootstrap-icons>/icons`. A test fails if an icon is missing.
- **CSP:** no inline event handlers or `eval`. An inline `<script>` needs `nonce="{{ csp_nonce }}"`.
- **Themes:** light and dark are set on `<html data-theme>` before first paint, from the visitor's saved choice or their system setting. Styles and charts use CSS variables, so they follow the theme without re-rendering.

## Football data pipeline

```
API-Football ─▶ raw JSON (S3) ─▶ transform (DuckDB) ─▶ Soda + dbt gates ─▶ database ─▶ processed Parquet (S3)
```

Every load goes through one stage function (`football/stages.py`). It stages the rows in DuckDB, verifies them against the Soda contract (`football/soda/`), then runs `dbt build` on the models in `data_modelling/`. Both are blocking gates, and a crash in either counts as a failure. Only after both pass does it promote the raw file, sync crests, load the database and upload processed Parquet. The database delete and insert run in one transaction, so the old fixtures stay if anything goes wrong.

Every API pull is written to `raw/_pending/...` first; only a run that passes both gates copies it over the real raw key, so a failed or `--check-only` pull never replaces the good raw file. `make ingest` (`ingest_football`) is a diagnostic pull into `raw/_pending/` that nothing promotes; use `make pipeline` or `run_football_pipeline` to load. A failed league-season is recorded as failed with the reason, sends one Telegram alert (`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`) and makes the command exit non-zero. dbt takes about 8.6s cold and 0.34s warm per league-season on a dev machine.

Only one run happens at a time. A run holds a lock that the system releases if it crashes or is killed, and the next run marks any rows a dead run left as running as failed.

| Command                 | What it does                                                       |
| ----------------------- | ------------------------------------------------------------------ |
| `make pipeline`         | The whole pipeline for one league and season (default 39)          |
| `make pipeline-all`     | The pipeline for every league in the admin, current season         |
| `make ingest`           | Diagnostic pull into `raw/_pending/`; nothing promotes it          |
| `make transform`        | Turn raw JSON into Parquet                                         |
| `make soda-check`       | Check the DuckDB copy against the Soda contract by hand            |
| `make dbt-build`        | Build and test the dbt models in `data_modelling/`                 |
| `make rebuild-football` | Reload the database from the object store, without calling the API |

`LEAGUE` and `SEASON` take API-Football ids. A season is its starting year, so `2026` is 2026/27. They default to the Premier League (39) and the current season, which rolls over in July.

```bash
make pipeline                          # Premier League, current season
make pipeline LEAGUE=140 SEASON=2025   # La Liga 2025/26
```

`make pipeline-all` works from the leagues and seasons added in the admin. By default it runs every league for the current season. `LEAGUE` and `SEASON` narrow it, and both take comma-separated lists. `SEASON=all` means every season, for backfilling:

```bash
make pipeline-all SEASON=2016              # every league, 2016/17
make pipeline-all LEAGUE=357 SEASON=all    # one new league, every season
make pipeline-all LEAGUE=39,140 SEASON=2016,2017
```

Two management commands take extra flags, run from `beara_bones/`:

```bash
python manage.py run_football_pipeline --league 39 --season 2025 --check-only   # pull and gate, load nothing
python manage.py run_football_pipeline --league 39 --season 2025 --from-storage # use the stored raw file, no API
python manage.py rebuild_football_from_storage --check-only                      # gate every stored league-season
```

The football page offers only the leagues and seasons added in the admin, under **Data → Leagues / Seasons**. Staff can also start a refresh from the page; it runs as a background task. Working files go to `data/football/`, which git ignores.

## Configuration

Settings come from environment variables, read from `.env` in the repo root. `.env.example` documents each one. The main ones:

| Variable                                                  | Purpose                                                                                                                        |
| --------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------ |
| `DJANGO_SETTINGS_MODULE`                                  | `beara_bones.settings_dev` or `beara_bones.settings.prod`                                                                      |
| `DJANGO_SECRET_KEY`                                       | Required everywhere                                                                                                            |
| `ALLOWED_HOSTS`                                           | Comma-separated host names (production)                                                                                        |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | Postgres connection; defaults `beara`, `beara`, `beara`, `127.0.0.1`, `5432` (production must set the name, user and password) |
| `RAPIDAPI_KEY`                                            | API-Football access for the pipeline                                                                                           |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`                  | Telegram alerts for failed pipeline runs (unset = log only)                                                                    |
| `S3_ENDPOINT`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`           | S3 object store; leave the endpoint empty to use local files                                                                   |
| `S3_REGION`, `S3_SECURE`                                  | Signing region and HTTPS for the object store                                                                                  |
| `TASK_WORKER`                                             | `true` once a `db_worker` process runs background jobs                                                                         |
| `UPTIME_KUMA_URL`, `UPTIME_KUMA_STATUS_SLUG`              | Status page for the landing page's service dots                                                                                |
| `NETDATA_URL`                                             | Local Netdata agent for the About page's live vitals                                                                           |
| `CSP_REPORT_ONLY`                                         | `true` to log CSP violations instead of blocking them                                                                          |

## Project structure

```
beara_bones/              Django project (manage.py lives here)
  beara_bones/            Settings (base, dev, prod), URLs, WSGI/ASGI
  home/                   Landing and about pages, base template, shared CSS and JS
  data/                   Football page, season API, pipeline admin, demo data command
  learning/               Learning vault: models, storage, markdown and PDF views
  e2e/                    Playwright browser tests
football/                 The data pipeline (a plain Python package, not a Django app)
data_modelling/           dbt-duckdb models of the fixtures data (Soda/dbt gates)
scripts/                  Icon sprite and site image generators
tests/                    pytest suite for the pipeline
docs/                     Deployment guide and README images
```

## Deployment

In production, NGINX terminates HTTPS and serves static files. It passes everything else to Granian, which runs Django over WSGI. Data lives in Postgres and an S3 store, and a `db_worker` process runs background jobs. [docs/deployment.md](docs/deployment.md) covers the complete setup: configuration, object storage, systemd units, the NGINX site and how to check it.

After pulling changes on the server:

```bash
make deploy
```

This installs dependencies, runs migrations, collects static files and restarts the services.

## Licence

[MIT](LICENSE). The team crests and football data come from API-Football and belong to their owners; they aren't covered by this licence.
