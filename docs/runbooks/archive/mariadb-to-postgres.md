# Moving from MariaDB to Postgres (one-time)

_Archived from `docs/deployment.md` on 21 December 2026: a one-off rollout that has been done. Kept as a record; don't run it again._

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

## Pre-checks: names that differ only by case

MariaDB compared names without regard to case, so it did not keep two usernames or two folder names apart that Postgres now does. The new code refuses them, and `loaddata` would fail on one. Run both queries on MariaDB (they prompt for the password). Each must return no rows:

```bash
mariadb -h 127.0.0.1 -u beara_bones -p beara_bones -e "SELECT LOWER(username), COUNT(*) FROM auth_user GROUP BY LOWER(username) HAVING COUNT(*) > 1"
mariadb -h 127.0.0.1 -u beara_bones -p beara_bones -e "SELECT owner_id, parent_id, LOWER(name), COUNT(*) FROM learning_learningdirectory GROUP BY owner_id, parent_id, LOWER(name) HAVING COUNT(*) > 1"
```

Any row is a clash. Rename one of the pair on MariaDB (in the admin, or in the vault) and run the query again. The second query groups by owner and parent, so two folders with the same name under different parents are fine.

## Steps

Commands assume the repo is in `/srv/beara_bones`, the database is `beara_bones` and `.env` has `DJANGO_SETTINGS_MODULE=beara_bones.settings.prod`.

**1. Install and prepare Postgres 17.** Follow [Install Postgres](../../deployment.md#install-postgres), up to and including the `psql ... SELECT version()` check. MariaDB keeps running on port 3306 beside it, and the site does not notice.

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

**Before retrying after a rollback**, empty the Postgres database: it now holds migrated tables and perhaps part of the data. Drop it, create it again with the same command as in [Install Postgres](../../deployment.md#install-postgres), and start again from step 2 (step 1 is already done; `createuser` would fail because the role exists):

```bash
sudo -u postgres dropdb beara_bones
sudo -u postgres psql -c "CREATE DATABASE beara_bones OWNER beara_bones ENCODING 'UTF8' LC_COLLATE 'en_US.UTF-8' LC_CTYPE 'en_US.UTF-8' TEMPLATE template0"
```

Once the site is live on Postgres and taking writes, MariaDB is stale, and going back would lose those writes. After go-live, fix forward, or restore a Postgres backup (see Backups under Operations). Do not roll back to MariaDB.

**10. Later, as a separate decision:** [remove MariaDB](#removing-mariadb-later).

## Rehearse it locally first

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

## Removing MariaDB (later)

_This last part is a separate step, not part of the cutover. If MariaDB still runs on the Pi, it still applies._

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
