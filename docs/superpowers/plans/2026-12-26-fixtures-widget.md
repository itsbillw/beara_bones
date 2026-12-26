# Fixtures and results card: build plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Put a "Fixtures and results" card on the football Overview that pages through a season's matchweeks and play-offs, and names the clubs that went up and down.

**Architecture:** Three new published tables hold the new facts, worked out in dbt from games already stored. The season payload gains one key, `fixtures`, which is null until those tables exist, and the card stays hidden while it is null. One script without page access decides what each game says; a second one draws it.

**Tech stack:** dbt on DuckDB, Postgres 17, Django, plain JavaScript modules with no build step, pytest, `node --test`, Playwright. Nothing new is installed.

**Spec:** [`docs/superpowers/specs/2026-12-26-fixtures-widget-design.md`](../specs/2026-12-26-fixtures-widget-design.md). Read it before your task: its tables of labels and its criteria are part of every task here. Status: **waiting for `/plan-review` and the owner's approval. Nothing is built.**

## Global Constraints

- Rearranged means **more than five days** (5 × 86,400,000 ms) from the middle game of its matchweek, either side. The middle game is `dates[len(dates) // 2 + 1]` of the sorted dates, as in `fct_matchweeks.sql`.
- "No result" means kicked off **more than two days before the last download** (`pulled_at`), never today's date.
- The new facts never stop the nightly update: every new data test that could fail on real data has `severity: warn`.
- The new facts go in tables of their own. No column is added to an existing table.
- Play-off games never join `matches` in the payload.
- The embedded payload stays under **11,176 bytes** gzipped (2 × 5,588; ADR-0013).
- `/data` stays within Lighthouse's limits: 260 KB in total, 95 KB of scripts, layout shift 0.05, full marks for accessibility, best practices and SEO.
- Controls that turn the page are at least **44 pixels** high. Layout is checked at **390, 360 and 320** pixels wide.
- Text reaches the page only through `textContent` (the `el()` helper), never `innerHTML`.
- One serving table per SQL statement (ADR-0008). Golden files change only through `UPDATE_MARTS_GOLDEN=1`, and the diff is read.
- Copy is British English and word for word as in the spec. Scores use an en dash: `2–0`.
- Commit subjects are at most 72 characters. Push `claude/kind-bohr-iinfi2` after every task; never `main`.

## Review Focus

Five things the spec implies but doesn't spell out, each with a test in the task named:

1. **The visitor switches league while the card is on another page.** It starts afresh, or hides, with nothing left over from the old season (Task 6).
2. **The visitor presses the browser's Back button after opening a club.** The card is still on the same matchweek (Task 6).
3. **A game with no date at all.** It says "Date TBC", counts as "to come" and comes last (Tasks 5 and 6).
4. **Facts older than the games,** as after a revert and a second merge. Games the page doesn't know are ignored and the page loads (Task 4).
5. **A play-off opponent the supplier gives no id.** Its name shows with no badge, and nothing breaks (Task 4).

## Before starting

- Tests need Postgres: `service postgresql start`, then `pg_isready`.
- `make dbt-checks` downloads from `hub.getdbt.com`, which this environment blocks. Before Task 1, ask the owner through the environment card to allow it. If the answer is no, record "not run here" and rely on the same check on the pull request.

## File map

| File                                                                  | Job                                                               | Task |
| --------------------------------------------------------------------- | ----------------------------------------------------------------- | ---- |
| `data_modelling/seeds/team_codes.csv`                                 | The eight new club codes                                          | 1    |
| `data_modelling/seeds/league_above.csv`, `season_notes.csv`           | Which league is above which; notes on odd seasons                 | 2    |
| `data_modelling/models/intermediate/int_fixture_timing.sql`           | Per game: to come, rearranged, which leg                          | 2    |
| `data_modelling/models/intermediate/int_league_season_status.sql`     | Per season: finished, next season in                              | 2    |
| `data_modelling/models/marts/dim_season_fixtures.sql`                 | Published: which page opens                                       | 2    |
| `data_modelling/models/marts/fct_fixture_labels.sql`                  | Published: rearranged games and legs                              | 2    |
| `data_modelling/models/intermediate/int_team_moves.sql`               | Per club: up or down, before the oddity check                     | 3    |
| `data_modelling/models/marts/fct_team_moves.sql`                      | Published: clubs that went up or down                             | 3    |
| `data_modelling/tests/warn_*.sql`                                     | The two oddity checks, warnings only                              | 1, 3 |
| `football/testing.py`                                                 | A made-up story of six league-seasons, shared by every test layer | 2    |
| `beara_bones/data/serving_models.py`, two migrations                  | Read models for the three tables                                  | 2, 3 |
| `beara_bones/data/serving_payload.py`                                 | The payload's `fixtures` key                                      | 4    |
| `beara_bones/data/static/data/js/season/fixtures_model.js`            | What each page and game says, without touching the page           | 5    |
| `beara_bones/data/static/data/js/season/fixtures.js`                  | Draws the card and handles taps and keys                          | 6    |
| `beara_bones/data/templates/data/data.html`, `season.css`, `views.py` | The card's place, look and kept space                             | 6    |
| `beara_bones/data/static/data/js/season/kpis.js`                      | The tiles at the top                                              | 7    |
| `beara_bones/data/management/commands/seed_demo_football.py`          | The demo league shows every case                                  | 8    |

---

### Task 1: Club codes that nobody shares (data-engineer)

**Files:**

- Create: `data_modelling/seeds/team_codes.csv`, `data_modelling/tests/warn_shared_team_codes.sql`
- Modify: `data_modelling/seeds/schema.yml`, `data_modelling/models/marts/dim_team.sql`, `dim_team_season.sql` and their `short_name` descriptions in `schema.yml`, `football/gates.py` (`CURRENT_SELECT`)
- Test: `tests/test_dbt_marts.py`, `tests/test_serving.py:100`, `tests/test_stages.py:526-534`, `beara_bones/orchestration/tests/test_assets.py:43`

**Interfaces:**

- Produces: seed `team_codes(team_id bigint, name varchar, code varchar)`; `CURRENT_SELECT = "fixtures_current+ league_zones team_codes"`; the test helper `_warnings(db: Path) -> set[str]`.

- [ ] **Step 1: Write the failing tests** in `tests/test_dbt_marts.py`

```python
def _warnings(db: Path) -> set[str]:
    """The checks that warned in the warehouse's last build."""
    results = last_build(db, since=datetime(2000, 1, 1, tzinfo=UTC))
    return {r["unique_id"].split(".")[2] for r in results if r["status"] == "warn"}


def _one_game(home: tuple[int, str], away: tuple[int, str]) -> dict:
    row = {"fixture_id": 1, "date": datetime(2025, 8, 16, 14, tzinfo=UTC), "status_short": "NS"}
    row |= {"league_name": "L", "league_round": "Regular Season - 1", "home_team_id": home[0]}
    row |= {"home_team_name": home[1], "away_team_id": away[0], "away_team_name": away[1]}
    return api_page(40, 2025, [row])


NEW_CODES = {
    (1356, "Blackpool"): "BPL", (3850, "Drogheda United"): "DRO", (535, "Malaga"): "MGA",
    (82, "Montpellier"): "MTP", (102, "Nancy"): "NCY", (652, "Shamrock Rovers"): "SHA",
    (3842, "Sligo Rovers"): "SLI", (720, "Valladolid"): "VLD",
}  # fmt: skip


def test_the_code_list_is_the_designs():
    rows = csv.DictReader((DBT_PROJECT_DIR / "seeds" / "team_codes.csv").open())
    assert {(int(r["team_id"]), r["name"]): r["code"] for r in rows} == NEW_CODES


def test_a_listed_club_has_its_own_code_in_both_team_tables(tmp_path):
    db = build_marts(tmp_path, {(40, 2025): _one_game((1356, "Blackpool"), (67, "Blackburn"))})
    for table in ("dim_team", "dim_team_season"):
        assert dict(_query(db, f"select name, short_name from main.{table}")) == {
            "Blackpool": "BPL",
            "Blackburn": "BLA",
        }
    assert "warn_shared_team_codes" not in _warnings(db)


def test_two_clubs_with_one_code_only_warn(tmp_path):
    db = build_marts(tmp_path, {(40, 2025): _one_game((1, "Monaco"), (2, "Montrose"))})  # asserts the build passed
    assert "warn_shared_team_codes" in _warnings(db)
```

