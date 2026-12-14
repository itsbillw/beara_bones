# beara_bones

Django-based personal site and playground. Production runs on a **Raspberry Pi 4** with **DietPi OS**, behind NGINX, using **MariaDB**. The site includes a **football data** section (animated season race, live table, team spotlight + ingest pipeline), and a **learning vault** (invite-only document library with PDF/markdown viewing).

## Quick start (local dev)

1. **Clone and enter the repo**

   ```bash
   cd beara_bones
   ```

2. **Install dependencies** (uses [uv](https://github.com/astral-sh/uv))

   ```bash
   uv sync
   ```

3. **Configure environment**

   ```bash
   cp .env.example .env
   ```

   Set at least `DJANGO_SECRET_KEY` (any value is fine for local dev). Local dev uses **SQLite** via `beara_bones.settings_dev`; no database vars are required.

4. **Run the dev server**

   ```bash
   make run-dev
   ```

   Open http://127.0.0.1:8000/

5. **Optional: pre-commit hooks** (lint + tests on every commit)

   ```bash
   make install-hooks
   ```

## Make targets

Run `make help` for the full list. Common targets:

| Command              | Description                                    |
| -------------------- | ---------------------------------------------- |
| `make run-dev`       | Dev server (SQLite, `settings_dev`)            |
| `make test`          | Django tests (home, data, learning)            |
| `make test-football` | Pytest for the `football` package              |
| `make test-all`      | Django + football tests                        |
| `make test-e2e`      | Browser smoke tests (Playwright + Chromium)    |
| `make coverage`      | Combined coverage report                       |
| `make lint`          | Pre-commit checks (ruff, mypy, bandit, etc.)   |
| `make check`         | Lint + all tests (run before push)             |
| `make deploy`        | Production deploy after `git pull` (see below) |

### Football pipeline

| Command                 | Description                                                            |
| ----------------------- | ---------------------------------------------------------------------- |
| `make ingest`           | Phase 1: RapidAPI → object store (raw JSON)                            |
| `make transform`        | Phase 2: object store → CSV/Parquet                                    |
| `make soda-check`       | Phase 3: Soda 4 contract verification                                  |
| `make dbt-build`        | Phase 4: dbt-duckdb build (`data_modelling/`)                          |
| `make pipeline`         | Full pipeline: ingest → transform → DuckDB → Soda → dbt → MariaDB + S3 |
| `make pipeline-all`     | Pipeline for every League×Season in Django Admin                       |
| `make rebuild-football` | Rebuild MariaDB from the object store (no API calls)                   |

Pipeline output under repo root `/data/football/` is gitignored.

**Choosing the league and season.** `make ingest`, `make transform` and `make pipeline` take `LEAGUE` and `SEASON` (API-Football ids; the season is its start year, so `2026` is 2026/27). By default they use the Premier League (39) and the current season, which switches over every July.

```bash
make pipeline                          # Premier League, current season
make pipeline SEASON=2025              # Premier League 2025/26
make pipeline LEAGUE=140 SEASON=2026   # La Liga 2026/27
uv run python -m football.pipeline --help
```

The `/data` dashboard only offers leagues and seasons that exist in Django Admin (**Data → Leagues / Seasons**). The pipeline logs a warning when it loads one that isn't there yet. `make pipeline-all` (and the dashboard's Refresh button) runs every League × Season in Admin, with one API call each.

## Architecture

```
beara_bones/          Django project (run manage.py from beara_bones/)
  home/               Landing, about, base template, theme
  data/               Football dashboard (/data), pipeline admin
  learning/           Invite-only vault (/learning)
football/             Standalone pipeline package (not a Django app)
data_modelling/       dbt-duckdb project
tests/                Pytest for football/
```

**Request flow (production):** NGINX → Granian (WSGI) → Django. NGINX serves `/static/` straight from disk (WhiteNoise covers development). The football page at `/data` is a Django template plus one dependency-free script (`data/static/data/js/season.js`) that renders SVG charts in the browser. Learning documents live in the S3 object store (Garage in production) or `MEDIA_ROOT/learning/` (local dev without `S3_*` settings).

**Frontend assets and CSP:** every script, style and icon is served from the site itself; there are no CDN requests. Vendored files: pdf.js (`learning/static/learning/vendor/pdfjs/`). Icons are an SVG sprite of the Bootstrap Icons the site uses; write `{% icon "name" %}` in templates or `UI.icon("name")` in JS, then run `uv run python scripts/build_icon_sprite.py <bootstrap-icons>/icons` to rebuild the sprite (a test fails if one is missing). Django's built-in Content Security Policy is enforced: no inline event handlers or `eval`; an inline `<script>` needs `nonce="{{ csp_nonce }}"`. Set `CSP_REPORT_ONLY=true` to log violations without blocking.

## Apps

### Home (`/`)

Landing page, about, and static content. Provides the shared **base template** (navbar, footer, theme toggle) plus the shared stylesheets and `ui.js`; the frontend uses native HTML (`<dialog>`, popovers) and plain CSS rather than a framework.

### Data (`/data`)

- **Football page:** league/season pickers; an animated points/position race you can play or scrub matchweek by matchweek; a table that travels in time with it (overall, home, away, last six), with zones, movement and form; a team spotlight (form, results, upcoming fixtures with difficulty, position over the season, home/away split, head-to-head across every stored season); a results grid, an attack-vs-defence scatter and season records. The server sends one compact season payload (`data/season.py`, also at `/data/api/season`) and the browser does the season maths in `season.js`, so scrubbing needs no requests. Head-to-head comes from `/data/api/h2h?a=&b=`.
- **Demo data:** `uv run python beara_bones/manage.py seed_demo_football` seeds a fictional 20-team league (this season part-played, last season complete) for local development.
- **Refresh:** staff can POST to `/data/refresh` to start the pipeline in the background. A lock file prevents overlapping runs.
- **Crests:** `/data/crest/<team_id>/` proxies PNG crests from the object store, falling back to a generated monogram badge, cached for a day.
- **Admin:** pipeline control views for staff (`/data/admin/pipeline/`).

Season payloads are cached in Django’s cache (`FOOTBALL_DASHBOARD_CACHE_TIMEOUT`, default 600s). The pipeline bumps a cache version on success so stale data is not served after a refresh.

### Learning (`/learning`)

Invite-only vault: per-user directory trees, markdown notes with wikilinks/backlinks, PDF viewing with progress, zip import/export, search and filters. Requires a valid `LearningInvite` to sign up.

## Theme system

Light/dark theme is shared across all pages.

1. **Inline script** in `home/base.html` runs before paint: reads `localStorage` key `itsbillw-theme`, falls back to `prefers-color-scheme`, sets `document.documentElement.dataset.theme`, and writes cookie `itsbillw-theme`.
2. **`home/js/theme.js`** wires the navbar toggle: updates `localStorage`, cookie, and `data-theme` on `<html>`.
3. **CSS** in `home/css/base_style.css` (and app-specific styles) use `[data-theme="light"]` / `[data-theme="dark"]` selectors.
4. **Charts** on the football page are SVG styled with the same CSS variables, so they follow the theme without re-rendering.

Theme preference persists across visits via cookie + localStorage.

## Environment variables

See `.env.example` for the full list. Summary:

| Variable                                                  | Purpose                                    |
| --------------------------------------------------------- | ------------------------------------------ |
| `DJANGO_SECRET_KEY`                                       | Required in all environments               |
| `ALLOWED_HOSTS`                                           | Comma-separated hosts (production)         |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | MariaDB (production; dev uses SQLite)      |
| `RAPIDAPI_KEY`                                            | Football ingest (RapidAPI)                 |
| `S3_ENDPOINT`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`           | S3 object store for pipeline + learning    |
| `S3_REGION`                                               | Signing region (Garage: `garage`)          |
| `S3_SECURE`                                               | `true`/`false` for HTTPS to the store      |
| `S3_FOOTBALL_BUCKET`                                      | Football bucket (default `football`)       |
| `S3_LEARNING_BUCKET`                                      | Learning vault bucket (default `learning`) |
| `LEARNING_MAX_UPLOAD_MB`                                  | Upload size limit (default 25)             |
| `LEARNING_INVITE_EXPIRY_DAYS`                             | Invite TTL (default 7)                     |

### Object storage

Raw API JSON, processed Parquet, team crests (bucket `football`) and learning uploads (bucket `learning`) live in an S3-compatible store. Production runs [Garage](https://garagehq.deuxfleurs.fr) on the Pi, listening on `127.0.0.1:3900` only; any S3 server works. The code uses the `minio` Python SDK as a plain S3 client (`football/object_store.py`).

The old `MINIO_*` names (`MINIO_ENDPOINT`, `MINIO_BUCKET`, …) still work as deprecated fallbacks and log a warning; the `S3_*` name wins when both are set. `S3_SECURE` defaults to the endpoint's scheme (`http://` or `https://`), else `true`. Garage needs `S3_REGION` set to its `s3_region` (default `garage`); without it every request fails with `AuthorizationHeaderMalformed`.

Garage 2.6 has a small web admin at `/ui/` on its admin port (3903); keep that port on localhost and reach it over an SSH tunnel. Keys and buckets are easiest from the CLI:

```bash
garage key create beara-bones
garage bucket create football && garage bucket create learning
garage bucket allow --read --write --owner football --key beara-bones
garage bucket allow --read --write --owner learning --key beara-bones
```

## Testing

```bash
make test-all      # Django + football
make test-e2e      # browser smoke tests (once first: uv run playwright install chromium)
make coverage      # Combined coverage report
make check         # lint + tests
```

- **Django tests:** `beara_bones/*/tests.py` (home, data, learning)
- **Football tests:** `tests/test_football.py` (pytest)
- **Browser smoke tests:** `beara_bones/e2e/` drives headless Chromium against Django's live test server. They cover page loads, theme toggle, menus, dialogs and their focus, the mobile navbar, wikilink previews, the HTMX metadata save and the delete confirmation. Any browser console error fails a test, which catches broken scripts and CSP violations. They're skipped unless `E2E=1` and run in their own CI job.

Coverage omits migrations, settings entrypoints, and test modules. Run from repo root; Django tests use `beara_bones.settings_dev` and an in-memory/SQLite test database.

## Production deploy (Raspberry Pi / DietPi / MariaDB)

- Settings module: `beara_bones.settings.prod` (WSGI/ASGI default; `make deploy` uses this).
- Requires **Django 6.1**, **Python 3.13+** and **MariaDB 10.11+** (check with `mariadb --version`; DietPi on Debian Bookworm or newer ships a compatible version).
- PyMySQL driver — no native MySQL client build required on the Pi.
- SSL terminated at NGINX (Certbot installed via system packages); Django sets secure cookies and HSTS.

After pulling changes on the server:

```bash
make deploy
```

This runs `uv sync`, `migrate`, `collectstatic --noinput --clear`, and `sudo systemctl restart beara-web`. Override the service name with `make deploy SYSTEMCTL_SERVICE=...` if yours differs.

### Web server: Granian

The site runs under [Granian](https://github.com/emmett-framework/granian), a Rust HTTP server, through Django's WSGI interface. Every view is synchronous, so there's no ASGI layer: one dependency replaces gunicorn + uvicorn + uvicorn-worker. `make serve-granian` runs the same server locally with dev settings.

Example unit, `/etc/systemd/system/beara-web.service` (adjust `User` and paths; NGINX must proxy to the same address):

```ini
[Unit]
Description=beara_bones website (Granian)
After=network.target mariadb.service garage.service

[Service]
User=bill
WorkingDirectory=/home/bill/website/beara_bones/beara_bones
Environment=DJANGO_SETTINGS_MODULE=beara_bones.settings.prod
ExecStart=/home/bill/website/beara_bones/.venv/bin/granian \
    --interface wsgi --workers 2 --blocking-threads 4 --respawn-failed-workers \
    --host 127.0.0.1 --port 8000 \
    beara_bones.wsgi:application
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

To listen on a Unix socket instead of a port, replace `--host`/`--port` with `--uds /run/beara-web/web.sock --uds-permissions 660`, add `RuntimeDirectory=beara-web` and `Group=www-data` under `[Service]`, and point NGINX's `proxy_pass` at `http://unix:/run/beara-web/web.sock`.

Then `sudo systemctl daemon-reload && sudo systemctl enable --now beara-web`. `.env` is read by the settings, so the unit needs no `EnvironmentFile`.

### Static files: served by NGINX

`collectstatic` writes every CSS, JS and image file to `beara_bones/static/`, each under a name that includes a hash of its content (`site.3f2a9c1b7d4e.css`) plus a gzipped copy. NGINX serves that folder straight from disk, so those requests never reach Python. A hashed name changes whenever the file does, so browsers can cache those for a year. WhiteNoise stays installed: it serves static files in development, and in production if this block is missing.

Add this inside the site's `server { ... }` block (the one with `listen 443`), next to the existing `location /`, adjusting the path to the repo:

```nginx
    # Static files straight from disk (collectstatic output); no trip through Python.
    location /static/ {
        root /home/bill/website/beara_bones/beara_bones;
        access_log off;
        gzip_static on;
        gzip_vary on;
        add_header X-Content-Type-Options nosniff;
        add_header Cache-Control "public, max-age=3600";

        # Names with a content hash never change: cache for a year.
        location ~* "\.[0-9a-f]{12}\.\w+$" {
            add_header X-Content-Type-Options nosniff;
            add_header Cache-Control "public, max-age=31536000, immutable";
        }
    }
```

- **`root`, not `alias`:** `/static/home/css/site.css` maps to `<root>/static/home/css/site.css`, which is where `STATIC_ROOT` puts it.
- **`add_header`:** NGINX drops `add_header` lines inherited from the `server` block in any location that sets its own. If the `server` block has some (an HSTS header, say), repeat them in both locations above.
- **Don't add `/media/`:** learning vault documents are private and go through Django's permission checks.

NGINX runs as `www-data` and has to be able to reach the files. Check that it can:

```bash
sudo -u www-data test -r /home/bill/website/beara_bones/beara_bones/static/home/css/site.css && echo readable
```

If that prints nothing, `namei -l` on the same path shows which folder blocks it, usually the home folder. `chmod o+x /home/bill` lets other users pass through it without listing what's inside.

Then `sudo nginx -t && sudo systemctl reload nginx`. To confirm NGINX is answering, fetch a hashed file:

```bash
css=$(curl -s https://itsbillw.eu/ | grep -o '/static/home/css/site\.[0-9a-f]\{12\}\.css' | head -1); curl -sI -H 'Accept-Encoding: gzip' "https://itsbillw.eu$css" | grep -iE '^(HTTP|cache-control|content-encoding|cross-origin-opener-policy)'
```

You want `200`, `max-age=31536000, immutable` and `content-encoding: gzip`, and no `cross-origin-opener-policy` line: Django adds that header, so its absence shows the file never reached Python.

Background pipeline jobs use Django's built-in **Tasks** framework with the database backend ([django-tasks-db](https://pypi.org/project/django-tasks-db/)). Queued tasks are rows in MariaDB (visible in the admin), so there's no Redis or separate broker. A worker process runs them:

```bash
make worker
# or: cd beara_bones && DJANGO_SETTINGS_MODULE=beara_bones.settings.prod uv run python manage.py db_worker
```

On the Pi, run it under systemd and tell the site a worker exists with `TASK_WORKER=true` in `.env`. Without that, the "Refresh pipeline" buttons start a detached subprocess instead of queueing. Example unit, `/etc/systemd/system/beara-worker.service` (adjust `User` and paths to match your `beara-web` unit):

```ini
[Unit]
Description=beara_bones background task worker
After=network.target mariadb.service

[Service]
User=dietpi
WorkingDirectory=/path/to/beara_bones/beara_bones
Environment=DJANGO_SETTINGS_MODULE=beara_bones.settings.prod
ExecStart=/path/to/uv run python manage.py db_worker
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

Then `sudo systemctl daemon-reload && sudo systemctl enable --now beara-worker`. `make deploy` restarts it when it's running (override the name with `WORKER_SERVICE=`). Old task results can be cleared with `manage.py prune_db_task_results`.

The cache is Django's file-based cache in `beara_bones/cache/` (up to 1,000 entries, 10-minute expiry), so there's no Redis to run. It holds the rendered football data, crests and the Uptime Kuma statuses; deleting the folder is a safe way to clear it.

If you're upgrading a Pi that used Redis: remove `REDIS_URL` from `.env` before deploying (it's ignored now), then `sudo systemctl disable --now redis-server` once the site is up.

## Project layout (detail)

- **`beara_bones/beara_bones/`** — Django config (`settings/`, `settings_dev` shim, `urls`, WSGI/ASGI)
- **`beara_bones/data/`** — Football models, HTMX dashboard, views, management commands
- **`beara_bones/learning/`** — Vault models, storage abstraction, markdown/PDF views
- **`football/`** — Ingest, transform, Soda contracts, DuckDB views, pipeline orchestration
- **`data_modelling/`** — dbt sources, staging, marts
