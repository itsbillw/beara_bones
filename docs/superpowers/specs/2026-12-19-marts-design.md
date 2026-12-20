# Project D: the football logic moves into dbt marts, and the site reads them

_Design, 19 December 2026. Rebased on `main` at `d909c27` (after PR #61). Background: `docs/reviews/2026-12-18-repo-review.md`, sections 3.5, 5.4, 5.6, 5.8 and 9, and Project C's design (`2026-12-19-raw-layer-design.md`), whose `fixtures_current` model this project builds on._

## Intent

After Project C, the data reaching the site is checked and flattened in dbt. But the football itself is still worked out three times, outside the modelling layer:

| Fact                                                                                             | Where it is computed today                                                      |
| ------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------- |
| Match state, round number, regular season or playoff, team identity                              | `data/season.py`, `football/rounds.py`, `data/loading.py`                       |
| The league table and its tie-breaks                                                              | `data/season.py` (`standings`, for the landing-page teaser) **and** `season.js` |
| Matchweeks, the table at every matchweek (overall, home, away, form, half time), the race series | `season.js` (`buildSnapshots`, `buildModel`, `tableAt`), on every page load     |
| Per-team stats, streaks, season records                                                          | `season.js` (`teamStats`, `currentStreak`, `renderRecords`)                     |
| Half-time game state                                                                             | `football_models.js` (`teamGameState`, `leagueGameState`)                       |
| Elo across seasons                                                                               | `data/elo.py`                                                                   |
| Head-to-head                                                                                     | `data/season.py`                                                                |

Project D makes the README's claim literally true: **dbt marts hold the football logic, once, with tests, and the site reads the marts.** The browser keeps only interactive work: the attack-and-defence fit and the Monte Carlo projection, plus drawing and interaction.

```
fixtures_current (C) ──▶ dbt intermediate ──▶ dbt marts (+ unit tests, contracts) ──✗──▶ stop, alert, site keeps last publish
                                                      │ ✓
                                                      ▼
                              publish: COPY into Postgres serving.*_next, swap in one transaction
                                                      │
                                                      ▼
                              Django reads serving.* (managed = False) ──▶ page, teaser, h2h, Elo
```

The audience is everyone (review, section 9): a README reader sees layered dbt with marts, contracts and an exposure; a data engineer sees unit-tested tie-breaks and Elo, and an atomic serving load; a site visitor sees no change at all.

## Goals

1. **Layered dbt models**: staging (C) → intermediate (the long one-row-per-team-per-match shape) → marts, holding every deterministic fact in the table above.
2. **Elo as a dbt Python model**, reproducing `data/elo.py` exactly.
3. **Tests on the logic**: dbt unit tests for tie-breaks, matchweek cutoffs, streaks and Elo, with hand-made inputs; generic tests on keys and relationships; **enforced contracts** on every mart the site reads; an **exposure** declaring the football page.
4. **An atomic serving load**: the pipeline copies the marts into a `serving` schema in Postgres and swaps them in with one transaction. The pipeline owns those tables; Django reads them through `managed = False` models. The `football` package still never imports Django.
5. **The site reads the marts**: the season payload, the landing-page teaser, the head-to-head and Elo endpoints, the league and season defaults, the crest monogram and the Fixture admin.
6. **The duplicated logic is deleted** from Python and JavaScript (see "What gets deleted").
7. **The site doesn't change**, and this is proven on the Pi over every league-season (6 leagues × 17 seasons: 93 with data, 9 empty) before the site switches.

## Non-goals (later projects)

- Dagster, schedules, source freshness, deploy on merge (E). Freshness belongs with a scheduler that can act on it.
- The "How this works" page and published dbt docs (F).
- Moving `football_models.js` to an ES module with `node --test`, Biome, `sqlfluff` (the review's step 11). D only deletes from it.
- A separate read-only Postgres role for the web app. Both still use the one `DATABASE_URL` role; splitting roles is a later hardening step.
- Incremental dbt models. At this size, full rebuilds are cheap; measure first.
- Changing what any number means. Where today's Python and JS disagree, D picks the page's (JS) behaviour and says so (see "Known disagreements").

## Anti-goals: these would make D a failure even if it "works"

- **The page changes**: a table order, a matchweek boundary, a streak label, a record, an Elo point or a head-to-head count differs from today for any league-season.
- **The site reads a half-published state**: some serving tables from one run and some from another, or an empty table during a load.
- **Bad marts reach the site**: a failed mart test or contract still publishes.
- **The site is switched before parity is proven** on the Pi's real data.
- **A check that prints a line per league-season** by default, or a rollout step whose "good" isn't stated in one line.
- **Permanent new weight on the Pi**: Node stays installed, or a new always-on service appears.
- **The payload balloons**: the page's embedded season data grows past 2× today's gzipped size.

## Approaches considered

1. **The pipeline copies the marts into Postgres with psycopg `COPY`, in two steps (chosen by the user).** D1 adds the marts, the serving tables and a parity check while the site still reads the old code. Node is installed on the Pi for one parity run over every league-season, then removed. D2 switches the site and deletes the old logic, only after that check reports no differences. Costs two deploys; the site can't change before parity is proven.
2. **DuckDB's Postgres extension writes the serving tables directly.** Less code, but the Pi must download a DuckDB extension whose version is tied to DuckDB's, so an upgrade or a network blip at load time can break a run. Rejected.
3. **One switch-over, parity checked only in CI** against a recorded sample. Quicker, no Node on the Pi, but a quirk in one of 93 league-seasons would reach the site. Rejected.

## The design

### 1. Time and order: the two rules everything depends on

- **Matchweek cutoffs use Europe/London (decided).** Today `buildSnapshots` closes a round at the end of the day in the _viewer's_ time zone. dbt computes it once, in Europe/London, which handles BST. For UK viewers nothing changes; a viewer far from the UK may see an occasional late game counted one matchweek differently. Everything else stays in UTC (C's rule).
- **Name tie-breaks use locale order, as the page does.** `compareTotals` ends with `name.localeCompare`. Binary order puts "Mallorca" before "Málaga"; locale order doesn't. Full ties on points, goal difference and goals are common at early matchweeks, so this matters. The marts sort with DuckDB's ICU collation. **The builder must confirm ICU is available offline in the DuckDB wheel on Linux arm64 and x86-64** (no runtime extension download, see Approach 2). The parity check is what proves the collation matches Node's `localeCompare`.
- **Every "in order" means `date, fixture_id`**, as today's queries and stable sorts do. Every SQL window and `row_number` states its full order explicitly.

### 2. dbt layers

Model names below are the design's; the builder may rename within the `stg_` / `int_` / `fct_` / `dim_` convention.

**Seeds**

- `league_zones` replaces `ZONES` in `data/season.py`: `league_id, from_pos, to_pos, label, kind`. The default for other leagues (top four and bottom three, only with 8 or more teams) is a rule in `dim_league_season`, not seed rows.

**Intermediate**

- `int_matches`: one row per fixture in `fixtures_current`, with derived columns:
  - `team_key` for home and away: the API id, or the stable negative id from the name when the API gave none (`team_key` in `data/season.py`, using CRC-32). DuckDB may have no CRC-32 function; if not, this column is computed in a Python model. It must match `team_key` exactly.
  - `state`: `played`, `live`, `cancelled` or `upcoming` (`match_state`).
  - `round_number` (`round_number`), `stage` (`round_stage`).
  - `in_page`: whether the season page shows it. Regular-season fixtures only, unless the league-season has none, then all (`season_payload`).
  - `shown_hg`, `shown_ag` (goals only for played or live) and `shown_hth`, `shown_hta` (half-time only for played games with both values), exactly as the payload does now.
- `int_team_matches`: two rows per `in_page` played match with a date, one per side: `team_key`, `opponent_key`, `is_home`, `gf`, `ga`, `result` (W/D/L), `points`, the half-time goals, the half-time state (lead/level/behind), and the match's sequence within the season.

**Marts** (all `table`; every one the site reads has `contract: enforced: true`)

| Mart                     | Grain                                                                                                                                                                                          | Replaces                                                          |
| ------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------- |
| `fct_matches`            | one row per fixture, every stage, every league-season                                                                                                                                          | `data_fixture` (the `Fixture` table), and the payload's `matches` |
| `dim_team`               | one row per `team_key`: name, short name, has a real id                                                                                                                                        | `short_name`, `_team`, the monogram's name lookup                 |
| `dim_league_season`      | league × season: league name from the data, team count, total rounds, zones                                                                                                                    | `total_rounds`, zones, `league_season_defaults`'s fixture lookup  |
| `fct_matchweeks`         | league × season × snapshot k (0 = Start): label, short label, round, cutoff, games counted                                                                                                     | `buildSnapshots`                                                  |
| `fct_standings_by_round` | league × season × k × view (overall, home, away, form, ht) × team: pos, p, w, d, l, gf, ga, gd, pts, and the form entries (fixture ids, oldest first)                                          | `tableAt`, `buildModel`'s series, `standings`                     |
| `fct_team_season`        | league × season × team: ppg, home and away ppg, form ppg (last six), clean sheets, failed to score, goals for and against, longest winning and unbeaten runs, current streak (kind and length) | `teamStats`, `currentStreak`, the records' per-team pass          |
| `fct_season_records`     | league × season × record: the fixture or team, and its value                                                                                                                                   | `renderRecords`'s selection, including its tie order              |
| `fct_game_state`         | league × season × team (plus a league row): W/D/L after leading, level and behind at half time, points won from losing positions and dropped from winning ones, goals by half                  | `teamGameState`, `leagueGameState`                                |
| `fct_elo_ratings`        | league × team × game: day, season, rating (rounded as today)                                                                                                                                   | `elo_history`'s series                                            |
| `fct_elo_seasons`        | league × season: label input, start day, end day                                                                                                                                               | `elo_history`'s seasons                                           |
| `fct_head_to_head`       | team pair (lower key first): played, wins each side, draws, goals each side                                                                                                                    | `head_to_head`'s summary                                          |

Notes on the rules each must keep:

- **Matchweeks** keep every detail of `buildSnapshots`: rounds are used when at least 80% of played games have a round number, otherwise weeks; a round closes at the end of the day of its last game within 5 days of the round's median date, and never earlier than the previous round's close; the last cutoff is stretched to the last game. The race series is the overall view of `fct_standings_by_round`; the games in each window come from `fct_matches.snapshot_k`.
- **The form view** is the last six games up to the snapshot; **the ht view** counts only games with a half-time score, as if they stopped at half time.
- **Streak text stays in the browser.** The mart gives the streak's kind (`won_run`, `unbeaten`, `lost_run`, `winless`, `last_result`) and length, following `currentStreak`'s precedence exactly; the JS formats the words. Labels are presentation, the rule is logic.
- **Elo** keeps `data/elo.py`'s inputs and constants: every stage, every dated played fixture of the league, ordered by date and fixture id; start 1500, K 20, home advantage 60, season carry 0.8, newcomers start at the leavers' carried average, the margin multiplier. There is no pandas in the dependencies and D adds none: the model works on plain Python rows and returns a DuckDB relation.
- **Python models and dbt's limits (my call).** dbt can't enforce contracts on Python models, and dbt unit tests run only on SQL models. So:
  - the Elo arithmetic is a plain function in `data_modelling` (no dbt or Django imports), called by a Python model `int_elo_ratings`, and unit-tested with pytest using the hand-made cases listed under Tests;
  - `fct_elo_ratings` and `fct_elo_seasons` are thin SQL marts over it, so the contracts, generic tests and exposure apply as for every other mart;
  - if `team_key`'s CRC-32 needs Python, it lives in its own small Python model (`int_team_keys`) tested the same way, and `int_matches` stays SQL so its unit tests can mock that input.
- **Weeks-mode cutoffs keep today's quirk.** In weeks mode the JS adds 7 × 24 h to the first cutoff, so cutoffs drift an hour across a clock change. The marts copy that rather than "fix" it, so the page doesn't change.
- **Head-to-head** keeps today's scope: every played meeting in any league, any season, any stage, matched on the API team id (so teams with no API id have none, as now). The meetings list comes from `fct_matches`; the summary from `fct_head_to_head`. Showing the record from the other team's side stays in the view: that's presentation.
- **Labels** that come from Django config (league names from `League`, season labels from `Season`) stay joined in Django. They're site configuration, not football logic.

**Tests**

- **Unit tests** (dbt 1.8+, hand-made rows):
  - tie-breaks: points, then goal difference, then goals, then name in locale order (with an accented pair);
  - matchweek cutoffs: a rearranged game more than 5 days after the median lands in a later matchweek; the weeks fallback under 80% numbered; a Saturday 23:30 UTC game in BST belongs to the next London day;
  - form and ht views; each streak kind and the precedence between them;
  - head-to-head counts and goals;
  - with pytest instead (Python models, see above): Elo (one game's numbers checked by hand, the season carry, a newcomer taking the leavers' average, the first season starting everyone at 1500) and, if it is in Python, `team_key` for a team with no id.
- **Generic tests**: unique keys on every mart; `relationships` from team columns to `dim_team`; `accepted_values` on `state`, `view`, `result` and streak kind; not-null on positions and points.
- **Contracts** on every mart in the table above, so a column or type change fails the build before publish.
- **Exposure**: the football page (`/data`), the teaser and the two JSON endpoints depend on the serving marts.
- The existing `fct_fixtures` is folded into `fct_matches` or kept, the builder's call; nothing outside dbt reads it.

### 3. Publishing to Postgres

A new module in `football` (`football/serving.py`; the name is the builder's call), using psycopg directly, with no Django:

```python
def publish_marts(db_path: Path, database_url: str) -> PublishResult: ...
```

1. **Build and test the marts.** `dbt build --select fixtures_current+` (or the marts' selector). Any failing test or contract is a `GateFailure`; nothing is published, an alert is sent, and the site keeps the last publish.
2. **Copy** each serving mart from DuckDB into `serving.<name>_next` with `COPY ... FROM STDIN` (binary or text, builder's call), after creating the `_next` table from the mart's contract.
3. **Swap in one transaction**: for every table, drop the old one and rename `_next` into place, then commit. Readers see the old set or the new set, never a mix. The `ACCESS EXCLUSIVE` locks are held for milliseconds.
4. **Record** the publish: a `serving.publish_log` row (run id, finished at, row count per table, duration). D's own commands print from it; the "How this works" page (F) can show it later.

Rules:

- **The pipeline owns the `serving` schema.** It creates the schema and tables on first publish. Django never migrates them.
- **Column types come from the dbt contracts**, the single source of truth. The publisher maps DuckDB types to Postgres types from the mart's columns. A test asserts that every `managed = False` Django model's fields match its mart's contract, so the two can't drift.
- **Indexes** the views need (league and season on most tables, team pair on head-to-head, team key on the matches) are created on `_next` before the swap.
- **When it runs**: once at the end of every `run_football_pipeline` and `rebuild_football_from_storage` that loaded at least one league-season, not once per league-season. A rebuild of every league-season publishes once. It takes `PipelineLock`, since it reads the warehouse.
- **Budget**: the whole publish (all leagues and seasons, roughly half a million rows) should take under 90 s (ruling R12: dbt is 52 of the Pi's 61 s, so the per-league fallback can't help). D1's rollout measured it.
- **After a publish**, the command bumps the football cache version (Django side), so cached payloads are dropped.
- `make publish-marts` runs it by hand.

### 4. What the site reads (D2)

- **`Fixture`** becomes `managed = False` on `serving.fct_matches`. A migration removes `data_fixture` from Django's state and drops the table (`make deploy` backs the database up first). The Fixture admin stays read-only, now over the serving table.
- **New read models** (`managed = False`) for the other serving marts. How Django addresses the `serving` schema (a schema-qualified `db_table` or a search path) is the builder's call.
- **The season payload** keeps every field it has today and adds the precomputed facts the JS used to derive:
  - `snapshots`: label, short label, round, cutoff and count per k;
  - `tables`: the **overall** view, per k, rows in position order, as compact arrays (`[team, p, w, d, l, gf, ga, pts, [form]]`). Form is the last five entries the page shows (`r.form.slice(-5)`), as indexes into `matches`. The race series is read from these rows;
  - `team_stats`, `records` and `game_state` (per team and league);
  - each match's `k` (its snapshot).
    The exact array layout is the builder's call; it's documented in a comment at the top of the payload builder and of `season.js`. **Budget**: the embedded payload stays under 2× today's gzipped size, measured by the parity check for every league-season.
- **The other four views (home, away, form, ht) come from a new endpoint, prefetched (my call).** Five views at every matchweek won't fit the budget embedded. So `/data/api/season/tables?league=&season=` returns them in the same layout, cached like the payload, and `season.js` fetches it once, right after the first render, not when a view is opened. Switching views then needs no wait, as today. If a view is opened before the fetch has finished, it shows when the fetch lands.
- **The teaser** reads the top rows of the overall view at the last k.
- **The h2h and Elo endpoints** return exactly today's JSON, built from `fct_matches`, `fct_head_to_head`, `fct_elo_ratings` and `fct_elo_seasons`. Their caching stays as it is.

### 5. What gets deleted (D2)

**Python**

- `data/elo.py` (all of it).
- From `data/season.py`: `match_state`, `round_number`, `short_name`, `team_key`, `_team`, `ZONES`, `default_zones`, `TableRow`, `standings`, and the computing parts of `head_to_head`. What remains builds payloads from serving rows (and is renamed if that reads better).
- `data/loading.py` (`load_fixtures`, `fixture_from_row`) and the `load` callback from `run_league_season`: a passed pull now ends at "outcome recorded, `fixtures_current` rebuilt"; the publish at the end of the command puts it on the site.
- `football/rounds.py` (now in `int_matches`); `Fixture.Stage` keeps its choices as plain constants.
- The check-only diff (`data/fixture_diff.py`) compares a pull's rows with `serving.fct_matches` instead of `data_fixture`; it isn't deleted.

**JavaScript**

- `season.js`: `buildSnapshots`, `compareTotals`, `tableAt`, `addResult`, the totals walk and series in `buildModel`, the computing in `teamStats`, `currentStreak` and `renderRecords`. They become reads of the payload. Drawing, interaction, formatting and `difficulty` (a display rule over positions) stay.
- `football_models.js`: `halfTimeState`, `fullTimeResult`, `teamGameState`, `leagueGameState`. The fit, expected points, Poisson and the simulation stay.

### 6. The parity check (D1)

The proof that the site won't change, run on the Pi over every league-season. It compares today's answers with the marts' answers, computed from the same data.

**Today's answers, from today's code, unchanged:**

- **Python** (standings, Elo, head-to-head, the payload's teams, matches, zones and total rounds): today's functions, run against `data_fixture`.
- **JavaScript**: D1 moves the computing parts of `season.js` that D2 deletes (snapshots, tables for every view, series, team stats, streaks, the records' selection) **verbatim** into a new pure file, `season_facts.js`, shaped like `football_models.js` (`window.SeasonFacts` in the browser, `module.exports` under Node). `season.js` calls it, so the page runs exactly the code the check runs. This is a move, not a rewrite: the diff must show the functions' bodies unchanged apart from taking the model as an argument instead of reading `state`. The Playwright smoke tests cover the page after the move.

**The command**: `manage.py check_marts_parity` (name is the builder's call):

1. Exports, for each league-season, today's payload (from `data_fixture`) and the marts' version (from `serving`) to one file under the data directory.
2. Runs `node` on a small script in the repo (no npm packages, Node 18 compatible, run with `TZ=Europe/London`) that loads `season_facts.js` and `football_models.js`, computes today's facts from each payload and compares them with the marts', writing the differences back as JSON.
3. Compares the Python facts itself.
4. Prints, using `BatchReport`, `group_by_league` and `quiet_pipeline_logs` from `data/batch_report.py` (PRs #58–#60):
   - one line per difference, naming the league-season, the fact and the first differing value (for example `league=140 season=2019 table view=overall k=1: pos 7 Málaga vs Mallorca`);
   - one summary line: `102 league-season(s): 93 identical, 0 differ, 0 inputs differ, 9 empty; Elo: 6 leagues identical; h2h: 4,812 pairs identical; payload: largest 1.6× today (gzip)`;
   - with `-v 2`, a line per league-season as well.
   - Exit code 0 only with no differences.
5. Without `node` on the path, it stops with one line saying so and how to install it, before doing anything else.

**Same inputs first (my call).** Today's side reads `data_fixture` in Postgres; the marts read `fixtures_current` in DuckDB. They can differ, for example where a pull passed but the site load then failed (C allows that), or where a season hasn't been reloaded since C. So the check compares the input fixtures first. A league-season whose inputs differ is counted as `inputs differ`, listed, and not compared further, so a data gap never looks like a marts bug. The D1 rollout runs `rebuild_football_from_storage` before the check, so both sides load from the same pulls. **Clean means 0 `inputs differ` and 0 `differ`.** A league-season with no fixtures on either side (an `empty` pull, PR #60; league 357, 2010–2018 today) is counted as `empty`, grouped by league as `BatchReport` does, and is neither identical nor different. The marts simply have no rows for it, and the page shows its usual empty state.

**Floating point**: points per game and similar compare to 1e-9; Elo compares as the rounded integers the page shows.

**In CI**: the same check runs on the test fixtures (recorded real seasons, including an accented-name tie and a BST late kick-off), so a parity break fails the build before it reaches the Pi. Node is already on GitHub's runners.

**Known disagreements** (today's Python and JS don't agree with each other; the marts follow the page):

- The teaser sorts names in binary order and the page in locale order. After D the teaser follows the page. The check counts teaser differences separately and lists them; they're expected only in full ties with accented names.
- The teaser counts played games with no kick-off date; the page doesn't. After D neither does. Also counted and listed separately.

Any other difference is a bug in the marts, fixed before D2.

### 7. Rollout on the Pi

Each PR's description carries its steps, written for `bill@itsbillw.eu` and `~/website/beara_bones`, in as few blocks as possible, each command saying what it proves and what good looks like.

**D1** (marts, publish, parity; the site still reads the old code):

```
cd ~/website/beara_bones && git pull && make deploy
cd beara_bones && uv run --no-dev python manage.py rebuild_football_from_storage   # good: "... 0 failed"; site rows and marts now come from the same pulls, and it publishes at the end
uv run --no-dev python manage.py publish_marts                       # good: "published 11 tables, N rows in Xs", X under 90 s (ruling R12: dbt is 52 of the Pi's 61 s, so the per-league fallback can't help) (a timed rerun of the publish)
sudo apt install -y nodejs                                           # temporary, for the next line only
uv run --no-dev python manage.py check_marts_parity                  # good: "102 league-season(s): 93 identical, 0 differ, 0 inputs differ, 9 empty" and Elo/h2h identical
sudo apt purge -y nodejs && sudo apt autoremove -y                   # Node off the Pi again
```

If the parity check shows differences, paste only its output: each difference is one line. They're fixed in follow-up commits on D1 and the check is rerun (Node goes on and off again).

**D2** (the site switches; old logic deleted), after D1's check is clean:

```
cd ~/website/beara_bones && git pull && make deploy                  # backs up, then drops data_fixture
cd beara_bones && uv run --no-dev python manage.py publish_marts     # good: same table count, row counts as D1, X under 90 s (ruling R12: dbt is 52 of the Pi's 61 s, so the per-league fallback can't help)
```

Then open `/data` and the landing page: they should look exactly as before. A refresh from the admin should end with a new publish (`publish_log` row; the command prints it).

## Left to the builder

- Module, model, command and file names; whether `fct_fixtures` stays.
- How `team_key`'s CRC-32 is computed in dbt (SQL if DuckDB has it, else a Python model).
- The payload's compact array layout, within the 2× gzip budget.
- `COPY` format; how Django addresses the `serving` schema.
- How `season_facts.js` takes the model (an argument object is fine), as long as the bodies are otherwise unchanged.
- How the Node script and the command exchange data (files under the data directory, or stdin/stdout).

## Done means

- **D1**: the marts, unit tests (dbt and pytest), contracts and exposure exist; `publish_marts` swaps the serving tables atomically and runs at the end of both commands; `season_facts.js` holds the moved JS; `check_marts_parity` passes in CI and, on the Pi, reports 0 differences across every league-season; Node is off the Pi again.
- **D2**: the site reads only serving tables; `data_fixture`, `data/elo.py`, `data/loading.py`, `football/rounds.py`, `season_facts.js` and the deleted JS and Python functions are gone; the payload is within budget; `make check` and CI pass, including the e2e smoke tests.
- The README pipeline section and diagram, `docs/deployment.md` (publish, parity, rollout) and `Makefile` help describe the new behaviour.
