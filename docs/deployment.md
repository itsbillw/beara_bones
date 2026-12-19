# Deployment

How to run beara_bones in production on a single Linux host. The reference deployment is a Raspberry Pi 4, but nothing here depends on ARM: any machine that runs Python 3.14 works the same way.

```
Browser ──HTTPS──▶ NGINX ──▶ Granian (WSGI) ──▶ Django ──▶ MariaDB
                     │                            ├──▶ S3 object store
                     └─ /static/ from disk        └──▶ db_worker (background tasks)
```

The examples assume the repo is cloned to `/srv/beara_bones`, runs as a user called `deploy`, and is served at `example.com`. Replace those three throughout.

## Requirements

- Python 3.14 and [uv](https://docs.astral.sh/uv/). uv installs the right Python itself if the system's is older.
- MariaDB 10.11 or newer. The app uses the pure-Python PyMySQL driver, so no MySQL client libraries need compiling. Backups use `mariadb-dump`, from the `mariadb-client` package that comes with the server.
- An S3-compatible object store for pipeline data and vault uploads. [Garage](https://garagehq.deuxfleurs.fr) is light enough for a Raspberry Pi; MinIO, Ceph or AWS S3 work too.
- NGINX with a TLS certificate (for example from Let's Encrypt via Certbot).
- A [RapidAPI](https://rapidapi.com/api-sports/api/api-football) key for API-Football, if you want live football data.

## 1. Configure the app

```bash
git clone https://github.com/itsbillw/beara_bones.git /srv/beara_bones
cd /srv/beara_bones
echo 'export UV_NO_DEV=1' >> ~/.profile && export UV_NO_DEV=1
uv sync --locked --no-dev
cp .env.example .env
```

`UV_NO_DEV=1` keeps the development tools (pytest, Playwright, mypy...) off the server: without it, every `uv run` installs them again. The `make` targets that run on the server pass `--no-dev` themselves.

Edit `.env`. Production needs at least:

```dotenv
DJANGO_SETTINGS_MODULE=beara_bones.settings.prod
DJANGO_SECRET_KEY=<long random string>
ALLOWED_HOSTS=example.com,www.example.com
DB_NAME=beara_bones
DB_USER=beara_bones
DB_PASSWORD=<password>
DB_HOST=127.0.0.1
DB_PORT=3306
S3_ENDPOINT=127.0.0.1:3900
S3_ACCESS_KEY=<key id>
S3_SECRET_KEY=<secret>
TASK_WORKER=true
```

To generate a secret key, run:

```bash
uv run python -c "import secrets; print(secrets.token_urlsafe(50))"
```

The settings read `.env` themselves, so the systemd units below need no `EnvironmentFile`. `.env.example` lists every option.

Then create the tables, collect static files and add an admin account:

```bash
cd /srv/beara_bones/beara_bones
uv run python manage.py migrate
uv run python manage.py collectstatic --noinput
uv run python manage.py createsuperuser
```

## 2. Object storage

The app needs two buckets: `football` for raw API responses, processed Parquet and team crests, and `learning` for vault uploads. Both names can be changed with `S3_FOOTBALL_BUCKET` and `S3_LEARNING_BUCKET`. The code talks to the store with the `minio` SDK as a plain S3 client, so any S3 server works.

With Garage, create a key and the buckets, then give the key access to both:

```bash
garage key create beara-bones
garage bucket create football
garage bucket create learning
garage bucket allow --read --write --owner football --key beara-bones
garage bucket allow --read --write --owner learning --key beara-bones
```

Garage also needs `S3_REGION` to match the `s3_region` in `garage.toml` (the default is `garage`). Without it, every request fails with `AuthorizationHeaderMalformed`. `S3_SECURE` defaults to the endpoint's scheme; set it to `false` for plain HTTP on localhost.

Keep Garage's admin port (3903) bound to localhost; it serves a small web UI at `/ui/` that you can reach over an SSH tunnel.

## 3. Web server: Granian

[Granian](https://github.com/emmett-framework/granian) is a Rust HTTP server. It runs Django through the WSGI interface, because every view is synchronous.

`/etc/systemd/system/beara-web.service`:

```ini
[Unit]
Description=beara_bones website (Granian)
After=network.target mariadb.service

[Service]
User=deploy
WorkingDirectory=/srv/beara_bones/beara_bones
Environment=DJANGO_SETTINGS_MODULE=beara_bones.settings.prod
ExecStart=/srv/beara_bones/.venv/bin/granian \
    --interface wsgi --workers 2 --blocking-threads 4 --respawn-failed-workers \
    --host 127.0.0.1 --port 8001 \
    beara_bones.wsgi:application
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

If the object store runs on the same machine, add its unit to `After=` (for example `garage.service`).

Two workers with four threads each is plenty for a small site on four cores. `make serve-granian` runs the same server locally with development settings.

**Unix socket instead of a port:**

1. In `ExecStart`, replace `--host` and `--port` with `--uds /run/beara-web/web.sock --uds-permissions 660`.
2. Under `[Service]`, add `RuntimeDirectory=beara-web` and `Group=www-data`.
3. Point NGINX at `http://unix:/run/beara-web/web.sock`.

## 4. Background worker

The football refresh runs as a background job through Django's built-in Tasks framework with the [django-tasks-db](https://pypi.org/project/django-tasks-db/) backend. Queued tasks are rows in the database, visible in the admin, so there's no Redis or separate message broker. A worker process runs them.

`/etc/systemd/system/beara-worker.service`:

```ini
[Unit]
Description=beara_bones background task worker
After=network.target mariadb.service

[Service]
User=deploy
WorkingDirectory=/srv/beara_bones/beara_bones
Environment=DJANGO_SETTINGS_MODULE=beara_bones.settings.prod
ExecStart=/srv/beara_bones/.venv/bin/python manage.py db_worker
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

Set `TASK_WORKER=true` in `.env` so the site queues jobs. Without it, the refresh buttons start a detached subprocess instead. `manage.py prune_db_task_results` clears old results.

Enable both services:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now beara-web beara-worker
```

## 5. NGINX

A complete site configuration, `/etc/nginx/sites-available/beara_bones`. It does four things:

- **TLS:** terminates HTTPS and redirects plain HTTP to it.
- **Static files:** serves `/static/` straight from disk. These are the hashed, pre-compressed files that `collectstatic` writes.
- **Compression:** compresses pages and JSON on the fly.
- **Security headers:** it's the only place they're set. Django sends some of the same headers, and the `proxy_hide_header` lines drop Django's copies so each is sent once.

```nginx
server {
    listen 80;
    server_name example.com www.example.com;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl http2;
    server_name example.com www.example.com;

    ssl_certificate     /etc/letsencrypt/live/example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/example.com/privkey.pem;
    include /etc/letsencrypt/options-ssl-nginx.conf;
    ssl_dhparam /etc/letsencrypt/ssl-dhparams.pem;

    server_tokens off;

    # Compress pages and JSON from Django (static files are already compressed).
    gzip on;
    gzip_vary on;
    gzip_proxied any;
    gzip_min_length 1024;
    gzip_types application/json application/xml application/manifest+json text/plain;

    # Security headers. A location with its own add_header drops these, so /static/ repeats them.
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-Frame-Options "DENY" always;

    # Static files straight from disk (collectstatic output); no trip through Python.
    location /static/ {
        root /srv/beara_bones/beara_bones;
        access_log off;
        gzip_static on;
        add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
        add_header X-Content-Type-Options "nosniff" always;
        add_header Cache-Control "public, max-age=3600";

        # Names with a content hash (site.40317ce562d9.css) never change: cache for a year.
        location ~* "\.[0-9a-f]{12}\.\w+$" {
            add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
            add_header X-Content-Type-Options "nosniff" always;
            add_header Cache-Control "public, max-age=31536000, immutable";
        }
    }

    location / {
        proxy_pass http://127.0.0.1:8001;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        # Django sends these too; drop its copies so the headers above are the only ones.
        proxy_hide_header Strict-Transport-Security;
        proxy_hide_header X-Content-Type-Options;
        proxy_hide_header X-Frame-Options;
    }
}
```

Notes:

- **`root`, not `alias`:** `/static/home/css/site.css` maps to `<root>/static/home/css/site.css`, which is where `STATIC_ROOT` puts it.
- **Don't serve `/media/` from NGINX.** Vault documents are private and must go through Django's permission checks.
- **`includeSubDomains`** makes browsers insist on HTTPS for every subdomain for a year. Leave it out if any subdomain is served over plain HTTP.
- **`X-Forwarded-Proto`** is required: the production settings trust it to know a request arrived over HTTPS.

NGINX runs as `www-data`, which must be able to read the static files. This prints `readable` if it can:

```bash
sudo -u www-data test -r /srv/beara_bones/beara_bones/static/home/css/site.css && echo readable
```

If it doesn't, `namei -l` on that path shows which directory blocks access. Then enable the site and reload:

```bash
sudo ln -s /etc/nginx/sites-available/beara_bones /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
```

## 6. Check it

Fetch a page. You want exactly one each of `strict-transport-security`, `x-content-type-options` and `x-frame-options`, plus `content-encoding: gzip`:

```bash
curl -sI -H 'Accept-Encoding: gzip' https://example.com/ | grep -iE '^(HTTP|content-encoding|strict-transport|x-content-type|x-frame)'
```

Fetch a hashed static file. You want `immutable` and `content-encoding: gzip`, and no `cross-origin-opener-policy` line: Django adds that header, so its absence shows NGINX served the file without involving Python.

```bash
css=$(curl -s https://example.com/ | grep -o '/static/home/css/site\.[0-9a-f]\{12\}\.css' | head -1)
curl -sI -H 'Accept-Encoding: gzip' "https://example.com$css" | grep -iE '^(HTTP|cache-control|content-encoding|cross-origin-opener-policy)'
```

## Updating

After `git pull`, run:

```bash
make deploy
```

It runs, stopping at the first step that fails:

1. `uv sync --locked --no-dev`: installs exactly what `uv.lock` lists, and stops if the lockfile is out of step with `pyproject.toml`. When `.python-version` changes, it downloads that Python and rebuilds `.venv` in place; the services pick it up at step 5.
2. `manage.py check --deploy`: stops on any settings error, including a database it can't reach. Warnings are printed but don't stop it.
3. `manage.py backup_db`: dumps the database to `backups/` before `migrate` can change it.
4. `migrate`, then `collectstatic --noinput --clear`.
5. Restarts `beara-web`, and also `beara-worker` if that's running. If your services have other names, use `make deploy SYSTEMCTL_SERVICE=... WORKER_SERVICE=...`.

If uv says it can't read `uv.lock`, update it first with `uv self update`.

## Alerts

A failed pipeline run sends one Telegram message per run. To set it up:

1. Message `@BotFather` on Telegram, send `/newbot`, and copy the bot token.
2. Send any message to your new bot, then open `https://api.telegram.org/bot<token>/getUpdates` and read `chat.id` from the result.
3. Set `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` in `.env`.
4. Restart the worker: `sudo systemctl restart beara-worker`.

Without them, failures are only logged.

## First deploy of the pipeline gates

1. Deploy (`git pull && make deploy`). `uv sync` installs dbt and Soda.
2. Run `cd beara_bones && uv run --no-dev python manage.py rebuild_football_from_storage --check-only`. Every stored league-season must pass; a run that prints "No League or Season" checked nothing. If real history fails a check, change the rule in a follow-up commit, with the failing data in view (for example, exclude awarded matches, AWD and WO, from a score rule). There is no allowlist: a rule that real data breaks is the wrong rule.
3. Set `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` in `.env` (see Alerts), and restart the worker.
4. Trigger one refresh from the admin, and confirm it succeeds and the site is unchanged.

## Operations

- **Cache:** Django's file-based cache in `beara_bones/cache/` holds season data, crests and service statuses, up to 1,000 entries for 10 minutes each. Deleting the folder is a safe way to clear it.
- **Logs:** `journalctl -u beara-web` and `journalctl -u beara-worker`. Server errors appear there with their tracebacks; `LOG_LEVEL` in `.env` (default `INFO`) sets how much else does.
- **Backups:** `make backup-db` writes `backups/<database>-<UTC time>.sql.gz`, readable only by the deploy user, and keeps the newest 10. `make deploy` makes one each time. The password reaches `mariadb-dump` through a private temporary file, so it never appears in the process list. To restore one, stop the services and run `gunzip -c backups/<file>.sql.gz | mariadb -u <user> -p <database>`. The dumps live on the same disk as the database, so copy them elsewhere too.
- **Uptime monitoring (optional):** point `UPTIME_KUMA_URL` and `UPTIME_KUMA_STATUS_SLUG` at a public [Uptime Kuma](https://github.com/louislam/uptime-kuma) status page, and the homepage shows a live status dot for each service on it.
- **Live vitals (optional):** with [Netdata](https://www.netdata.cloud) running on the same machine, set `NETDATA_URL=http://127.0.0.1:19999` and the About page shows CPU, temperature, memory, uptime, disk and network figures, refreshed every 30 seconds. The app reads Netdata server-side and caches it for 15 seconds, so Netdata doesn't need to be reachable from outside.
- **CSP problems after a deploy:** set `CSP_REPORT_ONLY=true` to log violations in the browser console without blocking anything, while you find the cause.
