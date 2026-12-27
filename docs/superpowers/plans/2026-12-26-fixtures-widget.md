# Fixtures and results card: build plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Put a "Fixtures and results" card on the football Overview that pages through a season's matchweeks and play-offs, and names the clubs that went up and down.

**Architecture:** Three new published tables hold the new facts, worked out in dbt from games already stored. The season payload gains one key, `fixtures`, which is null until those tables exist, and the card stays hidden while it is null. One script without page access decides what each game says; a second one draws it.

**Tech stack:** dbt on DuckDB, Postgres 17, Django, plain JavaScript modules with no build step, pytest, `node --test`, Playwright. Nothing new is installed.

**Spec:** [`docs/superpowers/specs/2026-12-26-fixtures-widget-design.md`](../specs/2026-12-26-fixtures-widget-design.md). Read it before your task: its tables of labels and its criteria are part of every task here. Plan status: **approved by the owner on 27 December 2026. Points deductions wait for step 2. Built on this branch and not yet released.**

## Global Constraints

- Rearranged means **more than five days** (5 × 86,400,000 ms) from the middle game of its matchweek, either side. The middle game is `dates[len(dates) // 2 + 1]` of the sorted dates, as in `fct_matchweeks.sql`.
- "No result" means kicked off **more than two days before the last download** (`pulled_at`), never today's date.
- An odd fact only warns: every new data test that could fail on real data has `severity: warn`. A fault in the new tables themselves (a broken query, a null in a not-null column) can still stop an update. The site then keeps the old data and Telegram says so. Don't change the publisher to skip tables.
- A fault in the card hides the card, never the page, and is reported: on the server through `page_failed()`, in the browser through `console.error`.
- The new facts go in tables of their own. No column is added to an existing table.
- Play-off games never join `matches` in the payload.
- The embedded payload stays under **11,176 bytes** gzipped (2 × 5,588; ADR-0013).
- `/data` stays within Lighthouse's limits: 260 KB in total, 95 KB of scripts, layout shift 0.05, full marks for accessibility, best practices and SEO.
- Controls that turn the page are at least **44 pixels** high. Layout is checked at **390, 360 and 320** pixels wide.
- Text reaches the page only through `textContent` (the `el()` helper), never `innerHTML`.
- The diagram on "How this works" stays within 1,150 pixels (`test_how_it_works.py`). No limit in an existing test is raised to make room.
- One serving table per SQL statement (ADR-0008). Golden files change only through `UPDATE_MARTS_GOLDEN=1`, and the diff is read.
- Copy is British English and word for word as in the spec. Scores use an en dash: `2–0`.
- Commit subjects are at most 72 characters. Push `claude/kind-bohr-iinfi2` after every task; never `main`.

## Review Focus

Five things the spec implies but doesn't spell out, each with a test in the task named:

1. **The visitor switches league while the card is on another page.** It starts afresh, or hides, with nothing left over from the old season (Task 6).
2. **The visitor presses the browser's Back button after opening a club.** The card is still on the same matchweek (Task 6).
3. **A game with no date at all.** It says "Date TBC", counts as "to come" and comes last (Tasks 5 and 6).
4. **Facts older than the games,** as after a revert and a second merge. The card stays hidden until the next update, and games the page doesn't know are ignored (Task 4).
5. **A play-off opponent the supplier gives no id.** Its name shows with no badge, and nothing breaks (Task 4).

## Before starting

- Tests need Postgres: `service postgresql start`, then `pg_isready`.
- `make dbt-checks` downloads from `hub.getdbt.com`, which this environment blocks. The same two packages are on their makers' GitHub pages, which it allows. So, in Tasks 2 and 3, run it in a scratch copy of the repo: clone tag `v1.4.1` of `dbt-labs/dbt-project-evaluator` and tag `1.3.0` of `dbt-labs/dbt-utils`, point `dbt_checks/packages.yml` at the two folders with `local:`, and set the evaluator's own `packages.yml` to `packages: []`. Never commit those edits. The architect's trial passed all 78 checks this way.
- The live site's pages are read once, in Task 3. Not between 23:30 and 05:00 Madrid time, when the nightly jobs run.

## File map

| File                                                                  | Job                                                                 | Task |
| --------------------------------------------------------------------- | ------------------------------------------------------------------- | ---- |
| `data_modelling/seeds/team_codes.csv`                                 | The eight new club codes                                            | 1    |
| `data_modelling/seeds/league_above.csv`, `season_notes.csv`           | Which league is above which; notes on odd seasons                   | 2    |
| `data_modelling/models/intermediate/int_fixture_timing.sql`           | Per game: to come, rearranged, which leg                            | 2    |
| `data_modelling/models/intermediate/int_seasons.sql`                  | Per season: finished, next season in                                | 2    |
| `data_modelling/models/marts/dim_season_fixtures.sql`                 | Published: which page opens                                         | 2    |
| `data_modelling/models/marts/fct_fixture_labels.sql`                  | Published: rearranged games and legs                                | 2    |
| `data_modelling/models/intermediate/int_team_moves.sql`               | Per club: up or down, before the oddity check                       | 3    |
| `data_modelling/models/marts/fct_team_moves.sql`                      | Published: clubs that went up or down                               | 3    |
| `data_modelling/tests/warn_*.sql`                                     | The two oddity checks, warnings only                                | 1, 3 |
| `football/testing.py`                                                 | A made-up story of eight league-seasons, shared by every test layer | 2    |
| `beara_bones/data/serving_models.py`, two migrations                  | Read models for the three tables                                    | 2, 3 |
| `beara_bones/data/serving_payload.py`                                 | The payload's `fixtures` key                                        | 4    |
| `beara_bones/data/static/data/js/season/fixtures_model.js`            | What each page and game says, without touching the page             | 5    |
| `beara_bones/data/static/data/js/season/fixtures.js`                  | Draws the card and handles taps and keys                            | 6    |
| `beara_bones/data/templates/data/data.html`, `season.css`, `views.py` | The card's place, look and kept space; codes on drawn badges        | 1, 6 |
| `beara_bones/data/static/data/js/season/kpis.js`                      | The tiles at the top                                                | 7    |
| `beara_bones/data/management/commands/seed_demo_football.py`          | The demo league shows every case                                    | 8    |

---

### Task 1: Club codes that nobody shares (data-engineer)

**Files:**