- [ ] **Step 2: See them fail.** Run: `uv run pytest tests/test_dbt_marts.py -k "code" -q`. Expected: three failures, the first on the missing seed.
- [ ] **Step 3: Add the seed and use it.** Eight rows, as `NEW_CODES`, with a comment-free header `team_id,name,code`. In both models, left join on the team's id and take `coalesce(code, <today's rule>)`. In `schema.yml`: column types, a description, and `not_null` and `unique` on `team_id` (these are about our own list, so they may fail the build).
- [ ] **Step 4: Add the warning.** `warn_shared_team_codes.sql` starts `{{ config(severity='warn') }}` and returns every league-season with two clubs on one code. It covers the clubs in `dim_team_season` and those in the season's play-off games (codes from `dim_team`).
- [ ] **Step 5: Add `team_codes` to `CURRENT_SELECT`** and to the three tests that name `league_zones`: `tests/test_serving.py:100` expects the new string, `test_stages.py` that `team_codes` is in it and isn't built after a load, `test_assets.py:43` that the unfed list is the seeds, sorted.
- [ ] **Step 6: Run.** `uv run pytest tests/test_dbt_marts.py tests/test_serving.py tests/test_stages.py beara_bones/orchestration beara_bones/data/tests/test_serving_payload.py -q`. Expected: all pass, and no golden file changes (none holds these clubs' ids).
- [ ] **Step 7: Commit** "Give eight clubs a code that no rival shares", then push.

---

### Task 2: Which page opens, and each game's labels (data-engineer)

**Files:**

- Create: `data_modelling/seeds/league_above.csv`, `season_notes.csv`; `models/intermediate/int_fixture_timing.sql`, `int_league_season_status.sql`; `models/marts/dim_season_fixtures.sql`, `fct_fixture_labels.sql`; `beara_bones/data/migrations/0012_fixtures_card_models.py`
- Modify: `seeds/schema.yml`, both `schema.yml` and `unit_tests.yml` files under `models/`, `models/exposures.yml`, `football/gates.py`, `football/serving.py` (`SERVING_INDEXES`), `football/testing.py`, `beara_bones/data/serving_models.py`, `beara_bones/data/tests/helpers.py` (`_publish`)
- Test: `tests/test_dbt_marts.py` (`== 12` becomes `== 14`), the dbt unit tests, the seed tests from Task 1

**Interfaces:**

- Consumes: `_warnings`, `CURRENT_SELECT` from Task 1.
- Produces:
  - Seeds `league_above(league bigint, league_above bigint, clubs_up integer)`: one row, `40,39,3`. `season_notes(league bigint, season bigint, note varchar)`: one row, `40,2025`, with the spec's Southampton sentence. Both join `CURRENT_SELECT`.
  - `int_fixture_timing`: `league, season, fixture_id, round_number, state, date, home_key, away_key, middle_at, is_matchweek_game, is_playoff_game, is_to_come, is_rearranged, leg`.
  - `int_league_season_status`: `league, season, league_above, clubs_up, is_finished, moves_known`; one row per league-season with a matchweek game.
  - `dim_season_fixtures` (one row per league-season): `league bigint, season bigint, opens_playoffs boolean, open_round integer, results_round integer, is_finished boolean, moves_known boolean, has_league_above boolean, playoffs_note varchar`. Not null: all but `open_round`, `results_round`, `playoffs_note`.
  - `fct_fixture_labels` (only games with something to say): `league bigint, season bigint, fixture_id bigint, is_rearranged boolean, leg integer`. Not null: all but `leg`.
  - Django models `ServingSeasonFixtures`, `ServingFixtureLabel`.
  - `football.testing`: `build_marts`, `publish_pages` and the Django helper `_publish` take `pulled_at: datetime = PULLED_AT`; `league_rows(teams: Mapping[int, str], *, first: datetime, now: datetime, league_name: str, first_id: int) -> list[dict[str, Any]]`; `story_pages(now: datetime) -> dict[tuple[int, int], dict[str, Any]]`.

**The rules, as columns:**

- `is_matchweek_game`: on the page, stage `regular`, with a round number. `is_playoff_game`: stage `playoff` and not on the page. So a cup has neither, and gets no card.
- `middle_at`: from the matchweek's dated games that are neither cancelled nor `PST`.
- `is_to_come`: state `upcoming` or `live`, not `PST`, and either undated or `date >= pulled_at - interval 2 days`.
- `leg`: 1 or 2 by date when the same two clubs meet exactly twice in one play-off `league_round`; else null.
- `is_finished`: no matchweek game to come, and at least one played.
- `moves_known`: finished, and next season is in full, in this league and in the league above if it has one. In full means at least n × (n − 1) matchweek games for its n clubs. All 110 stored seasons meet that.
- The page that opens is the spec's five steps in order. Break ties by the lower round. With nothing at all to choose, open the first matchweek.
- `results_round`: the round of the latest played game that isn't rearranged.

**The story** (`story_pages(now)`), used by Tasks 2, 3, 4 and 6. `league_rows` makes a double round robin, one matchweek a week from `first`; the last game of each matchweek is a day later. A game kicked off before `now` is `FT`, 2–0 to the lower team id, 1–0 at half time; the others are `NS`. Venues are `"<home> Ground"`.

| League-season | Clubs                                                                                                                               | First game                 | Extra                                                                                                                        |
| ------------- | ----------------------------------------------------------------------------------------------------------------------------------- | -------------------------- | ---------------------------------------------------------------------------------------------------------------------------- |
| 39, 2024      | 1 Arsenal, 2 Brighton & Hove Albion, 3 Chelsea, 4 Everton, 5 Fulham, 6 Leicester, 7 Ipswich, 8 Southampton                          | 52 weeks before `now`      | none                                                                                                                         |
| 40, 2024      | 11 Leeds, 12 Burnley, 13 Sunderland, 14 Bristol City, 15 Sheffield Utd, 16 Coventry, 17 Millwall, 18 Luton, 19 Plymouth, 20 Cardiff | 52 weeks before `now`      | "Semi-finals": 16 v 13, 15 v 14, then both returns; "Final": 13 v 14, 1–1, `PEN`                                             |
| 39, 2025      | 1 to 5, 11, 12, 13                                                                                                                  | 6 weeks and 4 hours before | Matchweek 4's first game `SUSP` at 1–0; 5's first game `NS`, moved to 2 hours after `now`; 9's first `PST`; 10's first `TBD` |
| 40, 2025      | 14 to 17, 6, 7, 8, 21 Wrexham, 22 Birmingham, 23 Wycombe                                                                            | 6 weeks and 3 days before  | Matchweek 18's first game has no date                                                                                        |
| 78, 2023      | 31 Bayern München, 32 Borussia Dortmund, 33 VfB Stuttgart, 34 Hertha BSC                                                            | 104 weeks before           | "Relegation Round": 35 Hamburger SV v 33, 3–0; 33 v 35, 1–1                                                                  |
| 78, 2024      | 31, 32, 35, 36 Heidenheim                                                                                                           | 52 weeks before            | none                                                                                                                         |

- [ ] **Step 1: Write the dbt unit test for `int_fixture_timing`.** I ran these rows through a trial query; the expected values are its output. Mock `int_matches` with these columns; everything is league 1, season 2025, `pulled_at` 2025-12-28 15:00:00+00.

| fixture | date (UTC)          | state     | status | round / stage        | home v away | is_to_come | is_rearranged | leg |
| ------- | ------------------- | --------- | ------ | -------------------- | ----------- | ---------- | ------------- | --- |
| 1       | 2025-12-20 14:59:59 | played    | FT     | 17 regular           | 1 v 2       | false      | **true**      |     |
| 2       | 2025-12-26 14:59:59 | live      | SUSP   | 17 regular           | 3 v 4       | **false**  | false         |     |
| 3       | 2025-12-26 15:00:00 | live      | 1H     | 17 regular           | 5 v 6       | true       | false         |     |
| 4       | 2025-12-31 15:00:00 | upcoming  | NS     | 17 regular           | 7 v 8       | true       | **false**     |     |
| 5       | 2025-12-31 15:00:01 | upcoming  | NS     | 17 regular           | 9 v 10      | true       | **true**      |     |
| 6       | 2026-01-20 15:00:00 | upcoming  | PST    | 17 regular           | 11 v 12     | false      | false         |     |
| 7       | 2026-01-20 15:00:00 | cancelled | CANC   | 17 regular           | 13 v 14     | false      | false         |     |
| 8       | none                | upcoming  | TBD    | 17 regular           | 15 v 16     | true       | false         |     |
| 11      | 2026-05-08 19:00:00 | upcoming  | NS     | Semi-finals, playoff | 1 v 2       | true       | false         | 1   |
| 12      | 2026-05-12 19:00:00 | upcoming  | NS     | Semi-finals, playoff | 2 v 1       | true       | false         | 2   |
| 13      | 2026-05-23 14:00:00 | upcoming  | NS     | Final, playoff       | 1 v 3       | true       | false         |     |

`middle_at` is 2025-12-26 15:00:00 for games 1 to 8. Add league 2 with one game "Round of 16", stage `playoff`, `in_page` true: both `is_…_game` columns are false.

- [ ] **Step 2: Write the unit test for `dim_season_fixtures`,** one league per case, mocking `int_fixture_timing`, `int_league_season_status` and `season_notes`. Also checked with a trial query.

| League | Games (matchweek and what is left)                                                  | League above | Opens     | `results_round` |
| ------ | ----------------------------------------------------------------------------------- | ------------ | --------- | --------------- |
| 1      | 17 played and one to come; 18 to come                                               | no           | 17        | 17              |
| 2      | 17 played; 18 to come                                                               | no           | 18        | 17              |
| 3      | 15 has one that is not to come, not played; 17 played; 18 to come                   | no           | 18        | 17              |
| 4      | 15 has a rearranged one to come tomorrow; 17 played; 18 to come                     | no           | 18        | 17              |
| 5      | 15 has a rearranged one to come; 38 played                                          | no           | 15        | 38              |
| 6      | 46 played; a play-off game played                                                   | 39           | play-offs | 46              |
| 7      | 34 played; a play-off game played                                                   | no           | 34        | 34              |
| 8      | 34 played; a play-off game to come                                                  | no           | play-offs | 34              |
| 9      | 46 played; no play-off games                                                        | 39           | 46        | 46              |
| 10     | 17 with its middle game on 10 January; 18 on 3 January; both to come                | no           | 18        | none            |
| 11     | 1 and 2, nothing played or to come                                                  | no           | 1         | none            |
| 12     | 15 has a rearranged one played on 28 December; 17 played on 26 December; 18 to come | no           | 18        | 17              |

- [ ] **Step 3: Write the unit test for `int_league_season_status`,** with two clubs a season, so 2 games are "in full". Season S is finished unless stated: (40, 2001) with 40 and 39 in full in 2002: known. (40, 2011) with 39 at 1 game in 2012: not known. (40, 2021) with 40 missing in 2022: not known. (40, 2031) with a game to come: not finished, not known. (39, 2001) with 39 in full in 2002: known.
- [ ] **Step 4: Write the end-to-end test** in `tests/test_dbt_marts.py`, and change `== 12` to `== 14`.

```python
NOW = datetime(2025, 12, 27, 16, tzinfo=UTC)


