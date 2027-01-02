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
2. **Compare.** A new download is compared with the copy in use, the newest `passed` pull in the file store. It is refused if a game with a result is missing, if it has over 5% fewer games, or if over 5% of the results have gone (at least three). An empty answer is refused when the copy in use has games. So is any download when the copy can't be read. A refused pull gets a `failed` outcome, isn't loaded, and the site keeps the copy in use. If the data file (step 3) has lost that copy, it is loaded again from the file store. With no copy in the store, there is nothing to compare with, and the download goes on ([ADR-0033](adr/0033-a-shrunken-download-is-refused.md)). [When a download is refused](#when-a-download-is-refused) says what to do.
3. **Load.** dlt adds the pull's fixtures to a DuckDB warehouse, `data/football/football.duckdb`. dbt staging models in `data_modelling/` flatten them.
4. **Check.** The Soda contract (`football/soda/`) and the dbt tests look at this pull's rows only. Both must pass, and a crash in either counts as a failure ([ADR-0004](adr/0004-fail-closed-gates.md)).
5. **Record the outcome.** A pull that passes gets a `passed` outcome beside it, team crests are fetched and the warehouse's current view, `fixtures_current`, is rebuilt. If that rebuild fails, the run fails and sends an alert.
6. **Publish.** At the end of the run, dbt builds the marts once and `football/serving.py` copies all 17 into Postgres in one transaction, so the site sees the whole old set or the whole new one ([ADR-0007](adr/0007-atomic-publish.md)). Each publish is logged in `serving.publish_log`.

Steps 1 to 5 go through one function, in `football/stages.py`, for each league-season ([ADR-0002](adr/0002-one-stage-function.md)). Only one run happens at a time. It holds a lock that the system releases if the run crashes or is killed, and the next run marks anything it left unfinished as failed.

**When something fails.** The league-season gets a `failed` outcome with the reason, one Telegram alert goes out and the command exits with an error. The pull is kept, and the site goes on serving the last publish. A mart that fails stops the publish, but never a league-season's load. A refused download gets words of its own in the alert, and one more message says when the league is updating again ([When a download is refused](#when-a-download-is-refused)).

**If the football data file is lost,** type `make rebuild-football` before the next update, or past seasons leave the site. An update downloads only the current seasons, and publishes what the data file holds. The command builds the file again from the stored copies, without the API. A league whose download fails for another reason on such a night can leave the site too.

**When there is nothing to load.** If the API has no fixtures yet, and we have no copy of the season with games in it, the pull gets an `empty` outcome. There is nothing to check or load, and no message is sent. If we do have games, or our copy can't be read, an empty answer is [refused](#when-a-download-is-refused).

## What the site reads

The marts are matchweeks, the table at every matchweek in five views, form, streaks, records, half-time game state, Elo ratings and head-to-heads, and the facts for the league table and for the fixtures card (both below). They live in `data_modelling/models/marts/`, each with an enforced contract. The football page, its JSON endpoints (`/data/api/season`, `/data/api/season/tables`, `/data/api/h2h`, `/data/api/elo`, `/data/api/elo/club`), the homepage's football card and the read-only Fixture admin all read them.

The [data model site](https://itsbillw.github.io/beara_bones/) describes every model and every column the site reads. It is rebuilt from made-up fixtures when `main` changes ([ADR-0017](adr/0017-dbt-docs-from-made-up-fixtures.md)).

## The fixtures card's facts

The "Fixtures and results" card on the football page needs a few more facts. All of them are worked out from games already stored, so nothing new is downloaded ([ADR-0027](adr/0027-fixtures-facts-warn-and-never-block.md)):

- **The page the card opens on**, one per league and season (`dim_season_fixtures`).
- **Which games were rearranged**, and which play-off games are a first or second leg (`fct_fixture_labels`).
- **Which clubs went up or down** (`fct_team_moves`). This is judged by the league each club plays in next season, so nobody is named until next season's fixtures are all in. A line with the wrong number of clubs on it is left off the page, with a warning: going up, anything but the number in `league_ladder.csv`; going down, none, or more than four.

## The league table's facts

Results alone don't make a right table, so two more marts say what the results can't. The page shows what is in them only after an update that brought them ([ADR-0028](adr/0028-points-deductions-kept-by-hand.md)):

- **Points taken off, or given back** (`fct_points_deductions`): one row for each ruling, with the matchweek it counts from. The points and places in the overall table already include them. The home, away, last-six and half-time tables stay as played.
- **What each season's table says besides its rows** (`dim_season_table`): whether its games are over, the champion, the notes under the table, and which leagues share one scale of Elo ratings (numbers for a club's strength).

A season's games are over once none is left to play. A postponed game is still left, and so is one whose result hasn't come. Some results never come, so a season that has begun also counts as over once the league's next season is loaded. Until its games are over, a season has no champion and no "Final table". The fixtures card has a rule of its own, because it only picks which page to open on: there, a postponed game doesn't keep a season open, and nor does a result that is two days late.

## The five hand-kept lists

Some facts are in no download, so people keep them by hand. The lists are in [`data_modelling/seeds/`](../data_modelling/seeds/). Each is a plain table: the first line names the columns, and each line after it is one entry, with commas between the values.

| List                                                | What it says                                                        |
| --------------------------------------------------- | ------------------------------------------------------------------- |
| [`points_deductions.csv`](#points-taken-off-a-club) | Points that a league took off a club, or gave back                  |
| [`table_places.csv`](#the-coloured-places)          | Which places in the table are coloured, and what they mean          |
| [`league_notes.csv`](#notes-on-seasons-and-leagues) | Notes on odd seasons, and on leagues with a rule of their own       |
| [`league_ladder.csv`](#which-league-is-above-which) | Which league is above which, and how far apart they are in strength |
| [`team_codes.csv`](#three-letter-codes)             | Clubs whose three-letter code would be the same as a rival's        |

**To change a list, on GitHub:**

1. Open the list (the links above lead to its part of this page, and [this folder](https://github.com/itsbillw/beara_bones/tree/main/data_modelling/seeds) has the files), and press the pencil, "Edit this file".
2. Add your line under the last one, or change the line that is wrong. If you added a line, press Enter once at its end. The list must end with exactly one line break. Leave no spaces after a line, and leave the first line of the list as it is.
3. Press **Commit changes**, choose "Create a new branch for this commit and start a pull request", and press **Propose changes**, then **Create pull request**. A pull request is a change that waits for its checks and for you.
4. Wait for the checks, about 10 minutes. If the one called `check` fails, open it and look for the words of your line: the message beside them says what is wrong. If it says "Fixing" and the name of the list, the reason is that line break, or a stray space at the end of a line. Nothing has gone live. Correct the list in the same pull request, and the checks run again.
5. When all are green, press **Merge pull request**. The site shows the change after that night's update.

**To see it the same day,** wait until the bottom of the football page shows the code of your merge after "Version", usually within 40 minutes in the daytime. Then press **Refresh pipeline** at the top of the page. Pressed earlier, it still uses the old list.

**Three rules for all of them:**

- **The lists are public,** and so are the reasons, notes and sources in them. They are about clubs, never about a person. If a source's address contains somebody's name, look for another source.
- **Put double quotes round words that have a comma in them.** A source can't have a comma or a space.
- **A list never changes its columns under its old name.** The Pi's data file keeps each list as a table, and an older version of the code can't refill it with other columns: the nightly update would stop. A list that gains or loses a column gets a new name instead. Never use these old names again: `league_zones`, `season_notes`, `league_above`.

To find a club's or a league's id, open **Fixtures** in the admin and search for the club. The league's id is in the list. Open a match to see the club's id.

### Points taken off a club

`points_deductions.csv` has one line for each ruling. This one took 12 points off Wigan in the Championship of 2019/20:

```
league,season,team_id,name,points,applies_from,reason,source
40,2019,61,Wigan,12,2020-08-04,went into administration,https://www.skysports.com/football/news/...
```

| Column         | What to write                                                                                                                                                                                                                                                      |
| -------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `league`       | The league's id: 39 is the Premier League, 40 the Championship, 61 Ligue 1, 78 the Bundesliga, 135 Serie A, 140 La Liga, 357 the League of Ireland                                                                                                                 |
| `season`       | The year the season starts in: `2026` for 2026/27                                                                                                                                                                                                                  |
| `team_id`      | The club's id                                                                                                                                                                                                                                                      |
| `name`         | The club's name exactly as the site writes it. It is there to catch a wrong id                                                                                                                                                                                     |
| `points`       | How many points were taken off. For points given back, a minus: `-4`                                                                                                                                                                                               |
| `applies_from` | The date of the ruling, as `2026-12-17`. The points come off from the first matchweek that ends on or after it. If the club starts the season with fewer points, write 1 July of that year (1 January for Ireland). If you aren't sure, use the best date you have |
| `reason`       | Why, in a few plain words about the club, without a full stop: `went into administration`. The page shows it in brackets after the points                                                                                                                          |
| `source`       | The address of a page that gives the amount and the reason. It starts with `https://`                                                                                                                                                                              |

**Points given back are a line of their own.** Don't change or remove the first line: the table at an earlier matchweek still needs it. Everton's 2023/24 is three lines: 10 off, 4 back, 2 off.

**If the club's season is over,** a second list, `FINISHED` in [`tests/test_lists.py`](../tests/test_lists.py), guards it, so that nobody changes an old table by accident. It holds the points taken off each club in the end, less any given back. They aren't the club's points in the table. The entry `(40, 2019, 61): 12` says: league 40, season 2019, club 61 (Wigan), 12 points off.

When you change one of these on purpose, the check fails and names the club, with "If you meant it, change FINISHED in this file too". Put the new number of points off there, in the same pull request. If you'd rather not touch that file, ask Claude to do it. A club that isn't in `FINISHED` needs no change there.

What each source says is in [the points deductions, line by line](points-deductions.md).

No check can find a new ruling in the season being played. Somebody has to notice it and add the line. [The comparison with the supplier's tables](#compare-our-points-with-the-suppliers) helps.

### The coloured places

`table_places.csv` says what the coloured stripes beside the table mean. They change when a league changes its rules:

```
league,season_from,season_to,pos_from,pos_to,label,kind
40,,2025,3,6,Promotion play-offs,uel
40,2026,,3,8,Promotion play-offs,uel
```

These two lines say that places 3 to 6 of the Championship led to the play-offs up to 2025/26, and that places 3 to 8 do from 2026/27.

- `season_from` and `season_to` are the first and the last season that the line is about. Empty means no limit.
- `pos_from` and `pos_to` are the first and the last place.
- `label` is what the key under the table says. For a league that clubs go up from, keep to "Automatic promotion", "Promotion play-offs" and "Relegation": the page has short forms of these for the projected finish. "Automatic promotion" shows there as "Top two", so if the league ever sends up another number of clubs straight away, change that short form too (`SHORT` in `projection.js`).
- `kind` is the colour: `ucl` is blue, `uel` amber, `playoff` purple and `rel` red.

**When the places change,** write the last season of the old rule in the old line's `season_to`, and add a line for the new one. The colours of past seasons then stay right. Two lines that colour the same place in one season fail the check. The projected finish and the club pages follow by themselves.

### Notes on seasons and leagues

`league_notes.csv` explains what looks wrong but isn't. The columns are the league's id, the year the season starts in, what the note is about, the note and where the fact comes from:

```
league,season,kind,note,source
40,2025,playoffs,"Southampton won their semi-final but were then expelled, so Middlesbrough played in the final.",https://...
```

The kind is one of three:

- `playoffs`: shows on that season's play-offs page.
- `table`: about that season's league table, which differs from the official one. It also stops the nightly warning about who went down.
- `ties`: the league separates level clubs by a rule of its own. It is about every season, so the season is left empty. No champion is named if the top two are level on points.

The `table` and `ties` notes show under the league table, in its Overall view. A note needs a source. Keep to one note per league, season and kind.

### Which league is above which

`league_ladder.csv` has one line. It says that three clubs go up from the Championship (40) to the Premier League (39) each season, and that Championship ratings start 225 points lower:

```
league,league_above,clubs_up,rating_gap
40,39,3,225
```

Only a league listed here has a "Went up" line. Both leagues must be on the site. List each league once, as a repeat stops every update.

**Don't change `clubs_up`, the number of clubs that go up.** It applies to every season, so a new number takes facts away from the past ones. In a trial with 4 instead of 3, a finished season lost its "Went up" line and its P letters. If the league now sends up another number, tell Claude: the list first needs a range of seasons, as the coloured places have.

A new line changes more than that line:

- The lower league's play-offs page: a finished season opens on it, and it no longer says that the games decide who stays.
- The Elo ratings of both leagues, in every season. They share one scale from then on, and a club keeps its rating when it moves between them ([ADR-0029](adr/0029-one-rating-scale-for-two-leagues.md)).

**At most two leagues can share a scale for now.** So don't add a league below the Championship, or above the Premier League. The page has words for two only: with a third, it would show each league's ratings without the joined lines, and send you a message about a failed page. A pair of its own, such as Germany's two top leagues, is fine.

### Three-letter codes

`team_codes.csv` gives a club its own three-letter code, where the one made from its name is also a rival's. The columns are the club's id, its name and the code:

```
team_id,name,code
1356,Blackpool,BPL
```

The code is three capital letters. List each club once. A club listed twice stops every update.

### The nightly warnings about the lists

Four checks run in each update. They never stop it, and nobody gets a message ([ADR-0027](adr/0027-fixtures-facts-warn-and-never-block.md)). Look for them in [Dagster](deployment.md#dagster), the tool that runs the nightly update, on the table named here, and always after you have changed a list.

| Warning                             | Shown on                 | What it means, and what to do                                                                                                                                                                                                                                                                                              |
| ----------------------------------- | ------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `warn_deductions_on_the_wrong_club` | `fct_points_deductions`  | A line of `points_deductions.csv` has a club id that isn't in that league and season, or another name for it. **With an unknown id the points don't come off anybody. With another name they do come off the club with that id, perhaps the wrong one.** Correct the id or the name                                        |
| `warn_unexplained_relegation`       | `fct_standings_by_round` | A club went down without finishing at the bottom of our table. A points deduction is probably missing: look for the ruling and add its line. If the league decided it another way, as Spain does between level clubs, add a `table` note to `league_notes.csv` instead. That explains it on the page, and the warning goes |
| `warn_odd_team_moves`               | `int_team_moves`         | A "Went up" or "Went down" line has the wrong number of clubs, and is left off the page. If the league now sends up another number, tell Claude. [Don't change `clubs_up`](#which-league-is-above-which), which would take facts away from past seasons                                                                    |
| `warn_shared_team_codes`            | `dim_team_season`        | Two clubs in one league have the same code. Give one of them its own in `team_codes.csv`                                                                                                                                                                                                                                   |

## Load real data

You need two things in `.env`:

- an API-Football key from RapidAPI, as `RAPIDAPI_KEY`
- an S3 file store and its keys, in the `S3_*` settings. Every pull is kept there, so without a store the pipeline stops with `ObjectStoreNotConfigured`. [Object storage](deployment.md#2-object-storage) shows how to set up Garage.

To see the football page without either, load the made-up demo league, as the [README](../README.md) shows.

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

| Command                                                           | What it does                                                       |
| ----------------------------------------------------------------- | ------------------------------------------------------------------ |
| `make pipeline`                                                   | The whole pipeline for one league and season                       |
| `make compare-download`                                           | Show what a refused download lacks; changes nothing                |
| `make pipeline LEAGUE=… SEASON=… ACCEPT_GAMES=… ACCEPT_RESULTS=…` | Accept a smaller download                                          |
| `make pipeline-all`                                               | The pipeline for every league in the admin, current season         |
| `make rebuild-football`                                           | Rebuild the warehouse and the site from raw pulls, without the API |
| `make publish-marts`                                              | Rebuild the marts and publish them                                 |
| `make prune-raw`                                                  | Delete raw pulls past their keep-by date (`DRY_RUN=1` only counts) |
| `make ingest`                                                     | Save one pull to look at; nothing loads it                         |
| `make soda-check`                                                 | `PULL_ID=...`: build and check that pull's rows in the warehouse   |
| `make dbt-build`                                                  | Build and test the dbt models                                      |
| `make dbt-docs`                                                   | Build the data model site into `build/dbt-docs/index.html`         |
| `make dbt-checks`                                                 | Check the dbt project's structure                                  |

Some commands take extra flags, run from `beara_bones/`:

```bash
uv run --no-dev python manage.py run_football_pipeline --league 39 --season 2025 --check-only    # download and check, load nothing
uv run --no-dev python manage.py run_football_pipeline --league 39 --season 2025 --from-storage  # use the latest passed pull, no API
uv run --no-dev python manage.py rebuild_football_from_storage --check-only                      # check the latest passed pull of everything
```

A check-only run compares what it would load with the site. It prints a line for each league-season that differs, any failures, then a summary such as `102 league-season(s): 93 identical, 0 differ, 9 empty, 0 skipped (no passed pull), 0 failed`. Add `-v 2` to see every league-season.

## When a download is refused

This part is for somebody who has had a message about a refused download, and may be reading it on a phone.

**What happened.** A download is one league's season, fetched from the supplier, API-Football. The new one had lost games or results, so it wasn't used. **Visitors still see the league as it was,** but new results don't show, and the "How this works" page says that the download was blocked. The site goes on showing the copy it already had, which this page calls our copy. The one exception is the message about [the data file](#if-the-message-says-the-data-file-has-no-copy).

**What the message's words mean:**

| The message says                                  | It means                                                                                                                                                                         |
| ------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| "The new download has 12 games, and ours has 380" | Games are missing. It may add "games with a result are missing"                                                                                                                  |
| "had a result no longer have one"                 | The games are there, but some scores have gone                                                                                                                                   |
| "The new download is empty"                       | No games at all. [It can't be accepted](#an-empty-answer)                                                                                                                        |
| "(a stored file is missing or damaged)"           | Our copy couldn't be read, so nothing was compared. Ask Claude                                                                                                                   |
| "(the file store didn't answer)"                  | Our copy couldn't be read, so nothing was compared. Season being played: wait up to three nights. Past season: [download it again](#wait-first). If it still says so, ask Claude |
| "(the log says why)"                              | Our copy couldn't be read, so nothing was compared. Season being played: wait up to three nights. Past season: [download it again](#wait-first). If it still says so, ask Claude |
| "you accepted no fewer than"                      | You tried to accept, and the supplier sent less than you typed. [Look](#look-first) again                                                                                        |
| "To accept that, add ACCEPT_RESULTS=80"           | You typed the number of games only, and results have gone too. [Look](#look-first), and use the line there                                                                       |

### Wait first

**For the season being played, wait up to three nights.** The nightly update tries it again. If the supplier only sent a short answer, a later night brings the full one, and you need do nothing. The league stands still until then: new results don't show. After three nights, [look](#look-first).

From the second night on, the nightly message says which night it is. A night runs from noon to noon in Spain, so pressing Refresh again that afternoon or evening doesn't add one. A Refresh that is refused before noon counts as the night before, so the next nightly message can be one night ahead. When the league loads again, one more message says so: "Premier League 2026/27 is updating again."

**A past season isn't tried again by itself.** To try it once more:

1. **Not between 23:30 and 05:00 Spain time:** the nightly update and a backup run then.
2. Sign in to the Pi, and type [the block at the start](deployment.md#start-here).
3. Download it again, with your league's number and season, and no `ACCEPT_` words:

   ```bash
   make pipeline LEAGUE=39 SEASON=2019
   ```

**Good** is a last line that says "Pipeline completed.". **If it is refused again, look first.** If the lines say anything else, change nothing more, and show Claude a screenshot of the last lines. Cut out anything personal first.

### Look first

**Not between 23:30 and 05:00 Spain time:** the nightly update and a backup run then.

1. **Sign in to the Pi,** which means connecting to it from your phone or computer with SSH (a way to type commands on another computer). Then type [the block at the start](deployment.md#start-here). It takes you to the project's folder. All is well if it lists `deploys.log` and prints the same name twice.
2. **Type this,** with your league's number and season in place of the two here:

   ```bash
   make compare-download LEAGUE=357 SEASON=2026
   ```

   The season is the year it starts in: `2026` for 2026/27, and for the League of Ireland's 2026. The league's number:

   | Number | League            |
   | ------ | ----------------- |
   | 39     | Premier League    |
   | 40     | Championship      |
   | 61     | Ligue 1           |
   | 78     | Bundesliga        |
   | 135    | Serie A           |
   | 140    | La Liga           |
   | 357    | League of Ireland |

   For another league, look in the admin, under **Data → Leagues**. The command only reads. It changes nothing and doesn't ask the supplier.

It shows our copy and the refused download, with their dates, games and results, and why it was refused. Then it lists, for each club, how many of its games are missing:

- **One club is in every missing game,** such as `Dundalk: 16 of 36 missing` where the missing games are all Dundalk's and the others miss 1 or 2: it may have left, so check the league's own site. A club that leaves in mid-season can keep the games it has played.
- **Even one other game is missing too, and every club has lost games:** probably a cut-short answer. The command says "DON'T ACCEPT THIS". Don't. If you aren't sure, ask Claude.
- **Every game is there, but results have gone:** check some of those scores on the league's own site.
- **Our copy says "it can't be read":** nothing could be compared, and there is no list of clubs and no line that accepts. The words in brackets say what to do, as in the table above.

Under "Nothing has been changed." the command says which of these it sees. Follow that line.

### Accept, or don't

**Accept only if you know the drop is real,** because the league says so. If you aren't sure, don't: nothing is lost by waiting, and you can ask Claude.

To accept, copy the last line that `make compare-download` printed, whole, paste it and press Enter. It looks like this:

```bash
make pipeline LEAGUE=357 SEASON=2026 ACCEPT_GAMES=144 ACCEPT_RESULTS=128
```

It downloads again, and takes the new answer only if it has at least that many games, and games with a result. All other checks still apply. **Only the numbers are checked,** not that the same games are missing as in the list you saw. So look at the league on the site afterwards.

- **Good** is a last line that says "Pipeline completed.", and just above it one with "1 loaded", "0 failed" and "published". Then reload the football page and look at the league.
- **"you accepted no fewer than":** the supplier sent less this time. Nothing changed. Look first again.
- **"Another pipeline run is in progress":** wait a few minutes, and type it again.
- **The connection dropped:** sign in, type the block, and then the same line again. That is safe.
- **Anything else:** change nothing more, and show Claude a screenshot of the last lines. Cut out anything personal first.

**If Uptime Kuma,** the service that watches from outside, shows the update as "down", it stays so until the next nightly update, also after accepting. Only that update can tell it that all is well.

### An empty answer

An empty answer, with no games at all, can't be accepted. Wait for the nightly update. After three nights, ask Claude. For a past season, ask Claude.

### If you accepted by mistake

**Not between 23:30 and 05:00 Spain time.** Sign in to the Pi, and type [the block at the start](deployment.md#start-here). Then download the season again, with no `ACCEPT_` words:

```bash
make pipeline LEAGUE=357 SEASON=2026
```

If the supplier now sends the full season, it replaces the short one. Look at the league on the site. **If it is still short, stop and ask Claude.** The full copy is still kept: [the tidy-up never deletes the fullest one](#how-long-pulls-are-kept).

### If the message says the data file has no copy

This is another, rarer message:

> The Pi's football data file has no copy of this league, and none could be loaded into it. This league may be missing from the site, now or after the next update. When you can, type this on the Pi: make rebuild-football.

The data file is where the Pi builds the site's football tables. This command builds it again from the copies we have stored. It downloads nothing. **Not between 23:30 and 05:00 Spain time.**

1. Sign in to the Pi, and type [the block at the start](deployment.md#start-here).
2. Type this:

   ```bash
   make rebuild-football
   ```

   Nobody has timed it. If the connection drops, sign in, type the block, and then this again.

**Good** is a last line that says "Rebuild completed.", and just above it one with "0 failed; published 17 tables", or another number of tables. Then reload the football page and look at the league. "Another pipeline run is in progress" means: wait a few minutes, and type it again.

**If the league is still missing, or the lines say anything else,** such as "0 loaded, 0 empty": change nothing more, and show Claude a screenshot of the last lines. Cut out anything personal first.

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

Pulls are kept for 90 days (`FOOTBALL_RAW_RETENTION_DAYS`). Two passed pulls of every league-season are kept for good:

- the newest, so a finished season stays
- the fullest: the one with the most games with a result, then the most games. A tie goes to the newer one. So a smaller download that was accepted can't remove a full season ([ADR-0033](adr/0033-a-shrunken-download-is-refused.md)).

The games are counted from the stored pages. A passed pull whose games can't be counted, or with no game to read, is kept too, and the log names it. If it is the newest one, every passed pull of that league-season is kept. Refused, failed, unfinished, unchecked and empty pulls go after 90 days. Every run except a check-only one tidies up at the end.

## Starting a new season

Each league follows a calendar: **August–May** (the default) or **calendar year** (the League of Ireland). You set it in the admin's Leagues list. Each calendar has one current season, which routine refreshes fetch; every other season counts as finished.

To move on, each summer or each winter once the new fixtures are out:

1. Under **Data → Seasons**, add the new season if it isn't listed.
2. Select it and run **Make current for August–May leagues** or **Make current for calendar-year leagues**.