- Create: `data_modelling/seeds/team_codes.csv`, `data_modelling/tests/warn_shared_team_codes.sql`
- Modify: `data_modelling/seeds/schema.yml`, `data_modelling/models/marts/dim_team.sql`, `dim_team_season.sql` and their `short_name` descriptions in `schema.yml`, `football/gates.py` (`CURRENT_SELECT`), `beara_bones/data/views.py:187` (`_monogram_svg`)
- Test: `tests/test_dbt_marts.py`, `tests/test_serving.py:100`, `tests/test_stages.py:526-534`, `beara_bones/orchestration/tests/test_assets.py`, `beara_bones/data/tests/test_crests.py`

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

In `test_assets.py`, so that Dagster shows the warning (it drops a check that reads two tables unless the check names one):

```python
def test_the_cards_warnings_show_on_a_table(self) -> None:
    _, checks = assets.dbt_specs()
    shown = {(spec.asset_key.to_user_string(), spec.name) for spec in checks}
    self.assertIn(("dim_team_season", "warn_shared_team_codes"), shown)
```

In `test_crests.py`, `MonogramTests`: add Blackpool (id 1356, no badge) to the made-up games; its drawn badge says "BPL", not "BLA".

- [ ] **Step 2: See them fail.** Run: `uv run pytest tests/test_dbt_marts.py beara_bones/orchestration/tests/test_assets.py beara_bones/data/tests/test_crests.py -k "code or warnings or Monogram" -q`. Expected: the five new tests fail, the first on the missing seed.
- [ ] **Step 3: Add the seed and use it.** Eight rows, as `NEW_CODES`, with a comment-free header `team_id,name,code`. In both models, left join on the team's id and take `coalesce(code, <today's rule>)`. In `schema.yml`: column types, a description, and `not_null` and `unique` on `team_id` (these are about our own list, so they may fail the build).
- [ ] **Step 4: Add the warning, and use the codes on drawn badges.** `_monogram_svg` takes the letters from `ServingTeam.short_name`, and from `short_name(name)` only for a club without a row. `warn_shared_team_codes.sql` starts `{{ config(severity='warn', meta={'dagster': {'ref': {'name': 'dim_team_season'}}}) }}` and returns every league-season with two clubs on one code. It covers the clubs in `dim_team_season` and those in the season's play-off games (codes from `dim_team`).
- [ ] **Step 5: Add `team_codes` to `CURRENT_SELECT`** and to the three tests that name `league_zones`: `tests/test_serving.py:100` expects the new string, `test_stages.py` that `team_codes` is in it and isn't built after a load, `test_every_model_of_the_publish_is_drawn_with_its_tests` that the unfed list is the seeds, sorted.
- [ ] **Step 6: Run.** `uv run pytest tests/test_dbt_marts.py tests/test_serving.py tests/test_stages.py beara_bones/orchestration beara_bones/data -q`. Expected: all pass, and no golden file changes (none holds these clubs' ids).
- [ ] **Step 7: Commit** "Give eight clubs a code that no rival shares", then push.

---

### Task 2: Which page opens, and each game's labels (data-engineer)

**Files:**

- Create: `data_modelling/seeds/league_above.csv`, `season_notes.csv`; `models/intermediate/int_fixture_timing.sql`, `int_seasons.sql`; `models/marts/dim_season_fixtures.sql`, `fct_fixture_labels.sql`; `beara_bones/data/migrations/0012_fixtures_card_models.py`
- Modify: `seeds/schema.yml`, both `schema.yml` and `unit_tests.yml` files under `models/`, `models/exposures.yml`, `football/gates.py`, `football/serving.py` (`SERVING_INDEXES`), `football/testing.py`, `beara_bones/data/serving_models.py`, `beara_bones/data/tests/helpers.py` (`_publish`)
- Test: `tests/test_dbt_marts.py` (`== 12` becomes `== 14`), the dbt unit tests, the tests that name the seeds (`test_serving.py`, `test_stages.py`, `test_assets.py`), and `beara_bones/data/tests/test_how_it_works.py`, unchanged

**Interfaces:**

- Consumes: `_warnings`, `CURRENT_SELECT` from Task 1.
- Produces:
  - Seeds `league_above(league bigint, league_above bigint, clubs_up integer)`: one row, `40,39,3`. `season_notes(league bigint, season bigint, note varchar, source varchar)`: one row, `40,2025`, with the spec's Southampton sentence and the ESPN link the spec gives for it. The source stays in the seed; it isn't published. Both seeds join `CURRENT_SELECT`.
  - `int_fixture_timing`: `league, season, fixture_id, round_number, state, date, home_key, away_key, middle_at, is_matchweek_game, is_playoff_game, is_to_come, is_rearranged, leg`.
  - `int_seasons`: `league, season, league_above, clubs_up, is_finished, moves_known`; one row per league-season with a matchweek game.
  - `dim_season_fixtures` (one row per row of `int_seasons`, so a cup or a season without matchweek numbers has none): `league bigint, season bigint, opens_playoffs boolean, open_round integer, results_round integer, is_finished boolean, moves_known boolean, has_league_above boolean, playoffs_note varchar`. Not null: all but `open_round`, `results_round`, `playoffs_note`.
  - `fct_fixture_labels` (only games with something to say): `league bigint, season bigint, fixture_id bigint, is_rearranged boolean, leg integer`. Not null: all but `leg`.
  - Django models `ServingSeasonFixtures`, `ServingFixtureLabel`.
  - `football.testing`: `build_marts`, `publish_pages` and the Django helper `_publish` take `pulled_at: datetime = PULLED_AT`; `league_rows(teams: Mapping[int, str], *, first: datetime, now: datetime, league_name: str, first_id: int) -> list[dict[str, Any]]`; `story_pages(now: datetime) -> dict[tuple[int, int], dict[str, Any]]`.

**The rules, as columns:**

- `is_matchweek_game`: on the page, stage `regular`, with a round number. `is_playoff_game`: stage `playoff` and not on the page. So a cup has neither, and gets no card.
- `middle_at`: from the matchweek's dated games that are neither cancelled nor `PST`.
- `is_to_come`: state `upcoming` or `live`, not `PST`, and either undated or `date >= pulled_at - interval 2 days`.
- `is_rearranged`: a matchweek game more than five days from `middle_at`. A postponed or cancelled game never is.
- `leg`: 1 or 2 by date when the same two clubs meet exactly twice in one play-off `league_round`; else null.
- `is_finished`: no matchweek game to come, and at least one played.
- `moves_known`: finished, and next season is in full, in this league and in the league above if it has one. In full means at least n × (n − 1) matchweek games for its n clubs. All 110 stored seasons meet that.
- The page that opens is the spec's five steps in order. Break ties by the lower round. With nothing at all to choose, open the first matchweek.
- `results_round`: the round of the latest played game that isn't rearranged.

**The story** (`story_pages(now)`), used by Tasks 2, 3, 4 and 6. `league_rows` makes a double round robin, one matchweek a week from `first`; the last game of each matchweek is a day later. A game kicked off before `now` is `FT`, 2–0 to the lower team id, 1–0 at half time; the others are `NS`. Venues are `"<home> Ground"`. The tests use `now` = 27 December 2025, 16:00 UTC, a Saturday.

| League-season | Clubs                                                                                                                               | First game                 | Extra                                                                                                                                                                                   |
| ------------- | ----------------------------------------------------------------------------------------------------------------------------------- | -------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 39, 2024      | 1 Arsenal, 2 Brighton & Hove Albion, 3 Chelsea, 4 Everton, 5 Fulham, 6 Leicester, 7 Ipswich, 8 Southampton                          | 52 weeks before `now`      | none                                                                                                                                                                                    |
| 40, 2024      | 11 Leeds, 12 Burnley, 13 Sunderland, 14 Bristol City, 15 Sheffield Utd, 16 Coventry, 17 Millwall, 18 Luton, 19 Plymouth, 20 Cardiff | 52 weeks before `now`      | "Semi-finals": 16 v 13 and 15 v 14, two weeks after the last matchweek's first game; both returns, three weeks after; "Final": 13 v 14, four weeks after, 1–1, `PEN`                    |
| 39, 2025      | 1 to 5, 11, 12, 13                                                                                                                  | 6 weeks and 4 hours before | Each a matchweek's first game: 3's still `NS`, with no result; 4's `SUSP` at 1–0; 5's `NS`, moved to 2 hours after `now`; 9's `PST`; 10's `TBD`; 12's played early, 8 days before `now` |
| 40, 2025      | 14 to 17, 6, 7, 8, 21 Wrexham, 22 Birmingham, 23 Wycombe                                                                            | 6 weeks and 3 days before  | Matchweek 18's first game has no date                                                                                                                                                   |
| 78, 2023      | 31 Bayern München, 32 Borussia Dortmund, 33 VfB Stuttgart, 34 Hertha BSC                                                            | 104 weeks before           | "Relegation Round": 35 Hamburger SV v 33, 3–0, two weeks after the last matchweek's first game; 33 v 35, 1–1, a week later                                                              |
| 78, 2024      | 31, 32, 35, 36 Heidenheim                                                                                                           | 52 weeks before            | none                                                                                                                                                                                    |
| 78, 2025      | 31, 32                                                                                                                              | 4 weeks after `now`        | Only its first game is loaded, so it isn't in full                                                                                                                                      |
| 2, 2025       | 41 Real Madrid, 42 Inter                                                                                                            | 3 weeks before             | A cup: only "Round of 16", 41 v 42 and 42 v 41                                                                                                                                          |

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
| 9       | 2025-12-26 14:59:59 | upcoming  | NS     | 17 regular           | 17 v 18     | **false**  | false         |     |
| 10      | 2025-12-26 15:00:00 | upcoming  | NS     | 17 regular           | 19 v 20     | **true**   | false         |     |
| 11      | 2026-05-08 19:00:00 | upcoming  | NS     | Semi-finals, playoff | 1 v 2       | true       | false         | 1   |
| 12      | 2026-05-12 19:00:00 | upcoming  | NS     | Semi-finals, playoff | 2 v 1       | true       | false         | 2   |
| 13      | 2026-05-23 14:00:00 | upcoming  | NS     | Final, playoff       | 1 v 3       | true       | false         |     |

`middle_at` is 2025-12-26 15:00:00 for games 1 to 10. Games 9 and 10 pin the two-day limit for a game that simply never got a result. Add league 2 with one game "Round of 16", stage `playoff`, `in_page` true, and league 3 with one `regular` game without a round number: both `is_…_game` columns are false.

- [ ] **Step 2: Write the unit test for `dim_season_fixtures`,** one league per case, mocking `int_fixture_timing`, `int_seasons` and `season_notes`. Also checked with a trial query.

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

League 13 has a game of a cup and no row in `int_seasons`: no row comes out.

- [ ] **Step 3: Write the unit test for `int_seasons`,** with two clubs a season, so 2 games are "in full". Season S is finished unless stated: (40, 2001) with 40 and 39 in full in 2002: known. (40, 2011) with 39 at 1 game in 2012: not known. (40, 2021) with 40 missing in 2022: not known. (40, 2031) with a game to come: not finished, not known. (39, 2001) with 39 in full in 2002: known. Then the club's own league half loaded: (40, 2041) with 40 at 1 game and 39 in full in 2042: not known. (78, 2001) with 78 at 1 game in 2002: not known.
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
        (78, 2024, False, 6, 6, True, False),  # next season is only half loaded
        (78, 2025, False, 1, None, False, False),
    ]  # and no row for the cup


def test_only_games_with_something_to_say_have_labels(story):
    found = _query(
        story,
        "select league, season, is_rearranged, leg, count(*) from main.fct_fixture_labels group by all order by all",
    )
    assert found == [(39, 2025, True, None, 2), (40, 2024, False, 1, 2), (40, 2024, False, 2, 2),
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
- [ ] **Step 7: Add the two Django models and the migration** (`makemigrations data -n fixtures_card_models`; it only records state, `managed = False`). Keep the file as `makemigrations` writes it, `CreateModel` only: the guide for a site that is down reads it to decide whether going back is safe. Primary keys: `(league, season)` and `(league, season, fixture_id)`.
- [ ] **Step 8: Run.** `uv run pytest tests beara_bones/data beara_bones/orchestration -q -n auto`. Expected: all pass, golden files untouched. If the diagram test fails, join or rename models; don't raise its limit. Then `make typecheck`, and `make dbt-checks` in the scratch copy ("Before starting"); a rule broken on purpose gets its line and reason in `dbt_checks/seeds/`.
- [ ] **Step 9: Commit** "Work out which matchweek the fixtures card opens on", then push.

---

### Task 3: Which clubs went up and down (data-engineer)

**Files:**

- Create: `models/intermediate/int_team_moves.sql`, `models/marts/fct_team_moves.sql`, `data_modelling/tests/warn_odd_team_moves.sql`, `beara_bones/data/migrations/0013_team_moves_model.py`, `docs/adr/0027-fixtures-facts-warn-and-never-block.md`
- Modify: the schema, unit test, exposure, gates, serving and model files of Task 2; `docs/adr/README.md`; the "12 tables" in `README.md:20`, `docs/pipeline.md:26`, `docs/deployment.md:1200-1202`, `docs/adr/0007-atomic-publish.md:13`, `docs/adr/README.md:43`, and the examples in `beara_bones/data/publishing.py:74` and `tasks.py:14` (all become 15)
- Test: `tests/test_dbt_marts.py` (`== 14` becomes `== 15`), dbt unit test, `beara_bones/orchestration/tests/test_assets.py`

**Interfaces:**

- Consumes: `int_fixture_timing`, `int_seasons`, `league_above`, the `story` fixture.
- Produces: `fct_team_moves(league bigint, season bigint, team_key bigint, direction varchar, in_playoffs boolean)`, all not null, `direction` one of `up`, `down`; only clubs that moved. Django model `ServingTeamMove`. `int_team_moves` has the same columns plus `clubs_in_line bigint`, the number of clubs with that direction that season.

**The rule:** for seasons with `moves_known`, over the clubs in matchweek games. Up: in `league_above` next season. Down: in neither. A line is **odd** when "up" isn't exactly `clubs_up`, or "down" isn't 1 to 4. `fct_team_moves` leaves out an odd line; the warning lists it, a line of nobody included.

- [ ] **Step 1: Write the failing tests.** In the unit test for `fct_team_moves`, mock `int_team_moves` and `league_above`: league 40 with `clubs_in_line` 3 up and 3 down keeps six rows; league 40 with 2 up keeps only its "down" rows; league 78 with 5 down keeps none. Then in `tests/test_dbt_marts.py`:

```python
def test_the_story_names_every_club_that_moved(story):
    found = _query(
        story, "select league, season, direction, team_key, in_playoffs from main.fct_team_moves order by all"
    )
    assert found == [
        (39, 2024, "down", 6, False),
        (39, 2024, "down", 7, False),
        (39, 2024, "down", 8, False),
        (40, 2024, "down", 18, False),
        (40, 2024, "down", 19, False),
        (40, 2024, "down", 20, False),
        (40, 2024, "up", 11, False),
        (40, 2024, "up", 12, False),
        (40, 2024, "up", 13, True),
        (78, 2023, "down", 33, True),
        (78, 2023, "down", 34, False),
    ]  # fmt: skip  (nobody for 78/2024: its next season is only half loaded)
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


