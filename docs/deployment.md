# Deployment

**Is the site down, or did the Pi send you here?** Go to [When the site is down](#when-the-site-is-down).

**Do you want to go back to an earlier copy of the database?** Go to [Restore a database backup](#restore-a-database-backup).

**Do you need to hide the About me page now?** Go to [Hide the About me page in a hurry](#hide-the-about-me-page-in-a-hurry).

How to run beara_bones in production on a single Linux host. The reference deployment is a Raspberry Pi 4, but nothing here depends on ARM: any machine that runs Python 3.14 works the same way.

```
Browser ──HTTPS──▶ NGINX ──▶ Granian (WSGI) ──▶ Django ──▶ Postgres
                     │                            ├──▶ S3 object store
                     └─ /static/ from disk        └──▶ db_worker (background tasks)
```

The examples assume the repo is cloned to `/srv/beara_bones`, runs as a user called `deploy`, and is served at `example.com`. Replace those three throughout.

## Requirements

- Python 3.14 and [uv](https://docs.astral.sh/uv/). uv installs the right Python itself if the system's is older.
- Postgres 17, with the matching client tools (`postgresql-client-17`), installed from the PostgreSQL project's own apt repository (PGDG), because Debian 12 only packages 15. [Install Postgres](#install-postgres) below has the commands. The app uses the `psycopg` driver, which ships its own libpq, so nothing needs compiling. Backups use `pg_dump`, which must be at least as new as the server. Have these tools at 17.6 or later (`psql --version` shows yours), as older versions of `psql` can be made to run commands hidden in a backup file (PostgreSQL's fix is known as CVE-2025-8714). No version makes a changed file safe: only use one that has always been in your own hands.
- An S3-compatible object store for the raw football downloads and the team crests. [Garage](https://garagehq.deuxfleurs.fr) is light enough for a Raspberry Pi; MinIO, Ceph or AWS S3 work too.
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

**Create the role and database.** `createuser --pwprompt` asks for the password, so it never appears on a command line. The database uses UTF-8 with the `en_US.UTF-8` locale, which is what the `postgres:17` image uses in development and CI (it reports `en_US.utf8`). Keeping them the same means that names sort the same way everywhere.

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

**Is this new Pi to take over from a lost one?** Do items 1 and 2 of [After losing the Pi](#after-losing-the-pi) first. The database user must have the old one's name, or no backup can be loaded.

```bash
sudo -u postgres createuser --pwprompt beara_bones &&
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
install -m 600 .env.example .env
```

`UV_NO_DEV=1` keeps the development tools (pytest, Playwright, mypy...) off the server: without it, every `uv run` installs them again. The `make` targets that run on the server pass `--no-dev` themselves.

There are two environments ([ADR-0020](adr/0020-web-service-without-the-pipeline.md)). `.venv` has everything the site and the pipeline need; the worker, the timers and every command use it. `make web-env` makes `.venv-web`, which leaves out dbt, Soda, dlt and DuckDB; only the web service uses it.

Edit `.env`, which only you can read. Production needs at least:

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
CONTACT_EMAIL=<an address visitors may see>
```

Without `CONTACT_EMAIL` the site has no email link and no `security.txt`, the file that says where to report a security problem. `MASTODON_URL` and `INSTAGRAM_URL` add those links to the footer. After changing `.env` on a running site, restart it: `sudo systemctl restart beara-web`.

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

The app needs one bucket, `football`, for raw API pulls and team crests. `S3_FOOTBALL_BUCKET` changes its name. The code talks to the store with the `minio` SDK as a plain S3 client, so any S3 server works.

With Garage, create a key and the bucket, then give the key access to it:

```bash
garage key create beara-bones
garage bucket create football
garage bucket allow --read --write --owner football --key beara-bones
```

Garage also needs `S3_REGION` to match the `s3_region` in `garage.toml` (the default is `garage`). Without it, every request fails with `AuthorizationHeaderMalformed`. `S3_SECURE` defaults to the endpoint's scheme; set it to `false` for plain HTTP on localhost.

Keep Garage's admin port (3903) bound to localhost; it serves a small web UI at `/ui/` that you can reach over an SSH tunnel.

**Garage's own folders, from a backup of the whole disk.** Skip this, unless [After losing the Pi](#after-losing-the-pi) has sent you here, together with Claude. Files can't be copied out of these folders, but Garage can run on them again. This was tried with Garage 2.6.0 on throwaway stores, never on a Pi:

1. Set up the new store, with the old one's version of Garage, and stop it. Move its two folders aside. Copy the old two into their places with `cp -a`, and leave those on the drive as they are. They are `metadata_dir` (the keys, the bucket and the small files) and `data_dir` (the rest) in the old `garage.toml`. One without the other is no use. Both must belong to the user that Garage runs as.
2. The new `garage.toml` can stay, but its `db_engine` must be the old one's. With another, Garage starts with an empty store and doesn't say so.
3. Start Garage. Its keys are the old ones again. **Was the old Pi stolen?** Don't use them: make a new key, and ask Claude to remove the old ones. Otherwise copy `S3_ACCESS_KEY` and `S3_SECRET_KEY` from the old `.env`, and if that is lost, make a new key too. Give a new key access to the bucket, as above, but with its ID after `--key`: the old key can have the same name.
4. `garage bucket info football` must show files. `make rebuild-football` then reads the newest ones.

**The copy can be broken if Garage was writing at the time.** A quick copy lost only the files of that moment. A slow one, during heavy writing, couldn't be read at all. With `sqlite`, Garage then says "database disk image is malformed". With `lmdb` it starts, and says "No such key" to the site. What helped each time was a snapshot, a copy of its database that Garage makes itself, in `snapshots` in the metadata folder. Stop Garage, and move every `db.*` in the metadata folder aside. Then put the snapshot's file there, as `db.sqlite`, or as `data.mdb` in a new folder `db.lmdb`. Files newer than the snapshot are lost.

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

**Is this new Pi to take over from a lost one?** Leave this part out until the restore is done: its first run would send the empty database off-site, as the newest backup. [After losing the Pi](#after-losing-the-pi) says when to do it.

`make deploy` and `make backup-db` keep gzipped dumps in `backups/`, on the same disk as the database and the object store. Two more timers get copies off the Pi and prove they restore:

- **Nightly, 04:30:** `offsite_backup` makes a fresh dump, then copies `backups/*.sql.gz` and the `football` bucket (the raw pulls and crests) to an rclone remote. It only copies, never syncs, so a bucket emptied by mistake can't empty its backup. A file that changed is kept, before being replaced, under `replaced/<UTC time>/`. Off-site dumps older than 90 days are pruned, and so are files replaced more than 90 days ago.
- **Twice a month:** `restore_test` fetches the newest off-site dump, loads it with `psql` into a scratch database, checks that every table is there with users and a publish in it, and empties the scratch database again. It refuses a dump that was cut short, which lacks the words "PostgreSQL database dump complete" at its end. It also fails if the newest dump is over 36 hours old, which catches a nightly copy that has quietly stopped.

Both send a Telegram alert when they fail and report to their own Uptime Kuma push monitor.

**1. The destination.** Install rclone (`sudo apt install rclone`) and, as the deploy user, run `rclone config` to add a remote for the off-site storage: Backblaze B2, Cloudflare R2, or SFTP to another machine all work. Then add a second remote of type **crypt** that wraps a folder on the first, so everything is encrypted before it leaves the Pi. Keep the crypt passwords somewhere other than the Pi (a password manager): without them the backup can't be read. Save rclone's configuration file there too, as a new Pi needs it: `nano "$(rclone config file | tail -n 1)"` shows it, and Ctrl and X closes it and takes it off the screen. Name the crypt remote, for example, `offsite`, and check it:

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

The first upload of the bucket can take hours, hence the backup's 6-hour limit; later runs copy only what's new. Enable both timers and run each once by hand:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now beara-offsite-backup.timer beara-restore-test.timer
sudo systemctl start beara-offsite-backup.service && journalctl -u beara-offsite-backup -n 20 --no-pager
sudo systemctl start beara-restore-test.service && journalctl -u beara-restore-test -n 20 --no-pager
```

Good is a last line like `Copied the dumps and the football bucket to offsite:beara`, then `Restored beara_bones-20261222t033000z.sql.gz (2h old): 17 tables, 1 users, 57 publishes`. `make offsite-backup` and `make restore-test` run the same commands.

**4. Kuma.** Add two push monitors, as for the nightly refresh: one for the backup (interval 93600 seconds, 26 hours) with its URL in `.env` as `BACKUP_PUSH_URL`, and one for the restore test (interval 1468800 seconds, 17 days; Kuma doesn't accept intervals much longer than that) as `RESTORE_TEST_PUSH_URL`. Retries 0 for both.

### Restoring from off-site

This is only for a new Pi that takes over from a lost one. [After losing the Pi](#after-losing-the-pi) sends you here, twice, and says when. The part above needn't be set up for it. You need rclone, the program that copies files to and from the off-site storage, and its configuration, as you saved it from the old Pi.

**The database backups,** before anything else is set up:

1. **Install rclone, and make an empty configuration file.** The last line says where that file is:

   ```bash
   sudo apt install -y rclone && rclone config touch && rclone config file
   ```

2. **Paste your saved configuration into that file.** This opens it. Afterwards press Ctrl and O, then Enter, to save it, and Ctrl and X to leave it:

   ```bash
   nano "$(rclone config file | tail -n 1)"
   ```

   Do you have only the passwords, and not the file? Then make the two remotes again, with the old names and passwords, as "1. The destination" above says. Do nothing else there.

3. **See whether the old copies can be read:**

   ```bash
   rclone lsd "offsite:beara"
   ```

   `offsite:beara` is the name that this guide gives to the off-site folder. If yours has another, use that one, here and below.

   - It lists `db` and `football`, and perhaps `replaced`: go on.
   - Anything else: the configuration isn't right, or the name is another. [Stop](#what-stop-means).

4. **Copy the backups** into the folder that [After losing the Pi](#after-losing-the-pi), item 1, has made. This prints nothing. Then go back there:

   ```bash
   rclone copy "offsite:beara/db" ~/old-backups
   ```

**The football files,** once the new Pi is set up: these are the raw pulls and the crests, from which the football tables are built again.

1. **Say where the old copies are.** Type [the first block](#step-0-sign-in-and-choose-the-backup), then this. If the off-site folder has another name, put that one between the quotes. If the files are on a drive, type in its place the line that the search in [After losing the Pi](#after-losing-the-pi), item 5, printed. It prints nothing:

   ```bash
   R="offsite:beara"
   ```

2. **Copy them into the new object store.** rclone gets the store's address and keys from `.env`, and keeps them nowhere:

   ```bash
   R="${R:?do item 1 first}" site "${DB:?type the first block again}" shell --no-imports -c "import os; from home import offsite; os.environ.update(offsite.store_env()); os.execlp('bash', 'bash', '-c', 'B=\${S3_FOOTBALL_BUCKET:-football}; rclone lsf bearastore: | grep -x \$B/ && rclone lsf -R --files-only \"\$R/\$B\" | grep -m 1 . && rclone copy \"\$R/\$B\" bearastore:\$B')" && echo COPIED || echo 'NOT COPIED'
   ```

   `football/` comes first: the new store answers, and its bucket is there. If it doesn't answer, the box takes a minute or two to say so. Then comes the name of one of the old files, which begins with `raw/` or `crests/`: the old copies are there too. After that, nothing comes until the last word, which can take hours. If the connection drops, sign in, do item 1 again, and type this box again. It goes on where it stopped.

   - `COPIED`: all the files are there. Go back to [After losing the Pi](#after-losing-the-pi), item 6, or item 8 if you have already done step 7.
   - `NOT COPIED`, with the name of a file above it: the copying broke off. Type the box again, which does no harm. If it says so again: [stop](#what-stop-means), and show Claude the lines above it.
   - `NOT COPIED`, with `football/` but no name of a file: no football files were found where `R` points. Do item 1 again, with the name that worked for the database backups, or for a drive with the line that the search printed. Then type this box again. If it says so again: [stop](#what-stop-means).
   - `NOT COPIED`, without `football/`: the new store doesn't answer, or has no such bucket. Look at [Object storage](#2-object-storage) once more: is the bucket made, and may the key use it? Are the five settings right in `.env`: `S3_ENDPOINT`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`, `S3_REGION`, and `S3_SECURE=false` for a store on the Pi itself? Then type the box again. If it says so again: [stop](#what-stop-means).

## 5. NGINX

A complete site configuration, `/etc/nginx/sites-available/beara_bones`. It does five things:

- **TLS:** terminates HTTPS and redirects plain HTTP to it.
- **Static files:** serves `/static/` straight from disk. These are the hashed, pre-compressed files that `collectstatic` writes.
- **Compression:** compresses pages and JSON on the fly.
- **Security headers:** it's the only place they're set. Django sends some of the same headers, and the `proxy_hide_header` lines drop Django's copies so each is sent once.
- **Rate limits:** each address may try the login page 10 times a minute and fetch crests 20 times a second (with bursts), answering `429` beyond that. Django adds its own lockout on top (see Notes).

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

    # The login page: a few tries a minute per address, after a burst of 5.
    location ~ ^/admin/login/$ {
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
- **The login page's address:** an older server has `^/(learning|admin)/login/$` there. That works just as well and can stay.
- **`includeSubDomains`** makes browsers insist on HTTPS for every subdomain for a year. Leave it out if any subdomain is served over plain HTTP.
- **`X-Forwarded-Proto`** is required: the production settings trust it to know a request arrived over HTTPS.
- **`X-Real-IP`** is required too: the production settings read the client's address from it for the login lockout (`TRUST_X_REAL_IP`). That is safe because NGINX overwrites it on every request and the app server listens only on `127.0.0.1` (or a local socket).
- **Login lockout:** besides the rate limit, Django (django-axes) locks a username out for 15 minutes after five wrong passwords from one address; trying again meanwhile doesn't extend it. A success clears the count. To lift a lockout early: `uv run --no-dev python manage.py axes_reset_username <username>` with the username in lower case (attempts are stored that way), or `axes_reset` for all, from `beara_bones/` with the production settings.
- **A forgotten password:** from `beara_bones/`, run `uv run --no-dev python manage.py changepassword <username>` and type the new password twice. Nothing shows while you type. A good answer is "Password changed successfully". If five wrong tries have locked the account, lift the lockout as above.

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
2. `manage.py check --deploy`: stops on any settings error. It doesn't open the database: step 3 is the first that does. Warnings are printed but don't stop it. Then a plain `check` with `.venv-web`, which stops if the site needs a package it lacks.
3. `manage.py backup_db`: dumps the database to `backups/` before `migrate` can change it, and stops if it can't reach it.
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
- **A migration ran:** the new version stays in place, because the old code might not work with the changed database. The message ends in "It needs you". Follow [When the site is down](#when-the-site-is-down), whether the football page opens or not. It also tells you whether the old code can work with the change. If it can't, don't restore a copy of the database by yourself, as that loses what has been added since: see [part C of the project map](PROJECT_MAP.md#how-to-undo-a-release-today).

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
3. Show Claude a screenshot of the last lines, and the one of the error if you took it. Say which part you were in. Cut out anything personal first, such as a name, an e-mail address, or a long row of letters and signs (a password's stored form, or a key). If you can't tell, describe it instead. Delete the screenshots afterwards.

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

It may ask for your password. You don't need to understand the answer. Scroll up to the last line with `Error:` in it (not `[ERROR]`), if there is one, take a screenshot there for Claude, and cut out anything personal, such as a name or an e-mail address.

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

Does the site still open, and is the About me page shown? First read [Before you undo the release that added the About me page](#before-you-undo-the-release-that-added-the-about-me-page).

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
   - It lists `beara_bones/home/migrations/0002_drop_learning_vault.py`, and otherwise only files in `beara_bones/learning/`: the old version can work with that ([why](#the-learning-vaults-removal-once-after-the-release-that-removes-it)). Go to step 4.
   - It lists anything else: the database changed. Ask how:

     ```bash
     git diff GOOD HEAD -- '*/migrations/*' | grep '^+' | grep -oE 'migrations\.[A-Z]\w+' | sort -u
     ```

     - "fatal": as above.
     - You see at least one of `migrations.AddField`, `migrations.AddIndex` and `migrations.CreateModel`, and nothing else except `migrations.Migration`: things were only added, and the old version can work with that. Go to step 4.
     - Anything else, also when it prints nothing: [stop](#what-stop-means). This release may have removed or changed something in the database that the old version needs. **Don't press Revert on GitHub.** The site stays as it is until Claude helps, and there is nothing else to try.

4. **Go back.**

   **First: does GOOD have the download rule?** The rule refuses a football download that has lost games or results. Type this with your code in place of GOOD:

   ```bash
   git cat-file -e GOOD:football/comparison.py 2>/dev/null && echo 'HAS THE RULE' || echo 'NO RULE'
   ```

   - `HAS THE RULE`: go on to the box with `git reset`, below.
   - `NO RULE`: first keep the old downloads. Such a version deletes every download over 90 days old but the newest of each season. That can include full copies that the rule kept, and they can't be got back. Type this first, and **write down what it prints,** or "nothing" (if it says 3650, keep what you wrote down before):

     ```bash
     grep '^FOOTBALL_RAW_RETENTION_DAYS=' .env
     ```

     Then type this:

     ```bash
     sed -i '/^FOOTBALL_RAW_RETENTION_DAYS=/d' .env && printf '\nFOOTBALL_RAW_RETENTION_DAYS=3650\n' >> .env
     grep '^FOOTBALL_RAW_RETENTION_DAYS=' .env
     make restart-services
     ```

     You should see `FOOTBALL_RAW_RETENTION_DAYS=3650`. If you don't: [stop](#what-stop-means). If only `make restart-services` fails, go on, as step 5 restarts the programs again. If step 5 fails too, tell Claude before 23:45 Spain time.

     **Put it back only when a version with the rule is live again.** Claude will say when. Keep a screenshot of this part, as it can leave GitHub's page when the release is taken out. To put it back: `sed -i '/^FOOTBALL_RAW_RETENTION_DAYS=/d' .env`, then, only if you wrote down a line, `echo 'THAT LINE' >> .env`, and then `make restart-services`.

   **Then go back.** Type this with your code in place of GOOD, and only once. A second time would empty the list that step 6 needs.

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

## Restore a database backup

**Have you begun already, and signed in again or lost your place?** Type [the first block](#step-0-sign-in-and-choose-the-backup), then go to [Where am I?](#where-am-i)

The **database** is where the site keeps its accounts, its settings, the history of its football updates and the text of the About me page. A **backup** is a copy of it, made at one moment. To **restore** a backup is to put that copy in the place of the database that the site uses now. This page calls that one **the live database**.

These steps load the backup beside the live database, look at it there, and then swap the two names. The live database isn't deleted, so a bad backup can't cost you anything. Until the swap, in step 7, you can [give up](#give-up-before-the-swap) at any point. After it, you can swap back.

### Is a restore what you need?

- **You don't know who or what did the damage:** not yet. [Stop](#what-stop-means), and ask Claude first. If somebody got in, a restore lets them in again, with the password from the day of the backup.
- **Accounts or settings were deleted or spoiled, and you can't put them right by hand:** yes.
- **Football results are wrong or missing:** no. They can be built again without a restore. Type [the first block](#step-0-sign-in-and-choose-the-backup), then `make rebuild-football`. Good is a last line that says "Rebuild completed.", and just above it one with "0 failed; published 17 tables", or another number of tables. Anything else: [stop](#what-stop-means).
- **The site is down:** not yet. Go to [When the site is down](#when-the-site-is-down) first, which finds out why.
- **A release removed or changed something in the database:** no. Step 4 would do the same to the backup. [Stop](#what-stop-means), and ask Claude.
- **The releases were paused before you began here,** for example because somebody went back to an older version of the site: [stop](#what-stop-means), and ask Claude. The end of these steps takes the pause off, and the Pi would bring the newer version back. Not sure? Type [the first block](#step-0-sign-in-and-choose-the-backup), then `ls .deploy-hold`. "No such file" means that there is no pause.
- **The Pi or its disk is lost:** go to [After losing the Pi](#after-losing-the-pi).

**What it costs:**

- Changes to accounts and settings since the backup are lost, and so is the history of football updates since then. Football results aren't: step 8 builds them again.
- Everybody has to sign in again, with the password from the day of the backup.
- The About me text goes back to the day of the backup. The page is then hidden until you have read it and ticked its box again (step 8).
- The site is down from step 6 to step 8.

**When to begin:** between 05:00 and about 21:00 Spain time. The nightly jobs run from 23:30 to 05:00, and you must be done by then. Nobody has timed a restore on the Pi, so 21:00 is a guess.

**Good to know:**

- You can copy each grey box whole. After pasting it, press Enter. Do one box at a time, and wait until you can type again.
- Many boxes end in a word in capitals, such as `CREATED`. The list below the box says what to do then. Lines that begin with `INFO` or `warning`, and "could not change directory", don't matter.
- "type the first block again" in an answer: nothing was done. Type [the first block](#step-0-sign-in-and-choose-the-backup), then the same box again.
- `sudo` runs a command as the Pi's administrator. It may ask for a password: see [Good to know](#good-to-know) further up. After "3 incorrect password attempts" it has done nothing: type the same box again.
- A line with only `>`: part of the box is missing. Press Ctrl and C, and copy the whole box again.
- If an answer isn't in the list: [stop](#what-stop-means). Before step 6, the site isn't affected. From step 6 on it may be down: start it first, with only item 1 of [Give up](#give-up-before-the-swap).
- An AI tester has followed these steps on [a private copy](releases/no-lost-data/restore-trial.md), and the project's automatic checks type the commands. Nobody has done a whole restore on the Pi.

### Step 0. Sign in, and choose the backup

1. **Sign in to the Pi and type this, the first block.** It is needed again after every new sign-in, also after a dropped connection:

   ```bash
   cd "$(systemctl show -p WorkingDirectory --value beara-self-deploy | grep . || echo /srv/beara_bones)"
   DB=$(sed -n 's/^DB_NAME=//p' .env | tr -d "\"'"); echo "$DB"
   site() { (cd beara_bones && DB_NAME="$1" DJANGO_SETTINGS_MODULE=beara_bones.settings.prod uv run --no-dev python manage.py "${@:2}"); }
   keep() { [ ! -s ~/beara-restore/backup.sql.gz ] || cmp -s ~/beara-restore/backup.sql.gz "backups/$(cat ~/beara-restore/name)" || { mkdir -m 700 -p ~/kept-backups && mv ~/beara-restore/backup.sql.gz ~/kept-backups/"$(cat ~/beara-restore/name)"; }; }
   left() { site "$DB" dbshell -- -X -At -P pager=off -v ON_ERROR_STOP=1 -c "SELECT coalesce(string_agg(datname, ', ' ORDER BY datname), 'NOTHING LEFT') FROM pg_database WHERE datname IN ('restored_' || current_database(), 'before_restore_' || current_database())"; }
   unswapped() { case "$(left)" in *"NOTHING LEFT" | *"restored_$DB") ;; *"before_restore_$DB") echo 'ALREADY SWAPPED'; false ;; *) false ;; esac; }
   nospare() { case "$(left)" in *before_restore_*) echo 'OLD DATABASE THERE'; false ;; ?*) ;; *) false ;; esac; }
   ```

   It goes to the project's folder and prints the name of the live database, such as `beara_bones`. The other boxes put that name in by themselves.

   - One name: go on to item 2. **If a later step sent you here, go back to that step.** Lost your place? [Where am I?](#where-am-i)
   - "No such file or directory": the project is in another folder. Type `cd`, a space and that folder's name, then the box without its first line.
   - "Permission denied": you are signed in as another user than the project's. Sign in as that one, and type the box again.

2. **See whether an earlier restore left something behind:**

   ```bash
   : "${DB:?type the first block again}"; left
   ```

   - `NOTHING LEFT`: go on.
   - A name that begins with `before_restore_`: that is the old database of an earlier restore. While it is there, this restore can't swap the names. Go through these in order:
     1. Look at the four things in [Later](#later-delete-the-old-database), but type nothing there yet. If the first three aren't all true: [stop](#what-stop-means).
     2. The fourth saves a new backup, and the Pi then deletes the oldest of its ten. If you may need that one: [stop](#what-stop-means).
     3. Do the whole of [Later](#later-delete-the-old-database), **but not its last box**. In its place, do item 2 of [Give up](#give-up-before-the-swap): it deletes a `restored_` database too, if there is one, and never the last copy of a backup.
     4. Come back here, and type this box again.
   - Only a name that begins with `restored_`: a restore was begun and not ended. To go on with it, go to [Where am I?](#where-am-i) To begin afresh, do item 2 of [Give up](#give-up-before-the-swap), come back here, and type this box again.

3. **See which backups there are:**

   ```bash
   ls -1 backups/
   ```

   Each line is a file's name, such as `beara_bones-20261228T033000Z.sql.gz`. That is the database's name, the date (28 December 2026) and the time (03:30). **The time is in UTC, not Spain time.** Spain is one hour ahead of UTC in winter, and two in summer.

   The newest is at the bottom.

   - The names begin with the name that the first block printed: choose the newest file from before the trouble began.
   - They begin with another name: after [losing the Pi](#after-losing-the-pi), that is the old Pi's name for its database, so go on. Otherwise [stop](#what-stop-means).
   - None is old enough: the Pi keeps only the newest ten. If you have an older one somewhere else, copy it into `backups/` first. Only use a file that has always been in your own hands. For one in `~/kept-backups`, type `cp ~/kept-backups/* backups/`, then the box above again.

4. **Say which one you chose.** This asks for the file's name:

   ```bash
   read -r -p 'File name: ' F
   ```

   Type or paste the whole name as it stands in the list, without quote marks, and press Enter. It prints nothing more.

5. **Copy it to a safe place.** Every release makes a new backup and removes the oldest, so yours could go while you work:

   ```bash
   mkdir -m 700 -p ~/beara-restore
   : "${DB:?type the first block again}"; keep && rm -f ~/beara-restore/backup.sql.gz ~/beara-restore/name ~/beara-restore/load.log && cp "backups/${F:?do item 4 first}" ~/beara-restore/backup.sql.gz && echo "$F" > ~/beara-restore/name; ls ~/kept-backups/* 2> /dev/null
   ```

   - It prints nothing: go on to step 1. The copy is in `~/beara-restore`, a folder that only you can open. The `~` stands for your own folder on the Pi.
   - It prints only names of files in `kept-backups`: go on too. [Give up](#give-up-before-the-swap), item 2, says what they are.
   - "No such file or directory", or "do item 4 first": do items 4 and 5 again.

### Step 1. Pause the releases

The Pi installs new versions by itself, and that would get in the way now. An empty file called `.deploy-hold`, **the pause**, stops it. Nothing reminds you of the pause, so set a reminder on your phone.

1. **Put the pause on:**

   ```bash
   ls deploys.log && touch .deploy-hold
   systemctl is-active beara-self-deploy
   ```

   - `deploys.log`, then `inactive` or `failed`: the pause is on, and the Pi isn't at work. Go on. `failed` only means that its last look found something wrong.
   - `activating`: the Pi is at work. Wait a minute and type the last line again. If it still says so after 45 minutes: [stop](#what-stop-means).
   - "No such file or directory": you may be in another folder, and there is no pause. Type [the first block](#step-0-sign-in-and-choose-the-backup), then this box again. If the first block printed a name, and this box still says so, this Pi has never released anything by itself yet. Type `touch deploys.log`, then this box again.

2. **See whether a football update is running:**

   ```bash
   flock -n data/football/.refresh.lock true; case $? in 0) echo FREE ;; 1) echo BUSY ;; *) echo 'type the first block again' ;; esac
   ```

   - `FREE`: none is running. Go on to step 2.
   - `BUSY`: wait ten minutes and type it again. If it still says so after two hours: [stop](#what-stop-means).

### Step 2. Check the backup

This looks for damage, and for the words that every whole backup ends with:

```bash
(set -o pipefail; gunzip -c ~/beara-restore/backup.sql.gz | tail -n 12 | grep -q 'PostgreSQL database dump complete') && echo "WHOLE: $(cat ~/beara-restore/name)" || echo "BAD: do not use $(cat ~/beara-restore/name)"
```

- `WHOLE`, and the name of the file that you chose: go on to step 3. That means complete, not safe.
- `WHOLE`, and another name: go back to [step 0](#step-0-sign-in-and-choose-the-backup), item 4.
- `BAD`: the file is damaged, cut short or missing. Nothing is lost, as the live database hasn't been touched. Go back to [step 0](#step-0-sign-in-and-choose-the-backup), item 4, and take the next older file. If there is none, [give up](#give-up-before-the-swap) and ask Claude.

### Step 3. Load it beside the live database

The site stays up during this step.

1. **Is there room on the disk?**

   ```bash
   df -h /var/lib/postgresql
   site "${DB:?type the first block again}" dbshell -- -X -At -P pager=off -c "SELECT 'The live database: ' || pg_size_pretty(pg_database_size(current_database()))"
   ```

   The first answer has the free room, under `Avail`. The last line has the size of the live database. `G` or `GB` is a thousand times `M` or `MB`.

   - At least three times that size is free: go on.
   - Less: delete nothing to make room. [Give up](#give-up-before-the-swap), and ask Claude.

2. **Make a new, empty database.** Its name is `restored_` and then the live name:

   ```bash
   : "${DB:?type the first block again}"; nospare && echo "SELECT format('CREATE DATABASE %I OWNER %I TEMPLATE template0 ENCODING %L LC_COLLATE %L LC_CTYPE %L', 'restored_' || datname, pg_get_userbyid(datdba), pg_encoding_to_char(encoding), datcollate, datctype) FROM pg_database WHERE datname = :'db' \gexec" | sudo -u postgres psql -X -q -v ON_ERROR_STOP=1 -v db="${DB:?type the first block again}" && rm -f ~/beara-restore/load.log && echo CREATED || echo 'NOT CREATED'
   ```

   - `CREATED`: **skip the next box,** and go on to item 3.
   - `NOT CREATED`, with `OLD DATABASE THERE` above it: nothing was made, as there is a `before_restore_` database. **Have you swapped this time?** Go to [Where am I?](#where-am-i) Otherwise an earlier restore left it: do what [step 0](#step-0-sign-in-and-choose-the-backup), item 2, says about it. Then go on at step 0, item 3: "Give up" has deleted the copy of the backup and taken the pause off.
   - `NOT CREATED`, with "already exists" above it: one is left from an earlier try. Delete it with the box below, then type the box above again.
   - `NOT CREATED`, with anything else above it: type [the first block](#step-0-sign-in-and-choose-the-backup), then this box again. If it says so again: [stop](#what-stop-means).

   **Only to delete one that is left over:**

   ```bash
   sudo -u postgres dropdb --if-exists "restored_${DB:?type the first block again}" && rm -f ~/beara-restore/load.log && echo DELETED || echo 'NOT DELETED'
   ```

   - `DELETED`: go on as you were told.
   - `NOT DELETED`, with "is being accessed by other users" above it: a load is still running. Type `tail -f ~/beara-restore/load.log`, and wait for its last word, as item 3 says. Then type this box again.

3. **Load the backup into it:**

   ```bash
   : "${DB:?type the first block again}"; grep -qsx LOADED ~/beara-restore/load.log || (nohup flock -n ~/beara-restore/load.lock bash -c "exec > ~/beara-restore/load.log 2>&1; set -o pipefail; cd beara_bones && gunzip -c ~/beara-restore/backup.sql.gz | DB_NAME=restored_$DB DJANGO_SETTINGS_MODULE=beara_bones.settings.prod uv run --no-dev python manage.py dbshell -- -X -q -o /dev/null -v ON_ERROR_STOP=1 -v VERBOSITY=terse --single-transaction && echo LOADED || echo 'LOAD FAILED'" > /dev/null 2>&1 &); sleep 2; tail -f ~/beara-restore/load.log
   ```

   The screen can stay empty for some minutes. Wait until the last line says `LOADED` or `LOAD FAILED`.

   **After that word, press Ctrl and C. Until you do, no box works.** No Ctrl key? Close the app instead, sign in again and type the first block: then the boxes work too. Both stop only the lines on your screen, not the load.

   **If the connection drops, the load goes on.** Sign in, type [the first block](#step-0-sign-in-and-choose-the-backup), and then only `tail -f ~/beara-restore/load.log`. Typing the box again does no harm: it never loads a backup twice.

   - `LOADED`: go on to step 4.
   - "No such file or directory", with or without `LOAD FAILED`: type [the first block](#step-0-sign-in-and-choose-the-backup), then this box again. If it says so again, the copy of the backup isn't there, and there is nothing to load. Go back to [step 0](#step-0-sign-in-and-choose-the-backup), item 4.
   - `LOAD FAILED`, and a line above it has `role "…" does not exist` or `must be able to SET ROLE "…"`: the live database hasn't been touched. The backup belongs to a database user with another name than this Pi's, and an older file would fail in the same way. Delete the new database with the second box of item 2. On a new Pi, go to [After losing the Pi](#after-losing-the-pi), item 3. On any other, [give up](#give-up-before-the-swap), and ask Claude.
   - `LOAD FAILED`, with anything else above it: the live database hasn't been touched. Take a screenshot of the lines above it for Claude, and **cut out anything personal**, such as a name, an e-mail address, or a long row of letters and signs (a password's stored form, or a key). Then delete the new database with the second box of item 2, and do this step again from item 1. If it fails again, delete it once more and take the next older file, from [step 0](#step-0-sign-in-and-choose-the-backup), item 4.
   - Neither after an hour: [stop](#what-stop-means). The site isn't affected.

### Step 4. Make the restored database ready

1. **Bring it up to the version that the site runs:**

   ```bash
   site "restored_${DB:?type the first block again}" migrate
   ```

   - The last line is "No migrations to apply." or ends in `OK`: go on. (A migration is a recorded change of the database.)
   - "Error" in the last lines: [give up](#give-up-before-the-swap), and ask Claude.

2. **Sign everybody out of it, and hide the About me page.** Otherwise a browser that was signed in on the day of the backup would be let in again. And the backup could show words on the About me page that you have hidden or removed since. The same box makes sure that no browser shows an old football page that it has kept. It also stops an About me form, opened before the restore, from showing the page again when saved:

   ```bash
   site "restored_${DB:?type the first block again}" dbshell -- -X -At -P pager=off -v ON_ERROR_STOP=1 -c "DELETE FROM django_session" -c "UPDATE home_aboutme SET shown = false, saved_at = now(), saved_form = ''" -c "SELECT setval(pg_get_serial_sequence('serving.publish_log', 'id'), extract(epoch FROM now())::bigint)" && echo READY || echo 'NOT READY'
   ```

   - `READY`: go on.
   - `NOT READY`: type the box again. If it says so again, [give up](#give-up-before-the-swap), and ask Claude.

3. **Your password is the one from the day of the backup. Change it now if you have changed it since, or if you don't know who or what did the damage.** Otherwise the old one works again, also for somebody who shouldn't have it. Type this with the name that you sign in with in place of NAME:

   ```bash
   site "restored_${DB:?type the first block again}" changepassword NAME
   ```

   If neither is so, go on to step 5. The box asks for the new password twice, and nothing shows while you type.

   - "Password changed successfully": go on to step 5.
   - "does not exist": the name is mistyped. Step 5 lists the names.
   - A line that says what is wrong with the new password: it asks again by itself.
   - "Aborting": nothing has changed. Type the box again.

### Step 5. Compare the two

```bash
for d in "${DB:?type the first block again}" "restored_$DB"; do site "$d" dbshell -- -X -x -P pager=off -c "SELECT current_database() AS database, (SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public') AS tables, (SELECT count(*) FROM data_league) AS leagues, (SELECT string_agg(username || CASE WHEN is_superuser OR is_staff THEN ' (administrator)' ELSE '' END || CASE WHEN is_active THEN '' ELSE ' (closed)' END, ', ' ORDER BY username) FROM auth_user) AS accounts"; done
```

First comes the live database, then the restored one. `(administrator)` means that the account has rights in the site's admin, the pages where accounts and settings are changed. Look at the restored one:

- It has as many `tables` as the live one, the `leagues` that the site had on the day of the backup, and under `accounts` only your own: go on to step 6. (`leagues` is only a number. Whether a league's name or settings are right again, you see in step 8.)
- The same, with other accounts that you know: do what stands below this list, then go on to step 6.
- It has a name that you don't know: somebody may have got in. [Give up](#give-up-before-the-swap), and ask Claude.
- Something is missing from it: [give up](#give-up-before-the-swap). Then begin again with another backup, or ask Claude.
- Only the live one gives an "ERROR": that can be the trouble that you are mending. Go by the restored one alone.

**Only if other people have accounts:** the backup brings back who could sign in on that day, with the old password and rights. Compare the two lists: `(closed)` means that nobody can sign in with that account. What you have changed on purpose since the backup, do again now:

- **You changed the password of an account:** do [step 4](#step-4-make-the-restored-database-ready), item 3, with its name.
- **You closed or deleted an account, or took its rights away:** close it with these two boxes. The first asks for its name, not yours. Type it as the list shows it, and press Enter:

  ```bash
  read -r -p 'Account name: ' A
  ```

  ```bash
  echo "UPDATE auth_user SET is_active = false, is_staff = false, is_superuser = false WHERE username = :'name' RETURNING 'CLOSED: ' || username" | site "restored_${DB:?type the first block again}" dbshell -- -X -q -At -v ON_ERROR_STOP=1 -v name="${A:?type the box above first}" | grep '^CLOSED: ' || echo 'NOT CLOSED'
  ```

  - `CLOSED:` and the name: nobody can sign in with it, and it has no rights any more. After step 8 you can delete it in the site's admin, or open it again. **Was it your own?** You would be locked out: [give up](#give-up-before-the-swap), and begin again.
  - `NOT CLOSED`: nothing was done. Look at the name again, also at its capitals, and type both boxes again. If it says so again, [give up](#give-up-before-the-swap), and ask Claude.

### Step 6. Stop the site

**Don't begin this step after 23:00 Spain time.** Leave everything as it is, and go on here after 05:00. The site is up, and the restored database can wait.

1. **Check again that no football update is running.** It must say `FREE`. If it says `BUSY`, wait ten minutes and type it again:

   ```bash
   flock -n data/football/.refresh.lock true; case $? in 0) echo FREE ;; 1) echo BUSY ;; *) echo 'type the first block again' ;; esac
   ```

2. **See what is running:**

   ```bash
   systemctl is-active beara-web beara-worker beara-dagster.target
   ```

   It prints three words, in this order: the site, its worker (which runs the updates that you start yourself) and Dagster (which runs the nightly one). **Write down which of the three say `active`.** `activating` or `failed` counts too: that one should be running. Leave the names of the others out of every box from here on.

3. **Stop them.** The site is down from now until step 8:

   ```bash
   sudo systemctl stop beara-web beara-worker beara-dagster.target
   ```

   It prints nothing, and can take a minute and a half.

4. **Check that they have stopped:**

   ```bash
   systemctl is-active beara-web beara-worker beara-dagster.target
   ```

   - None says `active`: go on to step 7.
   - One still does: do items 3 and 4 again. If it still does, [give up](#give-up-before-the-swap), and ask Claude.

### Step 7. Swap the names

The live database gets `before_restore_` in front of its name, and the restored one gets the live name. Either both happen or neither:

```bash
sudo -u postgres psql -X -q -v ON_ERROR_STOP=1 --single-transaction -c "ALTER DATABASE \"${DB:?type the first block again}\" RENAME TO \"before_restore_$DB\"" -c "ALTER DATABASE \"restored_$DB\" RENAME TO \"$DB\"" && echo SWAPPED || echo 'NOT SWAPPED'
```

- `SWAPPED`: go on to step 8.
- `NOT SWAPPED`: nothing has changed. Look at the lines above it:
  - "is being accessed by other users": something is still connected. Go on below this list.
  - "does not exist" or "already exists": go to [Where am I?](#where-am-i)
  - "3 incorrect password attempts": type the box again.
  - Anything else: [give up](#give-up-before-the-swap), which starts the site again, and ask Claude.

**Only if something is still connected,** this shows what it is:

```bash
echo "SELECT datname AS database, usename AS account, application_name AS program, backend_start AS since FROM pg_stat_activity WHERE datname IN (:'db', 'restored_' || :'db', 'before_restore_' || :'db')" | sudo -u postgres psql -X -x -P pager=off -v ON_ERROR_STOP=1 -v db="${DB:?type the first block again}"
```

- "(0 rows)": it has gone. Swap again.
- `program` is `psql`: a window in which you typed something is still open. Close it, and swap again.
- `program` is `pg_dump`: a backup is being made. Wait five minutes, and swap again.
- `program` is empty: it is probably the site, its worker or Dagster. Do step 6 again **from item 3, with the names you wrote down before**, and swap again.
- Anything else, or it is still there after the third try: [give up](#give-up-before-the-swap), and tell Claude what the answer says.

### Step 8. Start the site, and look

This starts the site, and builds the football tables again from the data on the Pi. Until then they are as old as the backup:

```bash
sudo systemctl start beara-web beara-worker beara-dagster.target && make publish-marts
```

It takes a few minutes. Look at the last lines:

- One begins with "published 17 tables", or another number: go on.
- "Another pipeline run is in progress": wait ten minutes, and type only `make publish-marts`.
- "Unit … not found": this Pi doesn't have that one. Type the whole box again without its name.
- Anything else: type [the first block](#step-0-sign-in-and-choose-the-backup), then the whole box again, which does no harm. If it fails again, go on and look at the site all the same. If the site works, it has the football results from the day of the backup: [stop](#what-stop-means), and show Claude the last lines.

**Only now look at the site:**

1. Reload the [football page](#what-the-words-mean). It must show its league table.
2. Sign in, with "Owner sign-in" at the bottom of the page and the password from step 4.
3. See whether what you restored for is right again, such as an account that had been deleted.

- All three are right: do what stands below about the About me page. It ends by sending you to step 10.
- One of them isn't: wait two minutes and try again. If it still isn't, go on to step 9.

**The About me page is hidden now.** If you want it shown again, do this now or later: it stays hidden until you do. If you don't want it shown, leave it.

1. Sign in, and open [the About me form](https://itsbillw.eu/admin/home/aboutme/) at `/admin/home/aboutme/`. (On another server, use its own address.)
2. Read every part. Open each of the five lists, and each job, too. The words are as they were on the day of the backup: take out what you have removed since, and type in again what is missing.
3. Tick "Show this page to visitors".
4. Press Save. Good is "Saved. Visitors can see this now." If it says "Saved. Only you can see this.", the box isn't ticked: tick it, and save again.

If the form doesn't open or refuses to save, the page stays hidden, and nothing is lost by asking Claude.

Did [After losing the Pi](#after-losing-the-pi), item 8, send you here? Then go back there, to item 9. **Otherwise go on to step 10,** also if you leave the page hidden or show it later.

### Step 9. Only if something is wrong: swap back

This puts the old database back as it was. What has changed on the site since step 8 is lost.

**Not [after losing the Pi](#after-losing-the-pi):** the old database is the empty one there, so [stop](#what-stop-means) instead.

1. If you have taken the pause off already, do [step 1](#step-1-pause-the-releases) again, then come back here.

2. **Stop the site again,** with the same names as in step 6:

   ```bash
   sudo systemctl stop beara-web beara-worker beara-dagster.target
   ```

   It prints nothing, and can take a minute and a half.

3. **Swap back:**

   ```bash
   sudo -u postgres psql -X -q -v ON_ERROR_STOP=1 --single-transaction -c "ALTER DATABASE \"${DB:?type the first block again}\" RENAME TO \"restored_$DB\"" -c "ALTER DATABASE \"before_restore_$DB\" RENAME TO \"$DB\"" && echo 'SWAPPED BACK' || echo 'NOT SWAPPED BACK'
   ```

   - `SWAPPED BACK`: go on.
   - `NOT SWAPPED BACK`: nothing has changed. Don't go on: do what [step 7](#step-7-swap-the-names) says about the lines above it, **but swap with the box here, not the one in step 7**. Only where it says to give up, do item 4 instead, and then [stop](#what-stop-means).

4. **Start the site:**

   ```bash
   sudo systemctl start beara-web beara-worker beara-dagster.target
   ```

   Give it two minutes, reload the football page, and sign in again. For up to ten minutes, the page can still show what the rejected copy held. If it doesn't open, go to [When the site is down](#when-the-site-is-down).

5. **Only after `SWAPPED BACK`, delete the copy that you rejected.** It is called `restored_…` again. Do item 2 of [Give up](#give-up-before-the-swap), which takes the pause off too. Then tell Claude what was wrong.

### Step 10. Take the pause off

```bash
rm .deploy-hold
ls .deploy-hold deploys.log
```

- It lists `deploys.log`, and says that there is no `.deploy-hold`: the restore is done.
- It finds neither: you are in another folder, and the pause is still on. Type [the first block](#step-0-sign-in-and-choose-the-backup), then this box again.
- Anything else: [stop](#what-stop-means).

Two things are left on the Pi: the old database, and the copy of the backup. Both hold personal data, so don't keep them longer than you need. Set a reminder on your phone for tomorrow, to do the next part.

### Later: delete the old database

**Point of no return. After this you can't swap back.** Go on only when all four are true:

1. The football page shows its league table.

2. You can sign in, and what you restored for is right again.

3. One football update has finished well since the restore. The nightly one runs at 23:45. [How this works](https://itsbillw.eu/data/how-it-works) lists the newest runs: they must be from after the restore, and say "Passed". (On another server, use its own address.)

4. A new backup has just been saved. The Pi then deletes the oldest of its ten: if you may need that one, [stop](#what-stop-means). Otherwise type [the first block](#step-0-sign-in-and-choose-the-backup), then this. It must end in "Backed up the database to" and a file's name:

   ```bash
   make backup-db
   ```

**Now delete the old database:**

```bash
sudo -u postgres dropdb "before_restore_${DB:?type the first block again}" && echo DELETED || echo 'NOT DELETED'
```

- `DELETED`: go on.
- `NOT DELETED`, with "does not exist" above it: it has gone already. Go on.
- Anything else: [stop](#what-stop-means). The site isn't affected.

**Then delete the copy of the backup:**

```bash
rm -f ~/beara-restore/backup.sql.gz ~/beara-restore/name ~/beara-restore/load.log ~/beara-restore/load.lock && rmdir ~/beara-restore
```

It prints nothing, or "No such file or directory" if the copy has gone already. Then you are done. If there is a file in `~/kept-backups`, ask Claude whether it can go. If another step sent you here, go back to it.

### Where am I?

Type [the first block](#step-0-sign-in-and-choose-the-backup), then this. It changes nothing:

```bash
if [ ! -f beara_bones/manage.py ]; then echo "Pause: can't tell, type the first block again"; elif [ -e .deploy-hold ]; then echo "Pause: ON"; else echo "Pause: off"; fi
[ -s ~/beara-restore/backup.sql.gz ] && echo "Copy of the backup: there" || echo "Copy of the backup: not there"
[ ! -e ~/beara-restore/load.lock ] || flock -n ~/beara-restore/load.lock true && echo "Load: not running" || echo "Load: RUNNING"
echo "Last load: $(tail -n 1 ~/beara-restore/load.log 2> /dev/null || echo none)"
echo "Site, worker, Dagster: $(systemctl is-active beara-web beara-worker beara-dagster.target | paste -sd ' ')"
echo "SELECT datname FROM pg_database WHERE datname IN (:'db', 'restored_' || :'db', 'before_restore_' || :'db') ORDER BY 1" | sudo -u postgres psql -X -At -P pager=off -v ON_ERROR_STOP=1 -v db="${DB:?type the first block again}"
```

The last lines are the names of the databases that exist, out of three: the live one, which is the name that the first block printed, `restored_…` and `before_restore_…`.

`Pause: can't tell` means that you are in another folder. Type [the first block](#step-0-sign-in-and-choose-the-backup), then this box again.

**If the first word after "Site, worker, Dagster" isn't `active`, the site is down.** Start it now, whatever else you see here, with only item 1 of [Give up](#give-up-before-the-swap). That does no harm: step 6 stops it again.

Then read this table from the top, and take the first row that fits:

| What it shows                                                                       | What it means, and where to go                                                                                                                                                                                                                                                                                                                                                                        |
| ----------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| The live name isn't in the list                                                     | This shouldn't happen. [Stop](#what-stop-means)                                                                                                                                                                                                                                                                                                                                                       |
| `Load: RUNNING`                                                                     | The backup is being loaded. Type the box again every few minutes, until it says `not running`. Then take the row that fits                                                                                                                                                                                                                                                                            |
| All three names                                                                     | `before_restore_…` is left from an earlier restore, and is in the way of step 7. Do [Later](#later-delete-the-old-database), **but not its last box:** keep the copy of the backup. Then type the box of "Where am I?" again. If the four things there aren't all true: [stop](#what-stop-means)                                                                                                      |
| Live and `before_restore_…`, and `Last load: LOADED`, and the pause is `ON`         | You have swapped. Go to [step 8](#step-8-start-the-site-and-look), or on a new Pi to item 8 of [After losing the Pi](#after-losing-the-pi). (Had you already ended that restore with step 10? Then the pause is on for another reason: [stop](#what-stop-means))                                                                                                                                      |
| Live and `before_restore_…`, and `Last load: LOADED`, and the pause is `off`        | **Have you swapped, but not yet done step 8?** Go to [step 8](#step-8-start-the-site-and-look), or on a new Pi to item 8 of [After losing the Pi](#after-losing-the-pi). Otherwise the last restore is done, and only [Later](#later-delete-the-old-database) is left: do that before you begin another                                                                                               |
| Live and `before_restore_…`, and another `Last load`                                | **Has step 7 said `SWAPPED` to you this time?** Go to [step 8](#step-8-start-the-site-and-look). Otherwise nothing is loaded, and `before_restore_…` is left from an earlier restore. Do [Later](#later-delete-the-old-database), **but not its last box:** keep the copy of the backup. Then type the box of "Where am I?" again. If the four things there aren't all true: [stop](#what-stop-means) |
| Live and `restored_…`, and you were in step 9                                       | Go to [step 9](#step-9-only-if-something-is-wrong-swap-back), item 4                                                                                                                                                                                                                                                                                                                                  |
| Live and `restored_…`, and `Last load: LOADED`                                      | The backup is loaded, and you haven't swapped. Go to [step 4](#step-4-make-the-restored-database-ready). Doing it twice does no harm                                                                                                                                                                                                                                                                  |
| Live and `restored_…`, and another `Last load`, and the copy of the backup is there | The load failed or hasn't begun. Delete `restored_…` with the second box of [step 3](#step-3-load-it-beside-the-live-database), item 2. Then do step 3 from item 1                                                                                                                                                                                                                                    |
| Live and `restored_…`, and another `Last load`, and the copy isn't there            | There is nothing left to load. Do item 2 of [Give up](#give-up-before-the-swap), and begin again with [step 0](#step-0-sign-in-and-choose-the-backup)                                                                                                                                                                                                                                                 |
| Only live, and the copy of the backup is there, and `Last load: LOADED`             | You were in [Later](#later-delete-the-old-database). Only its last box is left                                                                                                                                                                                                                                                                                                                        |
| Only live, and the copy of the backup is there, and another `Last load`             | Nothing is loaded. Go to [step 1](#step-1-pause-the-releases), or on a new Pi without self-deploying to [step 2](#step-2-check-the-backup)                                                                                                                                                                                                                                                            |
| Only live, and the copy isn't there                                                 | No restore is under way, also if a backup is in `~/kept-backups`. If the pause is `ON` because of one, do [step 10](#step-10-take-the-pause-off). To begin one, go to [step 0](#step-0-sign-in-and-choose-the-backup)                                                                                                                                                                                 |

### Give up before the swap

This deletes the restored database and the copy of the backup, and takes the pause off. If that backup is no longer in `backups/`, the copy is kept. The live database isn't touched. After the swap, item 2 refuses, as only [step 9](#step-9-only-if-something-is-wrong-swap-back) brings the old database back.

1. **Only if you did step 6, or the site is down,** start it again, with the names that you wrote down in step 6:

   ```bash
   sudo systemctl start beara-web beara-worker beara-dagster.target
   ```

   It prints nothing. "Unit … not found": this Pi doesn't have that one. Type the box again without its name.

   **Sent here only to start the site? Go back now,** and leave out item 2.

2. **Clear up:**

   ```bash
   : "${DB:?type the first block again}"; unswapped && sudo -u postgres dropdb --if-exists "restored_$DB" && rm -f ~/beara-restore/load.log && keep && rm -f .deploy-hold ~/beara-restore/backup.sql.gz ~/beara-restore/name ~/beara-restore/load.lock && { [ ! -d ~/beara-restore ] || rmdir ~/beara-restore; } && { ls ~/kept-backups/* 2> /dev/null && echo 'GIVEN UP, COPY KEPT' || echo 'GIVEN UP'; } || echo 'NOT GIVEN UP'
   ```

   - `GIVEN UP`: everything is as it was before you began. Reload the football page, to be sure. If it doesn't open, do item 1, and give it two minutes.
   - `GIVEN UP, COPY KEPT`: the same, but the lines above name backups that were no longer in `backups/`. Each can be the last copy, so it is now in `~/kept-backups`, a folder that only you can open. [Step 0](#step-0-sign-in-and-choose-the-backup), item 3, says how to use it again. It holds personal data, so set a reminder for 90 days from now. **Ask Claude before you delete it.**
   - `NOT GIVEN UP`, with `ALREADY SWAPPED` above it: nothing was done, and the restored copy is the live database. To get the old one back, do [step 9](#step-9-only-if-something-is-wrong-swap-back). To keep the restored one, go on with [step 8](#step-8-start-the-site-and-look), or on a new Pi with item 8 of [After losing the Pi](#after-losing-the-pi). **You haven't swapped this time?** Then an earlier restore did, and has left its old database: do what [step 0](#step-0-sign-in-and-choose-the-backup), item 2, says about it.
   - `NOT GIVEN UP`, with "No such file or directory" above it: nothing was done, as you are in another folder. Type [the first block](#step-0-sign-in-and-choose-the-backup), then this box again.
   - `NOT GIVEN UP`, with "is being accessed by other users" above it: the backup is still being loaded. Wait for the last word of `tail -f ~/beara-restore/load.log`, press Ctrl and C, then type this box again.
   - Anything else: [stop](#what-stop-means).

### After losing the Pi

There is no live database to protect then, so the steps are nearly the same. **Do items 1 and 2 before you set anything up:** they find the name that the new Pi's database user must have. The **database user** is the account with which the site opens its database, not you. A backup loads only for a user with the same name as the old one.

**Was the Pi stolen, or don't you know where it is?** Whoever has it may have every key, and the accounts. Ask Claude the same day, and get this done together:

- **First copy your backups to a safe place,** before a thief can delete those off-site. Keep the passwords of the off-site encryption: nobody can read the old copies without them.
- **Change what works from anywhere:** the RapidAPI key, which pays for the football data; the Telegram token, which sends messages as the site's bot; the key of the off-site storage, which opens your copies there (your saved rclone file still holds the old one, so put the new one in it); and the push addresses of Uptime Kuma, which tell it that a job has run.
- **Never type these old ones on the new Pi:** the database password, which opens the database; the site's secret key, which protects the sign-ins; and the keys of the file store, which open the football files. The set-up in item 3 has you make new ones.
- **Change the password of every account before the swap,** with [step 4](#step-4-make-the-restored-database-ready), item 3. A thief can try to work out the old ones.
- **Tell Claude what else ran on the Pi,** as its passwords are out too.

1. **Bring the old database backups to the new Pi.** Sign in to it as the user that is going to run the site, which this guide calls `deploy`. Make a private folder for the backups. This prints nothing:

   ```bash
   mkdir -m 700 -p ~/old-backups
   ```

   Then copy the files into that folder. If they are off-site, [Restoring from off-site](#restoring-from-off-site) says how. If they are on a drive, connect it, and type `lsblk`. Find the drive by its size. Its folder is under `MOUNTPOINTS`, on the same line, or on one below it that begins with the same name, such as `sda1` under `sda`. **No folder there?** Then the Pi hasn't opened the drive. [Stop](#what-stop-means), and ask Claude. Otherwise type this, with that folder in place of `/mnt/drive`:

   ```bash
   find "/mnt/drive" -type f -name '*-20??????T??????Z.sql.gz' -exec cp {} ~/old-backups/ \; 2> /dev/null; ls -1 ~/old-backups
   ```

   It can take some minutes. At the end, `ls -1 ~/old-backups` must list names such as `beara_bones-20261228T033000Z.sql.gz`. If it doesn't, they aren't there, or they are closed to you: [stop](#what-stop-means).

2. **Read the name of the old database user:**

   ```bash
   for f in ~/old-backups/*.sql.gz; do gunzip -c "$f"; done | awk '/^ALTER .* OWNER TO /{print $NF}' | tr -d '";' | sort -u
   ```

   - One name: write it down, and go on. A line that begins with `gzip:` says that one of the files is damaged. That doesn't matter here.
   - More than one name, or none: [stop](#what-stop-means), and ask Claude which one to use.

3. **Set up the new Pi with this guide,** from [Requirements](#requirements) to [Check it](#6-check-it). That makes the site's database user and an empty live database.

   **Leave out two parts until the restore is done:** [Off-site backups and the restore test](#off-site-backups-and-the-restore-test), and [Self-deploying](#self-deploying). The first would send the empty database off-site, as the newest backup.

   **Give the database user the old name,** also where the guide writes `beara_bones` for it: after `createuser --pwprompt`, after `OWNER`, as the fourth of the five parts in `~/.pgpass`, after `psql -h 127.0.0.1 -U`, as `DB_USER` in `.env`, and in the part about off-site backups, later, after `createdb -O`. The database itself may have any name.

   **Is the new Pi set up already?** Type [the first block](#step-0-sign-in-and-choose-the-backup), then `grep '^DB_USER=' .env`.

   - It shows the old name: go on.
   - It shows another: [stop](#what-stop-means), and ask Claude to change the name of the new Pi's database user. Until then, step 3 can only end in `LOAD FAILED`.

4. **Put the backups where step 0 looks for them.** Type [the first block](#step-0-sign-in-and-choose-the-backup), then this. It also makes two folders that a new Pi doesn't have, and prints nothing:

   ```bash
   mkdir -m 700 -p backups; mkdir -p data/football
   mv ~/old-backups/*.sql.gz backups/ && rmdir ~/old-backups
   ```

5. **Bring the football files back into the file store.** If they are off-site, [Restoring from off-site](#restoring-from-off-site) says how. If they are on a drive, find its folder as item 1 says, and type this with that folder in place of `/mnt/drive`. It prints nothing:

   ```bash
   R="/mnt/drive"
   ```

   Then see in what form they are there. This only looks, and can take some minutes:

   ```bash
   : "${R:?type the box above first}"; find "$R" -type f -path '*/football/raw/*.json' 2> /dev/null | sed 's#/football/raw/.*##' | sort -u | while IFS= read -r d; do echo "R=${d@Q}"; done; find "$R" -type f -name node_key 2> /dev/null | sed 's#/node_key$##; s#^#GARAGE: #'; echo SEARCHED
   ```

   - One line that begins with `R=`: they are plain files. Type `sudo apt install -y rclone && rclone config touch`, and then that whole line. Then do item 2 of "The football files" in [Restoring from off-site](#restoring-from-off-site).
   - A line that begins with `GARAGE:`, and none with `R=`: somebody backed up the whole disk, and the files are inside the folders of Garage, the file store that this guide suggests. [Stop](#what-stop-means), and ask Claude to put them back, as [Object storage](#2-object-storage) says. **Until then, change and delete nothing on the drive.** Such a copy can be broken, and then looks like an empty store. Go on when Claude has seen the football files in the new one.
   - Only `SEARCHED`: is the drive connected, and its name right? Then type both boxes again. If it says so again, [stop](#what-stop-means): the files can be there all the same, in another form or closed to you. If they are lost, ask Claude about downloading them again.
   - Anything else, such as two lines with `R=`: [stop](#what-stop-means), and ask Claude which to take.

6. **Do step 0, and leave out step 1,** unless self-deploying is set up already. Choose the newest file from before you lost the old Pi. A newer one could hold the new Pi's empty database.

7. **Do steps 2 to 7.** Step 5 has nothing to compare with. The live database holds only what the setting up put into it, or gives an "ERROR", so look at the restored one alone.

8. **Do step 8 with this box in place of its own,** again without the names that you left out in step 6. The file that `make publish-marts` needs went with the old Pi, so this builds everything again from the football files:

   ```bash
   sudo systemctl start beara-web beara-worker beara-dagster.target && make rebuild-football
   ```

   Nobody has timed it. If the connection drops, sign in, type the first block, and then only `make rebuild-football`. Good is a last line that says "Rebuild completed.", and just above it one with "0 failed; published 17 tables", or another number of tables. Then look at the site, as step 8 says, and read what it says there about the About me page. If it says "0 loaded, 0 empty" and "0 failed" instead, it found no football files in the store that it can use: do item 5, and then only `make rebuild-football` again. If it says so again: [stop](#what-stop-means).

9. **Leave out step 10, if you left out step 1.** Set up the two parts that you left out in item 3: first [Off-site backups and the restore test](#off-site-backups-and-the-restore-test), with the old name after `createdb -O`, then [Self-deploying](#self-deploying). If you fetched the backups from off-site, rclone and its configuration are there already. The empty database is now the spare: [delete it](#later-delete-the-old-database) when the four things there are true. If the new database has another name, the Pi never deletes the old files in `backups/`: set a reminder for 90 days from now, and ask Claude to do it then.

## Alerts

A failed pipeline run sends one Telegram message per run, and so does a failed backup or deploy. A page of the live site that fails sends one too ([ADR-0025](adr/0025-alerts-for-site-errors.md)).

**A refused download,** one that has lost games or results, is told in words of its own: what was refused, which night it is and what to do. One more message says when the league is updating again. See [When a download is refused](pipeline.md#when-a-download-is-refused).

To set the messages up:

1. Message `@BotFather` on Telegram, send `/newbot`, and copy the bot token.
2. Send any message to your new bot, then open `https://api.telegram.org/bot<token>/getUpdates` and read `chat.id` from the result.
3. Set `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` in `.env`.
4. Restart the site and the worker: `sudo systemctl restart beara-web beara-worker`.

Without them, failures are only logged.

**When a page fails,** the message gives the kind of error, the line of code, the page and the running version, and the command that shows the full error in the site's log. The same fault is normally sent once an hour. If the site can't connect to the database, nothing is sent, as a nightly backup may stop it. An Uptime Kuma monitor on `/healthz` reports that (see [Self-deploying](#self-deploying)).

**When the object store is in trouble,** two messages come instead ([ADR-0026](adr/0026-the-site-gives-up-on-the-file-store.md)):

> The file store isn't answering (14:05, Spain time). Football pages work, but some badges may show initials. I'll tell you when the site next gets an answer from it.

> The file store is answering again.

The first means that the trouble has lasted a minute or more. What to do:

1. See whether the store is running, for example with `systemctl status garage`, and what it says, with `journalctl -u garage -n 50`. If the disk is full (`df -h`), make room first.
2. Restart it, for example with `sudo systemctl restart garage`. The site needs no restart: it tries the store again by itself, a minute after its last try.
3. A minute later, reload a football page that showed initials. The site only notices that the store is back when somebody asks for a badge that it hasn't kept, and then the second message comes. Some initials can stay for a minute after that, or a little longer if the store is slow. Reload the page once more.

Good to know:

- **The site asks the store only for badges,** and it keeps each real badge for good. Once it has them all it hardly asks, so an outage can pass without these messages. The nightly update needs the store too: if it can't use it, it fails and sends a message of its own.
- Each message normally comes once. On a full disk, each of the site's two processes may send its own.
- If only saving in the store fails, the pages look as usual and these messages don't come. The site's log says "Could not store sized crest". You hear of it from the nightly update, which saves its downloads there.
- If the whole disk is full, the site can't keep its own copies either, and the "a page of the site failed" message comes, with `OSError` in it. Make room first.
- One "a page of the site failed" message during a football update can be a false alarm: somebody loaded the page just as the tables changed. Open the football page. If it is healthy, carry on. If a second one comes, it is a real fault.
- If the store answers, but calls the site's questions bad, badges that the site hasn't kept show initials, and the site sends no message. The log has the reason after "The file store gave no usable answer": `BadRequest` usually points to a wrong `S3_REGION` in `.env`. `NoSuchBucket` points to a bucket that is gone, or to a wrong name in `S3_FOOTBALL_BUCKET`.
- A badge whose file is damaged, if the site hasn't kept it, shows initials, and no message comes. The log says `ProtocolError`, as the store began to answer and broke off. The other badges aren't affected. [Replacing a crest by hand](#operations) says how to put a good file in its place; the [off-site copy](#off-site-backups-and-the-restore-test) has one, under `football/crests/`. If every file fails like this, it is the store: go by the steps above.
- The first message needs two failed tries, at least a minute and at most an hour apart, with no answer in between. So silence doesn't prove that the store is well: if hardly anyone visits, the message can come late or not at all. The time in it is when the site first noticed, not when the store stopped. Until the all-clear has come, no second message is sent, even if the store was back in between and nobody asked it. Two short failures within the hour, with nobody asking the store in between, count as one outage. Very rarely, the time of a short failure that is over stays behind for up to an hour, and a message in that hour comes early, with that time.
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

**Retention.** `make prune-raw` deletes whole pulls older than `FOOTBALL_RAW_RETENTION_DAYS` (default 90), and always keeps the newest and the fullest passed pull of every league-season, and any that can't be counted (see [How long pulls are kept](pipeline.md#how-long-pulls-are-kept)). `make prune-raw DRY_RUN=1` counts what it would delete (`-v 2` on `manage.py prune_raw` lists each pull). `run_football_pipeline` runs retention at the end of every run that is not check-only; a prune failure is logged and alerted but does not fail the run.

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
- **Logs:** `journalctl -u beara-web` and `journalctl -u beara-worker`. Server errors appear there with their tracebacks; `LOG_LEVEL` in `.env` (default `INFO`) sets how much else does. Don't set it to `DEBUG` on the server: if the supplier's key has a stray space or line end, the nightly download would write the key to the log.
- **Backups:** `make backup-db` writes `backups/<database>-<UTC time>.sql.gz`, readable only by the deploy user, and keeps the newest 10. `make deploy` makes one each time. The dump is plain SQL made by `pg_dump`. The password reaches it through a private temporary `PGPASSFILE`, so it never appears in the process list, and `backup_db` refuses to run if `pg_dump` is older than the server (an apt upgrade can leave the client behind; install `postgresql-client-17` to fix it). The dumps live on the same disk as the database; the nightly off-site copy and the twice-monthly restore test (see [Off-site backups and the restore test](#off-site-backups-and-the-restore-test)) cover that.

  To restore one, follow [Restore a database backup](#restore-a-database-backup).

- **Uptime monitoring (optional):** point `UPTIME_KUMA_URL` and `UPTIME_KUMA_STATUS_SLUG` at a public [Uptime Kuma](https://github.com/louislam/uptime-kuma) status page, and the homepage shows a live status dot for each service on it.
- **Live vitals (optional):** with [Netdata](https://www.netdata.cloud) running on the same machine, set `NETDATA_URL=http://127.0.0.1:19999` and the About page shows CPU, temperature, memory, uptime, disk and network figures, refreshed every 30 seconds. The app reads Netdata server-side and caches it for 15 seconds, so Netdata doesn't need to be reachable from outside.
- **An update that fails after going back and forward again,** with "enforced contract, columns specification is missing": delete `/srv/beara_bones/data/football/dbt/target/partial_parse.msgpack` (dbt's saved reading of the project, beside the data file) and run the update again:

  ```bash
  rm /srv/beara_bones/data/football/dbt/target/partial_parse.msgpack
  ```

  This has only been seen with two copies of the project sharing that file, never with one folder updated in place, as on the Pi.

- **CSP problems after a deploy:** set `CSP_REPORT_ONLY=true` to log violations in the browser console without blocking anything, while you find the cause.

### Hide the About me page in a hurry

**First, use the form:**

1. Open [the About me form](https://itsbillw.eu/admin/home/aboutme/), and sign in. (On another server, use its own address.)
2. Untick "Show this page to visitors".
3. Press Save.

Good is "Saved. Only you can see this." Then [check that it worked](#check-that-it-worked).

"Saved. Visitors can see this now." means that the box is still ticked: untick it, and press Save again.

"Nothing was saved. Visitors still see the page as it was." means that the page is still public, even if the tick looks off. Open the form again from the link above, change nothing but the tick, and press Save.

**Only if the form doesn't open or won't save:** sign in to the Pi. Copy the whole box, paste it, and press Enter:

```bash
cd "$(systemctl show -p WorkingDirectory --value beara-self-deploy | grep . || echo /srv/beara_bones)/beara_bones" &&
DJANGO_SETTINGS_MODULE=beara_bones.settings.prod uv run --no-dev python manage.py shell --no-imports -c "from django.utils.timezone import now; from home.models import AboutMe; print(AboutMe.objects.update(shown=False, saved_at=now(), saved_form=''))"
```

Wait until you can type again, and look at the last line:

- `1`: the page is hidden. [Check that it worked](#check-that-it-worked).
- `0`: there is no About me text in the database, so there is nothing to hide. [Check that it worked](#check-that-it-worked) all the same.
- A line with only `>`: part of the box is missing. Press Ctrl and C, and copy the whole box again.
- "No such file or directory": the project is in another folder. Type `cd`, a space, that folder's name and `/beara_bones`, and press Enter. Then paste the box's second line, and press Enter.
- "Permission denied": you are signed in as another user than the project's. Sign in as that one, and type the box again.
- Anything else: the page may still be public. Ask Claude now, and show it a screenshot of the last lines. Cut out anything personal first.

A form that you had open before this box is refused when you save it. Open it again.

#### Check that it worked

Open [the About me page](https://itsbillw.eu/about/me) in a private window, which isn't signed in. Your browser may call it "Incognito".

- "This page wandered off.": it is hidden.
- Your words: it isn't hidden. Ask Claude now.
- Anything else: wait two minutes, and reload. If it is still something else, ask Claude.

In a window where you are signed in, you still see the page. That is meant: it says "Only you can see this page."

Hiding can't take back what search engines or other people have already copied.

### Before you undo the release that added the About me page

Do this **before** you press **Revert** on GitHub, or begin [part 4 of "When the site is down"](#4-go-back-to-the-version-before). After the undo there is no form.

An undo removes the page, but the words and the tick stay in the database.

1. Open the form, as above.
2. Untick "Show this page to visitors". Otherwise the page is public at once if the release comes back.
3. Only if the words should go for good: empty every box. Then open each of the five lists, and each job, and tick "Delete" on every entry.
4. Press Save. Good is "Saved. Only you can see this."

If the form doesn't open or won't save, use [the box above](#hide-the-about-me-page-in-a-hurry) to hide the page. It doesn't remove the words. Older backups still hold them either way.

### The correct table and shared ratings (once, after the release that adds them)

Follow [its deployment plan](releases/table-and-ratings/deployment-plan.md): the steps, what you should see, when to go back and how. The same steps are in the pull request's description, because a revert takes the plan out of the project.

**The Pi can't go back by itself this time.** Its automatic way back is off whenever a release has a migration (a recorded database change), and this one has two. They change no existing table, so going back by hand is safe. Nor will the server's own check tell you that the football page is broken: look at the page yourself.

### The learning vault's removal (once, after the release that removes it)

The site had a private library of notes and PDFs, called the learning vault. It has been removed ([ADR-0030](adr/0030-the-learning-vault-is-removed.md)). The release drops its tables. It leaves its files in the store, in the off-site copy and in the site's saved copies. Once a nightly backup from after the release is off the Pi, delete those with [the clean-up list](releases/remove-learning-vault/clean-up.md).

**The Pi can't go back by itself this time,** as this release changes the database. Going back by hand is safe, although tables are removed: the version before makes them again, empty. Press **Revert** on the pull request, or follow [part 4 of "When the site is down"](#4-go-back-to-the-version-before) if the site doesn't open. A revert takes this section out of the project too, so the same steps belong in the pull request's description.

**After going back, two things about the backups:**

- The restore test fails until the next nightly backup has run, as the newest one has no vault tables. That is expected.
- If the clean-up was done already, the nightly backup fails as well, because the version before also copies the vault's bucket. Give it an empty one. First find the name of the site's key:

  ```bash
  garage key list
  ```

  A good answer is a table with the columns "ID", "Created", "Name" and "Expiration", below a few lines marked "INFO". If it lists more than one key, run `garage bucket info football`. Under "KEYS FOR THIS BUCKET" it shows the site's key. Then make the bucket, with your key's name in place of `beara-bones`:

  ```bash
  garage bucket create learning
  garage bucket allow --read --write --owner learning --key beara-bones
  ```

  Good: the last answer shows your key with "RWO" under "KEYS FOR THIS BUCKET". "Bucket already exists" from the first command is fine: run the second. "Access key not found" or "2 matching keys": use the key's ID instead of its name. It begins with `GK`. "Permission denied": put `sudo` and a space in front of each `garage` command.

**To remove the vault again later,** the database change needs a new file name. The database remembers the old name, even after going back. **Pressing Revert on the revert is not enough:** it brings the file back under its old name. The seven tables would then stay, with whatever was added in between ([ADR-0030](adr/0030-the-learning-vault-is-removed.md), and the notes at the top of `beara_bones/home/migrations/0002_drop_learning_vault.py`). Ask a Claude Code session on this project to do the removal, and show it this paragraph.

## dbt docs on GitHub Pages

GitHub, not the Pi, serves the [dbt docs](https://itsbillw.github.io/beara_bones/). The `dbt docs` workflow rebuilds them when `main` changes the models ([ADR-0017](adr/0017-dbt-docs-from-made-up-fixtures.md)). Once per repo, set **Settings → Pages → Source** to **GitHub Actions**; until then the workflow's deploy job fails and the link on the "How this works" page leads nowhere. To rebuild by hand, run the workflow from the Actions tab.

## Archived runbook

[Moving from MariaDB to Postgres](runbooks/archive/mariadb-to-postgres.md) has been done. It is kept for its last section, removing MariaDB, which still applies if MariaDB runs on the Pi.