@pytest.fixture(scope="module")
def story(tmp_path_factory):
    return build_marts(tmp_path_factory.mktemp("story"), story_pages(NOW), pulled_at=NOW)


def test_each_story_season_opens_on_the_right_page(story):
    found = _query(story, "select league, season, opens_playoffs, open_round, results_round, is_finished, moves_known"
                          " from main.dim_season_fixtures order by 1, 2")  # fmt: skip
    assert found == [
        (39, 2024, False, 14, 14, True, True),
        (39, 2025, False, 7, 7, False, False),
        (40, 2024, True, None, 18, True, True),
        (40, 2025, False, 8, 7, False, False),
        (78, 2023, False, 6, 6, True, True),
        (78, 2024, False, 6, 6, True, False),
    ]


def test_only_games_with_something_to_say_have_labels(story):
    found = _query(
        story,
        "select league, season, is_rearranged, leg, count(*) from main.fct_fixture_labels group by all order by all",
    )
    assert found == [(39, 2025, True, None, 1), (40, 2024, False, 1, 2), (40, 2024, False, 2, 2),
                     (78, 2023, False, 1, 1), (78, 2023, False, 2, 1)]  # fmt: skip


def test_the_southampton_note_is_on_its_season(story):
    notes = _query(
        story, "select league, season, playoffs_note from main.dim_season_fixtures where playoffs_note is not null"
    )
    assert notes == [
        (40, 2025, "Southampton won their semi-final but were then expelled, so Middlesbrough played in the final.")
    ]