def test_an_awkward_season_does_not_stop_the_build(tmp_path):
    """A matchweek all called off, a game with no round number, a club with no id, and two clubs that meet three times."""
    first = NOW - timedelta(weeks=20)
    rows = league_rows({1: "A", 2: "B", 3: "C", 4: "D"}, first=first, now=NOW, league_name="L", first_id=1)
    rows[0]["status_short"], rows[1]["status_short"] = "PST", "CANC"  # all of matchweek 1
    rows[2]["league_round"] = "Regular Season"
    rows[3] |= {"home_team_id": None, "home_team_name": "No Id"}
    again = {
        "league_round": "Final",
        "home_team_id": 1,
        "home_team_name": "A",
        "away_team_id": 2,
        "away_team_name": "B",
    }
    rows += [rows[-1] | again | {"fixture_id": 100 + n, "date": NOW - timedelta(days=30 - n)} for n in range(3)]
    db = build_marts(tmp_path, {(78, 2024): api_page(78, 2024, rows)}, pulled_at=NOW)  # asserts the build passed
    assert _query(db, "select opens_playoffs, open_round, is_finished from main.dim_season_fixtures") == [
        (False, 6, True)
    ]
    assert _query(db, "select * from main.fct_fixture_labels where leg is not null") == []
```

In `test_assets.py`, the test from Task 1 also expects `("int_team_moves", "warn_odd_team_moves")`.

- [ ] **Step 2: See them fail.** Run: `uv run pytest tests/test_dbt_marts.py beara_bones/orchestration/tests/test_assets.py -k "moved or odd or awkward or publish_order or warnings" -q`. Expected: failures on the missing model and check. The awkward season may pass already; it must still pass at the end.
- [ ] **Step 3: Build** the models, the warning (`severity='warn'`, `meta` naming `int_team_moves`, a table that the check reads), the contract, the Django model and its migration.
- [ ] **Step 4: Write ADR-0027.** Context: the gates fail closed (ADR-0004), and all leagues are published together. Decision: the card's facts live in tables of their own, their checks only warn, and an odd line is left off the page. Consequences: an odd fact hides a line and warns; it never holds back the scores. A fault in the new tables themselves can still stop an update, as for any table: the site keeps the old data and Telegram says so. The two warnings show in Dagster, on `dim_team_season` and `int_team_moves`, because each check names its table there. Nobody is messaged about them, so the guide for rolling a season over says when to look (Task 8). A card that fails on the page is hidden and reported (Task 4).
- [ ] **Step 5: Change 12 to 15** in the places listed. Check with `grep -rnE "(all|the|published) 12 |12 (tables|serving|contracted)" README.md docs beara_bones football --include=*.md --include=*.py`: only dated history (the PR and spec records) may remain.
- [ ] **Step 6: Try it on real seasons.** With a throwaway script in the scratch folder, fetch the live site's public `/data/api/season` for every league and season it lists, as polite single requests, outside the hours in "Before starting". (Copies of 110 seasons may still be in the scratch folder's `live/`; use those first.) Turn them into pages with `api_page` and build them all at once. Expected:
  - the build passes. List every warning and say what it means;
  - 15 Championship seasons with three up and three down; Huddersfield up in 2016, Luton up in 2022, Wigan down in 2019;
  - each of the eight ids in `team_codes` belongs to the club named beside it, and no season has two clubs on one code.

  These copies hold no play-off games, so the first refresh on the Pi is the first meeting with real ones. Record the result in the task report. Commit none of it.

- [ ] **Step 7: Run** as in Task 2, Step 8, `make dbt-checks` in the scratch copy included. Expected: all pass.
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
    moved = sorted((payload["matches"][m]["round"], payload["matches"][m]["date"]) for m in card["rearranged"])
    self.assertEqual(moved, [(5, (NOW + timedelta(hours=2)).isoformat()), (12, (NOW - timedelta(days=8)).isoformat())])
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


def test_a_finished_season_with_half_a_next_one_names_nobody(self) -> None:
    card = self.card(78, 2024)
    self.assertEqual((card["finished"], card["moves"]), (True, None))


def test_a_cup_has_no_card(self) -> None:
    self.assertTrue(season_payload(2, 2025)["matches"])
    self.assertIsNone(self.card(2, 2025))


def test_facts_about_unknown_games_and_clubs_are_ignored(self) -> None:  # Review Focus 4
    before = self.card(39, 2025), self.card(40, 2024)
    self.assertNotIn(None, before)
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

A class of its own publishes the story with Hamburger SV's id removed (`home_team_id` and `away_team_id` None):

```python
def test_an_opponent_without_an_id_shows_by_name(self) -> None:  # Review Focus 5
    [club] = season_payload(78, 2023)["fixtures"]["clubs"]
    self.assertEqual((club["name"], club["crest"]), ("Hamburger SV", None))
