# The football pipeline

How a result gets from API-Football to the page, the commands that run it, and what to do each summer. On the server, [Dagster](https://dagster.io) starts the run every night and records how it went ([ADR-0024](adr/0024-dagster-runs-the-refresh.md)). [deployment.md](deployment.md#nightly-refresh) says how to set that up.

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
5. **Publish.** At the end of the run, dbt builds the marts once and `football/serving.py` copies all 17 into Postgres in one transaction, so the site sees the whole old set or the whole new one ([ADR-0007](adr/0007-atomic-publish.md)). Each publish is logged in `serving.publish_log`.

Steps 1 to 4 go through one function, in `football/stages.py`, for each league-season ([ADR-0002](adr/0002-one-stage-function.md)). Only one run happens at a time. It holds a lock that the system releases if the run crashes or is killed, and the next run marks anything it left unfinished as failed.

**When something fails.** The league-season gets a `failed` outcome with the reason, one Telegram alert goes out and the command exits with an error. The pull is kept, and the site goes on serving the last publish. A mart that fails stops the publish, but never a league-season's load.

**When there is nothing to load.** If the API has no fixtures yet, the pull gets an `empty` outcome. It isn't checked, loaded or alerted on.

## What the site reads

The marts are matchweeks, the table at every matchweek in five views, form, streaks, records, half-time game state, Elo ratings and head-to-heads, and the facts for the fixtures card (below). They live in `data_modelling/models/marts/`, each with an enforced contract. The football page, its JSON endpoints (`/data/api/season`, `/data/api/season/tables`, `/data/api/h2h`, `/data/api/elo`), the homepage's football card and the read-only Fixture admin all read them.

The [data model site](https://itsbillw.github.io/beara_bones/) describes every model and every column the site reads. It is rebuilt from made-up fixtures when `main` changes ([ADR-0017](adr/0017-dbt-docs-from-made-up-fixtures.md)).

## The fixtures card's facts

The "Fixtures and results" card on the football page needs a few more facts. All of them are worked out from games already stored, so nothing new is downloaded ([ADR-0027](adr/0027-fixtures-facts-warn-and-never-block.md)):

- **The page the card opens on**, one per league and season (`dim_season_fixtures`).
- **Which games were rearranged**, and which play-off games are a first or second leg (`fct_fixture_labels`).
- **Which clubs went up or down** (`fct_team_moves`). This is judged by the league each club plays in next season, so nobody is named until next season's fixtures are all in. A line with the wrong number of clubs on it is left off the page, with a warning: going up, anything but the number in `league_ladder.csv`; going down, none, or more than four.

### The three hand-written lists

They are in `data_modelling/seeds/`. Each is a plain table: the first line names the columns, and each line after it is one entry. To change one, add a line, open a pull request and merge it. The site shows the change after the next update: wait for the night's or, once the page's **Version** code shows your merge, press **Refresh pipeline**.

To find a club's or a league's id, open **Fixtures** in the admin and search for the club. The league's id is in the list. Open a match to see the club's id.

**`team_codes.csv`** gives a club its own three-letter code, where the one made from its name is also a rival's. The columns are the club's id, its name and the code:

```
team_id,name,code
1356,Blackpool,BPL
```

List each club once. A club listed twice stops every update.

**`league_ladder.csv`** says which league is above which. The columns are the league's id, the id of the league above, how many clubs go up each season, and how many points lower the league's Elo ratings start. This line says that three clubs go up from the Championship (40) to the Premier League (39), and that Championship ratings start 225 points lower:

```
league,league_above,clubs_up,rating_gap
40,39,3,225
```

Only a league listed here has a "Went up" line. Both leagues must be on the site. List each league once, as a repeat stops every update. A new line also changes the lower league's play-offs page: a finished season opens on it, and it no longer says that the games decide who stays. The two leagues' ratings change as well, in every season: they share one scale from then on, and a club keeps its rating when it moves between them ([ADR-0029](adr/0029-one-rating-scale-for-two-leagues.md)).

**`league_notes.csv`** holds notes on odd seasons and on leagues, so that nobody thinks the site is wrong. The columns are the league's id, the year the season starts in, what the note is about, the note and where the fact comes from:

```
league,season,kind,note,source
40,2025,playoffs,"Southampton won their semi-final but were then expelled, so Middlesbrough played in the final.",https://...
```

The kind is one of three:

- `playoffs`: shows on that season's play-offs page.
- `table`: about that season's league table, which differs from the official one. It also stops the nightly warning about who went down.
- `ties`: the league separates level clubs by a rule of its own. It is about every season, so the season is left empty. No champion is named if the top two are level on points.

The `table` and `ties` notes show under the league table, in its Overall view.

A note needs a source, and is about clubs, not people. It is public. Put double quotes round it if it has a comma, and keep to one note per league, season and kind.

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

## Compare our points with the supplier's

A league can take points off a club, and our tables only know about it from a hand-kept list, `data_modelling/seeds/points_deductions.csv`. This command helps to find a line that is missing. It asks the supplier, API-Football, for its own table of each season and lists every club whose points differ from ours. It changes nothing and saves nothing.

**When to run it.** In the morning, after the night's update has finished. Never between 23:30 and 05:00 Spain time: while this command runs, the nightly update can't start. After a release that changes the list, wait for the first nightly update, or every new deduction shows up as a difference.

On the Pi, from the project's folder:

```bash
cd beara_bones && uv run --no-dev python manage.py compare_points
```

It first says how many requests it will make: one for each league and season on the site, about 110, a second apart. That takes a few minutes. They come out of the same allowance as the nightly update's. To ask for less, add one or two of these to the end of the command:

- `--current`: only each league's current season. Run this now and then, to catch new rulings.
- `--league 40`: only one league, here the Championship.
- `--season 2019`: only one season, by the year it starts in. It can't be used with `--current`.

**The first run ever** should be one season, with `--league 40 --season 2019` at the end. That is one request, for the Championship 2019/20, when Wigan had 12 points taken off. The deduction is in our list and in the supplier's table, so Wigan shouldn't be listed. If it is, or the season isn't compared, find out why before you ask for all of them.

**What it prints.** A season is listed only if something differs or it couldn't be compared. This made-up answer means that one club has 12 points too many on our site, or too few in the supplier's table:

```
Championship 2019/20 (league 40, season 2019): 1 difference
  Example Town (club 999): 59 points in ours, 47 in the supplier's
Compared 110 of 110 seasons: 1 with differences, 0 not compared.
```

- **The supplier has fewer points:** a deduction is probably missing from our list. Look for a news report or the league's own statement that gives the amount, the date and the reason, then add a line. The supplier's table alone isn't enough.
- **We have fewer points:** our list may take off too many, or the supplier may have left the deduction out. Check the line's source.
- **A club is in only one of the tables,** or many clubs differ: the two don't cover the same games, so a deduction isn't the likely reason.
- **A season in play:** a game that ended after our last update counts in the supplier's table but not yet in ours. Run it again the next morning.

**"Not compared"** means just that: nothing is known about that season. The line says why. If the request failed, run the command again later for that league and season. If the supplier has no table for it, or our site has none, running it again won't help.

**It can stop early,** and says why: the supplier says there were too many requests, the key has too few left for the seasons still to come plus 50 spare, or three requests in a row failed. What it had found by then is still listed.

**What it can't find:** a deduction that was given back before the season ended, because the final points are the same. It doesn't compare places either, only points.

## How long pulls are kept

Pulls are kept for 90 days (`FOOTBALL_RAW_RETENTION_DAYS`), and the newest passed pull of every league-season is kept for good. Every run except a check-only one tidies up at the end.

## Starting a new season

Each league follows a calendar: **August–May** (the default) or **calendar year** (the League of Ireland). You set it in the admin's Leagues list. Each calendar has one current season, which routine refreshes fetch; every other season counts as finished.

To move on, each summer or each winter once the new fixtures are out:

1. Under **Data → Seasons**, add the new season if it isn't listed.
2. Select it and run **Make current for August–May leagues** or **Make current for calendar-year leagues**.