```

- [ ] **Step 5: See them fail.** Run: `uv run pytest tests/test_dbt_marts.py -k "story or publish_order or labels or note" -q`. Expected: failures on the missing `story_pages` and models.
- [ ] **Step 6: Build it.** The seeds, the two intermediate models, the two marts with enforced contracts and the `serving` tag, a description for every model and column, and `unique` tests with `config: {severity: warn}`. A null in a not-null column fails the build and so stops the update, so make those columns impossible to be null (`coalesce`), and leave out games without both clubs' keys. Add the marts to the end of `SERVING_MARTS` and `SERVING_INDEXES` (`[_LEAGUE_SEASON]` each) and to the exposure.
- [ ] **Step 7: Add the two Django models and the migration** (`makemigrations data -n fixtures_card_models`; it only records state, `managed = False`). Primary keys: `(league, season)` and `(league, season, fixture_id)`.
- [ ] **Step 8: Run.** `uv run pytest tests beara_bones/data beara_bones/orchestration -q -n auto`. Expected: all pass, golden files untouched. Then `make typecheck` and, if the site is allowed, `make dbt-checks`; a rule broken on purpose gets its line and reason in `dbt_checks/seeds/`.
- [ ] **Step 9: Commit** "Work out which matchweek the fixtures card opens on", then push.

---

### Task 3: Which clubs went up and down (data-engineer)

**Files:**

- Create: `models/intermediate/int_team_moves.sql`, `models/marts/fct_team_moves.sql`, `data_modelling/tests/warn_odd_team_moves.sql`, `beara_bones/data/migrations/0013_team_moves_model.py`, `docs/adr/0027-fixtures-facts-warn-and-never-block.md`
- Modify: the schema, unit test, exposure, gates, serving and model files of Task 2; `docs/adr/README.md`; the "12 tables" in `README.md:20`, `docs/pipeline.md:26`, `docs/deployment.md:1200-1202`, `docs/adr/0007-atomic-publish.md:13`, `docs/adr/README.md:43`, and the examples in `beara_bones/data/publishing.py:74` and `tasks.py:14` (all become 15)
- Test: `tests/test_dbt_marts.py` (`== 14` becomes `== 15`), dbt unit test

**Interfaces:**

- Consumes: `int_fixture_timing`, `int_league_season_status`, `league_above`, the `story` fixture.
- Produces: `fct_team_moves(league bigint, season bigint, team_key bigint, direction varchar, in_playoffs boolean)`, all not null, `direction` one of `up`, `down`; only clubs that moved. Django model `ServingTeamMove`. `int_team_moves` has the same columns plus `clubs_in_line bigint`, the number of clubs with that direction that season.

**The rule:** for seasons with `moves_known`, over the clubs in matchweek games. Up: in `league_above` next season. Down: in neither. A line is **odd** when "up" isn't exactly `clubs_up`, or "down" isn't 1 to 4. `fct_team_moves` leaves out an odd line; the warning lists it, a line of nobody included.

- [ ] **Step 1: Write the failing tests.** In the unit test for `fct_team_moves`, mock `int_team_moves` and `league_above`: league 40 with `clubs_in_line` 3 up and 3 down keeps six rows; league 40 with 2 up keeps only its "down" rows; league 78 with 5 down keeps none. Then in `tests/test_dbt_marts.py`:

```python
def test_the_story_names_every_club_that_moved(story):
    found = _query(
        story, "select league, season, direction, team_key, in_playoffs from main.fct_team_moves order by all"
    )
    assert found == [
        (39, 2024, "down", 6, False), (39, 2024, "down", 7, False), (39, 2024, "down", 8, False),
        (40, 2024, "down", 18, False), (40, 2024, "down", 19, False), (40, 2024, "down", 20, False),
        (40, 2024, "up", 11, False), (40, 2024, "up", 12, False), (40, 2024, "up", 13, True),
        (78, 2023, "down", 33, True), (78, 2023, "down", 34, False),
    ]  # fmt: skip
    assert "warn_odd_team_moves" not in _warnings(story)


def test_an_odd_set_of_moves_warns_and_names_nobody(tmp_path):
    """Five of the Bundesliga's clubs gone at once: the build passes, warns, and that line stays off the page."""
    first = datetime(2023, 8, 5, 14, tzinfo=UTC)
    old = {n: f"Old {n}" for n in range(1, 7)}
    new = {1: "Old 1", **{n: f"New {n}" for n in range(11, 16)}}
    pages = {
        (78, year): api_page(78, year, league_rows(teams, first=first.replace(year=year), now=NOW, league_name="B", first_id=year * 100))
        for year, teams in ((2023, old), (2024, new))
    }  # fmt: skip
    db = build_marts(tmp_path, pages, pulled_at=NOW)
    assert _query(db, "select * from main.fct_team_moves") == []
    assert "warn_odd_team_moves" in _warnings(db)
```

- [ ] **Step 2: See them fail.** Run: `uv run pytest tests/test_dbt_marts.py -k "moved or odd or publish_order" -q`. Expected: failures on the missing model.
- [ ] **Step 3: Build** the models, the warning (`severity='warn'`), the contract, the Django model and its migration.
- [ ] **Step 4: Write ADR-0027.** Context: the gates fail closed (ADR-0004), and all leagues are published together. Decision: the card's facts live in tables of their own, their checks only warn, and an odd line is left off the page. Consequences: a wrong fact can hide a line but never hold back the scores; warnings show on Dagster's checks, and nobody is messaged about them.
- [ ] **Step 5: Change 12 to 15** in the places listed. Check with `grep -rnE "(all|the|published) 12 |12 (tables|serving|contracted)" README.md docs beara_bones football --include=*.md --include=*.py`: only dated history (the PR and spec records) may remain.
- [ ] **Step 6: Try it on real seasons.** With a throwaway script in the scratch folder, fetch the live site's public `/data/api/season` for league 40, seasons 2011 to 2025, and league 39, seasons 2012 to 2026, as polite single requests. Turn them into pages with `api_page`, build, and count. Expected: 15 Championship seasons with three up and three down; Huddersfield up in 2016, Luton up in 2022, Wigan down in 2019. Record the result in the task report. Commit none of it.
- [ ] **Step 7: Run** as in Task 2, Step 8. Expected: all pass.
- [ ] **Step 8: Commit** "Work out which clubs went up and down each season", then push.

---

### Task 4: The season's data carries the card (backend-engineer)

**Files:**

- Modify: `beara_bones/data/serving_payload.py` (and its docstring, the payload's contract)
- Create: `beara_bones/data/tests/test_fixtures_card.py`
- Test: `beara_bones/data/tests/test_serving_payload.py` (key set, size), the golden files

**Interfaces:**

- Consumes: `ServingSeasonFixtures`, `ServingFixtureLabel`, `ServingTeamMove`, `story_pages`, `_publish(..., pulled_at=)`.
- Produces: `payload["fixtures"]`, null or:

```python
{
    "open": 18,  # a matchweek number, or "playoffs"
    "results": 17,  # the matchweek played most recently, or None
    "finished": False,  # the league games are over
    "promotes": True,  # there is a league above this one
    "rearranged": [152],  # indexes into matches
    "moves": None,  # not known yet, or {"up": [id], "down": [id], "playoffs": [id]} in table order
    "note": None,  # a sentence for the play-offs page
    "playoffs": [  # in date, fixture_id order
        {
            "id": 1,
            "date": "…",
            "name": "Semi-finals",
            "leg": 1,
            "home": 16,
            "away": 13,
            "hg": 0,
            "ag": 2,
            "hth": 0,
            "hta": 1,
            "state": "played",
            "status": "FT",
            "venue": "…",
        },
    ],
    "clubs": [{"id": 35, "name": "Hamburger SV", "short": "HSV", "crest": "/data/crest/35/"}],
}  # clubs: play-off clubs that aren't in teams
```

`moves["playoffs"]` lists the moved clubs that played in the play-offs. The key is also in `_empty_payload`, as None.

- [ ] **Step 1: Write the failing tests** in `test_fixtures_card.py`. One class publishes `story_pages(NOW)` with `pulled_at=NOW`, plus `(980, 2024)`: `synthetic_380` with five play-off games added, as in the story's 40/2024. `card(league, season)` is `season_payload(league, season)["fixtures"]`.

```python
def test_a_season_under_way(self) -> None:
    payload = season_payload(39, 2025)
    card = payload["fixtures"]
    self.assertEqual((card["open"], card["results"], card["finished"], card["promotes"]), (7, 7, False, False))
    [moved] = [payload["matches"][m] for m in card["rearranged"]]
    self.assertEqual((moved["round"], moved["date"]), (5, (NOW + timedelta(hours=2)).isoformat()))
    self.assertEqual((card["moves"], card["playoffs"], card["clubs"]), (None, [], []))


def test_a_finished_championship(self) -> None:
    payload = season_payload(40, 2024)
    card = payload["fixtures"]
    self.assertEqual((card["open"], card["promotes"]), ("playoffs", True))
    self.assertEqual(card["moves"], {"up": [11, 12, 13], "down": [18, 19, 20], "playoffs": [13]})
    self.assertEqual(
        [(g["name"], g["leg"]) for g in card["playoffs"]],
        [("Semi-finals", 1)] * 2 + [("Semi-finals", 2)] * 2 + [("Final", None)],
    )
    self.assertEqual(
        {m["round"] for m in payload["matches"]}, set(range(1, 19))
    )  # the play-offs stay out of the main list