```

The last class is a `TransactionTestCase` that publishes the story in `setUp`. (In a `TestCase`, reading the page and then publishing never finishes: the read holds a lock that the publish waits for.)

```python
CARD_TABLES = ("dim_season_fixtures", "fct_fixture_labels", "fct_team_moves")
PATHS = ("/data?league=39&season=2025", "/data/api/season?league=39&season=2025", "/data/api/season/tables?league=39&season=2025",
         "/data/api/elo?league=39", "/data/api/h2h?a=1&b=2", "/", "/_landing/football")  # fmt: skip


def assert_all_works_without_a_card(self) -> None:
    payload = season_payload(39, 2025)
    self.assertEqual((payload["fixtures"], len(payload["matches"])), (None, 56))
    self.client.force_login(get_user_model().objects.create_superuser("a", "a@b.com", "pass"))
    for path in (*PATHS, reverse("admin:data_fixture_changelist")):
        with self.subTest(path=path):
            self.assertEqual(self.client.get(path).status_code, 200)


def as_an_older_publish(self) -> None:
    """The newest publish as the code before the card would have logged it."""
    with connection.cursor() as cursor:
        cursor.execute("UPDATE serving.publish_log SET rows = rows - %s::text[]", [list(CARD_TABLES)])


def test_new_code_on_old_data(self) -> None:
    self.as_an_older_publish()
    with connection.cursor() as cursor:
        for table in CARD_TABLES:
            cursor.execute(f"DROP TABLE serving.{table}")
    self.assert_all_works_without_a_card()


