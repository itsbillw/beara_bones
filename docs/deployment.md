# Deployment

**Is the site down, or did the Pi send you here?** Go to [When the site is down](#when-the-site-is-down).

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
make web-env
cp .env.example .env
```

`UV_NO_DEV=1` keeps the development tools (pytest, Playwright, mypy...) off the server: without it, every `uv run` installs them again. The `make` targets that run on the server pass `--no-dev` themselves.

There are two environments ([ADR-0020](adr/0020-web-service-without-the-pipeline.md)). `.venv` has everything the site and the pipeline need; the worker, the timers and every command use it. `make web-env` makes `.venv-web`, which leaves out dbt, Soda, dlt and DuckDB; only the web service uses it.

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
ExecStart=/srv/beara_bones/.venv-web/bin/granian \
    --interface wsgi --workers 2 --blocking-threads 4 --respawn-failed-workers \
    --host 127.0.0.1 --port 8001 \
    beara_bones.wsgi:application
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

The site needs the database up first, which is why `postgresql.service` is in `After=`. If the object store runs on the same machine, add its unit to `After=` too (for example `garage.service`).

Two workers with four threads each is plenty for a small site on four cores. `make serve-granian` runs the same server locally with development settings.

If you change `--blocking-threads`, keep `AT_ONCE` in `beara_bones/home/file_store.py` at about half of it. That is how many threads of each worker may be at the object store at once, so the store itself can't hold them all. A request that waits for its turn holds a thread too, so that wait has limits of its own ([ADR-0026](adr/0026-the-site-gives-up-on-the-file-store.md)).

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

Set `TASK_WORKER=true` in `.env` so the site queues jobs. Without it, the refresh buttons start a detached subprocess instead, with the Python in `.venv`. `manage.py prune_db_task_results` clears old results.

Enable both services:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now beara-web beara-worker
```

### Nightly refresh

The football data is refreshed once a night, at 23:45 Spain time, late enough for the day's results. Set up the systemd timer below first. [Dagster](#dagster) can then take over from it: it runs the same refresh and shows every run on a page.

The timer runs `run_football_pipeline --scheduled`, which also checks that the newest passed pull is under 36 hours old (dbt source freshness) and reports the run to an Uptime Kuma push monitor. Only the scheduled run reports to Kuma, so a manual refresh from the admin can't keep the monitor green while the timer, or Dagster, is broken.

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

### Dagster

Dagster can run the nightly refresh instead of the timer ([ADR-0024](adr/0024-dagster-runs-the-refresh.md)). The steps, the checks, the Telegram messages and the Uptime Kuma push are the same. Its page shows the path from the downloads to the site, every table with the results of its tests, and every run, those started in the admin included. It uses about 500 MB of memory all day.

To switch over, as the user who runs the pipeline:

```bash
cd /srv/beara_bones && bash scripts/dagster.sh on
```

It asks for your sudo password, then:

1. checks that no refresh is running and that ports 3070 and 3071 are free;
2. installs and starts three services from `deploy/dagster/`: `beara-dagster-code` (the pipeline's code), `beara-dagster-daemon` (the scheduler) and `beara-dagster-web` (the page). `beara-dagster.target` starts, stops and restarts them as one. It also lets your user restart that target without a password, in `/etc/sudoers.d/zz-beara-dagster`, so that deploys can;
3. does one real refresh through Dagster, and prints how long it took and how much memory was left;
4. sets `DAGSTER_HOME` in `.env`, restarts the worker so that it reads it, and turns `beara-refresh.timer` off.

If anything goes wrong before the end, or less than 1 GB of memory was left, it puts everything back and the timer carries on. It ends by saying which of the two runs the refresh. To go back later:

```bash
cd /srv/beara_bones && bash scripts/dagster.sh off
```

This stops a refresh that Dagster is in the middle of. The timer then usually starts one at once, to make up for the nights it was off.

The page is at `http://<the server's address>:3070`. It has no login, so it is view-only and answers only private addresses, such as your home network's.

**Opening the page from elsewhere.** With SSH, nothing needs setting up. Run this on your own computer, then open http://localhost:3070:

```bash
ssh -N -L 3070:127.0.0.1:3070 deploy@example.com
```

For an address of its own, put it behind NGINX with a password. Don't forward port 3070 on the router, or proxy to it without a password: the page has no login of its own.

1. Add a DNS record for the subdomain, and get it a certificate: `sudo certbot certonly --nginx -d dagster.example.com`. To put it on a certificate you already have, name that with `--cert-name` and list **every** name on it with `-d`, the new one too: a name left out is dropped. The two `ssl_certificate` lines below then need that certificate's name instead of `dagster.example.com`.
2. Make the login: `sudo htpasswd -c /etc/nginx/.htpasswd-dagster <name>` (in Debian's `apache2-utils`). `-c` starts a new file, so leave it out to add a second person. Use a long password, as nothing limits the guesses.
3. Write `/etc/nginx/sites-available/dagster`:

   ```nginx
   # Upgrade header for Dagster's live updates (WebSocket)
   map $http_upgrade $dagster_connection {
       default upgrade;
       ''      close;
   }

   # Who needs no password: home, and a browser that has logged in, which gets a cookie for 30 days.
   # Some browsers don't send the password with live updates, but all of them send the cookie.
   geo $dagster_home {
       default         0;
       192.168.1.0/24  1;   # the home network
   }
   map "$dagster_home:$cookie_dagster_login" $dagster_realm {
       default        "Dagster";
       "~^1:"         off;
       "~^0:CHANGE_ME$" off;
   }
   map $dagster_realm $dagster_cookie {
       default  "dagster_login=CHANGE_ME; Path=/; Max-Age=2592000; Secure; HttpOnly; SameSite=Lax";
       off      "";
   }

   server {
       listen 80;
       server_name dagster.example.com;
       return 301 https://$host$request_uri;
   }

   server {
       listen 443 ssl http2;
       server_name dagster.example.com;

       ssl_certificate     /etc/letsencrypt/live/dagster.example.com/fullchain.pem;
       ssl_certificate_key /etc/letsencrypt/live/dagster.example.com/privkey.pem;
       include /etc/letsencrypt/options-ssl-nginx.conf;
       ssl_dhparam /etc/letsencrypt/ssl-dhparams.pem;

       server_tokens off;
       add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
       add_header X-Content-Type-Options "nosniff" always;
       add_header X-Frame-Options "SAMEORIGIN" always;
       add_header Set-Cookie $dagster_cookie;   # not "always": a refused login must not get it

       location / {
           auth_basic           $dagster_realm;
           auth_basic_user_file /etc/nginx/.htpasswd-dagster;

           proxy_pass http://127.0.0.1:3070;
           proxy_http_version 1.1;
           proxy_set_header Host $host;
           proxy_set_header Authorization "";
           proxy_set_header Upgrade $http_upgrade;
           proxy_set_header Connection $dagster_connection;

           # Live updates: don't buffer, allow long-lived connections
           proxy_buffering off;
           proxy_read_timeout 300s;
           proxy_send_timeout 300s;
       }
   }
   ```

4. Put in your own home network, or take that line out to ask for the password there too. If home is still asked, the router is sending its devices round by your public address: add a line for that too, and change it when your provider does. Then replace `CHANGE_ME` with a random secret, which must be letters and digits only, and keep the file to root, as anyone with the secret can see the page:

   ```bash
   sudo chmod 600 /etc/nginx/sites-available/dagster
   sudo sed -i "s/CHANGE_ME/$(openssl rand -hex 32)/" /etc/nginx/sites-available/dagster
   ```

5. Check that the secret is in, then turn it on. The first command must print nothing:

   ```bash
   sudo grep CHANGE_ME /etc/nginx/sites-available/dagster
   sudo ln -s /etc/nginx/sites-available/dagster /etc/nginx/sites-enabled/
   sudo nginx -t && sudo systemctl reload nginx
   ```

   If the test fails, fix the file, or take it out with `sudo rm /etc/nginx/sites-enabled/dagster`. Don't leave it: the other sites carry on for now, but NGINX won't start again after a reboot.

From outside, a private window must ask for the password once, and not again. If it never asks, the router makes visitors look as if they were at home: take the home network's line out. A new password doesn't log out a browser that has the cookie. To do that, put a new secret in both places and reload NGINX.

**Looking after it:**

```bash
systemctl list-units 'beara-dagster*'              # the target and its three services
sudo journalctl -u beara-dagster-code -n 50        # the last refresh's output
```

A night missed while the server was off is made up for when it starts, and a refresh that takes longer than two hours is stopped. The history is in `data/dagster`, which backups leave out: losing it loses only the record of past runs. Runs are kept for a year. After a change to a file in `deploy/dagster/`, run `bash scripts/dagster.sh on` again to install it.

### Off-site backups and the restore test

`make deploy` and `make backup-db` keep gzipped dumps in `backups/`, on the same disk as the database and the object store. Two more timers get copies off the Pi and prove they restore:

- **Nightly, 04:30:** `offsite_backup` makes a fresh dump, then copies `backups/*.sql.gz` and both buckets (`learning`, the vault uploads; `football`, the raw pulls and crests) to an rclone remote. It only copies, never syncs, so a bucket emptied by mistake can't empty its backup. A file that changed is kept, before being replaced, under `replaced/<UTC time>/`. Off-site dumps older than 90 days are pruned, and so are files replaced more than 90 days ago.
- **Twice a month:** `restore_test` fetches the newest off-site dump, loads it with `psql` into a scratch database, checks that every table is there with users and a publish in it, and empties the scratch database again. It fails if the newest dump is over 36 hours old, which also catches a nightly copy that has quietly stopped.

Both send a Telegram alert when they fail and report to their own Uptime Kuma push monitor.

**1. The destination.** Install rclone (`sudo apt install rclone`) and, as the deploy user, run `rclone config` to add a remote for the off-site storage: Backblaze B2, Cloudflare R2, or SFTP to another machine all work. Then add a second remote of type **crypt** that wraps a folder on the first, so everything is encrypted before it leaves the Pi. Keep the crypt passwords somewhere other than the Pi (a password manager): without them the backup can't be read. Name the crypt remote, for example, `offsite`, and check it:

```bash
rclone mkdir offsite:beara && rclone lsd offsite:
```

Put `BACKUP_REMOTE=offsite:beara` in `.env`. Always name a remote from `rclone.conf` there, never an rclone connection string (`:b2,account=…,key=…:`): those carry the keys on the command line and into error messages. The object store needs no rclone configuration: the job passes the `S3_*` settings to rclone through its environment.

**2. The scratch database**, created once, owned by the app's database user and marked with the comment `beara restore test scratch`. The restore test empties it before and after each run, and refuses any database without that comment, so a mistyped name can't empty another one. With the names from [Configure the app](#1-configure-the-app):

```bash
sudo -u postgres createdb -O beara_bones beara_bones_restore_test "beara restore test scratch"
```

That is the default name (`<DB_NAME>_restore_test`); set `RESTORE_TEST_DB_NAME` in `.env` only if you choose another.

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
Description=Restore test, the 2nd and 16th at 06:00 Spain time

[Timer]
OnCalendar=*-*-02,16 06:00:00 Europe/Madrid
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

**4. Kuma.** Add two push monitors, as for the nightly refresh: one for the backup (interval 93600 seconds, 26 hours) with its URL in `.env` as `BACKUP_PUSH_URL`, and one for the restore test (interval 1468800 seconds, 17 days; Kuma doesn't accept intervals much longer than that) as `RESTORE_TEST_PUSH_URL`. Retries 0 for both.

**Restoring from off-site** after losing the Pi: install rclone and paste the saved remote configuration (`rclone config file` shows where it lives), then `rclone copy offsite:beara/db backups/` for the dumps, and copy `offsite:beara/learning` (the vault files) and `offsite:beara/football` (the raw pulls and crests, which `rebuild_football_from_storage` rebuilds the warehouse from) back into new buckets of the same names, for example with `rclone copy offsite:beara/learning <store-remote>:learning`. Restore the newest dump as in [Operations](#operations).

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
- **Login lockout:** besides the rate limit, Django (django-axes) locks a username out for 15 minutes after five wrong passwords from one address, on both login pages; trying again meanwhile doesn't extend it. A success clears the count. To lift a lockout early: `uv run --no-dev python manage.py axes_reset_username <username>` with the username in lower case (attempts are stored that way), or `axes_reset` for all, from `beara_bones/` with the production settings.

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

From a phone, follow [part 3 of "When the site is down"](#3-release-the-new-version-by-hand) instead, also when the site is well. A dropped connection stops a plain `make deploy` halfway.

`make deploy` runs these steps, and stops at the first one that fails:

1. `uv sync --locked --no-dev`, then `make web-env` for `.venv-web`: installs exactly what `uv.lock` lists, and stops if the lockfile is out of step with `pyproject.toml`. When `.python-version` changes, it downloads that Python and rebuilds both in place; the services pick it up at step 5.
2. `manage.py check --deploy`: stops on any settings error, including a database it can't reach. Warnings are printed but don't stop it. Then a plain `check` with `.venv-web`, which stops if the site needs a package it lacks.
3. `manage.py backup_db`: dumps the database to `backups/` before `migrate` can change it.
4. `migrate`, then `collectstatic --noinput --clear`.
5. Restarts `beara-web`, and also `beara-worker` and Dagster if they are running or have crashed. If your services have other names, use `make deploy SYSTEMCTL_SERVICE=... WORKER_SERVICE=...`.

To go back to a version from before `.venv-web` existed, first point `beara-web` at `.venv/bin/granian` again: that version's `make deploy` doesn't update `.venv-web`. Before going back to a version without Dagster, or merging a change that takes it out, run `bash scripts/dagster.sh off`: that version removes Dagster's packages, and nothing would run the nightly refresh.

If uv says it can't read `uv.lock`, update it first with `uv self update`.

### Self-deploying

The server can do all of this itself ([ADR-0023](adr/0023-self-deploying.md)). Every 15 minutes by day, it looks for a new commit on GitHub's `main`. When every check of that commit has passed, it runs `make deploy`, then asks `/healthz` whether the new version is answering. To set it up:

1. **On GitHub, require the checks.** Merging now puts code live, so in Settings > Rules > Rulesets, edit the rule that protects `main`, turn on **Require status checks to pass**, and add `check`, `dbt`, `js`, `e2e`, `store`, `lighthouse` and the three named `analyse`. Leave out `audit`: it only runs when the packages change, so a pull request without it could never merge.

2. **Let the deploy user restart the services without a password.** Run `sudo visudo -f /etc/sudoers.d/beara-deploy` and add this line, with the path that `command -v systemctl` prints:

   ```text
   deploy ALL=(root) NOPASSWD: /usr/bin/systemctl restart beara-web, /usr/bin/systemctl restart beara-worker
   ```

   If Dagster runs the refresh, `scripts/dagster.sh` has added the line for it already. Now this must restart both without asking for one: `sudo -k; sudo -n systemctl restart beara-web && sudo -n systemctl restart beara-worker`.

3. **Check that the script can ask the site for its version.** This must print the same commit as `git rev-parse --short=12 HEAD`, with your own domain as the host:

   ```bash
   curl -s -H 'Host: example.com' -H 'X-Forwarded-Proto: https' http://127.0.0.1:8001/healthz
   ```

   If Granian listens elsewhere, use that address, and set it as `DEPLOY_HEALTH_URL` in `.env`. If it listens on a Unix socket, set the public address, `https://example.com/healthz`, as long as the server can reach it.

4. **Add the service**, `/etc/systemd/system/beara-self-deploy.service`. `PATH` must include the folder that `command -v uv` prints:

   ```ini
   [Unit]
   Description=beara_bones self-deploy
   After=network-online.target postgresql.service
   Wants=network-online.target

   [Service]
   Type=oneshot
   User=deploy
   WorkingDirectory=/srv/beara_bones
   Environment=PATH=/home/deploy/.local/bin:/usr/local/bin:/usr/bin:/bin
   ExecStart=/srv/beara_bones/.venv/bin/python scripts/self_deploy.py
   TimeoutStartSec=45min
   ```

   If your services have other names, add `Environment=SYSTEMCTL_SERVICE=... WORKER_SERVICE=...`, and use those names in the sudo line.

5. **Add its timer**, `/etc/systemd/system/beara-self-deploy.timer`. The hours keep it clear of the nightly refresh and of a backup that stops Postgres. It also looks after a reboot, to finish a deploy that a power cut stopped:

   ```ini
   [Unit]
   Description=Look for a new version every 15 minutes, 07:00 to 22:45 Spain time

   [Timer]
   OnBootSec=2min
   OnCalendar=*-*-* 07..22:00/15:00 Europe/Madrid

   [Install]
   WantedBy=timers.target
   ```

6. **Try it, then turn it on:**

   ```bash
   sudo systemctl daemon-reload
   sudo systemctl start beara-self-deploy.service   # one look now
   journalctl -u beara-self-deploy -n 20            # "abc1234 is the newest", or the deploy
   sudo systemctl enable --now beara-self-deploy.timer
   ```

**Uptime Kuma push monitor (recommended).** A timer that is off, or a broken `.venv`, can't send a message. In Kuma, add a **Push** monitor with a heartbeat interval of 36000 seconds (10 hours, as it doesn't look at night) and put its URL in `.env` as `DEPLOY_PUSH_URL`. Every look that finds nothing wrong reports to it. While the site is broken after a failed deploy, none does.

**Pausing it.** `touch .deploy-hold` in the repo root stops it until you remove the file. Do that before merging anything that needs a step on the server first, such as a new setting.

**When a deploy fails,** you get one Telegram message (see [Alerts](#alerts)), and that commit isn't tried again:

- **No migration ran:** the site is put back on the commit before. Merge a fix, and it is deployed as usual. If the commit was fine and the trouble has passed, [release it by hand](#3-release-the-new-version-by-hand).
- **A migration ran:** the new version stays in place, because the old code might not work with the changed database. The message ends in "It needs you". Follow [When the site is down](#when-the-site-is-down), whether the football page opens or not. It also tells you whether the old code can work with the change. If it can't, don't restore a copy of the database by yourself, as that loses what members have added since: see [part C of the project map](PROJECT_MAP.md#how-to-undo-a-release-today).

It also sends a message, and deploys nothing, when:

- a check failed on GitHub;
- the checkout has changed files, commits of its own or another branch, or a file that the new commit would overwrite;
- the site isn't running the commit that is checked out, for example after a `git pull` without `make deploy`, or because it is down (see [When the site is down](#when-the-site-is-down));
- sudo wants a password, or the disk is nearly full;
- it couldn't look for two hours.

It waits while a pipeline run is under way, and the pipeline page shows a run while it deploys. If a power cut stops a deploy, the look after the reboot finishes it. A commit that skipped CI is never deployed by itself; the next one takes it along.

`deploys.log` in the repo root has a line for each deploy. The page footer and `/healthz` show the running commit. An Uptime Kuma HTTP monitor on `https://example.com/healthz` also notices when the database is down.

You can still [deploy by hand](#3-release-the-new-version-by-hand); put `.deploy-hold` there first, so that the two don't meet.

## When the site is down

**If the [football page](#what-the-words-mean) opened before you restarted anything, or you're updating by hand, don't restart the site. Go to [part 5](#5-if-the-football-page-opens).** Otherwise begin here, one step at a time: type it, look at the answer, and go where the answer sends you.

### Start here

1. **Sign in to the Pi and type this.** You can copy each grey box whole. It is needed after every new sign-in, also after a dropped connection, and otherwise only when a step asks:

   ```bash
   cd "$(systemctl show -p WorkingDirectory --value beara-self-deploy)" && ls deploys.log
   id -un && systemctl show -p User --value beara-self-deploy
   TZ=Europe/Madrid date +%H:%M
   git rev-parse --short=7 HEAD
   ```

2. **Look at the answer,** from the top:

   - `deploys.log`: you are in the project's folder.
   - Two names, which must be the same. If they aren't, sign in as the second one and type the block again.
   - The time in Spain, for **the night rule**: from 23:30 to 05:00, don't begin part 2, 3 or 4. The football update and a backup run then. If part 1 doesn't help, wait until 05:00 and begin this page again.
   - A code of seven characters, such as `abc1234`. A phone can break it over two lines. It is the version that the Pi runs, or should run: usually the code in the Pi's message. The football page can show another one: see [part 5](#5-if-the-football-page-opens). **The first time in this trouble, write it down.** This page calls it LIVE. It stays the first one, unless a step says to write it down anew.

   If `deploys.log` isn't listed although the names are the same: [stop](#what-stop-means).

3. If a part sent you here, go back to the step you were at, such as "part 4, step 5". Your browser's Back button may only take you to the top of that part. Otherwise go to [part 1](#1-restart-the-site).

### What the words mean

- **The football page opens** when [itsbillw.eu/data](https://itsbillw.eu/data) shows its league table. (On another server, use its own address.) An error page doesn't count. Always reload it before you look. The homepage proves nothing: it opens even when the database is stopped.
- **The site is back** when the football page opens, and the code at its very bottom, after "Version", is the one you expect.
- **GitHub's list** is the [list of versions on GitHub](https://github.com/itsbillw/beara_bones/commits/main), the newest at the top. Each has its code and a mark. A green tick: its checks passed. A yellow dot: it is still being checked. A red cross: a check failed. If there is a line "Merge pull request …", its code and mark count, not those of the line below it.
- **The pause** is an empty file called `.deploy-hold`. While it is there, the Pi releases nothing by itself. Nothing reminds you of it: take it off when a step says so, not before.

### What "stop" means

1. Leave the file `.deploy-hold` where it is, if it is there. If the pause is on, set a reminder on your phone.
2. Change nothing more, on the Pi or on GitHub.
3. Show Claude a screenshot of the last lines, and the one of the error if you took it. Say which part you were in. Cut out members' details and invite links first. If you can't tell, describe it instead. Delete the screenshots afterwards.

The site may stay down until then. Waiting makes nothing worse.

### Good to know

- **If the Pi's message says "Deploying … failed", show it to Claude in the end, also when all seems well.** A football page that opens can't show that background jobs have stopped.
- **`sudo` may ask for a password,** except to restart the site. Type it only when it asks. It is the password of the user you signed in as, and nothing shows while you type it. "Sorry, try again" means: type it once more. Don't change this rule: without it, a fault in the site could take over the whole Pi at once. It isn't full protection.
- **If the message names another service than `beara-web`,** use that name wherever this page says `beara-web`, and type `make deploy SYSTEMCTL_SERVICE=…` with it in place of `make deploy`.
- **AI testers have tried this page on a private copy,** all five parts though not every answer, and never on the Pi itself.

### 1. Restart the site

If you restarted in the last half hour because the message said so, don't do it again. Once two minutes have passed since then, reload the football page, and go by the list below the grey box.

```bash
sudo systemctl restart beara-web
```

**It can sit there for up to a minute and a half,** with nothing on the screen. Wait until you can type again.

Then give the site two minutes, and reload the football page.

- **The site is back, with the code LIVE:** you are done. If the Pi also sent a "Deploying … failed" message, show Claude that. The Pi releases what is waiting by itself, at its next look between 07:00 and 22:45 Spain time, unless the pause is on.
- **The football page opens with another code than LIVE:** go to [part 5](#5-if-the-football-page-opens).
- **Anything else, also when only the homepage opens:** go to [part 2](#2-is-it-the-site-or-the-database).

### 2. Is it the site or the database?

Not between 23:30 and 05:00 Spain time: see [the night rule](#start-here).

Ask whether the database is running:

```bash
pg_isready
```

Look at the end of the answer:

- **`accepting connections`:** the database is running. Reload the football page once more. If it opens, go to [The database is back](#the-database-is-back). If not, go to [It is the site](#it-is-the-site).
- **`rejecting connections`:** the database is starting. Don't restart it. Wait a minute and type `pg_isready` again. When it says `accepting connections`, go to [The database is back](#the-database-is-back). If it doesn't within ten minutes: [stop](#what-stop-means).
- **`no response`:** the database is stopped. Go to [Start the database](#start-the-database).
- **Anything else:** [stop](#what-stop-means).

#### Start the database

```bash
sudo systemctl restart postgresql
```

It may ask for your password. When you can type again, type `pg_isready` once more.

- **`accepting connections`:** go to [The database is back](#the-database-is-back).
- **`rejecting connections`:** it is starting. Do as the first list of part 2 says.
- **Still `no response`, or anything else:** type this, to have something to show:

  ```bash
  df -h /
  sudo journalctl -u 'postgresql*' -n 30 --no-pager
  ```

  Delete nothing to make room, even if the disk is full (`100%`). Now [stop](#what-stop-means).

#### The database is back

Reload the football page. It should open by itself, within two minutes.

- **The site is back, with the code LIVE:** you are done. Tell Claude later that the database stopped. If the Pi also sent a "Deploying … failed" message, show that too. The Pi releases what is waiting by itself, unless the pause is on.
- **The football page opens with another code than LIVE:** go to [part 5](#5-if-the-football-page-opens).
- **It doesn't open:** type `sudo systemctl restart beara-web` once more, wait two minutes and reload the page. If it opens, go by the two lines above. If not, go to [It is the site](#it-is-the-site).

#### It is the site

```bash
sudo journalctl -u beara-web -n 30 --no-pager
```

It may ask for your password. You don't need to understand the answer. Scroll up to the last line with `Error:` in it (not `[ERROR]`), if there is one, take a screenshot there for Claude, and cut out members' details and invite links.

Look at the newest version in [GitHub's list](https://github.com/itsbillw/beara_bones/commits/main), at its "Merge pull request" line if there is one.

- **Its code is LIVE:** there is no fix yet. Go to [part 4](#4-go-back-to-the-version-before).
- **It has another code, with a green tick:** it may mend this. You don't need to know. Type this:

  ```bash
  git fetch -q origin main
  git --no-pager log -g --abbrev=7 --format=%h | grep "$(git rev-parse --short=7 FETCH_HEAD)"
  git --no-pager diff --name-only HEAD FETCH_HEAD -- '*/migrations/*'
  ```

  All three lines print nothing: go to [part 3](#3-release-the-new-version-by-hand). "fatal": type [the block at the start](#start-here), then this one again. Again "fatal", or anything else: the Pi has had this version before, or it changes the database. Go to [part 4](#4-go-back-to-the-version-before).

- **It has another code, with a yellow dot:** wait for its mark, usually about ten minutes. **A red cross, or anything else:** go to [part 4](#4-go-back-to-the-version-before).

### 3. Release the new version by hand

Not between 23:30 and 05:00 Spain time: see [the night rule](#start-here). Sign in and type [the block at the start](#start-here), unless you have done that since you last signed in.

1. **Pause the Pi's own releases:**

   ```bash
   ls deploys.log && touch .deploy-hold
   systemctl is-active beara-self-deploy
   ```

   - "No such file": you are in another folder, and there is no pause. Type [the block at the start](#start-here), then this one again.
   - `inactive` or `failed`: the Pi isn't at work. `failed` only means that its last look found something wrong.
   - `activating`: the Pi is at work. Wait a minute and type the last line again. If it still says so after 45 minutes: [stop](#what-stop-means).

   Reload the football page:

   - It doesn't open: if the Pi was at work just now, type [the block at the start](#start-here) again, and LIVE is the code that it prints. Otherwise keep the LIVE that you have. Go on.
   - It opens now, but you came here because it didn't: the site has recovered. Leave the pause on, and go to [part 5](#5-if-the-football-page-opens), which says when to take it off.
   - It opens, as it did before: LIVE is the code at its very bottom. Go on.

2. **Get the newest version.** If part 5 sent you here, leave this step out.

   ```bash
   git pull --ff-only
   ```

   "error", "fatal" or "Please specify which branch" in the answer: [stop](#what-stop-means). Anything else: go on.

3. **Check that it is the right one:**

   ```bash
   git rev-parse --short=7 HEAD
   ```

   Find this code in [GitHub's list](https://github.com/itsbillw/beara_bones/commits/main), and look at its mark.

   - A green tick: go on. This is the new code. From part 5, it can be the code in the Pi's message: its release was never finished.
   - A yellow dot: wait for its tick, usually about ten minutes.
   - A red cross: go to [part 4](#4-go-back-to-the-version-before).
   - The code isn't in the list: [stop](#what-stop-means).

4. **Release it:**

   ```bash
   nohup sh -c 'make deploy && echo FINISHED || echo FAILED' > ~/deploy.log 2>&1 &
   tail -f ~/deploy.log
   ```

   Lines run past for some minutes, with pauses. Wait until the last one says `FINISHED` or `FAILED`.

   **If the connection drops, the release goes on.** Sign in, type [the block at the start](#start-here) again, and then only `tail -f ~/deploy.log`.

   To type again, press Ctrl and C. No Ctrl key? Close the app, sign in and type the block at the start. Both stop only the lines, not the release.

   - `FINISHED`: give the site two minutes, and reload the football page. If the site is back, with the new code, go on.
   - `FAILED`, or the site isn't back after those two minutes: this happens, for instance when the new version doesn't mend the trouble. Leave `.deploy-hold` where it is, and go to [part 4](#4-go-back-to-the-version-before).
   - Neither after 45 minutes: [stop](#what-stop-means).

5. **Take the pause off:**

   ```bash
   rm .deploy-hold
   ls .deploy-hold deploys.log
   ```

   - It lists `deploys.log`, and says that there is no `.deploy-hold`: you are done. To be sure, reload the football page once more after 15 minutes. If the page stays away for five minutes, begin [this page](#when-the-site-is-down) again, and write LIVE down anew. Unless you were only updating, tell Claude what happened, and show it the Pi's message and any screenshot.
   - It finds neither: you are in another folder, and the pause is still on. Type [the block at the start](#start-here), and then this block again.
   - Anything else: [stop](#what-stop-means).

### 4. Go back to the version before

Not between 23:30 and 05:00 Spain time: see [the night rule](#start-here). Sign in and type [the block at the start](#start-here), unless you have done that since you last signed in. If you broke off after step 4, go on where you were. Once the release has started, don't start it again: type only `tail -f ~/deploy.log`.

1. **Pause the Pi's own releases.** Without this, it puts the bad version back:

   ```bash
   ls deploys.log && touch .deploy-hold
   systemctl is-active beara-self-deploy
   ```

   - "No such file": you are in another folder, and there is no pause. Type [the block at the start](#start-here), then this one again.
   - `inactive` or `failed`: the Pi isn't at work. `failed` only means that its last look found something wrong.
   - `activating`: the Pi is at work. Wait a minute and type the last line again. If it still says so after 45 minutes: [stop](#what-stop-means).

   If you come from part 3, keep the LIVE that you have, and go on. Otherwise reload the football page:

   - It doesn't open: if the Pi was at work just now, type [the block at the start](#start-here) again, and LIVE is the code that it prints. Otherwise keep the LIVE that you have. Go on.
   - It opens now, but you came here because it didn't: the site has recovered. Leave the pause on, and go to [part 5](#5-if-the-football-page-opens), which says when to take it off.
   - It opens, as it did before: LIVE is the code at its very bottom. Go on.

2. **Find the version to go back to.** This page calls it GOOD. Type this with your code in place of LIVE:

   ```bash
   grep -E "(Deployed|Deploying|Going back to) LIVE" deploys.log | tail -n 1
   ```

   If it prints nothing, check your code. In the table, take the first row from the top that fits:

   | What happened                                                                                   | GOOD is                                                            |
   | ----------------------------------------------------------------------------------------------- | ------------------------------------------------------------------ |
   | The message said "I keep being cut off"                                                         | None: [stop](#what-stop-means)                                     |
   | You come from part 3, and the football page opened when you began it, whatever its code         | LIVE itself                                                        |
   | The line says "Deployed LIVE (was …)"                                                           | The code after "was"                                               |
   | It says "Deploying LIVE failed" and "I left LIVE in place"                                      | The code that the grey box below this table prints                 |
   | Any other line, such as "Going back to LIVE failed too", or no line, as after a release by hand | None. An older version is no answer here: [stop](#what-stop-means) |

   Only if the fourth row fits, type this, with your code in place of LIVE:

   ```bash
   git --no-pager log -g --abbrev=7 --format=%h | grep -A1 LIVE | tail -n 1
   ```

   It prints the version that was there before LIVE. If it prints nothing, or LIVE itself: [stop](#what-stop-means).

   Write GOOD down too, and type it wherever a command says GOOD.

3. **Ask whether the database changed since then:**

   ```bash
   git --no-pager diff --name-only GOOD HEAD -- '*/migrations/*'
   ```

   - It prints nothing: the project's own changes left the database alone. Go to step 4. (A package that changes its own tables doesn't show here. That is rare, and would show as errors when saving or on some pages.)
   - "fatal" in the answer: the code is mistyped. Type it again. If it says so again: [stop](#what-stop-means).
   - It lists files: the database changed. Ask how:

     ```bash
     git diff GOOD HEAD -- '*/migrations/*' | grep '^+' | grep -oE 'migrations\.[A-Z]\w+' | sort -u
     ```

     - "fatal": as above.
     - You see at least one of `migrations.AddField`, `migrations.AddIndex` and `migrations.CreateModel`, and nothing else except `migrations.Migration`: things were only added, and the old version can work with that. Go to step 4.
     - Anything else, also when it prints nothing: [stop](#what-stop-means). This release may have removed or changed something in the database that the old version needs. **Don't press Revert on GitHub.** The site stays as it is until Claude helps, and there is nothing else to try.

4. **Go back.** Type this with your code in place of GOOD, and only once. A second time would empty the list that step 6 needs.

   ```bash
   git reset --keep GOOD
   ```

   - It prints nothing: go on.
   - "ambiguous argument" in the answer: the code is mistyped, and nothing has changed. Type it again. If it says so again: [stop](#what-stop-means).
   - Any other "error" or "fatal": [stop](#what-stop-means).

5. **Release it:**

   ```bash
   nohup sh -c 'make deploy && echo FINISHED || echo FAILED' > ~/deploy.log 2>&1 &
   tail -f ~/deploy.log
   ```

   Lines run past for some minutes, with pauses. Wait until the last one says `FINISHED` or `FAILED`.

   **If the connection drops, the release goes on.** Sign in, type [the block at the start](#start-here) again, and then only `tail -f ~/deploy.log`. The block now prints GOOD, as it should. LIVE stays as it was.

   To type again, press Ctrl and C. No Ctrl key? Close the app, sign in and type the block at the start. Both stop only the lines, not the release.

   - `FINISHED`: give the site two minutes, and reload the football page. If the site is back, with the code GOOD, go on.
   - `FAILED`, or the site isn't back after those two minutes, or neither word after 45 minutes: [stop](#what-stop-means).

6. **Take the bad version out on GitHub.** The site is up again. Look at the list below: if nothing in it closed a security hole, the rest can wait until morning. Allow about ten minutes for each pull request. If you leave it, write down "pause on, part 4, step 6": until the pause is off, no new version goes live, security fixes included. To go on, sign in, type [the block at the start](#start-here), and come back here.

   The pause must stay on until GitHub's newest is without the bad version, or the Pi brings it back. This lists what you have undone, the newest first:

   ```bash
   git --no-pager log --first-parent --oneline HEAD..ORIG_HEAD
   ```

   - "fatal": type [the block at the start](#start-here), then this one again.
   - It lists nothing, or says "fatal" again: [stop](#what-stop-means). The site goes on working as it is.
   - Anything else: each line is a pull request, with its number, such as `#12`.

   Do one of these on GitHub:

   - If GitHub's newest version is a fix for this trouble already, and isn't in the list above, there is nothing to merge: go by its mark below.
   - Or merge a fix.
   - Or revert each pull request in this list, one after the other, the newest first: open it (tap its number in [GitHub's list](https://github.com/itsbillw/beara_bones/commits/main)), press **Revert**, and merge the new pull request when its checks are green. Revert good changes among them too: that changes nothing in the database, and they can be put back later.
     - GitHub says that it can't revert one of them, or its checks fail: revert no more, and [stop](#what-stop-means). The site goes on working as it is.
     - The list has both `#12` and a line with `revert-12`: the second has undone the first already. Leave both alone. If that leaves nothing to revert, go by the mark of GitHub's newest below.

   Look at the newest version in [GitHub's list](https://github.com/itsbillw/beara_bones/commits/main). If you have merged something, it must be your last merge.

   - A green tick: go on.
   - A yellow dot: wait for its tick, usually about ten minutes.
   - A red cross: [stop](#what-stop-means). The site goes on working as it is.

7. **Take the pause off.** If you have signed in again since you last typed [the block at the start](#start-here), type it first.

   ```bash
   rm .deploy-hold
   ls .deploy-hold deploys.log
   ```

   - It lists `deploys.log`, and says that there is no `.deploy-hold`: you are done. Tell Claude what happened and which pull requests you reverted, show it the Pi's message and any screenshot, and say so later too if saving or some pages give errors. At its next look, within 15 minutes between 07:00 and 22:45 Spain time, the Pi releases GitHub's newest. Reload the football page after that: it should show that code. If it stays away for five minutes, begin [this page](#when-the-site-is-down) again, and write LIVE down anew.
   - It finds neither: you are in another folder, and the pause is still on. Type [the block at the start](#start-here), and then this block again.
   - Anything else: [stop](#what-stop-means).

### 5. If the football page opens

The site has probably recovered, so don't restart it.

**If your message says that something other than `beara-web` "didn't stay up": [stop](#what-stop-means).** Background jobs may not be running, and this page can't mend that.

1. Sign in and type [the block at the start](#start-here), unless you have done that since you last signed in.

2. **Wait for the Pi's next look.** You can't see it: note the time, wait 15 minutes, and reload the football page now and then. If the pause is on because you put it there, go on to step 3.

   After 22:45 Spain time, the next look is at 07:00. The site is up, so leave it for tonight, and go on to step 3 after 07:15.

   If the page stops opening while you wait, do step 3 at once. If it opens again by itself, wait on.

3. **See whether the Pi has finished.** During a release, the page shows the old code, and it can be away for a minute or two:

   ```bash
   systemctl is-active beara-self-deploy
   ```

   - `activating`: the Pi is at work. Wait a minute and type it again. If it still says so after 45 minutes: [stop](#what-stop-means).
   - `inactive` or `failed`, and the football page opens: the Pi has finished. Go on. `failed` only means that its last look found something wrong.
   - `inactive` or `failed`, and the football page doesn't open: the Pi can have released something. Type [the block at the start](#start-here) again, and write its code down as LIVE from now on. Then go to [part 1](#1-restart-the-site), or to [part 2](#2-is-it-the-site-or-the-database) if you have restarted the site already.

4. **Compare two codes:**

   ```bash
   git rev-parse --short=7 HEAD
   ls .deploy-hold
   ```

   First comes the Pi's code. Then `.deploy-hold` alone means that the pause is on, and "No such file" that it isn't. Now reload the football page, and look at the code at its very bottom.

   - "fatal" in the answer: you are in another folder. Type [the block at the start](#start-here), and then this block again.
   - The codes are the same: go on to step 5, whether the pause is on or not.
   - The codes differ, and the pause is on: work by hand was stopped or broken off here. Don't go on with it: [stop](#what-stop-means).
   - The codes differ, and the pause isn't on: a release was left half-way, or somebody pulled and didn't finish. The code at the bottom of the football page is LIVE from now on: write it down. Then do [part 3](#3-release-the-new-version-by-hand) without the block of `git pull`.

5. **See what the Pi says.** This may ask for your password:

   ```bash
   sudo journalctl -u beara-self-deploy -n 20 --no-pager
   ```

   The last look begins at the last line with "Starting", or at the top if there is none. Whatever it says, if the Pi also sent a "Deploying … failed" message, show Claude that. If step 4 listed `.deploy-hold`, go by the row "On hold", whatever the log says.

   | The last look says                                                     | Then                                                                                                                                                                                                                                                                                                                                                                            |
   | ---------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
   | "abc1234 is the newest", or "Deployed abc1234 (was …)"                 | Nothing to do                                                                                                                                                                                                                                                                                                                                                                   |
   | "isn't answering as"                                                   | Only now is the address the suspect. The line above it names it: see `DEPLOY_HEALTH_URL` in [Self-deploying](#self-deploying)                                                                                                                                                                                                                                                   |
   | "On hold"                                                              | The pause is on. If you have stopped, [that still holds](#what-stop-means): leave it on. If you went back to an older version, and haven't yet merged a fix or reverted every pull request in the list of [part 4](#4-go-back-to-the-version-before), step 6, go on there with those that are left. Otherwise do the last block of [part 3](#3-release-the-new-version-by-hand) |
   | Anything else, such as "failed before" or "abc1234 is not deployed: …" | The site is fine, and the line says why nothing new is released. If it names something for you to do and you can't tell what: [stop](#what-stop-means)                                                                                                                                                                                                                          |

## Alerts

A failed pipeline run sends one Telegram message per run, and so does a failed backup or deploy. A page of the live site that fails sends one too ([ADR-0025](adr/0025-alerts-for-site-errors.md)). To set it up:

1. Message `@BotFather` on Telegram, send `/newbot`, and copy the bot token.
2. Send any message to your new bot, then open `https://api.telegram.org/bot<token>/getUpdates` and read `chat.id` from the result.
3. Set `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` in `.env`.
4. Restart the site and the worker: `sudo systemctl restart beara-web beara-worker`.

Without them, failures are only logged.

**When a page fails,** the message gives the kind of error, the line of code, the page and the running version, and the command that shows the full error in the site's log. The same fault is normally sent once an hour. If the site can't connect to the database, nothing is sent, as a nightly backup may stop it. An Uptime Kuma monitor on `/healthz` reports that (see [Self-deploying](#self-deploying)).

**When the object store is in trouble,** two messages come instead ([ADR-0026](adr/0026-the-site-gives-up-on-the-file-store.md)):

> The file store isn't answering (14:05, Spain time). Football pages work, but some badges may show initials. Vault files can't be opened or saved. I'll tell you when the site next gets an answer from it.

> The file store is answering again.

The first means that the trouble has lasted a minute or more. What to do:

1. See whether the store is running, for example with `systemctl status garage`, and what it says, with `journalctl -u garage -n 50`. If the disk is full (`df -h`), make room first.
2. Restart it, for example with `sudo systemctl restart garage`. The site needs no restart: it tries the store again by itself, a minute after its last try.
3. Open a document in the vault. If a note gives an error page, or a PDF an empty box, wait a minute and try again. The site only notices that the store is back when somebody asks for a file, and then the second message comes. Football pages can still show some initials for a minute after that, or a little longer if the store is slow. Reload the page after a minute. Some vault pages can fail for up to a minute after the message too, as each of the site's two processes finds out for itself. Wait and try again.

Good to know:

- If the message "a page of the site failed" says `StoreTrouble`, it is about the object store too.
- Each message normally comes once. On a full disk, each of the site's two processes may send its own.
- If only saving fails, as with a full disk, the "a page of the site failed" message comes instead. The same goes for a store that answers, but calls the site's questions bad. The log then has its reason: `AuthorizationHeaderMalformed`, for example, points to a wrong `S3_REGION` in `.env`. `NoSuchBucket` points to a bucket that is gone, or to a wrong name in `S3_FOOTBALL_BUCKET` or `S3_LEARNING_BUCKET`. If only badges are affected, no message comes: they show initials, and the log is the only place that says why.
- A damaged file sends the "a page of the site failed" message too, once a member opens it. The log says `ProtocolError` just before the page that failed, as the store began to answer and broke off, and it names the page's address. Everything else keeps working, except exporting the file's folder, and a PDF that is opened with the damaged note beside it. Put back only that one file from the [off-site copy](#off-site-backups-and-the-restore-test). The document's id is in the page's address, and in the file's name in the `learning` bucket. Don't use the steps for losing the whole Pi: they can replace newer notes with older copies. There are no tried steps for a single file yet: leave the damaged one alone until there are. If every file fails like this, it is the store: go by the steps above. A damaged badge sends no message, and shows initials.
- The first message needs two failed tries, at least a minute and at most an hour apart, with no answer in between. So silence doesn't prove that the store is well: if hardly anyone visits, the message can come late or not at all. The time in it is when the site first noticed, not when the store stopped. Until the all-clear has come, no second message is sent, even if the store was back in between and nobody asked it. Two short failures within the hour, with nobody asking the store in between, count as one outage. Very rarely, the time of a short failure that is over stays behind for up to an hour, and a message in that hour comes early, with that time.
- A note can stay in the vault's list after its file has gone: if the store froze while the note was being deleted, it can finish the job once the page has already said "Not deleted". Opening the note then gives the error page every time, also when other notes open again. The log says `NoSuchKey` for it. Only then, delete it in the admin, under **Learning documents**. While the store is in trouble, every note gives the error page, and its file may be safe.
- The site's notes about an outage are in `beara_bones/cache/file_store_notes/`. Clearing that folder, or all of `beara_bones/cache/`, during one can mean that the first message comes again, or that the second never comes.

To check that messages arrive, send one from the repo root:

```bash
.venv/bin/python beara_bones/manage.py shell -c "from football.notify import notify; notify('Test from beara_bones')"
```

If the settings are missing, it says "Telegram not configured" instead.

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

## Marts and publishing

dbt builds the football facts as marts on top of the warehouse's `fixtures_current` (`data_modelling/models/marts/`). `football/serving.py` publishes the 17 contracted marts into Postgres `serving.*`: it copies each into `serving.<table>_next`, then swaps all of them in one transaction and adds a row to `serving.publish_log`. A reader sees the whole old set or the whole new set, and a failed publish leaves the old tables serving and sends one alert. The pipeline owns the `serving` schema; no Django migration touches it.

- **Publish:** `run_football_pipeline` and `rebuild_football_from_storage` publish once, at the end of any run that loaded something. `cd beara_bones && uv run --no-dev python manage.py publish_marts` (or `make publish-marts`) rebuilds the marts and publishes on demand. Good: `published 17 tables, N rows in Xs (dbt Ys, copy Zs)`, with X under 90; Y is building and testing the marts, Z is the copy and swap (both are in `publish_log`). A run's publish is logged with the run's batch id as its `run_id`, the `batch_id` its pipeline runs share (each run also keeps its pull id, rows, step timings and gate failures), so `SELECT * FROM data_pipelinerun WHERE batch_id = '<run_id>'` lists the runs behind a publish; `publish_marts` on its own logs a fresh id. At the end of a run, a good publish is part of the run's summary line (`… 0 failed; published 17 tables, …`); a failed one prints `not published: N failure(s): <first failure>` on a line of its own.
- **What reads them:** the football page, its JSON endpoints, the landing page's teaser and the read-only Fixture admin (on `serving.fct_matches`). Part 2 dropped `data_fixture`; a passed pull reaches the site at the publish that ends its run. The parity check that proved the marts against the old code (part 1) was removed with the old logic.

## Operations

- **League calendars (once, after the deploy that adds them):** every league starts on August–May. In the admin, under Data → Leagues, set the League of Ireland's calendar to **Calendar year** and save. Refreshes fetch the same season as before; its labels change from `2026/27` to `2026`.
- **Rolling seasons over:** in the admin, under Data → Seasons, add the new season if it isn't listed yet, then select it and run **Make current for August–May leagues** each summer once its fixtures are published, and **Make current for calendar-year leagues** each winter (the League of Ireland). Until then the nightly refresh keeps fetching the old season. **Before you make the new season current,** check on the football page that each of those leagues' old season says "Final table" over its table, and that its play-offs are finished. If not, a game is still to be played, or its result hasn't come: wait, or go ahead and load that season again after its last game (Data → Seasons, select the old season, run **Fetch data for the selected seasons (backfill)**). A season counts as over as soon as next season's games are loaded, and the nightly refresh no longer fetches the old one. The staff header on the football page shows what a refresh fetches, e.g. `· 2026/27 and 2026 only`. Then, once both English leagues have their new fixtures, check who went up and down. Open last season on the football page and read the "Went up" and "Went down" lines on the fixtures card. Next, ask: **have the play-off or relegation places changed?** If they have, change [the list of coloured places](pipeline.md#the-coloured-places). Then look in [Dagster](#dagster) for a warning on any of these four tables. Nothing sends you a message about them, and with the simple timer in place of Dagster they don't show at all. [What each one means, and what to do](pipeline.md#the-nightly-warnings-about-the-lists):
  - `int_team_moves`: a "Went up" or "Went down" line with the wrong number of clubs, left off the page.
  - `dim_team_season`: two clubs with one code.
  - `fct_standings_by_round`: a club went down without finishing at the bottom, so a points deduction may be missing from our list.
  - `fct_points_deductions`: a deduction with the wrong club id or name.
- **Cache:** Django's file-based cache in `beara_bones/cache/` holds season data and service statuses, up to 1,000 entries for 10 minutes each. Crests have their own cache in `beara_bones/cache/crests/` (2,000 entries), so serving crests can't push the season data out; only teams in `serving.dim_team` get one, other ids get a 404. It keeps real crests for good, so that they show even when the object store is away, and the initials of a team without a crest for a day. The third cache, `beara_bones/cache/file_store_notes/`, holds the site's notes about an object store in trouble (see [Alerts](#alerts)). Deleting `beara_bones/cache/` clears all three; deleting only `crests/` leaves the other two alone. The football JSON APIs send an `ETag` (the latest publish, the cache version, the deployed commit and the query) and `Cache-Control: public, no-cache`, so browsers check on every load and get a cheap `304` when nothing changed. Clearing the cache resets the cache version, so if you clear it after changing a league's calendar, also save that league again: otherwise a browser could be told an older copy is still current. The commit comes from `git rev-parse HEAD` in the checkout; set `RELEASE_ID` in `.env` if the site ever runs without one.
- **Replacing a crest by hand:** the site never looks for a newer one, so its copies must go too. In the `football` bucket, replace `crests/team_<id>.png` and delete its small copies, `crests/team_<id>_64.webp` and `crests/team_<id>_160.webp`. Then clear the site's own copies with `rm -r beara_bones/cache/crests`; they come back as people visit. Browsers keep the old crest for up to a day.
- **Logs:** `journalctl -u beara-web` and `journalctl -u beara-worker`. Server errors appear there with their tracebacks; `LOG_LEVEL` in `.env` (default `INFO`) sets how much else does.
- **Backups:** `make backup-db` writes `backups/<database>-<UTC time>.sql.gz`, readable only by the deploy user, and keeps the newest 10. `make deploy` makes one each time. The dump is plain SQL made by `pg_dump`. The password reaches it through a private temporary `PGPASSFILE`, so it never appears in the process list, and `backup_db` refuses to run if `pg_dump` is older than the server (an apt upgrade can leave the client behind; install `postgresql-client-17` to fix it). The dumps live on the same disk as the database; the nightly off-site copy and the twice-monthly restore test (see [Off-site backups and the restore test](#off-site-backups-and-the-restore-test)) cover that.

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

### The fixtures card (once, after the release that adds it)

Follow [its deployment plan](releases/fixtures-widget/deployment-plan.md): the steps, what you should see, when to go back and how. The same steps are in the pull request's description, because a revert takes the plan out of the project.

**The Pi can't go back by itself this time.** Its automatic way back is off whenever a release has a migration (a recorded database change), and this one has two. They change no existing table, so going back by hand is safe. If the site doesn't open at all, follow [part 4 of "When the site is down"](#4-go-back-to-the-version-before), which mustn't be started between 23:30 and 05:00.

**The server's own check won't tell you.** `/healthz` doesn't notice a broken football page, so look at the page yourself.

**If an update fails after going back and forward again** with "enforced contract, columns specification is missing", delete `/srv/beara_bones/data/football/dbt/target/partial_parse.msgpack` (dbt's saved reading of the project, beside the data file) and run the update again:

```bash
rm /srv/beara_bones/data/football/dbt/target/partial_parse.msgpack
```

This has only been seen with two copies of the project sharing that file, never with one folder updated in place, as on the Pi.

### The correct table and shared ratings (once, after the release that adds them)

This release gives the league table its points deductions, right places and letters, and puts the Premier League's and the Championship's ratings on one scale. The steps are also in the pull request's description, because going back takes them out of this guide.

**Two parts, minutes or hours apart.** The new version goes live by itself after the merge. Most of what is new shows only after the next football update, which you start at step 3.

**The Pi can't go back by itself this time.** Its automatic way back is off whenever a release has a migration (a recorded database change), and this one has two. They change no existing table, so going back by hand is safe. **There is no point of no return.** There is no new setting, key, service or cost.

**Before you merge,** read the words and sources of the nine lines listed in [`deductions.md`](releases/table-and-ratings/deductions.md): the site says them in public about named clubs. Then:

- Write down the code at the very bottom of [itsbillw.eu/data](https://itsbillw.eu/data), after "Version". This section calls it OLD.
- [Sign in to the Pi and type the block at the start](#start-here). Its last line must be OLD too. If it isn't, or you can't sign in, don't merge, and tell Claude.

1. **Merge the pull request between 08:00 and 12:00 Spain time,** on a day when you can sign in to the Pi. Merge nothing else that day.

   - You should see: a green tick on the merge in [GitHub's list](https://github.com/itsbillw/beara_bones/commits/main), usually within 10 minutes. Write down the seven-character code beside it. This section calls it NEW.
   - If you see a red cross: nothing has gone live. Tell Claude.

2. **Reload [itsbillw.eu/data](https://itsbillw.eu/data) every few minutes.**

   - You should see: at the very bottom, after "Version", the code NEW. It usually takes less than 40 minutes. The page can be away for a minute or two meanwhile.
   - **New at once, everywhere:**
     - A club's "On pace for" counts all the games it really has, and goes away once its season is over.
     - Goal differences below zero have a real minus sign.
     - When a score on the fixtures card may be out of date, the card says "Scores aren't live. This page updates once a night." The tile at the top says "Scores update once a night".
     - "Also coming up" gives the kick-off time.
     - Play-off rounds have short names, such as "Semi-final".
     - There is a "See the play-offs" link under the last matchweek.
     - With a keyboard, opening a club takes you to its name, and Back returns you to the link you pressed.
   - **New at once, on phones:** the weekday above each date on the card, a slightly wider table, the last three results under Form instead of five on the narrowest phones (up to 380 pixels wide), and "scroll for chances" above the projected finish.
   - **Not yet:** the asterisks, letters, footnotes and notes, the lower points, the new coloured places, "won on the pitch", and the joined ratings with their new caption.
   - **Telegram says "Deploying … failed" and "It needs you": don't wait.** The new version is in place but doesn't work properly. [Go back on the Pi](#going-back-from-this-release), also if the page opens.
   - Telegram says "Deploying … failed" and "The site is back on …": the site is well again, with OLD. Press **Revert** on the pull request and merge the new one, or the next merge brings this release again. Then tell Claude.
   - Telegram says "is not deployed": nothing has gone live, and nothing is broken. Tell Claude.
   - Any other message, or none, and the code OLD still shows after an hour: tell Claude. Don't press **Refresh pipeline**.

3. **Wait 5 minutes. Sign in to the site, open the football page and press Refresh pipeline** at the top. Reload the page when "Running" goes away.

   - You should see: in [this season's Championship table](https://itsbillw.eu/data?league=40&season=2026), "Southampton \*", and a line under the table that says why. On a phone, the table shows three-letter codes: "SOU \*".
   - "Pipeline is already running": wait until "Running" goes away, and press again.
   - "The refresh hasn't started", or still "Running" after 45 minutes: tell Claude. The site works meanwhile.
   - Anything else: go to step 4, which finds out why.

4. **Open [itsbillw.eu/data/how-it-works](https://itsbillw.eu/data/how-it-works)** and look at the top row of "Recent publishes".

   - You should see: a new row, with a time after you pressed the button, and **Tables: 17**. **A new row with 17: go on, whatever Telegram says about a league.**
   - Otherwise, take the first line that fits:
     - **Telegram says "Football publish failed":** [go back](#going-back-from-this-release). The site still works, with its old data.
     - **The row is new, and says 15:** the old version made that update. Wait 5 minutes and do steps 3 and 4 once more. 15 again: [go back](#going-back-from-this-release).
     - **Telegram says "Football pipeline failed", and the top row is the old one:** the download didn't work, and going back wouldn't help. Wait 30 minutes and do steps 3 and 4 once more. If it fails again, tell Claude. The page works without the new parts. The update tries again by itself at 23:45: do step 4 the next morning, and go on from there if it says 17.
     - **Nothing in Telegram, and the top row is the old one:** wait 10 minutes and look again. Still the old one: tell Claude.
     - **Anything else:** tell Claude.

5. **Open [the Championship 2024/25](https://itsbillw.eu/data?league=40&season=2024).** Then press Leeds in the table ("LEE" on a phone), and reload the page that opens.

   - You should see: C and P beside Leeds in the table. On Leeds' page, one unbroken rating line, with "Championship seasons shown" under it, also after the reload.
   - If you don't: wait 10 minutes, reload the page and look once more. Still wrong: [go back](#going-back-from-this-release).

6. **Open [the Championship 2021/22](https://itsbillw.eu/data?league=40&season=2021)** and look at Derby ("DER" on a phone), then [2025/26](https://itsbillw.eu/data?league=40&season=2025) and Sheffield Wednesday ("SWE"). In each, move the slider under the season race through the season.

   - You should see: points below zero in the table for a part of the season, lines in the race that go below zero, and no empty box on the page.
   - If you don't: wait 10 minutes, reload the page and look once more. Still wrong: [go back](#going-back-from-this-release).

7. **Look at two more things.** In the row from step 4, look at "Total", the seconds that building and publishing the tables took. Then open [Dagster](#dagster), and look at the tables `fct_points_deductions` and `fct_standings_by_round`.

   - You should see: a total near 82 seconds, which is what it was on 27 December 2026, and no warning on either table.
   - Over 90 seconds: tell Claude. It is no reason to go back.
   - A warning: [this table](pipeline.md#the-nightly-warnings-about-the-lists) says what to do. It is no reason to go back.

8. **On another morning, after a nightly update, compare our points with the supplier's.** Never between 23:30 and 05:00 Spain time. Sign in to the Pi and type this, for one season only:

   ```bash
   cd "$(systemctl show -p WorkingDirectory --value beara-self-deploy)/beara_bones"
   uv run --no-dev python manage.py compare_points --league 40 --season 2019
   ```

   - You should see: a last line that begins with "Compared 1 of 1", and no Wigan. [The guide to this command](pipeline.md#compare-our-points-with-the-suppliers) says what each answer means, and how to compare all seasons next.
   - If it stops: it says why. Nothing on the site changes, whatever it says.

**Go back at once if:**

- Telegram says "Deploying … failed" and "It needs you".
- The football page doesn't open, twice, 5 minutes apart.
- A section below the league table is empty, also 10 minutes later.
- Telegram says "Football publish failed".
- Telegram says "a page of the site failed" a second time, with "data", "football" or "address not known" in its line "Page:". One such message during an update can be a false alarm: somebody loaded the page just as the tables changed. After the first, once step 4 says 17, do steps 5 and 6. If what they say is there, carry on, and show Claude the message later. If not, go back.

The Pi's own check won't tell you: `/healthz` doesn't notice a broken football page.

#### Going back from this release

**Which one?** On the Pi, if the football page doesn't open or Telegram says "It needs you". Otherwise on GitHub.

**Code, on GitHub:**

1. Open the pull request on GitHub, press **Revert**, and create the new pull request that it offers.
2. Merge that one when its checks are green, usually after about 10 minutes. If a check fails, run it again once. If it fails again, or GitHub says that it can't revert, tell Claude.
3. Reload the football page now and then. Allow 15 to 35 minutes, plus the Pi's own time, and only between 07:00 and 22:45 Spain time. If the bottom still shows NEW an hour after the merge, tell Claude. If the page stops opening, go back on the Pi.
4. When the bottom of the football page shows the code of this second merge, do "Data" below.

**Code, on the Pi** (quicker, but not between 23:30 and 05:00 Spain time):

1. Follow [part 4 of "When the site is down"](#4-go-back-to-the-version-before), from its first line to its last. It also takes the release out on GitHub.
2. Two codes in it are known already. **LIVE is NEW,** also if the football page still shows OLD. **GOOD must come out as OLD.** If it doesn't, [stop](#what-stop-means).
3. When it asks whether the database changed, it lists two files, whose names begin with `0014` and `0015`. Its next question prints `migrations.CreateModel` and `migrations.Migration`, and nothing else. That means it is safe to go on. Anything else: [stop](#what-stop-means).
4. When the bottom of the football page shows OLD, or the code of the merge that took the release out, do "Data" below.

**Settings:** nothing to do. This release has none.

**Data:**

1. Wait 5 minutes, then press **Refresh pipeline**. Until that update has run, the page shows the lower points without a footnote, and the new ratings with the old caption.
2. Look at the top row of "Recent publishes": it should be new, and say **Tables: 15**. If not, wait 10 minutes and look again. Still not: tell Claude.
3. Leave the rest alone. Two extra tables and the renamed lists stay behind, and nothing reads them. Don't restore a copy of the database: that would lose what members saved since it was made.

**What is lost:** the new table, letters and joined ratings. Nothing that anybody saved, and no football data. If the release is merged again later, its new parts show after the next update.

**One wrong deduction is no reason to go back.** Change its line in [the list](pipeline.md#points-taken-off-a-club) and merge that.

**What was tried.** On 28 December 2026 an AI went from the version before to this one, back, and forward again, on a private copy with made-up seasons: once with one project folder updated in place, as on the Pi, and once with two folders on one data file. Every update worked, with 15, 17, 15 and 17 tables, and every address tried opened at each step, before the update and after it. After going back and updating, the page's data was exactly as before the release. **Nobody has done it on the Pi, or with the Revert button.**

## dbt docs on GitHub Pages

GitHub, not the Pi, serves the [dbt docs](https://itsbillw.github.io/beara_bones/). The `dbt docs` workflow rebuilds them when `main` changes the models ([ADR-0017](adr/0017-dbt-docs-from-made-up-fixtures.md)). Once per repo, set **Settings → Pages → Source** to **GitHub Actions**; until then the workflow's deploy job fails and the link on the "How this works" page leads nowhere. To rebuild by hand, run the workflow from the Actions tab.

## Archived runbook

[Moving from MariaDB to Postgres](runbooks/archive/mariadb-to-postgres.md) has been done. It is kept for its last section, removing MariaDB, which still applies if MariaDB runs on the Pi.