def test_a_club_from_another_division_has_a_name_and_a_code(self) -> None:
    card = self.card(78, 2023)
    self.assertEqual([(c["id"], c["name"], c["short"]) for c in card["clubs"]], [(35, "Hamburger SV", "HSV")])
    self.assertEqual(card["moves"], {"up": [], "down": [33, 34], "playoffs": [33]})


def test_a_finished_season_with_no_next_one_names_nobody(self) -> None:
    card = self.card(78, 2024)
    self.assertEqual((card["finished"], card["moves"]), (True, None))


def test_an_opponent_without_an_id_shows_by_name(self) -> None:  # Review Focus 5
    """A second publish of 78/2023 with Hamburger SV's id removed (home_team_id and away_team_id None)."""
    [club] = self.card(78, 2023)["clubs"]
    self.assertEqual((club["name"], club["crest"]), ("Hamburger SV", None))


def test_facts_about_unknown_games_and_clubs_are_ignored(self) -> None:  # Review Focus 4
    before = self.card(39, 2025), self.card(40, 2024)
    with connection.cursor() as cursor:
        cursor.execute("INSERT INTO serving.fct_fixture_labels VALUES (39, 2025, 999999999, true, null)")
        cursor.execute("INSERT INTO serving.fct_team_moves VALUES (40, 2024, 999999999, 'down', false)")
    cache.clear()
    self.assertEqual((self.card(39, 2025), self.card(40, 2024)), before)


def test_a_season_with_play_offs_is_within_the_size_limit(self) -> None:
    payload = season_payload(980, 2024)
    self.assertEqual(len(payload["fixtures"]["playoffs"]), 5)
    self.assertLessEqual(len(gzip.compress(json.dumps(payload, separators=(",", ":")).encode(), mtime=0)), 11_176)


def test_saved_copies_belong_to_one_release(self) -> None:
    keys = set()
    for release in ("old", "new"):
        with patch("data.serving_payload.release_id", return_value=release):
            keys.add(serving_payload._cache_key("season", 39, 2025))
    self.assertEqual(len(keys), 2)
```

A second class publishes the story, then drops the three new tables over its own connection, as before the first update:

```python
def test_new_code_on_old_data(self) -> None:
    self.assertIsNone(season_payload(39, 2025)["fixtures"])
    self.client.force_login(get_user_model().objects.create_superuser("a", "a@b.com", "pass"))
    for path in ("/data?league=39&season=2025", "/data/api/season?league=39&season=2025", "/data/api/season/tables?league=39&season=2025",
                 "/data/api/elo?league=39", "/", reverse("admin:data_fixture_changelist")):  # fmt: skip
        with self.subTest(path=path):
            self.assertEqual(self.client.get(path).status_code, 200)


def test_the_card_comes_with_the_next_publish(self) -> None:
    """After publishing the story again, the same call returns a card."""
```

- [ ] **Step 2: See them fail.** Run: `uv run pytest beara_bones/data/tests/test_fixtures_card.py -q`. Expected: `KeyError: 'fixtures'`.
- [ ] **Step 3: Implement** in `serving_payload.py`:
  - `_card_tables_exist() -> bool`: a `pg_catalog` query for `dim_season_fixtures`, like `published_version()`. The three tables arrive in one swap, so one is enough.
  - `_fixtures_card(league_id: int, season: int, index: dict[int, int], teams: list[dict[str, Any]], table: list[list[Any]]) -> dict[str, Any] | None`: None without the tables or without a `dim_season_fixtures` row. Play-offs come from `Fixture` (`stage="playoff", in_page=False`), outside clubs' codes from `ServingTeam`; one table per statement. Skip unknown ids, never index with them: a `KeyError` here would take the page down.
  - `_cache_key` includes `release_id()`.
- [ ] **Step 4: Update the pinned files on purpose.** Add `"fixtures"` to the expected keys, run `UPDATE_MARTS_GOLDEN=1 uv run pytest beara_bones/data/tests/test_serving_payload.py -k golden_files -q`, and check that `git diff` shows only the new key in the `season_*.json` files. If the size test fails, re-measure `PAYLOAD_GZIP_980_2024`, update it, and give the old and new figures in the commit and in ADR-0027.
- [ ] **Step 5: Run.** `uv run pytest beara_bones -q -n auto`, `make test-site`, `make typecheck`. Expected: all pass.
- [ ] **Step 6: Commit** "Send the fixtures card's facts with the season's data", then push.

---

### Task 5: What each page and game says (frontend-engineer)

**Files:**

- Create: `beara_bones/data/static/data/js/season/fixtures_model.js`, `js_tests/fixtures_model.test.js`
- Modify: `beara_bones/data/static/data/js/season/main.js` (import it, and add `fixtures` to its payload notes)

**Interfaces:**

- Consumes: `buildModel(data)` from `model.js` (`matches` with `when` as a Date) and the payload's `fixtures`.
- Produces, all pure and without page access. `now` is always passed in.

```js
/** Game: a match, plus {rearranged: boolean, name: string|null, leg: number|null} (name and leg: play-offs only).
 *  Page: {key: "18"|"playoffs", round: number|null, title: "Matchweek 18"|"Play-offs", games: Game[], from: Date|null, to: Date|null} */
