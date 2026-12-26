# The football pipeline

How a result gets from API-Football to the page, the commands that run it, and what to do each summer. On the server, [Dagster](https://dagster.io) starts the run every night and records what each step did ([ADR-0024](adr/0024-dagster-runs-the-refresh.md)). [deployment.md](deployment.md#nightly-refresh) says how to set that up.

```
API-Football ─▶ extractor ─▶ raw pulls (S3, immutable) ─▶ dlt ─▶ DuckDB warehouse ─▶ dbt staging ─▶ Soda + dbt tests ─▶ outcome
                                                                                                                       │
                          post-load build of fixtures_current ◀────────────────────────────────────────────────────────┘
                                                │
                                                └─▶ (end of run) dbt marts ─▶ publish ─▶ Postgres serving.* ─▶ site
```

A few words used throughout:

- **Pull:** one download of one league's season.
- **League-season:** one league in one season, such as La Liga 2025/26.
- **Gate:** a check that has to pass before the next step.
- **Mart:** a finished table of football facts, ready for the site to read.

## What happens in a run

1. **Download.** `football/extract.py` saves the API's pages exactly as received, plus a manifest, under `raw/api_football/fixtures/league=<L>/season=<S>/pulled_at=<UTC time>/`. Nothing there is ever rewritten ([ADR-0003](adr/0003-write-once-raw-layer.md)). `football/raw_store.py` is the only module that knows the layout.
2. **Load.** dlt adds the pull's fixtures to a DuckDB warehouse, `data/football/football.duckdb`. dbt staging models in `data_modelling/` flatten them.
3. **Check.** The Soda contract (`football/soda/`) and the dbt tests look at this pull's rows only. Both must pass, and a crash in either counts as a failure ([ADR-0004](adr/0004-fail-closed-gates.md)).
4. **Record the outcome.** A pull that passes gets a `passed` outcome beside it, team crests are fetched and the warehouse's current view, `fixtures_current`, is rebuilt. If that rebuild fails, the run fails and sends an alert.
5. **Publish.** At the end of the run, dbt builds the marts once and `football/serving.py` copies all 12 into Postgres in one transaction, so the site sees the whole old set or the whole new one ([ADR-0007](adr/0007-atomic-publish.md)). Each publish is logged in `serving.publish_log`.

Steps 1 to 4 go through one function, in `football/stages.py`, for each league-season ([ADR-0002](adr/0002-one-stage-function.md)). Only one run happens at a time. It holds a lock that the system releases if the run crashes or is killed, and the next run marks anything it left unfinished as failed.

**When something fails.** The league-season gets a `failed` outcome with the reason, one Telegram alert goes out and the command exits with an error. The pull is kept, and the site goes on serving the last publish. A mart that fails stops the publish, but never a league-season's load.

**When there is nothing to load.** If the API has no fixtures yet, the pull gets an `empty` outcome. It isn't checked, loaded or alerted on.

## What the site reads

The marts are matchweeks, the table at every matchweek in five views, form, streaks, records, half-time game state, Elo ratings and head-to-heads. They live in `data_modelling/models/marts/`, each with an enforced contract. The football page, its JSON endpoints (`/data/api/season`, `/data/api/season/tables`, `/data/api/h2h`, `/data/api/elo`), the homepage's football card and the read-only Fixture admin all read them.

The [data model site](https://itsbillw.github.io/beara_bones/) describes every model and every column the site reads. It is rebuilt from made-up fixtures when `main` changes ([ADR-0017](adr/0017-dbt-docs-from-made-up-fixtures.md)).

## Load real data

You need an API-Football key from RapidAPI, in `.env` as `RAPIDAPI_KEY`. With `S3_ENDPOINT` left empty, the pulls are kept as local files under `data/football/`, which git ignores.

```bash
make pipeline                          # Premier League, current season
make pipeline LEAGUE=140 SEASON=2025   # La Liga 2025/26
```

`LEAGUE` and `SEASON` take API-Football ids. A season is its starting year, so `2026` is 2026/27.

The football page offers only the leagues and seasons added in the admin, under **Data → Leagues / Seasons**. `make pipeline-all` works from the same list: every league, for its current season. Both settings narrow it and take lists. `SEASON=all` means every season, to fill in history:

```bash
make pipeline-all SEASON=2016              # every league, 2016/17
make pipeline-all LEAGUE=357 SEASON=all    # one new league, every season
make pipeline-all LEAGUE=39,140 SEASON=2016,2017
```

Staff can also start a refresh from the football page.

## Commands

| Command                 | What it does                                                       |
| ----------------------- | ------------------------------------------------------------------ |
| `make pipeline`         | The whole pipeline for one league and season                       |
| `make pipeline-all`     | The pipeline for every league in the admin, current season         |
| `make rebuild-football` | Rebuild the warehouse and the site from raw pulls, without the API |
| `make publish-marts`    | Rebuild the marts and publish them                                 |
| `make prune-raw`        | Delete raw pulls past their keep-by date (`DRY_RUN=1` only counts) |
| `make ingest`           | Save one pull to look at; nothing loads it                         |
| `make soda-check`       | `PULL_ID=...`: build and check that pull's rows in the warehouse   |
| `make dbt-build`        | Build and test the dbt models                                      |
| `make dbt-docs`         | Build the data model site into `build/dbt-docs/index.html`         |
| `make dbt-checks`       | Check the dbt project's structure                                  |

Some commands take extra flags, run from `beara_bones/`:

```bash
uv run --no-dev python manage.py run_football_pipeline --league 39 --season 2025 --check-only    # download and check, load nothing
uv run --no-dev python manage.py run_football_pipeline --league 39 --season 2025 --from-storage  # use the latest passed pull, no API
uv run --no-dev python manage.py rebuild_football_from_storage --check-only                      # check the latest passed pull of everything
```

A check-only run compares what it would load with the site. It prints a line for each league-season that differs, any failures, then a summary such as `102 league-season(s): 93 identical, 0 differ, 9 empty, 0 skipped (no passed pull), 0 failed`. Add `-v 2` to see every league-season.

## How long pulls are kept

Pulls are kept for 90 days (`FOOTBALL_RAW_RETENTION_DAYS`), and the newest passed pull of every league-season is kept for good. Every run except a check-only one tidies up at the end.

## Starting a new season

Each league follows a calendar: **August–May** (the default) or **calendar year** (the League of Ireland). You set it in the admin's Leagues list. Each calendar has one current season, which routine refreshes fetch; every other season counts as finished.

To move on, each summer or each winter once the new fixtures are out:

1. Under **Data → Seasons**, add the new season if it isn't listed.
2. Select it and run **Make current for August–May leagues** or **Make current for calendar-year leagues**.