def test_facts_left_from_before_a_revert_stay_hidden(self) -> None:  # Review Focus 4
    self.as_an_older_publish()  # the three tables are still there, with old facts
    self.assert_all_works_without_a_card()


def test_the_card_comes_with_the_next_publish(self) -> None:
    """After as_an_older_publish(), the page has no card; publishing the story again brings it."""


def test_a_fault_in_the_card_hides_the_card_and_tells_the_owner(self) -> None:
    broken = RuntimeError("broken")
    with patch("data.serving_payload._build_fixtures_card", side_effect=broken):
        # page_failed() itself stays real: it says nothing unless it is called while the error is being handled.
        with override_settings(ERROR_ALERTS=True), patch("home.error_alerts._report") as told:
            self.assertIsNone(season_payload(39, 2025)["fixtures"])
        self.assertEqual([call.args[0] for call in told.call_args_list], [broken])
        cache.clear()
        self.assert_all_works_without_a_card()


def test_a_table_without_a_column_hides_only_the_card(self) -> None:
    with connection.cursor() as cursor:
        cursor.execute("ALTER TABLE serving.dim_season_fixtures DROP COLUMN results_round")
    self.assert_all_works_without_a_card()
```

- [ ] **Step 2: See them fail.** Run: `uv run pytest beara_bones/data/tests/test_fixtures_card.py -q`. Expected: `KeyError: 'fixtures'`.
- [ ] **Step 3: Implement** in `serving_payload.py`:
  - `_card_is_published() -> bool`: whether the newest row of `serving.publish_log` lists `dim_season_fixtures` in `rows`. The tables arrive in one swap, so one name is enough. False before the first update with the new code, and after a revert and a second merge, when old facts are still lying there.
  - `_fixtures_card(league_id: int, season: int, index: dict[int, int], teams: list[dict[str, Any]], table: list[list[Any]]) -> dict[str, Any] | None`: None when it isn't published. Otherwise it calls `_build_fixtures_card` with the same arguments. On any `Exception` it logs it, calls, inside the `except` block, `page_failed()` from `home/error_alerts.py` (one Telegram message an hour at most) and returns None. No `transaction.atomic()` (ADR-0008). A page without its card is saved like any other, for ten minutes, so it mends itself.
  - `_build_fixtures_card(...)`, same arguments and result: None without a `dim_season_fixtures` row. Play-offs come from `Fixture` (`stage="playoff", in_page=False`), outside clubs' codes from `ServingTeam`; one table per statement. Skip unknown ids, never index with them.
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
buildFixtures(model, card); // {pages: Page[], open: number, results: number|null}, or null without a card or games. Throws when card.open is no page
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
  assert.equal(range("2026-12-26T10:00Z", "2026-12-27T10:00Z"), "26 to 27 Dec");
  assert.equal(
    range("2026-12-26T10:00Z", "2026-12-27T10:00Z", "long"),
    "26 to 27 December",
  );
  assert.equal(
    range("2026-04-30T10:00Z", "2026-05-02T10:00Z"),
    "30 Apr to 2 May",
  );
  assert.equal(
    range("2026-12-30T10:00Z", "2027-01-02T10:00Z"),
    "30 Dec 2026 to 2 Jan 2027",
  );
  assert.equal(range("2026-12-26T10:00Z", "2026-12-26T10:30Z"), "26 Dec");
});

test("dates are the visitor's own", () => {
  const before = process.env.TZ;
  try {
    process.env.TZ = "Pacific/Auckland";
    const evening = new Date("2026-12-26T19:30Z");
    assert.equal(dateRange(evening, evening, "short", "en-GB"), "27 Dec");
  } finally {
    if (before === undefined) delete process.env.TZ;
    else process.env.TZ = before;
  }
});
```

(10:00 UTC is the same day in Auckland, London and Los Angeles.)