buildFixtures(model, card); // {pages: Page[], open: number, results: number|null}, or null without a card or games
kindOf(game, now); // "played"|"in play"|"awaiting"|"to come"|"postponed"|"suspended"|"cancelled"|"abandoned"
rowOf(game, now); // {middle: string|null, label: string, extra: string, winner: number|null}
countsText(games, now); // "6 played, 1 in play, 3 to come", or "all played"
tagOf(page, now); // "Under way" | "Up next" | null
canChange(fixtures, index, now); // whether "Dates and times can change" shows
alsoComing(fixtures, now); // Game[]
movesOf(card, teams); // [{label: "Went up"|"Went down", clubs: [{team, note}]}], without empty lines
dateRange(from, to, month, locale); // "26 to 27 Dec"; month is "short" or "long"; locale undefined is the visitor's
```

- `rowOf().middle` is null when the kick-off time goes there. `label` shows at every width; `extra` (half-time score, ground) is hidden on phones and empty when there is a label.
- Order of `kindOf`: `PST`, then cancelled (`ABD` is "abandoned"), played, `SUSP` or `INT`, other live, then "awaiting" if `when <= now`, else "to come". Without a date it is "to come".
- `from` and `to` leave out rearranged, postponed, cancelled and abandoned games, unless nothing else is left. Games sort by date, undated last.
- `countsText` order: played, in play, awaiting results, to come, postponed, suspended, cancelled, abandoned.
- A page has begun when any game counted in `from`/`to` is played, in play or past its kick-off. `tagOf` is null when nothing on the page is still to be decided, so a finished season has no tag.
- `canChange`: after the page that opens, and with a game to come.
- `alsoComing`: rearranged games from other matchweeks, to come after `now` and before the opening page's `to`.
- `dateRange` uses `formatRangeToParts`, with the shared dash swapped for " to ".

- [ ] **Step 1: Write the failing tests.** `game(overrides)` defaults to round 17, clubs 1 v 2, `when` 2025-12-27T15:00Z, state `upcoming`, status `NS`, venue `"Old Trafford"`. `NOW` is 2025-12-27T18:00Z, `LATER` 2025-12-28T15:00Z.

```js
const ROWS = [
  // what, overrides, kind, middle, label, extra, winner
  [
    "played",
    { state: "played", status: "FT", hg: 2, ag: 0, hth: 1, hta: 0 },
    "played",
    "2–0",
    "",
    "Half time 1–0",
    1,
  ],
  [
    "played, no half-time score",
    { state: "played", status: "FT", hg: 1, ag: 1, hth: null },
    "played",
    "1–1",
    "",
    "",
    null,
  ],
  ["to come", { when: LATER }, "to come", null, "", "Old Trafford", null],
  [
    "time not fixed",
    { when: LATER, status: "TBD" },
    "to come",
    "TBC",
    "",
    "Old Trafford",
    null,
  ],
  ["no date", { when: null }, "to come", "TBC", "", "Old Trafford", null],
  ["no result yet", {}, "awaiting", null, "Result not in yet", "", null],
  [
    "in play",
    { state: "live", status: "2H", hg: 1, ag: 0 },
    "in play",
    "1–0",
    "In play at the last update",
    "",
    null,
  ],
  [
    "suspended",
    { state: "live", status: "SUSP", hg: 1, ag: 0 },
    "suspended",
    "1–0",
    "Suspended",
    "",
    null,
  ],
  [
    "interrupted, no score",
    { state: "live", status: "INT", hg: null, ag: null },
    "suspended",
    "–",
    "Suspended",
    "",
    null,
  ],
  ["postponed", { status: "PST" }, "postponed", "P", "Postponed", "", null],
  [
    "rearranged, to come",
    { when: LATER, rearranged: true },
    "to come",
    null,
    "Rearranged",
    "",
    null,
  ],
  [
    "rearranged, no result",
    { rearranged: true },
    "awaiting",
    null,
    "Rearranged, result not in yet",
    "",
    null,
  ],
  [
    "rearranged, played",
    { rearranged: true, state: "played", status: "FT", hg: 0, ag: 3 },
    "played",
    "0–3",
    "Rearranged",
    "",
    2,
  ],
  [
    "cancelled",
    { state: "cancelled", status: "CANC" },
    "cancelled",
    "–",
    "Cancelled",
    "",
    null,
  ],
  [
    "abandoned",
    { state: "cancelled", status: "ABD" },
    "abandoned",
    "–",
    "Abandoned",
    "",
    null,
  ],
  [
    "awarded",
    { state: "played", status: "AWD", hg: 3, ag: 0 },
    "played",
    "3–0",
    "Awarded",
    "",
    1,
  ],
  [
    "walkover",
    { state: "played", status: "WO", hg: 3, ag: 0 },
    "played",
    "3–0",
    "Awarded",
    "",
    1,
  ],
  [
    "extra time",
    {
      state: "played",
      status: "AET",
      hg: 2,
      ag: 1,
      name: "Semi-finals",
      leg: 2,
    },
    "played",
    "2–1",
    "Semi-finals, second leg, after extra time",
    "",
    1,
  ],
  [
    "penalties",
    { state: "played", status: "PEN", hg: 1, ag: 1, name: "Final", leg: null },
    "played",
    "1–1",
    "Final, decided on penalties",
    "",
    null,
  ],
];
for (const [what, overrides, kind, middle, label, extra, winner] of ROWS)
  test(`a game: ${what}`, () => {
    const g = game(overrides);
    assert.equal(kindOf(g, NOW), kind);
    assert.deepEqual(rowOf(g, NOW), { middle, label, extra, winner });
  });

test("the counts add up", () => {
  const games = ROWS.map(([, overrides]) => game(overrides));
  const text = countsText(games, NOW);
  assert.equal(
    text,
    "7 played, 1 in play, 2 awaiting results, 4 to come, 1 postponed, 2 suspended, 1 cancelled, 1 abandoned",
  );
  assert.equal(
    text.match(/\d+/g).reduce((sum, n) => sum + Number(n), 0),
    games.length,
  );
  assert.equal(
    countsText([game({ state: "played", status: "FT", hg: 1, ag: 0 })], NOW),
    "all played",
  );
});

test("date ranges", () => {
  const range = (a, b, month = "short") =>
    dateRange(new Date(a), new Date(b), month, "en-GB");
  assert.equal(range("2026-12-26T12:00Z", "2026-12-27T12:00Z"), "26 to 27 Dec");
  assert.equal(
    range("2026-12-26T12:00Z", "2026-12-27T12:00Z", "long"),
    "26 to 27 December",
  );
  assert.equal(
    range("2026-04-30T12:00Z", "2026-05-02T12:00Z"),
    "30 Apr to 2 May",
  );
  assert.equal(
    range("2026-12-30T12:00Z", "2027-01-02T12:00Z"),
    "30 Dec 2026 to 2 Jan 2027",
  );
  assert.equal(range("2026-12-26T12:00Z", "2026-12-26T18:00Z"), "26 Dec");
});
```

Then one test for each of these, on small hand-made seasons with exact results: pages run in round order with "Play-offs" last; `open` and `results` point at the right pages, the play-offs included; 12 games in, 12 games on the page; an undated game comes last; a card of null gives null; the tag is "Up next", then "Under way" once a game has kicked off, then null when all are played, and a postponed game's old date doesn't make it "Under way"; `canChange` is false on the page that opens, on earlier ones and on finished play-offs; `alsoComing` finds a rearranged game of matchweek 15 due before the page ends, and leaves out one due after it, one already kicked off and one of the same matchweek; `movesOf` gives "Went up" then "Went down", with "won the play-offs" and "lost the play-offs", and drops an empty line.

- [ ] **Step 2: See them fail.** Run: `make test-js`. Expected: "Cannot find module … fixtures_model.js".
- [ ] **Step 3: Implement** the module, with JSDoc types, importing nothing that touches the page.
- [ ] **Step 4: Run** `make test-js`, and `TZ=Pacific/Auckland npm run --silent test` to catch a dependence on this computer's time zone. Expected: both pass.
- [ ] **Step 5: Commit** "Decide what each game on the fixtures card says", then push.

---

### Task 6: The card on the page (frontend-engineer)

**Files:**

- Create: `beara_bones/data/static/data/js/season/fixtures.js`, `beara_bones/e2e/test_fixtures_card.py`
- Modify: `beara_bones/data/templates/data/data.html` (between the `fd-table-card` and `fd-proj-title` sections), `beara_bones/data/static/data/css/season.css`, `main.js`, `start.js` (`renderFixtures()` after `renderZones()`), `beara_bones/data/views.py`, `beara_bones/e2e/test_accessibility.py`
- Test: `beara_bones/data/tests/test_views.py`

**Interfaces:**

- Consumes: everything Task 5 produces; `teamButton`, `crest`, `longDateFmt`, `timeFmt` from `dom.js`; `tableTeamButton(team)` from `table.js` (full name for screen readers, code on phones).
- Produces: `renderFixtures() -> void` in `fixtures.js`; `_opening_games(season_data: dict[str, Any]) -> int` in `views.py`, passed to the template as `fixture_rows = range(…)`; these ids: `fd-fixtures` (the section), `fd-fixtures-title`, `-tag`, `-prev`, `-pick`, `-next`, `-sub`, `-jump`, `-list`, `-after`, `-live`.

**How it is put together:**

- The section is always in the template, `hidden` when `season_data.fixtures` is null, so a switch of league can show it. It holds `fixture_rows` waiting rows, like the tiles' waiting boxes.
- `-pick` is an ordinary `<select>` with a visually hidden label "Matchweek". Options read "Matchweek 17 · 26 to 27 Dec". It has a fixed width, so the arrows don't move.
- The arrows are buttons. Their name is "Previous: matchweek 16" or "Next: play-offs"; the number shows on a computer only. At either end the button has `aria-disabled="true"`, does nothing and keeps focus, and its name is "No earlier matchweek" or "No later matchweek".
- `-jump` is one button for "See matchweek 17's results" and "Back to matchweek 18" (or "Back to the play-offs"). Pressing it moves focus to `-pick`, since its own words change or go.
- `-live` is a visually hidden `aria-live="polite"` line. It gets the new page's title when the page turns, not on the first draw.
- `-list` is a `<ul>`; each game is a grid row: date, home, middle, away, label and extra. A club on the page's list is a button of full row height; another is plain text with its badge.
- A game without a date shows "Date TBC" where the date goes.
- `-after` holds, in this order and only when they apply (the spec says which page shows each): "Also coming up: …", "Dates and times can change", "These games decide who plays in this league next season", the note, "Went up: …" and "Went down: …" or the sentence about next season's fixtures. Its clubs use `teamButton`, names in full at every width.
- On highlighted rows all text uses `var(--color-text)`, not the muted grey, which misses the contrast rule there.
- Below 720 pixels the arrows and list sit on a line of their own under the title.

- [ ] **Step 1: Write the failing browser tests.** `FixturesCardTests(BrowserTestCase)` overrides `_publish_season` to publish `story_pages(timezone.now())` with `pulled_at` now, and adds leagues 40 and 78 and seasons 2023 and 2024. `self.open(league, season, width=1280)` loads the page and returns the card. Every test ends with `assertNoBrowserErrors()`.

```python
def test_it_opens_on_the_matchweek_under_way(self) -> None:
    card = self.open(39, 2025)
    expect(card.locator("#fd-fixtures-tag")).to_have_text("Under way")
    expect(card.locator("#fd-fixtures-sub")).to_have_text(re.compile(r"· 3 played, 1 to come$"))
    expect(card.locator("#fd-fixtures-list > li")).to_have_count(4)
    expect(card.locator("#fd-fixtures-list > li.is-next")).to_have_count(1)
    expect(card.locator("#fd-fixtures-jump")).to_be_hidden()
    expect(card.locator("#fd-fixtures-after")).to_contain_text(re.compile(r"Also coming up: .+ v .+ \(matchweek 5\)"))
    order = self.page.evaluate("[...document.querySelectorAll('#fd-panel-overview h2')].map(h => h.textContent)")
    self.assertEqual(
        order[order.index("Fixtures and results") - 1 :][:3],
        ["League table", "Fixtures and results", "Projected finish"],
    )


