# Scheduled refresh, heartbeat and freshness

_Design, 21 December 2026. Tier 1, item 1 of the repo review of 2026-12-21, now only in git history (§5.1, §7); the first half of Project E._

## Intent

Nothing refreshes the football data unless someone clicks a button or runs `make`, and nothing notices when no refresh happens. This makes the refresh run by itself once a night, and makes a refresh that stops, or fails, visible without anyone looking.

## Goals

1. **One scheduled refresh a night, at 23:45 Spain time** (the site's `TIME_ZONE`): late enough to catch the day's results. A morning run would add nothing, because nobody looks overnight (owner's decision).
2. **A heartbeat:** the scheduled run pings an Uptime Kuma push monitor. Success pushes `up`; a failure pushes `down` straight away. If no push arrives for 26 hours, Kuma alerts.
3. **Source freshness:** dbt's source freshness on passed pulls, warning when the newest is over 36 hours old, reported in the scheduled run's summary line.
4. **Documented** in `docs/deployment.md`: the timer, the service, and the Kuma monitor.

## Non-goals

- Refreshing more than once a day, or during match windows.
- Dagster, deploy on merge, the uv workspace (the rest of Project E).
- Freshness per league-season. dbt's freshness is per source table, so one league that keeps failing while others pass doesn't show; Telegram already alerts on each failure.

## Anti-goals

- A manual refresh keeping the heartbeat green while the timer is broken.
- A heartbeat or freshness problem failing an otherwise good run, or leaking the push token into logs.

## Approaches

- **systemd timer + `--scheduled` flag on `run_football_pipeline` (chosen).** No new service; the timer's oneshot unit runs the command directly, so its output is in `journalctl -u beara-refresh`. The flag makes the scheduled run the only one that pings, and adds the freshness check.
- Django Tasks scheduling: django-tasks has no scheduler, so something would still have to enqueue on a timer.
- Dagster schedule: a new always-on service for one nightly job; deferred to the rest of Project E.
- Pinging from the unit (`ExecStartPost=curl ...`): no code, but untested, it puts the token in the unit file, and it can't push `down` with the failure message.

## Design

- **`football/heartbeat.py`**, shaped like `football/notify.py`: `push(status, msg)` reads `UPTIME_KUMA_PUSH_URL` at call time, sends `GET <url>?status=up|down&msg=<msg>&ping=` with a 10 s timeout, never raises, and never logs the URL (it carries the token). Unset means a debug log and no request.
- **`gates.run_freshness(db_path)`** runs `dbt source freshness` in-process (like `run_dbt`) and returns `(status, detail)`: `pass`, `warn` or `error`, with the newest passed pull's age.
- **dbt:** `pull_outcomes` gets `loaded_at_field: decided_at` and `freshness: {warn_after: 36 hours}`, filtered to `status = 'passed'`.
- **`run_football_pipeline --scheduled`** (not with `--check-only`): after the run and publish, it checks freshness and appends it to the summary line (`; freshness ok (newest passed pull 2h old)` or `; freshness warn: ...`). A freshness warning also sends one Telegram alert. It then pushes `up` with the summary line, or, when the command is about to fail (a failed league-season, a failed publish), pushes `down` with the reason, then fails as before. A run refused because another holds the lock pushes `down` too.
- **systemd:** `beara-refresh.service` (`Type=oneshot`, `User=deploy`, settings.prod, `run_football_pipeline --source timer --scheduled`) and `beara-refresh.timer` (`OnCalendar=*-*-* 23:45:00 Europe/Madrid`, `Persistent=true`, so a missed run happens at the next boot).
- **Settings:** `UPTIME_KUMA_PUSH_URL` in `.env.example` and the README table.

## Left to the builder

Message wording; whether `--scheduled` implies a `--source` default of `timer`; the exact test split.