Then one test for each of these, on small hand-made seasons with exact results: pages run in round order with "Play-offs" last; `open` and `results` point at the right pages, the play-offs included; 12 games in, 12 games on the page; an undated game comes last; a card of null gives null, and one that opens on a page that doesn't exist throws; the tag is "Up next", then "Under way" once a game has kicked off, then null when all are played, and a postponed game's old date doesn't make it "Under way"; `canChange` is false on the page that opens, on earlier ones and on finished play-offs; `alsoComing` finds a rearranged game of matchweek 15 due before the page ends, and leaves out one due after it, one already kicked off and one of the same matchweek; `movesOf` gives "Went up" then "Went down", with "won the play-offs" and "lost the play-offs", and drops an empty line.

- [ ] **Step 2: See them fail.** Run: `make test-js`. Expected: "Cannot find module … fixtures_model.js".
- [ ] **Step 3: Implement** the module, with JSDoc types, importing nothing that touches the page.
- [ ] **Step 4: Run** `make test-js`, and `TZ=Pacific/Auckland npm run --silent test` to catch a dependence on this computer's time zone. Expected: both pass.
- [ ] **Step 5: Commit** "Decide what each game on the fixtures card says", then push.

---

### Task 6: The card on the page (frontend-engineer)

**Files:**

- Create: `beara_bones/data/static/data/js/season/fixtures.js`, `beara_bones/e2e/test_fixtures_card.py`
- Modify: `beara_bones/data/templates/data/data.html` (between the `fd-table-card` and `fd-proj-title` sections), `beara_bones/data/static/data/css/season.css`, `main.js`, `start.js`, `beara_bones/data/views.py`, `beara_bones/e2e/test_accessibility.py`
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
- `-list` is a `<ul>`; each game is a grid row: date (`.fd-fix-day` with `longDateFmt`, "Sat 27 Dec", on a computer; `.fd-fix-day-short` with `dateFmt`, "27 Dec", on a phone; only one is displayed), home, `.fd-fix-mid`, away, `.fd-fix-label` and `.fd-fix-extra`. The winner's side has the class `is-winner`, in bold. A club on the page's list is a button of full row height; another is plain text with its badge. Both hold the full name (`.fd-team-full`) and the code (`.fd-team-short`, `aria-hidden`), so a screen reader hears the full name on a phone too.
- The section has the `scroll-margin-top` of `.fd-tabs` (`season.css:213`), so a jump to it stops below the sticky header.
- `start.js` calls `renderFixtures()` before `renderKpis()`, so that the first tile knows whether there is a card to link to, and inside a `try`. If it throws, the section is hidden, the error goes to `console.error`, and everything below is still drawn.
- A game without a date shows "Date TBC" where the date goes.
- `-after` holds, in this order and only when they apply (the spec says which page shows each): "Also coming up: …", "Dates and times can change", "These games decide who plays in this league next season", the note, "Went up: …" and "Went down: …" or the sentence about next season's fixtures. Its clubs use `teamButton`, names in full at every width.
- On highlighted rows all text uses `var(--color-text)`, not the muted grey, which misses the contrast rule there.
- Below 720 pixels the arrows and list sit on a line of their own under the title.

- [ ] **Step 1: Write the failing browser tests.** `FixturesCardTests(BrowserTestCase)` overrides `_publish_season` to publish `story_pages(NOW)` with `pulled_at=NOW` (27 December 2025, 16:00 UTC), and adds leagues 2, 40 and 78 and seasons 2023 and 2024. Its pages use `timezone_id="Europe/Madrid"` (an hour ahead of the stored times, so a card that shows those would fail), `locale="en-GB"` and `page.clock.set_fixed_time(NOW)`, so every date and time below is exact. `self.open(league, season, width=1280)` loads the page and returns the card. `self.stub(league, season, change)` answers `**/data/api/season?*` with that season's payload after `change(payload)`, then picks the season in the page's own lists. Every test ends with `assertNoBrowserErrors()`, but for the one that breaks the card on purpose.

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


ROWS = [  # season, page, row, date, home, away, middle, label, extra (computer only), winner
    ((39, 2025), "7", 0, "Sat 27 Dec", ("Arsenal", "ARS"), ("Brighton & Hove Albion", "BHO"), "2–0", "", "Half time 1–0", ("Arsenal", "ARS")),
    ((39, 2025), "7", 3, "Sun 28 Dec", ("Fulham", "FUL"), ("Leeds", "LEE"), "13:00", "", "Fulham Ground", None),
    ((39, 2025), "3", 0, "Sat 29 Nov", ("Arsenal", "ARS"), ("Leeds", "LEE"), "13:00", "Result not in yet", "", None),
    ((39, 2025), "4", 0, "Sat 6 Dec", ("Arsenal", "ARS"), ("Fulham", "FUL"), "1–0", "Suspended", "", None),
    ((39, 2025), "5", 3, "Sat 27 Dec", ("Arsenal", "ARS"), ("Everton", "EVE"), "19:00", "Rearranged", "", None),
    ((39, 2025), "9", 0, "Sat 10 Jan", ("Burnley", "BUR"), ("Arsenal", "ARS"), "P", "Postponed", "", None),
    ((39, 2025), "10", 0, "Sat 17 Jan", ("Leeds", "LEE"), ("Arsenal", "ARS"), "TBC", "", "Leeds Ground", None),
    ((39, 2025), "12", 0, "Fri 19 Dec", ("Everton", "EVE"), ("Arsenal", "ARS"), "0–2", "Rearranged", "", ("Arsenal", "ARS")),
    ((40, 2024), "playoffs", 4, "Sat 24 May", ("Sunderland", "SUN"), ("Bristol City", "BCI"), "1–1", "Final, decided on penalties", "", None),
]  # fmt: skip