def test_between_matchweeks_it_links_to_the_last_results_and_back(self) -> None:
    card = self.open(40, 2025)
    expect(card.locator("#fd-fixtures-tag")).to_have_text("Up next")
    jump, pick = card.locator("#fd-fixtures-jump"), card.locator("#fd-fixtures-pick")
    expect(jump).to_have_text("See matchweek 7's results")
    jump.click()
    expect(pick).to_have_value("7")
    expect(pick).to_be_focused()
    expect(card.locator("#fd-fixtures-live")).to_have_text("Matchweek 7")
    expect(jump).to_have_text("Back to matchweek 8")
    jump.click()
    expect(pick).to_have_value("8")
    expect(card.locator("#fd-fixtures-after")).not_to_contain_text("Dates and times can change")
    pick.select_option("18")
    expect(card.locator("#fd-fixtures-list > li").last).to_contain_text("Date TBC")  # Review Focus 3
    expect(card.locator("#fd-fixtures-after")).to_contain_text("Dates and times can change")


def test_a_finished_championship_opens_on_its_play_offs(self) -> None:
    card = self.open(40, 2024)
    expect(card.locator("#fd-fixtures-pick")).to_have_value("playoffs")
    expect(card.locator("#fd-fixtures-list > li")).to_have_count(5)
    after = card.locator("#fd-fixtures-after")
    expect(after).to_contain_text("Went up: Leeds, Burnley, Sunderland (won the play-offs)")
    expect(after).to_contain_text("Went down: Luton, Plymouth, Cardiff")
    expect(after).not_to_contain_text("These games decide")
    expect(card.locator("#fd-fixtures-list > li").last).to_contain_text("Final, decided on penalties")
    expect(card.locator("#fd-fixtures-list > li").last.locator(".is-winner")).to_have_count(0)


def test_a_relegation_play_off_shows_the_outsider_without_a_link(self) -> None:
    card = self.open(78, 2023)
    expect(card.locator("#fd-fixtures-pick")).to_have_value("6")
    card.locator("#fd-fixtures-pick").select_option("playoffs")
    expect(card.locator("#fd-fixtures-list")).to_contain_text("Hamburger SV")
    expect(card.locator('#fd-fixtures-list button[data-team="35"]')).to_have_count(0)
    expect(card.locator("#fd-fixtures-after")).to_contain_text(
        "These games decide who plays in this league next season"
    )
    expect(card.locator("#fd-fixtures-after")).to_contain_text("VfB Stuttgart (lost the play-offs)")


def test_a_season_with_no_next_one_says_so(self) -> None:
    expect(self.open(78, 2024).locator("#fd-fixtures-after")).to_contain_text(
        "Clubs going up and down will show here once next season's fixtures are in"
    )


def test_the_arrows_stay_put_and_stop_at_both_ends(self) -> None:
    for width in (1280, 390, 360, 320):
        with self.subTest(width=width):
            card = self.open(40, 2024, width=width)  # 18 matchweeks and the play-offs
            prev, next_ = card.locator("#fd-fixtures-prev"), card.locator("#fd-fixtures-next")
            expect(next_).to_have_attribute("aria-disabled", "true")
            home = (self.place(prev), self.place(next_))  # left, top, width and height, from the card's own corner
            for page in [str(n) for n in range(18, 0, -1)]:
                prev.click()
                expect(card.locator("#fd-fixtures-pick")).to_have_value(page)
                self.assertEqual((self.place(prev), self.place(next_)), home)
            expect(prev).to_have_attribute("aria-disabled", "true")
            expect(prev).to_be_focused()
            self.assertGreaterEqual(min(box["height"] for box in home), 44)


def test_codes_show_in_full_on_the_narrowest_phone(self) -> None:
    """At 320 px on 40/2024's play-offs: every .fd-team-short in the list is visible with scrollWidth <= clientWidth,
    the list doesn't scroll sideways, .fd-fix-extra is hidden, .fd-fix-label is visible, and the play-off rows are
    announced with full club names (get_by_role("button", name="Bristol City"))."""


def test_a_club_opens_its_team_and_the_card_waits(self) -> None:  # Review Focus 2
    card = self.open(39, 2025)
    pick = card.locator("#fd-fixtures-pick")
    pick.select_option("3")
    card.locator("#fd-fixtures-list button[data-team]").first.click()
    expect(self.page.locator("#fd-tab-team")).to_have_attribute("aria-selected", "true")
    self.page.go_back()
    expect(pick).to_have_value("3")


def test_a_new_season_starts_the_card_afresh(self) -> None:  # Review Focus 1
    """On 39/2025 turn to matchweek 3, then use the page's season list to pick 2024: the card opens on 14. Then
    publish nothing new and stub /data/api/season to return the same payload with fixtures null: the card is hidden."""


def test_everything_works_by_keyboard(self) -> None:
    """On 40/2025: Tab from the last control of the table card reaches prev, pick, next, jump, then the first club;
    Enter on next goes to 9, ArrowDown on pick goes to 10, and focus stays where it was each time."""
