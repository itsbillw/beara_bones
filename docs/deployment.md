# Deployment

How to run beara_bones in production on a single Linux host. The reference deployment is a Raspberry Pi 4, but nothing here depends on ARM: any machine that runs Python 3.14 works the same way.

```
Browser ──HTTPS──▶ NGINX ──▶ Granian (WSGI) ──▶ Django ──▶ Postgres
                     │                            ├──▶ S3 object store
                     └─ /static/ from disk        └──▶ db_worker (background tasks)
```

The examples assume the repo is cloned to `/srv/beara_bones`, runs as a user called `deploy`, and is served at `example.com`. Replace those three throughout.

## Requirements

- Python 3.14 and [uv](https://docs.astral.sh/uv/). uv installs the right Python itself if the system's is older.
- Postgres 17, with the matching client tools (`postgresql-client-17`), installed from the PostgreSQL project's own apt repository (PGDG), because Debian 12 only packages 15. [Install Postgres](#install-postgres) below has the commands. The app uses the `psycopg` driver, which ships its own libpq, so nothing needs compiling. Backups use `pg_dump`, which must be at least as new as the server.
- An S3-compatible object store for pipeline data and vault uploads. [Garage](https://garagehq.deuxfleurs.fr) is light enough for a Raspberry Pi; MinIO, Ceph or AWS S3 work too.
- NGINX with a TLS certificate (for example from Let's Encrypt via Certbot).
- A [RapidAPI](https://rapidapi.com/api-sports/api/api-football) key for API-Football, if you want live football data.

## Install Postgres

These steps are for Debian 12 (bookworm) on arm64 or amd64, which is what the Raspberry Pi runs under DietPi. They use the PostgreSQL project's documented apt setup. Postgres 17 stays on the same major version everywhere (the `postgres:17` image locally and in CI), so a surprise at deploy time is unlikely.

Add the PGDG signing key and package source, then install the server and the client tools together. The client must be installed too: `make deploy` refuses to continue if `pg_dump` is older than the server.

```bash
sudo apt install -y curl ca-certificates
sudo install -d /usr/share/postgresql-common/pgdg
sudo curl -o /usr/share/postgresql-common/pgdg/apt.postgresql.org.asc --fail https://www.postgresql.org/media/keys/ACCC4CF8.asc
sudo sh -c 'echo "deb [signed-by=/usr/share/postgresql-common/pgdg/apt.postgresql.org.asc] https://apt.postgresql.org/pub/repos/apt bookworm-pgdg main" > /etc/apt/sources.list.d/pgdg.list'
sudo apt update
sudo apt install -y postgresql-17 postgresql-client-17
```

The package creates a cluster called `17 main` on port 5432 and starts it. Confirm that it is running and that nothing else listens on 5432:

```bash
pg_lsclusters
sudo ss -tlnp | grep 5432
```

**Listen on localhost only, and use scram-sha-256.** Both are Debian's defaults for Postgres 17; set them explicitly so a later change cannot loosen them:

```bash
sudo pg_conftool 17 main set listen_addresses localhost
sudo pg_conftool 17 main set password_encryption scram-sha-256
sudo grep -vE '^\s*(#|$)' /etc/postgresql/17/main/pg_hba.conf
```

In `pg_hba.conf`, the lines for TCP connections must use `scram-sha-256` and be limited to the loopback addresses. If they differ, edit them (`sudoedit /etc/postgresql/17/main/pg_hba.conf`) to read:

```
host    all    all    127.0.0.1/32    scram-sha-256
host    all    all    ::1/128         scram-sha-256
```

Then restart, and check that Postgres listens on loopback only:

```bash
sudo systemctl restart postgresql
sudo ss -tlnp | grep 5432
```

Every line must show `127.0.0.1:5432` or `[::1]:5432`, never `0.0.0.0` or `*`.

**Create the role and database.** `createuser --pwprompt` asks for the password, so it never appears on a command line. The database uses UTF-8 with the `en_US.UTF-8` locale, which is what the `postgres:17` image uses in development and CI (it reports `en_US.utf8`). Keeping them the same means vault listings sort the same way everywhere, and search indexing, which uses the regular expression `\W`, treats characters the same way too.

The locale must exist on the Pi **before** `CREATE DATABASE`, or the command fails with `invalid locale name`. Check:

```bash
locale -a | grep -i en_us.utf8
```

If that prints nothing, generate it. Uncomment `en_US.UTF-8 UTF-8` in `/etc/locale.gen` (or run `sudo dpkg-reconfigure locales` and tick it), then:

```bash
sudo sed -i 's/^# *\(en_US.UTF-8 UTF-8\)/\1/' /etc/locale.gen
sudo locale-gen
locale -a | grep -i en_us.utf8
```

The server reads locales when a database is created, so the `postgresql` restart above is only needed if you generated the locale after Postgres was already running and `CREATE DATABASE` still reports it missing. Run it again then (`sudo systemctl restart postgresql`).

```bash
sudo -u postgres createuser --pwprompt beara_bones
sudo -u postgres psql -c "CREATE DATABASE beara_bones OWNER beara_bones ENCODING 'UTF8' LC_COLLATE 'en_US.UTF-8' LC_CTYPE 'en_US.UTF-8' TEMPLATE template0"
```

To run `psql` as the deploy user without typing the password each time, keep it in `~/.pgpass`. The file must be private, or `psql` ignores it:

Put one line in it, in the format `host:port:database:user:password`, with the role's real password in place of `<password>`:

```
127.0.0.1:5432:beara_bones:beara_bones:<password>
```

```bash
install -m 600 /dev/null ~/.pgpass
nano ~/.pgpass
psql -h 127.0.0.1 -U beara_bones beara_bones -c 'SELECT version()'
```

The last command must print `PostgreSQL 17`.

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
DB_PORT=5432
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

The app needs two buckets: `football` for raw API pulls and team crests, and `learning` for vault uploads. Both names can be changed with `S3_FOOTBALL_BUCKET` and `S3_LEARNING_BUCKET`. The code talks to the store with the `minio` SDK as a plain S3 client, so any S3 server works.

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
After=network.target postgresql.service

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

The site needs the database up first, which is why `postgresql.service` is in `After=`. If the object store runs on the same machine, add its unit to `After=` too (for example `garage.service`).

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
After=network.target postgresql.service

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

### Nightly refresh

A systemd timer refreshes the football data once a night, at 23:45 Spain time, late enough for the day's results. It runs `run_football_pipeline --scheduled`, which also checks that the newest passed pull is under 36 hours old (dbt source freshness) and reports the run to an Uptime Kuma push monitor. Only this scheduled run reports to Kuma, so a manual refresh from the admin can't keep the monitor green while the timer is broken.

`/etc/systemd/system/beara-refresh.service`:

```ini
[Unit]
Description=beara_bones nightly football refresh
After=network-online.target postgresql.service
Wants=network-online.target

[Service]
Type=oneshot
User=deploy
WorkingDirectory=/srv/beara_bones/beara_bones
Environment=DJANGO_SETTINGS_MODULE=beara_bones.settings.prod
ExecStart=/srv/beara_bones/.venv/bin/python manage.py run_football_pipeline --source timer --scheduled
TimeoutStartSec=2h
```

`/etc/systemd/system/beara-refresh.timer`:

```ini
[Unit]
Description=Nightly football refresh at 23:45 Spain time

[Timer]
OnCalendar=*-*-* 23:45:00 Europe/Madrid
Persistent=true

[Install]
WantedBy=timers.target
```

`Persistent=true` runs a missed refresh at the next boot. A oneshot service has no time limit by default, so `TimeoutStartSec=2h` stops a hung run (a nightly run of the current season takes minutes). The stopped run sends Kuma nothing, so the monitor alerts when its 26 hours pass. The pipeline lock is released when the process ends, and the next run marks the stopped run's league-seasons as failed. Enable the timer, not the service:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now beara-refresh.timer
systemctl list-timers beara-refresh.timer   # shows the next run
sudo systemctl start beara-refresh.service  # optional: one run now, to test it
journalctl -u beara-refresh -n 50           # the run's output, ending with the summary line
```

The summary line ends with the freshness result, for example `; freshness ok (newest passed pull 2h old)`. A stale result also sends a Telegram alert (see [Alerts](#alerts)). Runs are recorded with source `timer` on the pipeline runs page.

**Uptime Kuma push monitor.** In Kuma, add a monitor of type **Push**, set the heartbeat interval to 93600 seconds (26 hours, so a run that's a little late doesn't page you) and retries to 0, and copy its push URL into `.env` as `UPTIME_KUMA_PUSH_URL`. Paste it with or without the `?status=up&msg=OK&ping=` Kuma shows: the query is replaced. Each scheduled run pushes `up` with its summary line, or `down` with the reason as soon as it fails (a failed league-season, a failed publish, another run holding the lock). If no push arrives for 26 hours, Kuma alerts, which is how a dead timer or a powered-off Pi shows up. Without the setting, the result is only logged. The URL holds the monitor's token, so the app never logs it.

### Off-site backups and the restore test

`make deploy` and `make backup-db` keep gzipped dumps in `backups/`, on the same disk as the database and the object store. Two more timers get copies off the Pi and prove they restore:

- **Nightly, 04:30:** `offsite_backup` makes a fresh dump, then copies `backups/*.sql.gz` and both buckets (`learning`, the vault uploads; `football`, the raw pulls and crests) to an rclone remote. It only copies, never syncs, so a bucket emptied by mistake can't empty its backup. A file that changed is kept, before being replaced, under `replaced/<UTC time>/`. Dumps and replaced files older than 90 days are pruned off-site.
- **Monthly:** `restore_test` fetches the newest off-site dump, loads it with `psql` into a scratch database, checks that every table is there with users and a publish in it, and empties the scratch database again. It fails if the newest dump is over 36 hours old, which also catches a nightly copy that has quietly stopped.

Both send a Telegram alert when they fail and report to their own Uptime Kuma push monitor.

**1. The destination.** Install rclone (`sudo apt install rclone`) and, as the deploy user, run `rclone config` to add a remote for the off-site storage: Backblaze B2, Cloudflare R2, or SFTP to another machine all work. Then add a second remote of type **crypt** that wraps a folder on the first, so everything is encrypted before it leaves the Pi. Keep the crypt passwords somewhere other than the Pi (a password manager): without them the backup can't be read. Name the crypt remote, for example, `offsite`, and check it:

```bash
rclone mkdir offsite:beara && rclone lsd offsite:
```

Put `BACKUP_REMOTE=offsite:beara` in `.env`. The object store needs no rclone configuration: the job passes the `S3_*` settings to rclone through its environment.

**2. The scratch database**, created once and owned by the app's database user (the restore test empties it before and after each run):

```bash
sudo -u postgres createdb -O beara beara_restore_test
```

**3. The timers.** `/etc/systemd/system/beara-offsite-backup.service`:

```ini
[Unit]
Description=beara_bones off-site backup
After=network-online.target postgresql.service
Wants=network-online.target

[Service]
Type=oneshot
User=deploy
WorkingDirectory=/srv/beara_bones/beara_bones
Environment=DJANGO_SETTINGS_MODULE=beara_bones.settings.prod
ExecStart=/srv/beara_bones/.venv/bin/python manage.py offsite_backup
TimeoutStartSec=6h
```

`/etc/systemd/system/beara-offsite-backup.timer`:

```ini
[Unit]
Description=Nightly off-site backup at 04:30 Spain time

[Timer]
OnCalendar=*-*-* 04:30:00 Europe/Madrid
Persistent=true

[Install]
WantedBy=timers.target
```

`/etc/systemd/system/beara-restore-test.service` is the same as the backup service with `Description=beara_bones restore test`, `ExecStart=/srv/beara_bones/.venv/bin/python manage.py restore_test` and `TimeoutStartSec=2h`. `/etc/systemd/system/beara-restore-test.timer`:

```ini
[Unit]
Description=Monthly restore test, the 2nd at 06:00 Spain time

[Timer]
OnCalendar=*-*-02 06:00:00 Europe/Madrid
Persistent=true

[Install]
WantedBy=timers.target
```

The first upload of the buckets can take hours, hence the backup's 6-hour limit; later runs copy only what's new. Enable both timers and run each once by hand:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now beara-offsite-backup.timer beara-restore-test.timer
sudo systemctl start beara-offsite-backup.service && journalctl -u beara-offsite-backup -n 20
sudo systemctl start beara-restore-test.service && journalctl -u beara-restore-test -n 20
```

Good is a last line like `Copied the dumps and the learning and football buckets to offsite:beara`, then `Restored beara-20261222T033000Z.sql.gz (2h old): 31 tables, 3 users, 57 publishes`. `make offsite-backup` and `make restore-test` run the same commands.

**4. Kuma.** Add two push monitors, as for the nightly refresh: one for the backup (interval 93600 seconds, 26 hours) with its URL in `.env` as `BACKUP_PUSH_URL`, and one for the restore test (interval 2764800 seconds, 32 days) as `RESTORE_TEST_PUSH_URL`. Retries 0 for both.

**Restoring from off-site** after losing the Pi: install rclone and paste the saved remote configuration (`rclone config file` shows where it lives), then `rclone copy offsite:beara/db backups/` for the dumps and `rclone copy offsite:beara/learning <dir>` for the vault files (upload those back into a new `learning` bucket with `rclone copy <dir> <store-remote>:learning`). Restore the newest dump as in [Operations](#operations).

## 5. NGINX

A complete site configuration, `/etc/nginx/sites-available/beara_bones`. It does five things:

- **TLS:** terminates HTTPS and redirects plain HTTP to it.
- **Static files:** serves `/static/` straight from disk. These are the hashed, pre-compressed files that `collectstatic` writes.
- **Compression:** compresses pages and JSON on the fly.
- **Security headers:** it's the only place they're set. Django sends some of the same headers, and the `proxy_hide_header` lines drop Django's copies so each is sent once.
- **Rate limits:** each address may try the two login pages 10 times a minute and fetch crests 20 times a second (with bursts), answering `429` beyond that. Django adds its own lockout on top (see Notes).

```nginx
# Rate-limit zones (this file is included inside NGINX's http block, where they must live).
limit_req_zone $binary_remote_addr zone=login:10m rate=10r/m;
limit_req_zone $binary_remote_addr zone=crests:10m rate=20r/s;
limit_req_status 429;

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

    # The login pages: a few tries a minute per address, after a burst of 5.
    location ~ ^/(learning|admin)/login/$ {
        limit_req zone=login burst=5 nodelay;
        proxy_pass http://127.0.0.1:8001;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_hide_header Strict-Transport-Security;
        proxy_hide_header X-Content-Type-Options;
        proxy_hide_header X-Frame-Options;
    }

    # Crests: a page shows a few dozen at once, so allow a burst of 100.
    location /data/crest/ {
        limit_req zone=crests burst=100 nodelay;
        proxy_pass http://127.0.0.1:8001;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_hide_header Strict-Transport-Security;
        proxy_hide_header X-Content-Type-Options;
        proxy_hide_header X-Frame-Options;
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
- **`X-Real-IP`** is required too: the production settings read the client's address from it for the login lockout (`TRUST_X_REAL_IP`). That is safe because NGINX overwrites it on every request and the app server listens only on `127.0.0.1` (or a local socket).
- **Login lockout:** besides the rate limit, Django (django-axes) locks a username out for 15 minutes after five wrong passwords from one address, on both login pages. A success clears the count. To lift a lockout early: `uv run --no-dev python manage.py axes_reset_username <username>` (or `axes_reset` for all), from `beara_bones/` with the production settings.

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
2. Run `cd beara_bones && uv run --no-dev python manage.py rebuild_football_from_storage --check-only`. Every league-season with a passed pull must pass; a run that prints "No League or Season" checked nothing. If real history fails a check, change the rule in a follow-up commit, with the failing data in view (for example, exclude awarded matches, AWD and WO, from a score rule). There is no allowlist: a rule that real data breaks is the wrong rule.
3. Set `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` in `.env` (see Alerts), and restart the worker.
4. Trigger one refresh from the admin, and confirm it succeeds and the site is unchanged.

## Raw layer

Every API pull is saved once, under its own prefix in the `football` bucket:

```
raw/api_football/fixtures/league=<L>/season=<S>/pulled_at=<YYYYMMDDTHHMMSSZ>/
    page-001.json, page-002.json, ...   the API pages, exactly as received
    _manifest.json                      written when the pull is complete
    _outcome.json                       passed or failed, written after the gates
```

A key is never written twice. dlt loads each pull into the DuckDB warehouse (`data/football/football.duckdb`, with dlt's state in `data/football/dlt/`), which `rebuild_football_from_storage` can rebuild from the pulls if the file is lost.

**Retention.** `make prune-raw` deletes whole pulls older than `FOOTBALL_RAW_RETENTION_DAYS` (default 90), and always keeps the newest passed pull of every league-season. `make prune-raw DRY_RUN=1` counts what it would delete (`-v 2` on `manage.py prune_raw` lists each pull). `run_football_pipeline` runs retention at the end of every run that is not check-only; a prune failure is logged and alerted but does not fail the run.

### Rolling out the raw layer (Project C)

On the Pi (`deploy@example.com`, repo `/srv/beara_bones`):

```bash
cd /srv/beara_bones && git pull && make deploy
cd beara_bones
uv run --no-dev python manage.py import_legacy_raw
uv run --no-dev python manage.py rebuild_football_from_storage --check-only   # summary: 0 differ, 0 failed (empty is fine)
uv run --no-dev python manage.py rebuild_football_from_storage
cd .. && make prune-raw DRY_RUN=1                                     # expect nothing to delete
```

Then trigger one refresh from the admin. A new pull with a `passed` outcome appears, and the site is unchanged.

Each command ends with a one-line summary and prints detail only for problems; add `-v 2` for every line. `import_legacy_raw` leaves the old objects alone. The old `raw/league_*_season_*.json`, `raw/_pending/` and `processed/` objects stay in the bucket, and removing them is a later decision. Remove `FOOTBALL_INGEST_SOURCE` from `.env` if it is set; nothing reads it now.

## Marts and publishing

dbt builds the football facts as marts on top of the warehouse's `fixtures_current` (`data_modelling/models/marts/`). `football/serving.py` publishes the 12 contracted marts into Postgres `serving.*`: it copies each into `serving.<table>_next`, then swaps all of them in one transaction and adds a row to `serving.publish_log`. A reader sees the whole old set or the whole new set, and a failed publish leaves the old tables serving and sends one alert. The pipeline owns the `serving` schema; no Django migration touches it.

- **Publish:** `run_football_pipeline` and `rebuild_football_from_storage` publish once, at the end of any run that loaded something. `cd beara_bones && uv run --no-dev python manage.py publish_marts` (or `make publish-marts`) rebuilds the marts and publishes on demand. Good: `published 12 tables, N rows in Xs (dbt Ys, copy Zs)`, with X under 90; Y is building and testing the marts, Z is the copy and swap (both are in `publish_log`). A run's publish is logged with the run's batch id as its `run_id`, the `batch_id` its pipeline runs share (each run also keeps its pull id, rows, step timings and gate failures), so `SELECT * FROM data_pipelinerun WHERE batch_id = '<run_id>'` lists the runs behind a publish; `publish_marts` on its own logs a fresh id. At the end of a run, a good publish is part of the run's summary line (`… 0 failed; published 12 tables, …`); a failed one prints `not published: N failure(s): <first failure>` on a line of its own.
- **What reads them:** the football page, its JSON endpoints, the landing page's teaser and the read-only Fixture admin (on `serving.fct_matches`). Part 2 dropped `data_fixture`; a passed pull reaches the site at the publish that ends its run. The parity check that proved the marts against the old code (part 1) was removed with the old logic.

### Rolling out the marts (Project D, part 2)

Part 1 added the marts and proved them against the old code with a parity check; that check and Node are gone. Part 2 switches the site to `serving.*`, drops the old table and deletes the old Python and JavaScript football logic. Migration 0009 drops `data_fixture` and two old views (`data_fixture_result`, `data_team_game`); the backup `make deploy` takes first is the way back. The order below (pull, install, publish with the new code, then deploy) fills the new `serving.fct_matches` before the migration runs, so the Fixture admin never meets the part 1 table. One short gap remains: the few seconds inside `make deploy` between `migrate` (which drops `data_fixture`) and the service restart, while the old processes still run, when a page or the Fixture admin can error. Don't start an admin refresh until `make deploy` has finished.

Run the block one line at a time and check each line's "good" before the next. The `# STOP` line is the rule for the publish: don't deploy past a bad one.

```bash
ssh deploy@example.com                                               # good: a shell prompt on the Pi
cd /srv/beara_bones && git pull                                      # good: fast-forwards to the part 2 commit with no conflicts; the new code is on disk, nothing running uses it yet
uv sync --locked --no-dev                                            # good: ends without an error; the lockfile matches pyproject.toml, so the publish below runs the new code
cd beara_bones && uv run --no-dev python manage.py publish_marts     # good: "published 12 tables, N rows in Xs (dbt Ys, copy Zs)", N about 427,453 (part 1's count; a little more if new games were pulled since), X under 90: serving.* is complete before anything reads it
# STOP: if that printed "not published: ...", said another run holds the lock ("Another pipeline run is in progress"), or X is 90 or more, paste that line and don't run make deploy
cd .. && make deploy                                                 # good: ends without an error: check --deploy passes, backup taken, migrate applies 0009 (data_fixture dropped), services restarted
# now trigger one refresh from the admin and wait for it to finish (a few minutes), then:
journalctl -u beara-worker --since "30 min ago" --no-pager | grep -E "published 12 tables|not published"   # good: one "... 0 failed; published 12 tables, N rows in Xs (dbt Ys, copy Zs)" line, N about 427,453 or a little more: a passed pull reached the site through the publish
```

If the last line prints `not published: ...` or nothing at all, paste the output of `journalctl -u beara-worker -n 30 --no-pager`. Then open `/data` and the landing page: good is that they look exactly as before.

## Operations

- **League calendars (once, after the deploy that adds them):** every league starts on August–May. In the admin, under Data → Leagues, set the League of Ireland's calendar to **Calendar year** and save. Refreshes fetch the same season as before; its labels change from `2026/27` to `2026`.
- **Rolling seasons over:** in the admin, under Data → Seasons, add the new season if it isn't listed yet, then select it and run **Make current for August–May leagues** each summer once its fixtures are published, and **Make current for calendar-year leagues** each winter (the League of Ireland). Until then the nightly refresh keeps fetching the old season. The staff header on the football page shows what a refresh fetches, e.g. `· 2026/27 and 2026 only`.
- **Cache:** Django's file-based cache in `beara_bones/cache/` holds season data and service statuses, up to 1,000 entries for 10 minutes each. Crests have their own cache in `beara_bones/cache/crests/` (2,000 entries, a day each), so serving crests can't push the season data out; only teams in `serving.dim_team` get one, other ids get a 404. Deleting the folder is a safe way to clear both. The football JSON APIs send an `ETag` (the latest publish, the deployed commit and the query) and `Cache-Control: public, max-age=300`, so returning browsers get a `304`. The commit comes from `git rev-parse HEAD` in the checkout; set `RELEASE_ID` in `.env` if the site ever runs without one.
- **Logs:** `journalctl -u beara-web` and `journalctl -u beara-worker`. Server errors appear there with their tracebacks; `LOG_LEVEL` in `.env` (default `INFO`) sets how much else does.
- **Backups:** `make backup-db` writes `backups/<database>-<UTC time>.sql.gz`, readable only by the deploy user, and keeps the newest 10. `make deploy` makes one each time. The dump is plain SQL made by `pg_dump`. The password reaches it through a private temporary `PGPASSFILE`, so it never appears in the process list, and `backup_db` refuses to run if `pg_dump` is older than the server (an apt upgrade can leave the client behind; install `postgresql-client-17` to fix it). The dumps live on the same disk as the database; the nightly off-site copy and the monthly restore test (see [Off-site backups and the restore test](#off-site-backups-and-the-restore-test)) cover that.

  To restore one, stop the services and load it into an empty database. The dump has no `DROP` statements, so recreate the database first:

  ```bash
  sudo systemctl stop beara-web beara-worker
  sudo -u postgres dropdb beara_bones
  sudo -u postgres psql -c "CREATE DATABASE beara_bones OWNER beara_bones ENCODING 'UTF8' LC_COLLATE 'en_US.UTF-8' LC_CTYPE 'en_US.UTF-8' TEMPLATE template0"
  gunzip -c backups/<file>.sql.gz | psql -v ON_ERROR_STOP=1 -h 127.0.0.1 -U beara_bones beara_bones
  sudo systemctl start beara-web beara-worker
  ```

- **Uptime monitoring (optional):** point `UPTIME_KUMA_URL` and `UPTIME_KUMA_STATUS_SLUG` at a public [Uptime Kuma](https://github.com/louislam/uptime-kuma) status page, and the homepage shows a live status dot for each service on it.
- **Live vitals (optional):** with [Netdata](https://www.netdata.cloud) running on the same machine, set `NETDATA_URL=http://127.0.0.1:19999` and the About page shows CPU, temperature, memory, uptime, disk and network figures, refreshed every 30 seconds. The app reads Netdata server-side and caches it for 15 seconds, so Netdata doesn't need to be reachable from outside.
- **CSP problems after a deploy:** set `CSP_REPORT_ONLY=true` to log violations in the browser console without blocking anything, while you find the cause.

## Moving from MariaDB to Postgres (one-time)

This is the cutover for the live site, done once. The data moves with Django's `dumpdata` and `loaddata`, so it carries over whatever the database engine. The site is down from step 2 to step 8; the target is a few minutes, with no maintenance page. Measured in rehearsal: ___

Before you start:

- Do the [rehearsal](#rehearse-it-locally-first) first, and the pre-checks below on the Pi.
- Do not run `make deploy` for the cutover, and do not `git pull` before step 5. The Pi must stay on the code that still talks to MariaDB (the commit before the Postgres change) until then, because steps 3 and 4 run on that code. Note the commit now: `git -C /srv/beara_bones rev-parse HEAD`.
- Do step 1 and the pre-checks in advance. Neither changes the live site.
- On the Pi, check that the old code has no unapplied migrations. It must print `migrations up to date`. If it fails, apply the pending migrations ahead of the cutover window, on the old code (the commit you noted), then run the check again. Do this a day or so before, not during the downtime. Do not `git pull` to do it; if the fix needs newer old-code commits, deploy them with `make deploy` while still on the MariaDB code, and note the new commit afterwards:

  ```bash
  cd /srv/beara_bones/beara_bones
  uv run --no-dev python manage.py migrate --check && echo "migrations up to date"
  ```

### Pre-checks: names that differ only by case

MariaDB compared names without regard to case, so it did not keep two usernames or two folder names apart that Postgres now does. The new code refuses them, and `loaddata` would fail on one. Run both queries on MariaDB (they prompt for the password). Each must return no rows:

```bash
mariadb -h 127.0.0.1 -u beara_bones -p beara_bones -e "SELECT LOWER(username), COUNT(*) FROM auth_user GROUP BY LOWER(username) HAVING COUNT(*) > 1"
mariadb -h 127.0.0.1 -u beara_bones -p beara_bones -e "SELECT owner_id, parent_id, LOWER(name), COUNT(*) FROM learning_learningdirectory GROUP BY owner_id, parent_id, LOWER(name) HAVING COUNT(*) > 1"
```

Any row is a clash. Rename one of the pair on MariaDB (in the admin, or in the vault) and run the query again. The second query groups by owner and parent, so two folders with the same name under different parents are fine.

### Steps

Commands assume the repo is in `/srv/beara_bones`, the database is `beara_bones` and `.env` has `DJANGO_SETTINGS_MODULE=beara_bones.settings.prod`.

**1. Install and prepare Postgres 17.** Follow [Install Postgres](#install-postgres), up to and including the `psql ... SELECT version()` check. MariaDB keeps running on port 3306 beside it, and the site does not notice.

**2. Freeze writes.** Stop the web server first so nothing new can be queued, then wait for the task queue to empty and stop the worker. The check counts queued and running tasks; it must print 0:

```bash
sudo systemctl stop beara-web
cd /srv/beara_bones/beara_bones
uv run --no-dev python manage.py shell -v 0 -c "from django_tasks_db.models import DBTaskResult; print(DBTaskResult.objects.filter(status__in=['READY', 'RUNNING']).count())"
```

If it prints more than 0, a pipeline refresh is still running or waiting. Wait a minute and run it again until it prints 0. (The same table is `django_tasks_database_dbtaskresult`, if you prefer SQL.)

A crashed worker can leave a `RUNNING` row that never finishes, so the count never reaches 0. A real run takes minutes. If a task has been `RUNNING` for far longer than that (check `started_at` in the list below), and `journalctl -u beara-worker -n 30 --no-pager` shows no activity, it is stale. Stop the worker, list the row, note what it was, then delete it. Task rows are not copied to Postgres anyway, and the next pipeline run marks the stale `PipelineRun` as failed.

```bash
sudo systemctl stop beara-worker
uv run --no-dev python manage.py shell -v 0 -c "from django_tasks_db.models import DBTaskResult; print(list(DBTaskResult.objects.filter(status='RUNNING').values_list('id', 'task_path', 'started_at')))"
uv run --no-dev python manage.py shell -v 0 -c "from django_tasks_db.models import DBTaskResult; print(DBTaskResult.objects.filter(status='RUNNING').delete())"
```

Once the count is 0, stop the worker (if it is not stopped already):

```bash
sudo systemctl stop beara-worker
```

**3. Take a final MariaDB backup**, with the old code:

```bash
cd /srv/beara_bones
make backup-db
ls -l backups | tail -3
```

**4. Record MariaDB's counts and export the data.** Still on the old code and the MariaDB `.env`. Keep a copy of that `.env` first: the rollback needs it.

```bash
cd /srv/beara_bones
cp -p .env .env.mariadb
cd beara_bones
(
  umask 077
  uv run --no-dev python manage.py shell -v 0 -c "import json; from django.apps import apps; print(json.dumps({m._meta.label: m._default_manager.count() for m in apps.get_models(include_auto_created=True) if m._meta.managed and not m._meta.proxy}, sort_keys=True, indent=2))" > counts-mariadb.json
  uv run --no-dev python manage.py dumpdata --natural-foreign --exclude contenttypes --exclude auth.permission --exclude sessions --exclude django_tasks_database -o cutover.json
)
ls -l counts-mariadb.json cutover.json
```

`--natural-foreign` makes foreign keys to permissions and content types refer to them by name, since their ids differ between databases. There is no `--natural-primary`, on purpose: users and groups keep their ids, so admin log entries, `users/<id>/` upload paths and cached keys still point at the right rows.

The one-liner prints the same JSON as the new `db_counts` command, which the old code does not have. It includes the link tables of many-to-many fields, such as `auth.User_groups`. The `umask`, set in a subshell so it does not leak into later steps, keeps both files private: `cutover.json` holds password hashes. What the dump leaves out, and why:

- **Sessions:** everyone signs in again.
- **Content types and permissions:** `migrate` recreates them.
- **The task queue** (`django_tasks_database`): rows are transient, and the pipeline's own history is kept in `PipelineRun`, which is copied.
- **Fixtures** are copied with everything else, which keeps the downtime short.

**5. Switch.** Pull the new code, install it, point `.env` at Postgres and create the tables:

```bash
cd /srv/beara_bones
git pull
uv sync --locked --no-dev
nano .env
```

In `.env`, set `DB_HOST=127.0.0.1`, `DB_PORT=5432`, and the Postgres `DB_NAME`, `DB_USER` and `DB_PASSWORD` from the install step. Then:

```bash
cd /srv/beara_bones/beara_bones
uv run --no-dev python manage.py migrate
uv run --no-dev python manage.py collectstatic --noinput --clear
```

**6. Load.**

```bash
uv run --no-dev python manage.py loaddata cutover.json
```

It must end with `Installed N object(s) from 1 fixture(s)`. `loaddata` also resets Postgres's id sequences. Check that it did: this prints `sequences behind: none`. If it names a model, the next insert into that table would collide with an existing row, so do not go live. Stop and roll back.

```bash
uv run --no-dev python manage.py shell -v 0 <<'EOF'
from django.apps import apps
from django.db import connection
from django.db.models import Max

bad = []
with connection.cursor() as c:
    for m in apps.get_models(include_auto_created=True):
        pk = m._meta.pk
        if not m._meta.managed or m._meta.proxy or not pk.get_internal_type().endswith("AutoField"):
            continue
        c.execute("SELECT pg_get_serial_sequence(%s, %s)", [m._meta.db_table, pk.column])
        seq = c.fetchone()[0]
        top = m._default_manager.aggregate(top=Max("pk"))["top"] or 0
        c.execute(f"SELECT CASE WHEN is_called THEN last_value ELSE 0 END FROM {seq}")
        if c.fetchone()[0] < top:
            bad.append(m._meta.label)
print("sequences behind:", bad or "none")
EOF
```

**7. Verify.** Count the rows on Postgres and compare with step 4. The filter drops the labels that were not copied (content types, sessions, permissions and the task queue); it keeps `auth.Group_permissions`, `auth.User_groups` and `auth.User_user_permissions`. The diff must print nothing:

```bash
uv run --no-dev python manage.py db_counts > counts-postgres.json
FILTER='with_entries(select(((.key | test("^(contenttypes|sessions|django_tasks_database)\\.")) or .key == "auth.Permission") | not))'
diff <(jq -S "$FILTER" counts-mariadb.json) <(jq -S "$FILTER" counts-postgres.json) && echo "counts match"
```

`jq` is `sudo apt install jq`. Without it, compare the two files by eye, ignoring those labels. Then take the first Postgres backup, which proves the new `backup_db` works here:

```bash
cd /srv/beara_bones
make backup-db
ls -l backups | tail -2
```

**8. Point the systemd units at Postgres, start the services** and smoke-check. The installed units still say `After=network.target mariadb.service`. Change them, look at the diff, and reload systemd:

```bash
sudo sed -i 's/mariadb\.service/postgresql.service/' /etc/systemd/system/beara-web.service /etc/systemd/system/beara-worker.service
grep -n '^After=' /etc/systemd/system/beara-*.service
sudo systemctl daemon-reload
```

Both lines must now read `After=network.target postgresql.service`. (Only `After=` is used; the units have no `Wants=` or `Requires=`. If yours do, change them the same way.) Then start:

```bash
sudo systemctl start beara-worker beara-web
journalctl -u beara-web -u beara-worker -n 30 --no-pager
```

Then, in a browser:

- the home page loads;
- a football page shows fixtures;
- you can sign in (everyone has to, because sessions were dropped);
- a vault search for a word you know returns documents;
- the admin's pipeline page loads and shows the run history.

NGINX also needs to read the static files that `collectstatic` just wrote. This must print `readable`:

```bash
sudo -u www-data test -r /srv/beara_bones/beara_bones/static/home/css/site.css && echo readable
```

The downtime ends here. Delete the working files, which hold real data, once you are happy: `rm beara_bones/cutover.json beara_bones/counts-*.json`. Keep `.env.mariadb` and the MariaDB data until you have removed MariaDB (below).

**9. Rollback.** This covers the cutover window only: use it if anything in steps 5 to 8, including the smoke check, fails. MariaDB has not been touched since step 2, so going back loses nothing:

```bash
cd /srv/beara_bones
sudo systemctl stop beara-web beara-worker
cp -p .env.mariadb .env
sudo sed -i 's/postgresql\.service/mariadb.service/' /etc/systemd/system/beara-web.service /etc/systemd/system/beara-worker.service
sudo systemctl daemon-reload
git checkout main && git reset --hard <the commit you noted before you started>
uv sync --locked --no-dev
cd beara_bones
uv run --no-dev python manage.py collectstatic --noinput --clear
sudo systemctl start beara-worker beara-web
```

`git reset --hard` keeps the Pi on `main` at the old commit, instead of a detached HEAD that would make a later `git pull` or `make deploy` fail. The `collectstatic` rebuilds the old code's static files, as `make deploy` does.

**Before retrying after a rollback**, empty the Postgres database: it now holds migrated tables and perhaps part of the data. Drop it, create it again with the same command as in [Install Postgres](#install-postgres), and start again from step 2 (step 1 is already done; `createuser` would fail because the role exists):

```bash
sudo -u postgres dropdb beara_bones
sudo -u postgres psql -c "CREATE DATABASE beara_bones OWNER beara_bones ENCODING 'UTF8' LC_COLLATE 'en_US.UTF-8' LC_CTYPE 'en_US.UTF-8' TEMPLATE template0"
```

Once the site is live on Postgres and taking writes, MariaDB is stale, and going back would lose those writes. After go-live, fix forward, or restore a Postgres backup (see Backups under Operations). Do not roll back to MariaDB.

**10. Later, as a separate decision:** [remove MariaDB](#removing-mariadb-later).

### Rehearse it locally first

Run steps 4 to 7 on your laptop against a copy of the real data. The data stays on the laptop: `cutover.json` and `counts-*.json` are git-ignored, and nothing from the Pi is ever committed.

1. Find the commit the Pi is running, and copy the newest backup down (the Pi's backups are MariaDB dumps until the cutover, so any `make backup-db` before it will do):

   ```bash
   ssh deploy@example.com 'git -C /srv/beara_bones rev-parse HEAD'    # note this SHA
   mkdir -p ~/rehearsal && cd ~/rehearsal
   scp deploy@example.com:/srv/beara_bones/backups/$(ssh deploy@example.com 'ls -t /srv/beara_bones/backups | head -1') .
   ls -l
   ```

2. Start a throwaway MariaDB 10.11 on a free port (3307 here). The password goes in a private env file, so it is on no command line:

   ```bash
   cd ~/rehearsal
   (umask 077; PW=$(openssl rand -hex 12); printf 'MARIADB_ROOT_PASSWORD=%s\nMARIADB_DATABASE=beara_bones\nMARIADB_USER=beara_bones\nMARIADB_PASSWORD=%s\n' "$PW" "$PW" > mariadb.env)
   docker run -d --name beara-mariadb-rehearsal -p 127.0.0.1:3307:3306 --env-file mariadb.env mariadb:10.11
   until docker exec beara-mariadb-rehearsal sh -c 'MYSQL_PWD="$MARIADB_ROOT_PASSWORD" mariadb -u root -e "SELECT 1"' >/dev/null 2>&1; do sleep 2; done
   ```

3. Load the dump into it:

   ```bash
   gunzip -c beara_bones-*.sql.gz | docker exec -i beara-mariadb-rehearsal sh -c 'MYSQL_PWD="$MARIADB_ROOT_PASSWORD" exec mariadb -u root beara_bones'
   ```

   Run the two [pre-check](#pre-checks-names-that-differ-only-by-case) queries here too. Open a prompt with `docker exec -it beara-mariadb-rehearsal sh -c 'MYSQL_PWD="$MARIADB_ROOT_PASSWORD" exec mariadb -u root beara_bones'` and paste each query.

4. Check out the commit the Pi runs (the SHA you noted) as a second working tree, and run step 4 there against the container. The settings read `.env` without overriding variables you export, so export the connection:

   ```bash
   cd <your clone of beara_bones>
   git worktree add ../beara-old <the SHA from the Pi>
   cd ../beara-old
   uv sync --locked
   cd beara_bones
   export DJANGO_SETTINGS_MODULE=beara_bones.settings.prod DJANGO_SECRET_KEY=rehearsal-only ALLOWED_HOSTS=localhost
   export DB_NAME=beara_bones DB_USER=beara_bones DB_PASSWORD="$(sed -n 's/^MARIADB_PASSWORD=//p' ~/rehearsal/mariadb.env)" DB_HOST=127.0.0.1 DB_PORT=3307
   ```

   Then run the two commands from step 4 (the count one-liner and `dumpdata`), in this directory. When they are done, `unset DJANGO_SETTINGS_MODULE DJANGO_SECRET_KEY ALLOWED_HOSTS DB_NAME DB_USER DB_PASSWORD DB_HOST DB_PORT`, so nothing leaks into the next step.

5. On this branch, start from an empty local Postgres, then run `migrate`, `loaddata`, the sequence check and the counts diff, as steps 5 to 7. Copy `cutover.json` and `counts-mariadb.json` from the old tree into `beara_bones/` of this branch first.

   ```bash
   docker compose down -v    # deletes the local Postgres data volume, so any local dev data is lost
   make db-up                # set DB_PORT first if 5432 is taken
   ```

   Time steps 4 to 8 and write the result into "Measured in rehearsal" above.

6. Restore a backup as the app role, not as a superuser. The compose `beara` role is a superuser, which hides permission errors, so make a plain role and a database it owns, and restore a dump made by that role. `psql -v ON_ERROR_STOP=1` must finish with no error. (Local `pg_dump` must be Postgres 17 for `make backup-db`; `docker exec` into the container is the alternative shown.)

   ```bash
   docker compose exec -T db psql -U beara -c "CREATE ROLE rehearsal_app LOGIN PASSWORD 'rehearsal_app'"  # pragma: allowlist secret
   docker compose exec -T db psql -U beara -c "CREATE DATABASE rehearsal_src OWNER rehearsal_app ENCODING 'UTF8' LC_COLLATE 'en_US.UTF-8' LC_CTYPE 'en_US.UTF-8' TEMPLATE template0"
   docker compose exec -T db psql -U beara -c "CREATE DATABASE rehearsal_dst OWNER rehearsal_app ENCODING 'UTF8' LC_COLLATE 'en_US.UTF-8' LC_CTYPE 'en_US.UTF-8' TEMPLATE template0"
   cd beara_bones
   DB_NAME=rehearsal_src DB_USER=rehearsal_app DB_PASSWORD=rehearsal_app uv run python manage.py migrate  # pragma: allowlist secret
   docker compose exec -T -e PGPASSWORD=rehearsal_app db pg_dump -h 127.0.0.1 -U rehearsal_app rehearsal_src | gzip > ../rehearsal.sql.gz  # pragma: allowlist secret
   gunzip -c ../rehearsal.sql.gz | docker compose exec -T -e PGPASSWORD=rehearsal_app db psql -v ON_ERROR_STOP=1 -q -h 127.0.0.1 -U rehearsal_app rehearsal_dst >/dev/null  # pragma: allowlist secret
   echo "restore exit: $?"
   ```

   Drop the scratch databases and role afterwards: `docker compose exec -T db psql -U beara -c "DROP DATABASE rehearsal_src" -c "DROP DATABASE rehearsal_dst" -c "DROP ROLE rehearsal_app"`, and `rm ../rehearsal.sql.gz`.

7. Clean up:

   ```bash
   docker rm -f beara-mariadb-rehearsal
   git worktree remove ../beara-old
   rm -f ~/rehearsal/mariadb.env cutover.json counts-*.json
   ```

### Removing MariaDB (later)

Do this only after the site has run on Postgres for long enough that you will never want the rollback, and at least one Postgres backup has been copied off the Pi.

1. Take a last MariaDB dump and keep it somewhere off the Pi:

   ```bash
   (umask 077; sudo mariadb-dump --all-databases | gzip > ~/mariadb-final-$(date +%F).sql.gz)
   ```

2. If you want the leftover Nextcloud database and its users gone, drop them before the purge (list them first with `SHOW DATABASES;` and `SELECT user, host FROM mysql.user;`; the names below are examples):

   ```bash
   sudo mariadb -e "DROP DATABASE nextcloud; DROP USER 'nextcloud'@'localhost'; FLUSH PRIVILEGES"
   ```

3. Remove MariaDB, and the cutover leftovers:

   ```bash
   sudo systemctl disable --now mariadb
   sudo apt purge mariadb-server mariadb-client
   sudo apt autoremove
   rm /srv/beara_bones/.env.mariadb
   ```

   `apt purge` may leave the data directory `/var/lib/mysql` behind. Delete it only once you are sure the final dump is safe.

4. If you opened port 3306 in the firewall, close it (`sudo ufw status`, then `sudo ufw delete allow 3306`). Check that nothing listens on it any more; this must print nothing:

   ```bash
   sudo ss -tlnp | grep 3306
   ```