def test_every_kind_of_row_reads_right(self) -> None:
    for width in (1280, 390):
        phone = width < 720
        name = ".fd-team-short" if phone else ".fd-team-full"
        for season, page, n, date, home, away, middle, label, extra, winner in ROWS:
            with self.subTest(width=width, season=season, page=page):
                card = self.open(*season, width=width)
                card.locator("#fd-fixtures-pick").select_option(page)
                row = card.locator("#fd-fixtures-list > li").nth(n)
                day = row.locator(".fd-fix-day-short" if phone else ".fd-fix-day")
                expect(day).to_have_text(date.split(" ", 1)[1] if phone else date)
                expect(day).to_be_visible()
                expect(row.locator(name)).to_have_text([home[phone], away[phone]])  # home first
                expect(row.locator(".fd-fix-mid")).to_have_text(middle)
                if label:
                    expect(row.locator(".fd-fix-label")).to_have_text(label)
                    expect(row.locator(".fd-fix-label")).to_be_visible()
                if extra:
                    expect(row.locator(".fd-fix-extra")).to_have_text(extra)
                    expect(row.locator(".fd-fix-extra")).to_be_visible(visible=not phone)
                won = row.locator(".is-winner").locator(name)
                expect(won).to_have_text([winner[phone]] if winner else [])
                if winner:
                    self.assertGreaterEqual(int(won.evaluate("e => getComputedStyle(e).fontWeight")), 600)


def test_the_list_names_every_page_with_its_dates(self) -> None:
    weeks = """15 to 16 Nov, 22 to 23 Nov, 29 to 30 Nov, 6 to 7 Dec, 13 to 14 Dec, 20 to 21 Dec, 27 to 28 Dec, 3 to 4 Jan,
        10 to 11 Jan, 17 to 18 Jan, 24 to 25 Jan, 31 Jan to 1 Feb, 7 to 8 Feb, 14 to 15 Feb"""
    expect(self.open(39, 2025).locator("#fd-fixtures-pick option")).to_have_text(
        [f"Matchweek {n} · {dates.strip()}" for n, dates in enumerate(weeks.split(","), 1)]
    )
    options = self.open(40, 2024).locator("#fd-fixtures-pick option")
    expect(options).to_have_count(19)
    expect(options.last).to_have_text("Play-offs · 10 to 24 May")


def test_the_arrows_say_where_they_go(self) -> None:
    card = self.open(40, 2024, width=390)
    prev, next_, pick = (card.locator(f"#fd-fixtures-{name}") for name in ("prev", "next", "pick"))
    for page, back, on in (
        ("playoffs", "Previous: matchweek 18", "No later matchweek"),
        ("18", "Previous: matchweek 17", "Next: play-offs"),
        ("1", "No earlier matchweek", "Next: matchweek 2"),
    ):
        pick.select_option(page)
        expect(prev).to_have_accessible_name(back)
        expect(next_).to_have_accessible_name(on)


def test_a_game_with_no_result_is_counted_as_waiting(self) -> None:
    card = self.open(39, 2025)
    card.locator("#fd-fixtures-pick").select_option("3")
    expect(card.locator("#fd-fixtures-sub")).to_have_text(re.compile(r"· 3 played, 1 awaiting results$"))


def test_a_twelve_game_matchweek_shows_twelve(self) -> None:
    """Stub 40/2024 with matchweek 17's five games and two of matchweek 16's moved to round 18: that page has 12 rows."""


def test_a_cup_shows_no_card(self) -> None:
    expect(self.open(2, 2025)).to_be_hidden()


def test_a_broken_card_leaves_the_rest_of_the_page(self) -> None:
    """Stub 39/2025 with fixtures {"open": 7}: the card is hidden, the records and the rest below it are drawn as without
    the stub, and self.errors holds exactly one line."""


def test_names_from_outside_are_only_ever_text(self) -> None:
    """Stub 78/2023 with EVIL = '<img src=x onerror="window.hacked=1">' as the play-off round's name, the outside club's
    name and code, and the note: the card shows EVIL as text, has no img[src="x"], and window.hacked is undefined."""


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
    self.page.set_viewport_size({"width": 390, "height": 800})
    self.assertIn("Hamburger SV", card.locator("#fd-fixtures-list").aria_snapshot())  # not only "HSV"