```

The three tests given as sentences are written out by the implementer with exactly those checks.

- [ ] **Step 2: Write the other failing tests.** In `test_views.py`: `_opening_games` gives 4 for the story's 39/2025, 5 for 40/2024's play-offs and 0 without a card, and the page has that many `fd-fix-row--waiting`. In `test_accessibility.py`: move `check` and `visit` into `AxeTestCase(BrowserTestCase)`, and add a story class that checks the page on 39/2025, and on 40/2024 on its play-offs, in both themes, at 1280 and 390 pixels.
- [ ] **Step 3: See them fail.** Run: `E2E=1 uv run pytest beara_bones/e2e/test_fixtures_card.py -q`. Expected: each fails on the missing card.
- [ ] **Step 4: Build** the template section, the styles, `fixtures.js` and the calls in `start.js` and `views.py`. Reuse `.fd-card`, `.fd-card-head`, `.fd-select` and `.fd-team-link`.
- [ ] **Step 5: Run** `make test-js`, `make test-e2e`, `uv run pytest beara_bones/data -q -n auto`. Expected: all pass, the existing test that the page doesn't jump while loading included.
- [ ] **Step 6: Look at it.** Take screenshots at 1280, 390 and 320 pixels, light and dark, on 39/2025, 40/2025 and 40/2024, and compare them with the spec's sketches. Attach them to the task report.
- [ ] **Step 7: Commit** "Show fixtures and results on the football Overview", then push.

---

### Task 7: The tiles at the top agree with the card (frontend-engineer)

**Files:**

- Modify: `beara_bones/data/static/data/js/season/kpis.js`, `beara_bones/data/views.py` (`_kpi_count`), `season.css`
- Test: `beara_bones/e2e/test_fixtures_card.py`, `beara_bones/data/tests/test_views.py`

**Interfaces:**

- Consumes: `state.data.fixtures`, `kindOf(game, now)` from Task 5, the section id `fd-fixtures`.
- Produces: `inPlay(model) -> Match[]` in `kpis.js`: live games that aren't `SUSP` or `INT`.

- [ ] **Step 1: Write the failing tests.**

```python
def test_the_first_tile_jumps_to_the_card(self) -> None:
    card = self.open(39, 2025, width=390)
    self.page.locator("#fd-kpis").get_by_role("link", name="Matchweek 7").click()
    expect(card.locator("#fd-fixtures-title")).to_be_in_viewport()


def test_no_tile_contradicts_the_card(self) -> None:
    """39/2025 has a suspended game: no tile says "Live now" or "In play at the last update", and "Next up" names
    matchweek 5's rearranged game, which is the next to kick off."""
```

Also with the season's answer stubbed in the browser (`page.route` on `/data/api/season`, then a season switch): a game with status `2H` gives the tile "In play at the last update"; a finished season with a play-off game to come gives "League games complete"; the same with none to come gives "Season complete"; a postponed game with a past date is never "Next up" while another game is to come. In `test_views.py`: `_kpi_count` doesn't count a tile for a season whose only live game is suspended and which has no game to come.

- [ ] **Step 2: See them fail.** Run: `E2E=1 uv run pytest beara_bones/e2e/test_fixtures_card.py -k "tile" -q`.
- [ ] **Step 3: Implement.** The first tile's value is a link to `#fd-fixtures` when the card shows, else plain text. "Next up" takes the first game to come after now that isn't postponed; if there is none, the first upcoming game, as today. `_kpi_count` uses the same rule for suspended games, so the kept boxes match what is drawn.
- [ ] **Step 4: Run** `make test-js`, `make test-e2e`, `uv run pytest beara_bones/data -q -n auto`. Expected: all pass.
- [ ] **Step 5: Commit** "Make the top tiles agree with the fixtures card", then push.

---

### Task 8: The demo league, the speed check and the guides (platform-engineer)

**Files:**

- Modify: `beara_bones/data/management/commands/seed_demo_football.py`, `beara_bones/data/tests/test_other_commands.py`, `docs/pipeline.md`, `docs/deployment.md`, `docs/PROJECT_MAP.md`
- Create: `docs/releases/fixtures-widget/decisions.md`

**Interfaces:**

- Consumes: the payload's `fixtures`, `api_page`.
- Produces: nothing that later tasks use.

- [ ] **Step 1: Write the failing test.** In `test_seeds_two_seasons`, "Seeded 760" becomes "Seeded 762", and the count of fixtures 762 (two play-off games more). Add:

```python
card = this["fixtures"]
self.assertIn(card["open"], (10, 11))
self.assertEqual({m["status"] for m in this["matches"]} & {"SUSP", "PST"}, {"SUSP", "PST"})
old = last["fixtures"]
self.assertEqual((len(old["moves"]["down"]), old["moves"]["playoffs"]), (3, [990021]))
self.assertEqual([(g["status"], g["leg"]) for g in old["playoffs"]], [("FT", 1), ("PEN", 2)])
```

- [ ] **Step 2: See it fail.** Run: `uv run pytest beara_bones/data/tests/test_other_commands.py -k Seed -q`.
- [ ] **Step 3: Extend the demo league.** Last season's clubs are the first 17 of `TEAMS` plus three that then went down: 990021 "Underhill Town", 990022 "Vicarsfield" and 990023 "Yarrowdale". Its play-off is 990021 against 990024 "Zelport", an outsider, in two "Relegation Round" legs, the second decided on penalties. This season's last played matchweek gets a `SUSP` game and the next one a `PST` game. Its late-played games already give rearranged ones. This season's other results must not change: draw nothing new from its random stream.
- [ ] **Step 4: Check the speed.** Run: `make lighthouse`. Expected: every limit met. Record `/data`'s total and script sizes before and after in the task report. If a limit is missed, stop and tell the lead; don't raise it.
- [ ] **Step 5: Update the guides.** `docs/pipeline.md`: the new facts, the three hand-written lists and how to add a line to each. `docs/PROJECT_MAP.md`: the card in what the page shows. `docs/deployment.md`, under Operations: "The fixtures card (once, after the release that adds it)", with the spec's four release steps, what a failed refresh leaves behind, and how to go back. State that `/healthz` doesn't notice a broken football page.
- [ ] **Step 6: Run everything on the final version** and read the output: `make coverage`, `make test-site`, `make typecheck`, `make test-js`, `make test-e2e`, `make dbt-checks` if allowed, `uv run pre-commit run --all-files`, and `makemigrations --check` as in `AGENTS.md`. `make test-store` isn't needed: no storage code changes.
- [ ] **Step 7: Write `decisions.md`** with the lead's "Rulings I made" and "Deferred minors", word for word. Commit "Show the fixtures card's cases in the demo league", push, and ask the owner to run `/release-check`.

---

## Which task proves each criterion

| Criterion                  | Proved in                                                                                             |
| -------------------------- | ----------------------------------------------------------------------------------------------------- |
| 1, 2, 5, 6, 10, 11, 13, 14 | Task 6 browser tests; 2, 10 and 11 also in Tasks 2 and 4                                              |
| 3, 4                       | Task 2 unit tests, cases 2 to 5 and 12                                                                |
| 7, 8                       | Task 5; labels on a phone in Task 6                                                                   |
| 9                          | Task 3, on the story and on real seasons. **Also by hand** against published lists, after the release |
| 12                         | Task 5: no "Play-offs" page without play-off games                                                    |
| 15                         | Task 1 for the codes, Task 6 at 320 pixels                                                            |
| 16                         | Tasks 5 and 6                                                                                         |
| 17                         | Task 7                                                                                                |
| 18                         | Task 6: keyboard, focus and the accessibility check                                                   |
| 19                         | Task 4 golden files and size; Task 8 speed check                                                      |
| 20                         | Task 4, new code on old data                                                                          |
| 21                         | Tasks 1 and 3: the build passes while a check warns                                                   |

Not automatic, and said so at `/release-check`: a real phone, a real screen reader, the supplier's names for play-off rounds, the refresh time on the Raspberry Pi, and the usefulness test with three people.

## Releasing and going back

One pull request, after `/release-check` and the owner's approval. Merging puts the code live within minutes, with the card hidden. The owner opens `/data`, then presses **Refresh pipeline** in the daytime, and the card appears. The two migrations change no table. To go back: **Revert** on the pull request, then merge it. The three extra tables stay, unused.