def test_a_season_whose_next_one_is_half_loaded_says_so(self) -> None:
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
    stub 39/2025 with fixtures null: the card is hidden."""


def test_everything_works_by_keyboard(self) -> None:
    """On 40/2025: Tab from the last control of the table card reaches prev, pick, next, jump, then the first club;
    Enter on next goes to 9, ArrowDown on pick goes to 10, and focus stays where it was each time."""
```

The tests given as sentences are written out by the implementer with exactly those checks.

- [ ] **Step 2: Write the other failing tests.** In `test_views.py`: `_opening_games` gives 4 for the story's 39/2025, 5 for 40/2024's play-offs and 0 without a card (a payload with no `fixtures` key included, as `test_data_page_keeps_a_box_for_each_key_figure` sends), and the page has that many `fd-fix-row--waiting`. In `test_accessibility.py`: move `check` and `visit` into `AxeTestCase(BrowserTestCase)`, and add a story class that checks the page on 39/2025, and on 40/2024 on its play-offs, in both themes, at 1280 and 390 pixels.
- [ ] **Step 3: See them fail.** Run: `E2E=1 uv run pytest beara_bones/e2e/test_fixtures_card.py -q`. Expected: each fails on the missing card.
- [ ] **Step 4: Build** the template section, the styles, `fixtures.js` and the calls in `start.js` and `views.py`. Reuse `.fd-card`, `.fd-card-head`, `.fd-select` and `.fd-team-link`.
- [ ] **Step 5: Run** `make test-js`, `make test-e2e`, `uv run pytest beara_bones/data -q -n auto`, and `make lighthouse` for a first look at the size (before this work: 81.6 KB of scripts out of 95, 225.5 KB in total out of 260). Expected: all pass, the existing test that the page doesn't jump while loading included. If a limit is missed, stop and tell the lead.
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
    for width in (1280, 390):
        card = self.open(39, 2025, width=width)
        self.page.locator("#fd-kpis").get_by_role("link", name="Matchweek 7").click()  # not 12, which had a game early
        title = card.locator("#fd-fixtures-title")
        expect(title).to_be_in_viewport()
        header = self.page.locator("#site-header").bounding_box()
        self.assertGreaterEqual(title.bounding_box()["y"], header["y"] + header["height"])


def test_no_tile_contradicts_the_card(self) -> None:
    """39/2025 has a suspended game: no tile says "Live now" or "In play at the last update", and "Next up" names
    matchweek 5's rearranged game, which is the next to kick off, not matchweek 3's game that never got a result."""
```

Also with the season's answer stubbed in the browser (`page.route` on `/data/api/season`, then a season switch): a game with status `2H` gives the tile "In play at the last update"; a finished season with a play-off game to come gives "League games complete"; the same with none to come gives "Season complete"; a postponed game with a past date is never "Next up" while another game is to come. In `test_views.py`: `_kpi_count` doesn't count a tile for a season whose only live game is suspended and which has no game to come.

- [ ] **Step 2: See them fail.** Run: `E2E=1 uv run pytest beara_bones/e2e/test_fixtures_card.py -k "tile" -q`.
- [ ] **Step 3: Implement.** With a card, the "Latest" tile says "Matchweek " and the card's `results`, so it can't name another matchweek; without one, or before any result, it says what it says today. The first tile's value is a link to `#fd-fixtures` when the card shows, else plain text. "Shows" means the section isn't hidden. "Next up" takes the first game to come after now that isn't postponed; if there is none, the first upcoming game, as today. `_kpi_count` uses the same rule for suspended games, so the kept boxes match what is drawn. It reads `status` and `fixtures` with `.get()`, as an existing test sends games and seasons without them.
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
- [ ] **Step 5: Update the guides.**
  - `docs/pipeline.md`: the new facts, the three hand-written lists and how to add a line to each. A season note needs a source, and is about clubs, not people.
  - `docs/PROJECT_MAP.md`: the card, in what the page shows.
  - `docs/deployment.md`, under Operations: "The fixtures card (once, after the release that adds it)", with "Releasing and going back" from this plan, word for word. State that `/healthz` doesn't notice a broken football page.
  - `docs/deployment.md`, "Rolling seasons over": once both English leagues have their new fixtures, open last season and check the "Went up" and "Went down" lines, then look in Dagster for a warning on `int_team_moves` (an odd line, left off the page) or `dim_team_season` (two clubs with one code). With the simple timer in place of Dagster, neither warning shows.
- [ ] **Step 6: Run everything on the final version** and read the output: `make coverage`, `make test-site`, `make typecheck`, `make test-js`, `make test-e2e`, `make dbt-checks` in the scratch copy, `uv run pre-commit run --all-files`, and `makemigrations --check` as in `AGENTS.md`. `make test-store` isn't needed: no storage code changes.
- [ ] **Step 7: Write `decisions.md`** with the lead's "Rulings I made" and "Deferred minors", word for word. Commit "Show the fixtures card's cases in the demo league", push, and ask the owner to run `/release-check`.

---

## Which task proves each criterion

| Criterion       | Proved in                                                                                                                                                                                             |
| --------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1, 2, 5, 13, 14 | Task 6 browser tests; 2 also in Tasks 2 and 4                                                                                                                                                         |
| 3, 4            | Task 2: unit cases 2 to 5 and 12, timing games 2, 3, 9 and 10, and the story's games with no result                                                                                                   |
| 6               | Task 6: the full list of options, and the way back                                                                                                                                                    |
| 7               | Task 5, and 12 rows on screen in Task 6                                                                                                                                                               |
| 8               | Task 5 for every kind of game; Task 6 for how each reads on a computer and a phone                                                                                                                    |
| 9               | Task 3, on the story and on real seasons. **Also by hand** against published lists, after the release                                                                                                 |
| 10              | Task 2 (missing, half loaded here, half loaded above), Task 4 and Task 6                                                                                                                              |
| 11              | Tasks 2, 4 and 6                                                                                                                                                                                      |
| 12              | Task 5: no "Play-offs" page without play-off games                                                                                                                                                    |
| 15              | Task 1, Task 3 on real seasons, Task 6 at 320 pixels                                                                                                                                                  |
| 16              | Tasks 5 and 6                                                                                                                                                                                         |
| 17              | Task 7. Tested as: the "Latest" tile names the card's last results; no tile says a game is live when the card says it is suspended, or that the season is complete while the card shows games to come |
| 18              | Task 6. Tested as: after each key, focus is on the control used, or on the drop-down if that control's words have gone; and the accessibility check finds nothing                                     |
| 19              | Task 4 golden files and size, where only the new key and the new codes may differ; Tasks 6 and 8 speed check                                                                                          |
| 20              | Task 4, new code on old data, and after a revert                                                                                                                                                      |
| 21              | Tasks 1 and 3: the build passes while a check warns, and on the awkward season                                                                                                                        |

Not automatic, and said so at `/release-check`: a real phone, a real screen reader, the supplier's names for play-off rounds, the refresh time on the Raspberry Pi, and the usefulness test with three people.

## Releasing and going back

One pull request, after `/release-check` and the owner's approval. The steps below also go in its description, because a revert takes them out of the guide. The platform-engineer turns them into the full deployment plan at `/release-check`.

**The Pi can't go back by itself this time.** Its automatic way back is off whenever a release has a migration (a recorded database change), and this one has two. They change no existing table, so going back by hand is safe. If the site doesn't open at all, follow [part 4 of "When the site is down"](../../deployment.md#4-go-back-to-the-version-before), which mustn't be started between 23:30 and 05:00.

| #   | Do this                                                                                                                                                                                           | You should see                                                                        | If you don't                                                        |
| --- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------- | ------------------------------------------------------------------- |
| 1   | Merge in the morning, on a day when you can sign in to the Pi                                                                                                                                     | A green tick on the merge in GitHub's list, usually within 10 minutes                 | A red cross: nothing has gone live. Tell Claude                     |
| 2   | Reload `itsbillw.eu/data` every few minutes                                                                                                                                                       | The league table as before, and at the very bottom the **Version** code of your merge | The old code after an hour: check Telegram. Don't press Refresh yet |
| 3   | Sign in and press **Refresh pipeline** at the top of that page. If the page doesn't open, the same button is at `itsbillw.eu/admin/data/pipeline/`. When "Running" goes away, **reload the page** | The card                                                                              | Go to step 4                                                        |
| 4   | Open `itsbillw.eu/data/how-it-works` and look at the top row of "Recent publishes"                                                                                                                | Published just now, **Tables: 15**                                                    | 12, or an old time: it wasn't published. Go back                    |
| 5   | Open this season, a finished Championship season and a finished Bundesliga season                                                                                                                 | The card on each                                                                      | Go back                                                             |

**Go back at once if** the football page doesn't open; a section below the league table stays empty; Telegram says "Football publish failed", or "a page of the site failed" with `/data` or "address not known" in it; or step 4 doesn't say 15.

**To go back:** press **Revert** on the pull request and merge the new one when its checks are green. When the page shows the new version code, press **Refresh pipeline**, which brings back the old club codes. The three extra tables stay, unused, and nothing anyone saved is lost. If this is merged again later, the card stays hidden until the next **Refresh pipeline**.
