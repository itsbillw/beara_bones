# A correct league table, and ratings that follow a club: build plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The league table shows the points, places and letters each club really has, a club's rating runs unbroken through both English leagues, and the fixtures card loses its small faults.

**Architecture:** Hand-kept lists in the dbt project feed two new published tables: one row per points deduction, and one row per season with its champion, notes and shared rating scale. The points in today's table simply become right, with no change to its columns. The season payload gains one key, `table_facts`, null until an update has brought the new tables. The page draws from that, through one small script that never touches the page and can be tested alone.

**Tech stack:** dbt on DuckDB, Postgres 17, Django, plain JavaScript modules with no build step, pytest, `node --test`, Playwright. Nothing new is installed.

**Spec:** [`docs/superpowers/specs/2026-12-27-table-and-ratings-design.md`](../specs/2026-12-27-table-and-ratings-design.md). Read it before your task: its tables of places and deductions, its exact words and its criteria are part of every task here. Plan status: **reviewed on 27 December 2026 and changed as [the plan review](../../releases/table-and-ratings/plan-review.md) says; approved by the owner the same day.**

## Where the build stands

| Task | State                             | Commits                         |
| ---- | --------------------------------- | ------------------------------- |
| 1    | Done, reviewed and pushed         | `34de566`                       |
| 2    | Done, reviewed and pushed         | `07dcce7`, `7762336`            |
| 3    | Done, reviewed and pushed         | `2bf1f33`, `43388e3`            |
| 4    | Done, reviewed and pushed         | `8ae851e`, `2881516`            |
| 5    | Done, reviewed and pushed         | `43e945b`                       |
| 6    | Done, reviewed and pushed         | `f9943a4`, `c04be24`            |
| 7    | Done and reviewed, but for Step 5 | `79d8978`                       |
| 8    | Done, reviewed and pushed         | `0309848`                       |
| 9    | Done, reviewed and pushed         | `829c1d2`, `0c0e415`            |
| 10   | Done, reviewed and pushed         | `c37a47a`                       |
| 11   | Done, reviewed and pushed         | `9907cca`, `6aaada3`            |
| 12   | Done and reviewed, but for Step 2 | `9fd2934`, `5f52244`, `064cf57` |

**The owner said to carry on, on 27 December 2026,** and Task 11 is confirmed: the supplier's standings give Wigan 47 points. Two checks need the real seasons and wait until this environment can reach the live site: Task 7's Step 5, and Task 12's Step 2 (the update's speed). Then come the final review's fixes and `/release-check`.

**Last checks:** `make test` before Task 7: 1,353 passed, 113 skipped. On Task 7's code (`79d8978`): the data and pipeline tests (965 passed, 17 skipped), the type check and the dbt structure checks. On Task 8's (`0309848`): all the site's tests (833 passed, 97 skipped), and the site without the pipeline (423 passed). On Task 9's: the JavaScript tests (73), the browser tests (115 passed, 1 skipped at `829c1d2`; the ratings, accessibility and smoke files again at `0c0e415`) and the speed limits. On Task 10's (`c37a47a`): the JavaScript tests (76), every browser test (132 passed, 1 skipped), the site's data tests (373 passed) and the speed limits, with 97.96 KB of scripts. On Task 11's (`9907cca`): the data and pipeline tests (1,007 passed, 17 skipped); at `6aaada3` its own tests again, and the site without the pipeline (423 passed). **On Task 12's (`5f52244`), everything:** `make coverage` 1,490 passed (94%), the site without the pipeline 423, JavaScript 76, browser tests 132, dbt structure checks 78 of 78, speed limits, types, migrations and pre-commit. Only documents have changed since.

The branch is `claude/kind-bohr-iinfi2`. Nothing is live and no pull request is open. To pick the build up in a new session, follow [the pick-up notes](../../releases/table-and-ratings/resume.md). Every decision made so far is in [`decisions.md`](../../releases/table-and-ratings/decisions.md). Earlier reviews added a few lines to later tasks: each is marked **Carried over**.

## Global Constraints

- **No column is added to, or removed from, a table the site reads today.** New facts go in `fct_points_deductions` and `dim_season_table`.
- **Nothing new shows before the first nightly update after the release:** no letters, footnotes, notes, joined ratings or new caption. Ask `serving.publish_log` what the latest update brought, never whether a table exists.
- A fault in anything new hides that part, never the page. On the server it is logged and reported through `page_failed()`; in the browser through `console.error`.
- Deductions, places, letters and ratings are worked out in the data models or on the server, not on the page (ADR-0006).
- A new check that could fail on real data has `severity: warn` (ADR-0027). The lists' form is checked by pytest, before a merge.
- **A list never changes its columns under its old name** (see "Two traps").
- **A new line in a list never needs a test changed.** Tests of a rule use a made-up list of their own. Only the checks of form, and the pinned totals of finished seasons, read the real ones.
- **No person is named** in the lists, in `deductions.md` or in a source's address, where another source exists.
- One serving table per SQL statement (ADR-0008). Golden files change only through `UPDATE_MARTS_GOLDEN=1`, and the diff is read.
- The embedded payload stays under **11,176 bytes** gzipped (ADR-0013). `/data` stays within Lighthouse's limits: 260 KB in total, **95 KB of scripts** (the owner allows raising this one to at most 100, only if the build needs it, with the reason in ADR-0022), layout shift 0.05, full marks for accessibility, best practices and SEO.
- The "How this works" diagram stays within **1,150 pixels**. No limit in an existing test is raised, apart from the scripts' one above.
- Text reaches the page only through `textContent` (the `el()` helper), never `innerHTML`.
- Copy is British English, word for word as in the spec. Ranges use an en dash (`1–2`), negative numbers a minus sign (`−3`).
- Layout is checked at **1280, 390, 360 and 320** pixels, light and dark. Controls that turn a page are at least 44 pixels high.
- Commit subjects are at most 72 characters. Push `claude/kind-bohr-iinfi2` after every task; never `main`.

## Review Focus

Five things the spec implies but doesn't spell out, each with a test in the task named:

1. **The Pi already holds the lists in their old shape.** The nightly update must work over that, and so must the old code after an undo (Tasks 1 and 12).
2. **Someone picks another club while a joined rating line is loading.** The first club's line must never show under the second club's name (Task 9).
3. **A deduction in the current season, dated after the last matchweek played.** It counts in the latest table at once, and moves to its own matchweek when that one is played (Task 2).
4. **A season that hasn't kicked off, with a deduction from the start.** The table shows −4 at the bottom, with no bar and no fault (Tasks 2 and 5).
5. **A letter or a deduction for a club the page doesn't know,** as when facts are older than the games. It is ignored (Task 4).

## Two traps, found and tested while planning

- **Adding a column to a hand-kept list stops the nightly update.** The Pi's data file keeps each list as a table, and dbt refills that table without changing its columns. In a trial, two extra columns ended in "Runtime Error in seed league_zones". A setting (`+full_refresh: true`) fixes it going forward, but not after an undo, because the old code doesn't have the setting. So **a list that gains a column gets a new name**, and the old name is never used again. The setting goes in too, so that later changes are safe in both directions.
- **The new tables push the public diagram to 1,307 pixels wide.** Drawn with all the hand-kept lists as one box, and 12 pixels between boxes instead of 18, the finished diagram measures 1,118.

## Before starting

- Tests need Postgres: `service postgresql start`, then `pg_isready`.
- `make dbt-checks` downloads from `hub.getdbt.com`, which this environment blocks. Run it in a scratch copy of the repo: clone tag `v1.4.1` of `dbt-labs/dbt-project-evaluator` and tag `1.3.0` of `dbt-labs/dbt-utils` from GitHub, point `dbt_checks/packages.yml` at the two folders with `local:`, and set the evaluator's own `packages.yml` to `packages: []`. Never commit those edits.
- **Real seasons.** Tasks 2, 3 and 7 are checked against every season on the live site. The planning session saved the live site's public `/data/api/season` and `/data/api/elo` answers; the lead passes on their path. If they are gone, fetch them once as polite single requests, not between 23:30 and 05:00 Madrid time. Play-off games are in `fixtures.playoffs`, but only 43 of the 109 seasons with games have that part: the rest were saved before the card went live. Ratings count play-off games, so **never compare ratings with the live site's**. Build the same files with the live version and with the new one, and compare those. None of this data is committed.
- Browser tests: `make test-e2e`. To run some: `E2E=1 uv run pytest beara_bones/e2e/<file> -k <word> -q`.

## File map

| File                                                                      | Job                                                                         | Task     |
| ------------------------------------------------------------------------- | --------------------------------------------------------------------------- | -------- |
| `data_modelling/seeds/table_places.csv` (was `league_zones.csv`)          | The coloured places, by season                                              | 1        |
| `data_modelling/seeds/points_deductions.csv`                              | Points taken off and given back, with dates, reasons and sources            | 2        |
| `data_modelling/seeds/league_notes.csv` (was `season_notes.csv`)          | Notes, each about the play-offs, the table or how level clubs are separated | 3        |
| `data_modelling/seeds/league_ladder.csv` (was `league_above.csv`)         | Which league is above which, and the rating gap between them                | 7        |
| `tests/test_lists.py`                                                     | The lists' form, and finished seasons' totals, checked before a merge       | 1, 2, 3  |
| `football/testing.py`                                                     | `build_marts` takes a made-up list in place of a real one                   | 2        |
| `data_modelling/models/marts/fct_points_deductions.sql`                   | Published: each deduction and the matchweek it counts from                  | 2        |
| `data_modelling/models/marts/dim_season_table.sql`                        | Published: per season, its champion, notes and shared rating scale          | 3, 7     |
| `data_modelling/tests/warn_deductions_on_the_wrong_club.sql`              | Warning: a line whose club isn't in that season                             | 2        |
| `data_modelling/tests/warn_unexplained_relegation.sql`                    | Warning: who went down isn't who finished at the bottom                     | 3        |
| `beara_bones/data/lineage_layout.py`                                      | The diagram draws the lists as one box                                      | 2        |
| `beara_bones/data/serving_models.py`, two migrations                      | Read models for the new tables                                              | 2, 3     |
| `beara_bones/data/serving_payload.py`                                     | The payload's `table_facts`; the shared ratings and one club's joined line  | 4, 8     |
| `beara_bones/data/static/data/js/season/table_model.js`                   | What letters, footnotes and keys say, without touching the page             | 5, 6     |
| `season/table.js`, `data.html`, `season.css`                              | The table's letters, asterisks, key and footnotes                           | 5        |
| `season/race.js`, `goals_model.js`, `projection.js`, `team.js`, `kpis.js` | Points below zero, the pace, and the explanation beside each number         | 6        |
| `football/elo.py`, `int_elo_ratings.py`                                   | One rating scale for two leagues                                            | 7        |
| `season/elo.js`                                                           | The caption, and one unbroken line per club                                 | 9        |
| `season/fixtures_model.js`, `fixtures.js`, `tabs.js`, `team.js`           | The card's six loose ends                                                   | 10       |
| `football/official.py`, `management/commands/compare_points.py`           | The one comparison with the supplier's tables                               | 11       |
| `docs/adr/0028-…`, `0029-…`, the guides                                   | The decisions, and how to keep the lists                                    | 2, 7, 12 |

`season/` is short for `beara_bones/data/static/data/js/season/`.

---

## Part 1: the table

### Task 1: The coloured places follow the season (data-engineer)

**Files:**

- Rename: `data_modelling/seeds/league_zones.csv` to `table_places.csv`
- Create: `tests/test_lists.py`
- Modify: `data_modelling/seeds/schema.yml`, `data_modelling/dbt_project.yml`, `data_modelling/models/marts/dim_league_season.sql`, `football/gates.py` (`CURRENT_SELECT`), `tests/test_dbt_marts.py`, and the tests that name the lists: `tests/test_serving.py:100`, `tests/test_stages.py:526-543`, `beara_bones/orchestration/tests/test_assets.py:43`

**Interfaces:**

- Produces: `table_places(league, season_from, season_to, pos_from, pos_to, label, kind)`. An empty `season_from` or `season_to` means no limit on that side. `dim_league_season.zones` keeps its shape. `tests/test_lists.py` has `rows(name: str) -> list[dict[str, str]]`, which Tasks 2 and 3 use.

- [x] **Step 1: Confirm each French and Irish row of the spec's table from a source** (a search summary is enough). If one is wrong, stop and tell the lead: the table is approved.
- [x] **Step 2: Write the failing tests.** Give `_one_game` optional `league` and `season` arguments (today's are 40 and 2025), and make the game's number from them: the same number in two seasons fails a gate.

```python
# tests/test_dbt_marts.py
RELEGATION, PLAY_OFF = "Relegation", "Relegation play-off"
UP = [(1, 2, "Automatic promotion", "ucl")]
DOWN = [(22, 24, RELEGATION, "rel")]
EUROPE = [(1, 3, "Champions League", "ucl"), (4, 4, "Champions League qualifying", "ucl")]
PLACES = {
    (40, 2011): [*UP, (3, 6, "Promotion play-offs", "uel"), *DOWN],
    (40, 2025): [*UP, (3, 6, "Promotion play-offs", "uel"), *DOWN],
    (40, 2026): [*UP, (3, 8, "Promotion play-offs", "uel"), *DOWN],
    (61, 2010): [*EUROPE, (18, 20, RELEGATION, "rel")],
    (61, 2015): [*EUROPE, (18, 20, RELEGATION, "rel")],
    (61, 2016): [*EUROPE, (18, 18, PLAY_OFF, "playoff"), (19, 20, RELEGATION, "rel")],
    (61, 2021): [*EUROPE, (18, 18, PLAY_OFF, "playoff"), (19, 20, RELEGATION, "rel")],
    (61, 2022): [*EUROPE, (17, 20, RELEGATION, "rel")],
    (61, 2023): [*EUROPE, (16, 16, PLAY_OFF, "playoff"), (17, 18, RELEGATION, "rel")],
    (61, 2026): [*EUROPE, (16, 16, PLAY_OFF, "playoff"), (17, 18, RELEGATION, "rel")],
    (357, 2019): [(1, 4, "Top four", "ucl"), (9, 9, PLAY_OFF, "playoff"), (10, 10, RELEGATION, "rel")],
    (357, 2026): [(1, 4, "Top four", "ucl"), (9, 9, PLAY_OFF, "playoff"), (10, 10, RELEGATION, "rel")],
}  # fmt: skip


def test_the_coloured_places_follow_the_season(tmp_path):
    db = build_marts(tmp_path, {key: _one_game((1, "A"), (2, "B"), *key) for key in PLACES})
    found = _query(db, "select league, season, zones from main.dim_league_season")
    assert {(league, season): [(z["from"], z["to"], z["label"], z["kind"]) for z in json.loads(zones)]
            for league, season, zones in found} == PLACES  # fmt: skip


def test_a_list_kept_in_an_old_shape_is_replaced(tmp_path):  # Review Focus 1
    db = build_marts(tmp_path, {(996, 2025): _page("names")})
    with duckdb.connect(str(db)) as con:
        con.execute("create or replace table main.table_places as select 1::bigint as league")
    assert run_dbt(db, None, select="table_places") == []
```

```python
# tests/test_lists.py: _place_problems(lines) -> list[str], one message for each season and place with two colours
def test_no_place_has_two_colours_in_one_season():
    line = {"league": "40", "season_from": "", "season_to": "2025", "pos_from": "1", "pos_to": "2"}
    clash = line | {"season_from": "2025", "season_to": "", "pos_from": "2", "pos_to": "3"}
    assert len(_place_problems([line, clash])) == 1  # second place, in 2025
    assert _place_problems([line, clash | {"season_from": "2026"}]) == []
    assert _place_problems(rows("table_places")) == []


# tests/test_stages.py
def test_the_update_reloads_every_hand_kept_list():
    assert {path.stem for path in (DBT_PROJECT_DIR / "seeds").glob("*.csv")} <= set(CURRENT_SELECT.split())
```

- [x] **Step 3: See them fail.** Run: `uv run pytest tests/test_lists.py tests/test_dbt_marts.py -k "places or colours or old_shape" -q`. Expected: no such file `table_places.csv`, and the first and last places of each league wrong.
- [x] **Step 4: Build.** Rename the list, add the two columns and the spec's rows; the rows of leagues 39, 140, 135 and 78, and France's first two, keep their values. In `dim_league_season.sql`, match the list to each league-season instead of each league. Describe the new columns. In `dbt_project.yml` add `seeds: football: +full_refresh: true`, with a comment saying why.
- [x] **Step 5: Run.** `uv run pytest tests beara_bones/data beara_bones/orchestration -q -n auto`. Expected: all pass, golden files untouched. A browser or payload test that named the Championship's old "Top four" is updated on purpose.
- [x] **Step 6: Commit** "Colour the league table's places by season", then push.

---

### Task 2: Points come off from their date (data-engineer)

**Files:**

- Create: `data_modelling/seeds/points_deductions.csv`, `data_modelling/models/marts/fct_points_deductions.sql`, `data_modelling/tests/warn_deductions_on_the_wrong_club.sql`, `docs/adr/0028-points-deductions-kept-by-hand.md`, `docs/releases/table-and-ratings/deductions.md`, a migration (`-n points_deduction_model`)
- Modify: `fct_standings_by_round.sql`, `seeds/schema.yml`, `marts/schema.yml`, `models/exposures.yml`, `football/gates.py` (`CURRENT_SELECT`, `SERVING_MARTS`), `football/serving.py` (`SERVING_INDEXES`), `beara_bones/data/serving_models.py`, `beara_bones/data/lineage_layout.py`, `football/testing.py`, `tests/test_lists.py`, `tests/test_dbt_marts.py`, `docs/adr/README.md`; `marts/unit_tests.yml`, where four tests of the table need the new table as an input; `beara_bones/orchestration/tests/test_assets.py`; and `dbt_checks/seeds/dbt_project_evaluator_exceptions.csv`, if `make dbt-checks` reports that `fct_points_deductions` rejoins what it is built from: one line and a reason for each

**Interfaces:**

- Produces: the list `points_deductions(league, season, team_id, name, points, applies_from, reason, source)`. `points` is positive when taken off, negative when given back. `name` is the supplier's name for that number (`Robur Siena`, `Sheffield Utd`, `Almeria`).
- Produces: the published table `fct_points_deductions(league bigint, season bigint, team_key bigint, seq integer, k bigint, points bigint, reason text)`. `seq` counts a league-season's lines from 1, by date. `k` is the matchweek the line counts from. A line whose club isn't in the season is left out. Read model: `ServingPointsDeduction`, key (league, season, seq).
- Produces: `fct_standings_by_round.pts` in the `overall` view is 3 per win and 1 per draw, less every line with that club and `k` at or before the row's.

- Produces: `build_marts(..., lists: Mapping[str, str] | None = None)` in `football/testing.py`. Given `{"points_deductions": "<CSV text>"}`, it builds from a copy of the dbt project in `tmp_path` with that list in place of the real one, by patching `football.gates.DBT_PROJECT_DIR`. (Tried while planning: it works, and the copy takes no time.)

**The rule for `k`:** 0 if the date is before the London day of the season's first played game, or if nothing has been played. Otherwise the first matchweek after Start whose `cutoff`, as a London date, is on or after the date. If there is none, the last matchweek there is.

- [x] **Step 1: Write the failing tests.** They use made-up seasons and a made-up list, so that adding a real line never breaks them. In `league_rows` the lower club id always wins, and matchweek n ends 7 days after the one before.

```python
# tests/test_dbt_marts.py
def _made_up(league, year, clubs, first, now=None):
    now = now or first + timedelta(weeks=60)
    rows = league_rows(clubs, first=first, now=now, league_name="L", first_id=(league * 10000 + year) * 1000)
    return api_page(league, year, rows)


def _clubs(size, **named):  # clubs with a name by id ("c45"), topped up to `size`
    known = {int(key[1:]): name for key, name in named.items()}
    return known | {n: f"Town {n}" for n in range(9001, 9001 + size - len(known))}


def _deductions(*lines):  # league, season, club id, name, points, date
    head = "league,season,team_id,name,points,applies_from,reason,source"
    return {
        "points_deductions": "\n".join(
            [head, *(f"{','.join(map(str, line))},broke rules,https://example.org" for line in lines)]
        )
    }


WIGAN = (40, 2019, 61, "Wigan", 12, "2020-08-04")
MADE_UP = _deductions(
    (39, 2023, 45, "Everton", 10, "2023-11-17"), (39, 2023, 45, "Everton", -4, "2024-02-26"),
    (39, 2023, 45, "Everton", 2, "2024-04-08"),
    (135, 2012, 492, "Napoli", 2, "2012-12-18"), (135, 2012, 492, "Napoli", -2, "2013-01-17"),
    (135, 2012, 499, "Atalanta", 2, "2012-07-01"), WIGAN,
    (40, 2026, 41, "Southampton", 4, "2026-07-01"), (61, 2026, 81, "Marseille", 1, "2026-12-17"),
)  # fmt: skip
MARSEILLE = _clubs(18, c81="Marseille")
AUGUST_2026 = datetime(2026, 8, 15, 14, tzinfo=UTC)


@pytest.fixture(scope="module")
def docked(tmp_path_factory):
    return build_marts(tmp_path_factory.mktemp("docked"), {
        (39, 2023): _made_up(39, 2023, _clubs(20, c45="Everton"), datetime(2023, 8, 13, 14, tzinfo=UTC)),
        (135, 2012): _made_up(135, 2012, _clubs(20, c492="Napoli", c499="Atalanta"),
                              datetime(2012, 8, 25, 14, tzinfo=UTC)),
        (40, 2019): _made_up(40, 2019, _clubs(6, c61="Wigan"), datetime(2019, 8, 3, 14, tzinfo=UTC)),
        (40, 2026): _made_up(40, 2026, _clubs(6, c41="Southampton"), AUGUST_2026, now=AUGUST_2026 - timedelta(days=1)),
        (61, 2026): _made_up(61, 2026, MARSEILLE, AUGUST_2026, now=datetime(2026, 12, 16, tzinfo=UTC)),
    }, lists=MADE_UP)  # fmt: skip


def _taken_off(db, league, season, team, view="overall"):
    """The points taken off, at each matchweek where that changed."""
    rows = _query(db, "select k, 3 * w + d - pts from main.fct_standings_by_round where view = "
                      f"'{view}' and (league, season, team_key) = ({league}, {season}, {team}) order by k")  # fmt: skip
    return {k: off for i, (k, off) in enumerate(rows) if i == 0 or off != rows[i - 1][1]}


def test_points_come_off_from_their_date(docked):
    assert _taken_off(docked, 39, 2023, 45) == {
        0: 0,
        15: 10,
        29: 6,
        35: 8,
    }  # Everton: two fall on a matchweek's last day
    assert _taken_off(docked, 135, 2012, 492) == {0: 0, 18: 2, 22: 0}  # Napoli, given back
    assert _taken_off(docked, 135, 2012, 499) == {0: 2}  # Atalanta, from the start
    assert _taken_off(docked, 40, 2019, 61) == {0: 0, 10: 12}  # Wigan, after the last game
    for view in ("home", "away", "form", "ht"):
        assert _taken_off(docked, 40, 2019, 61, view) == {0: 0}


def test_a_deduction_changes_the_order(docked):
    places = dict(_query(docked, "select k, pos from main.fct_standings_by_round where league = 40 and season = 2019"
                                 " and team_key = 61 and view = 'overall' and k >= 9"))  # fmt: skip
    assert places == {9: 1, 10: 2}  # 30 points less 12: level with the next club, on a better goal difference


def test_a_season_not_begun_shows_points_below_zero(docked):  # Review Focus 4
    assert _query(docked, "select k, pts, pos from main.fct_standings_by_round where league = 40 and season = 2026"
                          " and team_key = 41 and view = 'overall'") == [(0, -4, 6)]  # fmt: skip
    # Without the deduction every club is level, and Southampton is first by name.


def test_a_new_ruling_counts_at_once_then_finds_its_matchweek(docked, tmp_path):  # Review Focus 3
    assert _taken_off(docked, 61, 2026, 81) == {0: 0, 18: 1}  # 17 December, with matchweek 19 still to play
    later = _made_up(61, 2026, MARSEILLE, AUGUST_2026, now=datetime(2026, 12, 22, tzinfo=UTC))
    assert _taken_off(build_marts(tmp_path, {(61, 2026): later}, lists=MADE_UP), 61, 2026, 81) == {0: 0, 19: 1}


def test_a_line_on_the_wrong_club_warns(docked, tmp_path):
    first, check = datetime(2019, 8, 3, 14, tzinfo=UTC), "warn_deductions_on_the_wrong_club"
    assert check not in _warnings(docked)
    for n, club in enumerate(({"c61": "Some Other Club"}, {"c62": "Wigan"})):  # the wrong name; the wrong number
        folder = tmp_path / str(n)
        folder.mkdir()
        pages = {(40, 2019): _made_up(40, 2019, _clubs(6, **club), first)}
        assert check in _warnings(build_marts(folder, pages, lists=_deductions(WIGAN)))
```

```python
# tests/test_lists.py: _points_problems(lines: list[dict[str, str]]) -> list[str], one message per fault
GOOD = {"league": "40", "season": "2019", "team_id": "61", "name": "Wigan", "points": "12",
        "applies_from": "2020-08-04", "reason": "went into administration", "source": "https://example.org"}  # fmt: skip


IRISH = GOOD | {"league": "357", "season": "2026", "applies_from": "2026-03-10"}  # its season is a calendar year


@pytest.mark.parametrize("line", [GOOD, IRISH])
def test_a_good_points_line_passes(line):
    assert _points_problems([line]) == []


@pytest.mark.parametrize("line", [
    *(GOOD | slip for slip in (
        {"applies_from": "2020-13-04"}, {"applies_from": "2024-08-04"}, {"points": "0"}, {"points": "twelve"},
        {"points": "-3"}, {"reason": ""}, {"source": "Sky"}, {"source": "http://example.org"}, {"name": ""},
        {"team_id": "Wigan"}, {"league": "4"})),
    IRISH | {"applies_from": "2027-03-10"},
])  # fmt: skip
def test_a_slip_in_a_points_line_is_caught(line):
    assert len(_points_problems([line])) == 1


def test_a_repeated_points_line_is_caught():
    assert len(_points_problems([GOOD, GOOD])) == 1


def test_the_points_list_is_sound():
    assert _points_problems(rows("points_deductions")) == []


# League, season, club id: the points off at the end, for every finished season in the spec's table.
FINISHED = {
    (39, 2023, 45): 8, (39, 2023, 65): 4, (40, 2011, 1355): 10, (40, 2018, 54): 9, (40, 2019, 61): 12,
    (40, 2020, 74): 6, (40, 2021, 69): 21, (40, 2021, 53): 6, (40, 2022, 53): 6, (40, 2022, 61): 6,
    (40, 2024, 62): 2, (40, 2025, 74): 18, (40, 2025, 46): 6, (40, 2025, 60): 2,
    (135, 2010, 500): 3, (135, 2011, 499): 6, (135, 2012, 1583): 6, (135, 2012, 499): 2, (135, 2012, 498): 1,
    (135, 2012, 503): 1, (135, 2012, 492): 0, (135, 2014, 523): 7, (135, 2018, 491): 3, (135, 2020, 492): 0,
    (135, 2022, 496): 10, (61, 2012, 98): 2, (61, 2016, 112): 0, (61, 2021, 84): 1, (61, 2021, 80): 1,
    (61, 2023, 82): 1, (140, 2014, 723): 3,
}  # fmt: skip


def test_finished_seasons_keep_their_points():
    net = Counter()
    for line in rows("points_deductions"):
        net[int(line["league"]), int(line["season"]), int(line["team_id"])] += int(line["points"])
    changed = {club: net[club] for club, points in FINISHED.items() if net[club] != points}
    assert not changed, f"Finished seasons changed: {changed}. If you meant it, change FINISHED in this file too."
```

- **Dates.** A line's date falls between 1 June of its season's year and 31 August of the next. For the League of Ireland (357), which plays in a calendar year, it falls between 1 January and 31 December of the season's year.
- **Leagues.** A line's league is one that `table_places.csv` names.
- **Totals.** A club's lines in a season never add up to less than zero.
- **Repeats.** The same league, season, club, date and points.
- **`FINISHED`** is a second key on the numbers: a slip of the pen in an old season is caught before a merge. New lines, this season's lines, and changes of words don't touch it. Take out any club whose row couldn't be confirmed.

In `test_assets.py`, add `("fct_points_deductions", "warn_deductions_on_the_wrong_club")` to `test_the_cards_warnings_show_on_a_table`.

- [x] **Step 2: See them fail.** Run: `uv run pytest tests/test_lists.py tests/test_dbt_marts.py -k "points or deduction or ruling or wrong_club" -q`.
- [x] **Step 3: Build the list.** One line per ruling in the spec's table. "From the start" is dated 1 July (1 January in Ireland), whenever the ruling was made; "after the last game" uses a date after it. A line that gives points back repeats the reason of the line it undoes. Confirm each as the spec says ("How the builder confirms a row"), and record it in `deductions.md`: club and season, points, the words shown, the source's own words, and which published table it matches. **Quote only the words about the club and the points, never a person's name,** and choose a source whose address names nobody, where there is one. Leave out what can't be confirmed, and say so there. List apart **the nine lines the owner reads before release**: the spec's eight, and Southampton's.
- [x] **Step 4: Build the models,** the contract, the read model and its migration (`CreateModel` only, `managed = False`), and the warning. Its `meta` names `fct_points_deductions`; it looks only at league-seasons that are loaded, and compares names with `dim_team_season`. Public descriptions: points become "3 for a win, 1 for a draw, less any points taken off (overall view only)".
- [x] **Step 5: Keep the diagram within its limit.** In `lineage_layout.py`, `project_layout()` first joins every node of kind `seed` into one, `Node("lists", "hand-kept lists", "seed", "csv", False)`, with their edges. `COLUMN_GAP` becomes 12. Test: `test_real_project_draws_the_hand_kept_lists_as_one_box` finds exactly one node of kind `seed`, and the existing 1,150 test passes unchanged.
- [x] **Step 6: Write ADR-0028.** Context: the supplier's fixtures carry no deductions. Decision: a list kept by hand, dated, with a source for every line; its form is checked before a merge, its clubs by a nightly warning. Also: a list that gains a column gets a new name, and why. Consequences: someone must notice each new ruling; the reason is public, about a club and never a person.
- [x] **Step 7: Check every real season.** With a throwaway script, build the warehouse from the saved seasons. Add to `deductions.md`: each club's final points and place beside the published ones, and the bottom three of the six Championship seasons (2011/12, 2019/20, 2020/21, 2021/22, 2022/23, 2025/26) beside the clubs that went down. Expected: all match, apart from ties that Spain or Italy settles its own way, each one listed. A season with no deduction has the same table as today. **The eight seasons that the spec says must be right have no exceptions:** if one doesn't match, stop and tell the lead. Not a test in the repo, because it needs 110 real seasons.
- [x] **Step 8: Run** `uv run pytest tests beara_bones/data beara_bones/orchestration -q -n auto`, `make typecheck`, and `make dbt-checks` in the scratch copy. Expected: all pass, golden files untouched.
- [x] **Step 9: Prove that the owner can add a line.** Add two made-up lines to the real list: 3 points off a second Championship club this season, and Marseille's point given back in February. Run the same tests. Expected: all pass, with nothing else changed. Take the lines out.
- [x] **Step 10: Commit** "Take off points deductions from the date they apply", then push.

---

### Task 3: Champions, notes, and a warning when one is missing (data-engineer)

**Files:**

- Rename: `data_modelling/seeds/season_notes.csv` to `league_notes.csv`
- Create: `data_modelling/models/marts/dim_season_table.sql`, `data_modelling/tests/warn_unexplained_relegation.sql`, a migration (`-n season_table_model`)
- Modify: `dim_season_fixtures.sql`, the schema files, `marts/unit_tests.yml`, `exposures.yml`, `football/gates.py`, `football/serving.py`, `serving_models.py`, `tests/test_lists.py`, `tests/test_dbt_marts.py`, `test_assets.py` (the new warning, on `fct_standings_by_round`), and the tests and guides that count or name the tables and lists

**Interfaces:**

- Consumes: `fct_standings_by_round`, `fct_team_moves`, `int_seasons`.
- Produces: `league_notes(league, season, kind, note, source)`, with `kind` one of `playoffs`, `table` and `ties`. A `ties` note has no season, because it is about every season. It also marks a league that separates level clubs by its own rule.
- Produces: the published table `dim_season_table(league bigint, season bigint, champion bigint null, table_note text null, ties_note text null, rating_scale bigint null)`, one row per row of `int_seasons`. `rating_scale` is always null until Task 7 fills it. It is here from the start because Django writes no migration for a new column on a table it doesn't own (tried). If part 2 is dropped, take it out before the release. Read model: `ServingSeasonTable`, key (league, season).

**The champion:** the club in first place of the last `overall` table, once `is_finished`. Null if the league has a `ties` note and the first two clubs are level on points.

- [x] **Step 1: Write the failing tests.**

```python
def test_a_finished_season_has_one_champion(story):
    assert _query(story, "select league, season, champion from main.dim_season_table order by all") == [
        (39, 2024, 1), (39, 2025, None), (40, 2024, 11), (40, 2025, None),
        (78, 2023, 31), (78, 2024, 31), (78, 2025, None)]  # fmt: skip


def test_no_champion_when_spain_would_settle_it_another_way(tmp_path):
    def level(league):  # two clubs, one win each: level on points
        page = _made_up(league, 2013, {1: "A", 2: "B"}, datetime(2013, 8, 17, 14, tzinfo=UTC))
        page["response"][1]["goals"] = {"home": 1, "away": 0}
        return page

    db = build_marts(tmp_path, {(140, 2013): level(140), (78, 2013): level(78)})
    assert dict(_query(db, "select league, champion from main.dim_season_table")) == {140: None, 78: 1}


@pytest.mark.parametrize("league", [40, 140])  # with a league above it, and without
@pytest.mark.parametrize(("kind", "warns"), [("playoffs", True), ("table", False)])
def test_an_unexplained_relegation_warns_unless_a_table_note_explains_it(tmp_path, league, kind, warns):
    """The bottom club stays up and the next one goes down."""

    def season(lg, yr, *ids):
        return _made_up(lg, yr, {i: f"Club {i}" for i in ids}, datetime(yr, 8, 15, 14, tzinfo=UTC))

    pages = {(league, 2025): season(league, 2025, 1, 2, 3, 4, 5, 6)}
    if league == 40:
        pages |= {(40, 2026): season(40, 2026, 4, 6, 7, 8), (39, 2026): season(39, 2026, 1, 2, 3, 9)}
    else:
        pages[league, 2026] = season(league, 2026, 1, 2, 3, 4, 6, 7)
    note = {"league_notes": f"league,season,kind,note,source\n{league},2025,{kind},A note,https://example.org\n"}
    db = build_marts(tmp_path, pages, lists=note)
    assert ("warn_unexplained_relegation" in _warnings(db)) is warns


def test_a_season_that_adds_up_does_not_warn(story):
    assert "warn_unexplained_relegation" not in _warnings(story)
```

In `unit_tests.yml`: `dim_season_fixtures` given a `playoffs` note and a `table` note for one season gives one row with the first; `dim_season_table` given the same two and a `ties` note gives one row with the other two. In `test_lists.py`, `_note_problems(lines)`: one note at most per league, season and kind; only a `ties` note has no season; every note has an `https://` source. Feed it one slip of each kind and see it caught, then the real list.

- [x] **Step 2: See them fail.** Run: `uv run pytest tests/test_lists.py tests/test_dbt_marts.py -k "champion or relegation or note" -q`.
- [x] **Step 3: Build.** The list holds today's line as `playoffs`, and the spec's notes word for word: `table` for 140/2014, 140/2025 and 61/2019, `ties` for 140 and 135. Confirm each from a source; if one is wrong, tell the lead. The warning compares, for each season with `moves_known` and a "down" line, that many clubs from the bottom of the last `overall` table with the clubs that went down. It is silent for a season with a `table` note. Its `meta` names `fct_standings_by_round`.
- [x] **Step 4: Check every real season,** as in Task 2, Step 7. Expected: the warning lists nothing, and lists exactly 140/2014 and 140/2025 when the `table` notes are taken out. Every finished season has one champion. Add both to `deductions.md`. From dbt's own results, write in the task report how many seconds the new models and checks took over all the seasons.
- [x] **Step 5: Change 15 tables to 17** where the number is written: `README.md`, `docs/deployment.md`, `docs/pipeline.md`, `docs/adr/README.md`, `docs/adr/0007-atomic-publish.md`, `publishing.py`, `tasks.py`, `test_pipeline_service.py`. Check with `grep -rnE "\b15 (serving |contracted |published )?(tables|marts)|all 15" README.md docs beara_bones football`: only dated history may be left.
- [x] **Step 6: Run** as in Task 2, Step 8. **Commit** "Say who won each season, and warn of a missing deduction", then push.

---

### Task 4: The season's data carries the table's facts (backend-engineer)

**Files:**

- Modify: `beara_bones/data/serving_payload.py`, `beara_bones/data/tests/test_serving_payload.py`
- Create: `beara_bones/data/tests/test_table_facts.py`

**Interfaces:**

- Consumes: `ServingPointsDeduction`, `ServingSeasonTable`, and the card's `finished` and `moves`.
- Produces: `_is_published(table: str) -> bool`, in place of `_card_is_published()` (the name goes to the database as a value, never pasted into the statement), and the payload's new key:

```
table_facts: null | {
  final: bool,                               the league games are over
  letters: {"11": "CP", "12": "P", ...},     by club id; C, then P or R; empty until final
  waiting: bool,                             final, but who went up and down isn't known yet
  deductions: [[team, k, points, reason]],   in seq order; points are negative when given back
  notes: [str],                              the season's note, then the ties note
}
```

Null for a season without matchweeks, until an update has brought `dim_season_table`, and when building it fails. Without a card, `final` and `waiting` are false and there are no letters. Clubs that aren't in `teams` are left out.

- [x] **Step 1: Write the failing tests,** over `story_pages(NOW)` published as in `test_fixtures_card.py`.

```python
def facts(self, league: int, season: int) -> Any:
    return season_payload(league, season)["table_facts"]


def test_letters(self) -> None:
    self.assertEqual(self.facts(40, 2024)["letters"],
                     {"11": "CP", "12": "P", "13": "P", "18": "R", "19": "R", "20": "R"})  # fmt: skip
    self.assertEqual(self.facts(39, 2024)["letters"], {"1": "C", "6": "R", "7": "R", "8": "R"})
    waiting = self.facts(78, 2024)
    self.assertEqual((waiting["final"], waiting["waiting"], waiting["letters"]), (True, True, {"31": "C"}))
    under_way = self.facts(39, 2025)
    self.assertEqual((under_way["final"], under_way["waiting"], under_way["letters"]), (False, False, {}))


def test_letters_are_the_clubs_the_card_names(self) -> None:
    for league, season in ((39, 2024), (40, 2024), (78, 2023)):
        payload = season_payload(league, season)
        for letter, line in (("P", "up"), ("R", "down")):
            marked = {int(t) for t, letters in payload["table_facts"]["letters"].items() if letter in letters}
            self.assertEqual(marked, set(payload["fixtures"]["moves"][line]))


def test_deductions_and_notes(self) -> None:  # Review Focus 5: club 999 isn't in the season
    with connection.cursor() as cursor:
        cursor.execute("INSERT INTO serving.fct_points_deductions VALUES"
                       " (40, 2024, 20, 1, 0, 12, 'broke spending rules'), (40, 2024, 999, 2, 3, 5, 'x'),"
                       " (40, 2024, 20, 3, 9, -6, 'broke spending rules')")  # fmt: skip
        cursor.execute("UPDATE serving.dim_season_table SET table_note = 'One', ties_note = 'Two', champion = 999"
                       " WHERE league = 40 AND season = 2024")  # fmt: skip
    found = self.facts(40, 2024)
    self.assertEqual(found["deductions"], [[20, 0, 12, "broke spending rules"], [20, 9, -6, "broke spending rules"]])
    self.assertEqual(found["notes"], ["One", "Two"])
    self.assertEqual(found["letters"]["11"], "P")  # and no letter for 999
```

And, as the card's tests do: null for a cup and an empty season; null on an update from before the tables, with them dropped and with them left behind, while every page in `PATHS` answers 200; back with the next publish; a fault in `_build_table_facts` gives null, is logged and reaches `page_failed()`, and the card stays.

- [x] **Step 2: See them fail.** Run: `uv run pytest beara_bones/data/tests/test_table_facts.py -q`. Expected: `KeyError: 'table_facts'`.
- [x] **Step 3: Implement** `_table_facts(league_id, season, card, team_ids) -> dict[str, Any] | None` around `_build_table_facts` with the same arguments, after the card is built. Add the key to `_empty_payload` and to the layout in the module's docstring, whose `table` entry now says that points have deductions taken off.
- [x] **Step 4: Update the pinned files on purpose.** `UPDATE_MARTS_GOLDEN=1 uv run pytest beara_bones/data/tests/test_serving_payload.py -k golden_files -q`. The diff may add only `table_facts`. Re-measure the payload's size, set the pin, and correct the figure in ADR-0013. The 11,176 limit stays.
- [x] **Step 5: Run** `uv run pytest beara_bones -q -n auto`, `make test-site` and `make typecheck`. **Commit** "Send the table's letters, deductions and notes", then push.

---

### Task 5: Letters, asterisks and footnotes on the table (frontend-engineer)

**Files:**

- Create: `season/table_model.js`, `js_tests/table_model.test.js`, `beara_bones/e2e/test_table.py`
- Modify: `season/table.js`, `start.js`, `main.js` (its list of scripts and its description of the data), `beara_bones/data/templates/data/data.html`, `season.css`, `dom.js`, `tsconfig.strict.json`, `beara_bones/e2e/test_accessibility.py`

**Interfaces:**

- Consumes: `state.data.table_facts` (Task 4), called `facts` here; every function takes null.
- Produces, from `table_model.js`, which imports nothing that touches the page:
  - `checkedFacts(raw) -> facts | null`: the facts if they have the shape in Task 4, otherwise null. `init` in `start.js` calls it once, before anything draws, reports a bad shape with `console.error`, and puts the result back in `state.data.table_facts`
  - `takenOff(facts, team, k) -> number`: the net points off at matchweek `k`
  - `deductionText(facts, team, k) -> string | null`: null when nothing is off at `k`
  - `placesText(zone) -> string`: `"1–2 Automatic promotion"`, `"18 Relegation play-off"`
  - `lettersText(letters) -> string`: `"champion, promoted"`
  - `keyText(facts) -> string`: only the letters in use, then the waiting sentence if any
- Produces, from `dom.js`: `points(n) -> string`, with a real minus sign.

- [x] **Step 1: Write the failing tests.**

```js
const facts = {
  final: true, waiting: false, notes: [], letters: { 1: "CP", 2: "P", 3: "R" },
  deductions: [
    [1, 15, 10, "broke spending rules"], [2, 0, 1, "crowd trouble"], [3, 4, 12, "went into administration"],
    [3, 9, 9, "broke spending rules"], [4, 18, 2, "match-fixing case"], [4, 22, -2, "match-fixing case"],
    [1, 30, -4, "broke spending rules"], [1, 36, 2, "broke spending rules"],
  ],
}; // prettier-ignore
const text = (team, k) => deductionText(facts, team, k);

test("a footnote gives the net points at the matchweek on show", () => {
  assert.equal(text(1, 14), null);
  assert.equal(
    text(1, 15),
    "10 points taken off (broke spending rules), 4 later given back",
  );
  assert.equal(text(1, 30), "6 points taken off (broke spending rules)");
  assert.equal(text(1, 38), "8 points taken off (broke spending rules)");
  assert.equal(text(2, 0), "1 point taken off (crowd trouble)");
  assert.equal(
    text(3, 9),
    "21 points taken off (went into administration; broke spending rules)",
  );
  assert.equal(
    text(4, 20),
    "2 points taken off (match-fixing case), later given back",
  );
  assert.equal(text(4, 22), null);
  assert.equal(deductionText(null, 1, 38), null);
});

test("the key names the letters in use, or says that they are still to come", () => {
  assert.equal(keyText(facts), "C champion · P promoted · R relegated");
  assert.equal(keyText({ ...facts, letters: { 1: "C" }, waiting: true }),
    "C champion · P and R will show once next season's fixtures are in"); // prettier-ignore
  assert.equal(keyText({ ...facts, letters: {} }), "");
  assert.equal(lettersText("CP"), "champion, promoted");
});
```

`placesText` is tested on a range and on a single place.

The browser tests extend `StoryTestCase`, over 40/2024 (finished; Leeds 11 to Cardiff 20). `dock(payload, team, *lines)` adds `lines` to `table_facts.deductions`, and takes them off the club's points in `table` and, from each line's `k` on, in `series`. It puts `table` back in order.

```python
def row(self, club: str) -> Locator:
    return self.page.locator("#fd-table tbody tr").filter(has=self.page.get_by_role("button", name=club, exact=True))


def test_a_finished_season_shows_its_letters(self) -> None:
    self.open(40, 2024)
    expect(self.page.locator("#fd-table-sub")).to_have_text("Final table")
    expect(self.row("Leeds").locator("th")).to_have_accessible_name("Leeds champion, promoted")
    expect(self.row("Leeds").locator(".fd-letters")).to_contain_text("CP")
    expect(self.row("Cardiff").locator("th")).to_have_accessible_name("Cardiff relegated")
    expect(self.page.locator("#fd-table-notes")).to_have_text("C champion · P promoted · R relegated")
    self.page.locator('[data-table-view="home"]').click()
    expect(self.page.locator(".fd-letters")).to_have_count(0)
    expect(self.page.locator("#fd-table-notes")).to_be_hidden()


def test_a_deduction_has_an_asterisk_and_a_footnote(self) -> None:
    self.stub(40, 2024, lambda p: dock(p, 20, [0, 12, "went into administration"]))
    star = self.row("Cardiff").locator(".fd-star")
    expect(star).to_have_attribute("title", "12 points taken off (went into administration)")
    expect(self.row("Cardiff").locator("th")).to_have_accessible_name(
        "Cardiff points taken off, see the note under the table relegated"
    )
    expect(self.row("Cardiff").locator(".fd-col-pts")).to_have_text("−12")
    self.assertEqual(self.row("Cardiff").locator(".fd-pts-bar").evaluate("bar => bar.clientWidth"), 0)
    notes = self.page.locator("#fd-table-notes")
    expect(notes).to_contain_text("* Cardiff: 12 points taken off (went into administration).")
    expect(notes.get_by_role("link", name="Sources")).to_have_attribute(
        "href", "https://github.com/itsbillw/beara_bones/blob/main/data_modelling/seeds/points_deductions.csv"
    )
```

Also, each as a test of its own: 78/2024 says "P and R will show once next season's fixtures are in"; 39/2025 has no letters and says "As it stands"; the key reads "1–2 Automatic promotion" and so on; moving the slider back to before a line's matchweek takes away its asterisk and footnote; moving it back at all on 40/2024 takes away the letters, their key and "Final table"; Home, Away, Last 6 and Half time show no asterisk; with facts of the wrong shape (`{"letters": 7, "deductions": "x"}`) every section of the page still draws, and the error is in the console; two notes show in order; with `table_facts` null there are no letters, notes or "Final table"; a table of clubs on zero or less draws (Review Focus 4); nothing in a note is read as HTML. In `test_views.py`: the file that the "Sources" link names exists in the project, so that a renamed list can't break the link unseen.

- [x] **Step 2: Write the failing layout test.** At 390, 360 and 320 pixels, and with the letters and an asterisk on one row, the code, asterisk and letters of every row stay inside their cell and don't overlap, and the table doesn't scroll sideways. Below 381 pixels three results show under Form, otherwise five. Extend `test_accessibility.py` to 40/2024 with a deduction, in both themes.
- [x] **Step 3: See them fail.** Run: `make test-js`, then `E2E=1 uv run pytest beara_bones/e2e/test_table.py -q`.
- [x] **Step 4: Build.** `.fd-star` and `.fd-letters` sit after the club's button in the row's heading, each with its spoken words in a `visually-hidden` span and its marks `aria-hidden`. `#fd-table-notes` goes after `#fd-zones`, one `<p>` per line: the key, the footnotes in table order, the "Sources" link (its address is in the template), the notes. It is hidden outside the Overall view, and when empty. Letters show only at the last matchweek. The shorter Form column is CSS only. Add `table_model.js` to `tsconfig.strict.json`.
- [x] **Step 5: Run** `make test-js`, `make test-e2e` and `uv run pytest beara_bones/data -q -n auto`. Take screenshots of 40/2024 with a deduction at the four widths, light and dark, and compare them with the spec's sketch.
- [x] **Step 6: Commit** "Show who won, went up and went down in the table", then push.

---

### Task 6: Every number that uses points agrees with the table (frontend-engineer)

**Carried over from earlier reviews:**

- "Final table" shows in the Overall view only. On a finished season the other views show just their own words, such as "Home games only".
- The words spoken for a row get commas: "Cardiff, points taken off, see the note under the table, relegated" and "Leeds, champion, promoted".
- A range with an end below zero reads "−8 to −2"; others keep the dash, "30–40".
- On seasons where a club goes below zero, the race also draws and labels its bottom line ("−10"). Its label and "0" mustn't collide at 390 and 320 pixels.
- Goal difference in the league table uses the real minus sign too (`signed()` in `dom.js`). `renderNotes` in `table.js` mustn't change the list it is given. The letters line up with the club's name.
- Scripts passed 95 KB during this task: the limit in `lighthouserc.cjs` goes to 100, with the reason in ADR-0022.

**Files:**

- Modify: `season/table_model.js`, `race.js`, `goals_model.js`, `projection.js`, `team.js`, `model.js`, `kpis.js`, `data.html`, `season.css`, `js_tests/goals_model.test.js`, `js_tests/table_model.test.js`, `beara_bones/e2e/test_table.py`

**Interfaces:**

- Consumes: `takenOff`, `deductionText`, `points`, and the browser tests' `dock`.
- Produces: `changeText(facts, team, k) -> string | null`, the net change at exactly `k`: `"12 points taken off"`, `"4 points given back"`. `gamesPerTeam` leaves `model.js`.

- [x] **Step 1: Write the failing tests.**

```js
test("the race says what changed at the matchweek it happened", () => {
  const changed = (team, k) => changeText(facts, team, k);
  assert.deepEqual([14, 15, 30, 36].map((k) => changed(1, k)),
    [null, "10 points taken off", "4 points given back", "2 points taken off"]); // prettier-ignore
  assert.equal(changed(2, 0), "1 point taken off");
  assert.equal(changeText(null, 1, 15), null);
});

test("a club below zero keeps a believable range", () => {
  const table = { ...level, 4: { pts: -10, gd: 0, gf: 0 } };
  const odds = simulate(
    fitStrengths([], IDS),
    table,
    RESULTS.slice(0, 6),
    IDS,
    2000,
    39,
  );
  assert.ok(
    odds[4].lowPts >= -10 && odds[4].highPts <= -4, // two games left, so six points at most
    JSON.stringify(odds[4]),
  );
  assert.ok(
    odds[4].lowPts <= odds[4].meanPts && odds[4].meanPts <= odds[4].highPts,
  );
});
```

In the browser, over 39/2025 (under way), with club 13 (Sunderland) docked so that it stands at minus 10:

| Test                                               | What it asserts                                                                                                                                                                                      |
| -------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `test_the_race_reaches_below_zero`                 | In points mode every point of the club's line is inside the drawing, the axis has labels "−10" and "0", and the hover box at the line's matchweek says "N points taken off"                          |
| `test_the_projection_reaches_below_zero`           | The club's bar and marks are inside its cell, its range lies between its points now and those plus three for each game left, and "Sunderland: N points taken off (…)" shows under the table          |
| `test_expected_points_ignore_a_deduction`          | The gap beside xPts is the same with and without the deduction; the Team tab says "won on the pitch", never "actual"; the note says "Expected points are compared with the points won on the pitch." |
| `test_the_team_tab_explains_its_points`            | The deduction's words show under the club's points; "Points per game" is unchanged; its tile says "On pace for N pts, after M taken off", with N = ppg × the club's games that aren't cancelled − M  |
| `test_the_pace_counts_the_games_really_scheduled`  | With each game of the season listed twice, the pace doubles; with every game played, no club has a pace                                                                                              |
| `test_the_championship_s_chances_have_short_names` | 40/2025's headings are Title, Go up, Play-offs, Go down; 39/2025's are as before                                                                                                                     |
| `test_a_phone_says_the_chances_scroll`             | At 390 pixels "scroll for chances" shows above the projection table, at 1280 it doesn't                                                                                                              |
| `test_a_tie_at_the_top_names_no_champion`          | On a finished season with facts and no C, the tile says "Top of the table"; with one, "Champions"; **with no facts at all, "Champions" as today**                                                    |

- [x] **Step 2: See them fail.** Run: `make test-js`, then `E2E=1 uv run pytest beara_bones/e2e/test_table.py -q`.
- [x] **Step 3: Build.**
  - `goals_model.js`: `simulate` counts totals from the lowest starting points instead of from zero.
  - `race.js`: the points scale starts at the lowest total of any club, rounded down to a ten, never above zero. The grid lines follow, and zero is always one of them, also when they go up in twenties.
  - `projection.js`: the points a club won are `3 × w + d` of its row, wherever xPts is compared. The axis may start below zero. The short headings apply when a zone is labelled "Automatic promotion". On a finished season the line above says "…against the points it won on the pitch."
  - `team.js`: the pace, from the club's own games that aren't cancelled, only while it has games left.
  - No number in these places prints a hyphen for a minus.
- [x] **Step 4: Run** `make test-js`, `make test-e2e`, and **`make lighthouse`: record the size of the page's scripts** (90.8 KB before this work, limit 95). Over the limit: tell the lead, who raises it no further than needed, and to 100 at most. Over 100: stop, the owner chooses.
- [x] **Step 5: Commit** "Make the race, projection and Team tab agree with deductions", then push.

---

## Part 2: the ratings

### Task 7: One rating scale for two leagues (data-engineer)

**Carried over from earlier reviews:**

- In `tests/test_lists.py`: a column missing from a whole file gives a bare `KeyError` instead of a clear message; a note's season of `14` or `20144` passes and shouldn't; the league check and the "listed n times" message are written twice, so move them into `_line_problems`. A test for each slip.

**Files:**

- Rename: `data_modelling/seeds/league_above.csv` to `league_ladder.csv`
- Create: `docs/adr/0029-one-rating-scale-for-two-leagues.md`
- Modify: `football/elo.py`, `int_elo_ratings.py`, `dim_season_table.sql`, the models and unit tests that read `league_above`, the schema files, `football/gates.py`, `tests/test_elo.py`, `tests/test_dbt_marts.py`, `docs/adr/README.md`, and `dbt_checks/seeds/dbt_project_evaluator_exceptions.csv` (`int_elo_ratings` now feeds three tables: one line, with the reason)

**Interfaces:**

- Produces: `league_ladder(league, league_above, clubs_up, rating_gap)`, one line: `40,39,3,225`.
- Produces: `rate_together(leagues: Mapping[int, list[EloGame]], start: Mapping[int, float]) -> dict[int, tuple[list[EloPoint], list[EloSeason]]]` in `football/elo.py`, keyed by league. Each club's `seq` counts from 0 in each league. `rate` stays as it is.
- Produces: values in `dim_season_table.rating_scale` (Task 3): for leagues that share a scale, the id of the top one, on both. Null for a league with its own. It comes from the rows `int_elo_ratings` writes, so that the two can't disagree. It is therefore also null for a season with no game played yet.

**The rule** is the spec's ("Part 2, the rule"). A club that was in either league the season before keeps its rating, moved a fifth of the way towards the start of the league it is about to play in. **In the first season of all, a club begins at its own league's start:** 1500 for the top league, 1500 less the gap for the one below. **In any later season, a club that was in neither league the season before begins at 1275, the lower start, whichever league it joins.** So Norwich, QPR and Swansea, promoted in 2011 before our Championship games begin, start at 1275. Leagues share a scale only when both have games in the warehouse.

- [x] **Step 1: Write the failing tests** in `test_elo.py`. `game(season, day, home, away, hg, ag)` builds an `EloGame`; `opening(result, league, team, season)` gives that club's first point of that season.

```python
TOP, BELOW = 39, 40
START_AT = {TOP: 1500, BELOW: 1275}
LEAGUES = {
    TOP: [game(2010, 1, 1, 2, 3, 0), game(2011, 400, 1, 3, 1, 1), game(2012, 800, 1, 4, 2, 0)],
    BELOW: [game(2011, 390, 2, 4, 0, 2), game(2012, 790, 2, 5, 1, 0), game(2013, 1200, 3, 5, 1, 0)],
}


def test_a_club_keeps_its_rating_when_it_changes_league():
    result = rate_together(LEAGUES, START_AT)
    last = {(lg, p.team, p.season): p.rating for lg, (points, _) in result.items() for p in points}
    assert opening(result, TOP, 1, 2010) == opening(result, TOP, 2, 2010) == 1500  # the first season of all
    assert opening(result, BELOW, 2, 2011) == near(1275 + 0.8 * (last[TOP, 2, 2010] - 1275))  # went down
    assert opening(result, TOP, 4, 2012) == near(1500 + 0.8 * (last[BELOW, 4, 2011] - 1500))  # went up
    assert opening(result, BELOW, 4, 2011) == opening(result, BELOW, 5, 2012) == 1275  # new to both
    assert opening(result, TOP, 3, 2011) == 1275  # new to both, and joins the top one
    assert opening(result, BELOW, 3, 2013) == 1275  # a season in neither


def test_each_league_has_its_own_series_and_season_dates():
    result = rate_together(LEAGUES, START_AT)
    assert [p.seq for p in result[BELOW][0] if p.team == 2] == [0, 1, 2, 3]
    assert [(s.season, s.start_day, s.end_day) for s in result[TOP][1]] == [
        (2010, 1, 1),
        (2011, 400, 400),
        (2012, 800, 800),
    ]
```

`near` allows 1 point, because ratings are published whole. In `test_dbt_marts.py`, on the story: the opening rating of Leeds (11) in 39/2025 is within 1 of 1500 + 0.8 × (its last in 40/2024 − 1500), and Leicester's (6) in 40/2025 of 1275 + 0.8 × (its last in 39/2024 − 1275); `rating_scale` is 39 for leagues 39 and 40 and null for 78; with league 40 alone in the warehouse, it is null and ratings start at 1500.

- [x] **Step 2: See them fail.** Run: `uv run pytest tests/test_elo.py tests/test_dbt_marts.py -k "elo or rating or league" -q`.
- [x] **Step 3: Build.** Rename the list everywhere it is read (`int_seasons.sql`, `fct_team_moves.sql`, both unit test files). `int_elo_ratings` rates each group of leagues once and gains the column `rating_scale` on its season rows; its two published tables keep their columns.
- [x] **Step 4: Write ADR-0029.** Context: 35 clubs moved between the two leagues, and each line broke. Decision: one scale, the Championship 225 lower, moved towards its own league's start each summer. Consequences: no better at predicting, by a fair test; Championship ratings read about 200 lower; the Premier League's average isn't 1500, so no caption may say so.
- [ ] **Step 5: Check every real season.** Build the same saved seasons twice, with the live version (`git archive origin/main`) and with this one. Expected: the other five leagues' ratings are the same in both, row for row; Leeds has no gap from 2011/12 to today; every club that changed league opens where the rule says. **Report the biggest change** to any club's projected points and to any of its chances in 2026/27, in both English leagues, old ratings against new. Use the same two builds for that. Write it in `docs/releases/table-and-ratings/ratings.md`, with the seconds that the ratings took in each.
- [x] **Step 6: Run** as in Task 2, Step 8: the golden ratings are untouched. **Commit** "Rate the Premier League and Championship on one scale", then push.

---

### Task 8: One club's joined line (backend-engineer)

**Files:**

- Modify: `beara_bones/data/serving_payload.py`, `views.py`, `urls.py`, `beara_bones/data/tests/test_serving_payload.py`
- Create: `beara_bones/data/tests/test_shared_ratings.py`

**Interfaces:**

- Consumes: `ServingSeasonTable.rating_scale`, `_is_published`. A league shares a scale if **any** of its seasons says so, because a season that hasn't kicked off has none yet. Otherwise the joined line would vanish each summer.
- Produces: `elo_history(league)` gains one key:

```
shared: null | {
  leagues: ["Premier League", "Championship"],   the top one first
  other: "Championship",                         the one that isn't this league
  since: "2010/11",                              the top league's first rated season
  movers: [11, ...],                             clubs with ratings in both, by id
  club_url: "/data/api/elo/club",
}
```

- Produces: `GET /data/api/elo/club?league=&team=` (`elo_club_api`, `@require_GET @cached_api`), from `club_elo(league_id, team_id) -> dict[str, Any] | None`:

```
{name, seasons: [{year, label, start, end}], series: [[day, year, rating]],
 lower: {name: "Championship", years: [2011, ...], text: "2011/12 to 2019/20, 2023/24 and 2024/25"}}
```

`seasons` covers every season of either league, from the earlier start to the later end. `series` is in season, then `seq` order. `lower` is about the league below, whichever page asks. For a league that shares no scale, a club without ratings in both, or an update from before the new tables: a 404 with a JSON `error`, and nothing is cached. Missing or bad numbers: 400, as in `elo_api`.

- [x] **Step 1: Write the failing tests.** On the story: `elo_history(39)["shared"]` has the leagues' names from the admin, `other` "Championship", and exactly the clubs with ratings in both; `elo_history(40)`'s has `other` "Premier League" and the same `movers`; `elo_history(78)["shared"]` is null; with `rating_scale` emptied for 39/2025 alone, `elo_history(39)["shared"]` is unchanged. Leeds's `series` is the same from either league, has no gap between 2024 and 2025, and `lower["years"]` is `[2024]`. `_season_words(["2011/12", …])` on years 2011 to 2019, 2023 and 2024 gives the text above; one season gives its label; two in a row "2023/24 and 2024/25". Also: the 404 and 400 cases, with nothing in the cache after a 404; a fault while working out `shared` gives null, is logged and reported, and the ratings still show; an update from before the tables gives null.
- [x] **Step 2: See them fail,** then implement. Season labels come from the same place as `_elo_history`'s.
- [x] **Step 3: Update the golden ratings on purpose:** the diff may add only `"shared": null`.
- [x] **Step 4: Run** as in Task 4, Step 5. Record Leeds's answer in bytes, gzipped (about 4 KB expected). **Commit** "Serve one club's rating across both English leagues", then push.

---

### Task 9: One unbroken line on the page (frontend-engineer)

**Carried over from earlier reviews:**

- The scripts' limit is 100 KB now, as the owner allowed. The page stands at 95.18 KB after Task 6. Keep it small, and report the size.

**Files:**

- Modify: `season/elo.js`, `state.js`, `data.html:200`, `season.css`
- Create: `beara_bones/e2e/test_ratings.py`

**Interfaces:**

- Consumes: `shared` and the club answer (Task 8).
- **When it asks:** whenever the rating chart is drawn while the Team tab is on show, and when the tab is shown. The `team:shown` event isn't enough: it doesn't fire when the page opens on the Team tab, as after a reload or from a shared link.
- Produces: nothing that later tasks use.

- [x] **Step 1: Write the failing browser tests,** over the story.

```python
def test_the_caption_gives_the_league_s_own_average(self) -> None:
    self.open(40, 2025)
    ends = [int(text) for text in self.page.locator("#fd-elo .fd-elo-value").all_inner_texts()]
    average = int(self.page.locator("#fd-elo-sub").inner_text().split("is on ")[1].split(".")[0])
    self.assertAlmostEqual(average, sum(ends) / len(ends), delta=0.5)
    expect(self.page.locator("#fd-elo-sub")).to_have_text(
        "Team strength from every stored result in the Premier League and Championship, on one scale. "
        f"The average club in this league is on {average}. Change is over this season."
    )
```

| Test                                                               | What it asserts                                                                                                                                                                                                |
| ------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `test_a_club_that_moved_has_one_line`                              | Leeds's Team tab, from 39/2025 and from 40/2024: one `.fd-elo-line`, one `.fd-elo-lower` band, "Championship seasons shown: 2024/25.", and "1500: where Premier League clubs started in 2024/25"               |
| `test_the_line_loads_only_when_the_team_tab_opens`                 | No request to `/data/api/elo/club` before the tab opens, one after, none when the tab is opened again                                                                                                          |
| `test_the_line_loads_however_the_tab_was_reached`                  | The line shows on opening `/data?league=39&season=2025&view=team&team=11` directly; after a reload; with the league's ratings held back until after the tab opens; and after changing season with the tab open |
| `test_today_s_chart_shows_while_it_loads`                          | With the answer held back, this league's line and "Championship seasons are loading" show; from 40/2024 it says "Premier League seasons are loading"                                                           |
| `test_a_line_that_cannot_load_says_so`                             | On a 500, this league's line stays, with "Championship seasons couldn't be loaded just now"                                                                                                                    |
| `test_a_slow_line_never_shows_under_another_club` (Review Focus 2) | Leeds's answer is held back, another club that moved is picked, then Leeds's arrives: the chart is still the second club's. The same after changing league                                                     |
| `test_a_club_from_one_league_asks_for_nothing`                     | A club not in `movers` gets today's chart, no request and neither message                                                                                                                                      |
| `test_other_leagues_and_old_data_are_as_before`                    | 78/2024, and 39/2025 with `shared` null: today's caption once loaded, today's chart, and no line about 1500 or other seasons                                                                                   |

- [x] **Step 2: See them fail.** Run: `E2E=1 uv run pytest beara_bones/e2e/test_ratings.py -q`.
- [x] **Step 3: Build.** Keep answers in `state.clubElo`, by league and club. The mark for the lower league's seasons is a tinted band behind the line. The line about 1500, with a short piece of the dashed line before it, and the sentence about seasons go in the page under the chart, not in the drawing, so that they can be read on a phone (my call). Until the ratings arrive, the caption is only "Team strength from every stored result.", because "1500 is average" would be wrong for a moment in England (my call).
- [x] **Step 4: Run** `make test-js`, `make test-e2e` and **`make lighthouse`: record the scripts' size**, as in Task 6, Step 4. Add the Team tab of 39/2025 to the accessibility test. Screenshots at 1280 and 390, light and dark.
- [x] **Step 5: Commit** "Draw a club's rating as one line across both leagues", then push.

---

## Part 3: the card

### Task 10: The card's six loose ends (frontend-engineer)

**Carried over from earlier reviews:**

- The same limit on scripts applies: report the size.
- In `tabs.js`, going Back to another club shows the tab before it picks the club, so the club left behind is asked for first. While you are there, pick the club first.

**Files:**

- Modify: `season/fixtures_model.js`, `fixtures.js`, `kpis.js`, `team.js`, `tabs.js`, `season.css`, `data.html:5`, `js_tests/fixtures_model.test.js`, `beara_bones/e2e/test_fixtures_card.py`, `beara_bones/data/tests/test_views.py`

**Interfaces:**

- Produces: `roundName(name: string) -> string` and `scoresAreOld(page, now) -> boolean` in `fixtures_model.js`; the event `overview:back`, sent by `tabs.js` when the browser's Back button returns to the Overview.

- [x] **Step 1: Write the failing script tests.**

```js
test("play-off rounds have short names", () => {
  const names = {
    "Promotion Play-offs - Semi-finals": "Semi-final", "Promotion Play-offs - Semi Final": "Semi-final",
    "Semi-finals": "Semi-final", "Promotion Play-offs - Final": "Final", Finals: "Final", Final: "Final",
    "Relegation Round": "Relegation Round", "Play-offs - Eliminator A": "Eliminator A", "": "",
  }; // prettier-ignore
  for (const [name, short] of Object.entries(names))
    assert.equal(roundName(name), short);
});
```

`scoresAreOld` is true for a page with a game in play or waiting for its result, false when all are played or to come. `alsoComing` includes a game at 21:00 on the matchweek's last day, whose last game is at 15:00, and leaves out one at 00:30 the next day, in the visitor's own time zone.

- [x] **Step 2: Write the failing browser tests.**
  - Under a page with a game in play: "Scores aren't live. This page updates once a night." No such line on a page that is all played. The tile says "Scores update once a night". In `test_views.py`: the page's description has no "live" in it.
  - "Also coming up" reads "…, Tue 12 January, 20:00 (matchweek 5)", and has no time when the status is `TBD`.
  - At 390 pixels a row's day reads "Sat" above "27 Dec", in a column no wider than today's; on a computer nothing changes. The phone dates in `ROWS` are updated on purpose.
  - Under matchweek 18 of 40/2024, "See the play-offs" opens that page and leaves the keyboard on the drop-down. It is at least 44 pixels high on a phone. 39/2024 has none.
  - `test_opening_a_club_moves_the_keyboard_to_its_name`, by keyboard only: from the table, the card and the ratings list, Enter on a club puts focus on the club's heading on the Team tab. The browser's Back (`page.go_back()`: Alt+Left does nothing in the test browser) returns focus to that same club in that same list. A club opened from one of the Team tab's own lists also puts focus on the heading. After the season has been changed, focus isn't forced anywhere. In the Team drop-down, the arrow keys change the club and focus stays on the drop-down.
- [x] **Step 3: See them fail.** Run: `make test-js`, then `E2E=1 uv run pytest beara_bones/e2e/test_fixtures_card.py -q`.
- [x] **Step 4: Build.** `h3.fd-team-name` takes focus with `tabindex="-1"` and no extra scrolling, only when a club is opened from a link. `team.js` remembers the link used; if a redraw has replaced it, the same club's link in the same card is used, and otherwise nothing.
- [x] **Step 5: Try Alt+Left once by hand,** in Chromium with its window showing if this computer allows it. If not, put it on the list of things nobody checked.
- [x] **Step 6: Run** `make test-js`, `TZ=Pacific/Auckland npm run --silent test`, `make test-e2e`, `uv run pytest beara_bones/data -q -n auto`, and **`make lighthouse`: record the scripts' size**. Over the limit: as in Task 6, Step 4.
- [x] **Step 7: Commit** "Tidy the fixtures card's words, dates and keyboard use", then push.

---

## Finishing

### Task 11: Compare our points with the supplier's tables (backend-engineer), only if the trial works

**Carried over from earlier reviews:**

- **Confirmed:** on 27 December 2026 the owner found 47 points for Wigan in the supplier's standings (league 40, season 2019). Build this task.

**Build this only if the owner has said that the supplier's own table gives Wigan 47 points for the Championship 2019/20.** At 59, or with no answer by now, skip it, record a ruling and say so at `/release-check`. It can come later by itself. The owner sends only Wigan's points, never a picture of the test page: such a page can show the key.

**Files:**

- Create: `football/official.py`, `beara_bones/data/management/commands/compare_points.py`, their tests
- Modify: `football/extract.py` (`_attempt`, its one-request function, takes the address's last part, `fixtures` by default), `docs/pipeline.md`

**Interfaces:**

- Produces: `official_points(league: int, season: int, *, http: httpx.Client | None = None) -> tuple[dict[int, int], int | None]`, from one `GET /v3/standings?league=&season=`: points by club id, and how many requests the key has left, if the supplier says. **One try, no repeats.** Several groups are joined; a club in two of them has its highest total. It raises `OutOfRequests` when the supplier says "too many requests", and `ExtractError` for any other failure.
- Produces: `manage.py compare_points [--league N] [--season YYYY] [--current]`.

- [x] **Step 1: Write the failing tests,** with a stand-in for the supplier (`httpx.MockTransport`).
  - It lists each club whose points differ, with both totals, and each club that only one side has.
  - It says first how many requests it will make, never makes more, and waits a second between them.
  - It holds the pipeline's lock, as `football/ingest.py` does, and refuses to start while another football job has it.
  - It stops at once when the supplier says "too many requests"; when the first answer shows fewer requests left than it still needs plus 50; and after three failures in a row. It says why, and what it found so far. One failed season is named, and the rest go on.
  - The key never appears in what it prints or logs, also when a request fails.
  - It writes nothing: no file, no table, no raw pull.
- [x] **Step 2: See them fail, build, run** `uv run pytest tests beara_bones/data -q -n auto`, `make test-site` and `make typecheck`. Our side reads the last `overall` table of each season, one statement per table.
- [x] **Step 3: Write in `docs/pipeline.md`** when to run it (in the morning, never near the nightly update), the command, what a difference means, and what it can't find: a deduction that was given back.
- [x] **Step 4: Commit** "Compare our points with the supplier's tables on request", then push.

---

### Task 12: There and back, the update's speed, and the guides (platform-engineer)

**Carried over from earlier reviews:**

- Bring the scripts' limit in `lighthouserc.cjs` and ADR-0022 down from 100 KB to what the finished build needs, rounded up to a whole kilobyte with about one to spare.
- The release steps, the deployment plan and the stakeholder summary must say what shows at once, before the first update. On phones: three results under Form up to 380 pixels wide, a slightly wider table, and a hint that the projection scrolls. Everywhere: the corrected pace, and a real minus sign in goal difference.
- `decisions.md` exists already: finish it, don't start it.
- `docs/pipeline.md` names the page's data addresses: add `/data/api/elo/club`. Where it describes `league_ladder`, say that at most two leagues can share a rating scale until the page learns about three.
- Small fixes left from Task 7's review (deferred minors 7, 8 and 9 in `decisions.md`): do them here.

**Files:**

- Modify: `docs/pipeline.md`, `docs/deployment.md`, `docs/development.md` if a command was added, `docs/PROJECT_MAP.md`, `beara_bones/data/tests/test_other_commands.py`
- Create: `docs/releases/table-and-ratings/decisions.md`

- [x] **Step 1: Go there and back on one data file** (Review Focus 1). In the scratch folder, unpack `origin/main` with `git archive`. On one DuckDB file and one test database holding the story: publish with the live version, then with this branch, then with the live version, then with this branch again. Expected: every publish succeeds, with 15, 17, 15 and 17 tables. After each, every address in `PATHS` answers 200, with the other version's code as well. Put the output in the task report.
- [ ] **Step 2: Compare the update's speed.** On this computer, **with nothing else running**, from the same real seasons, time the dbt build and publish three times for each version, taking turns. Write down every time, and the seconds that the new models and checks take in dbt's own results. Expected: the middle time of this branch is at most 5% above the live version's. If not, stop and tell the lead. This computer's times swing (19 to 23 seconds for one version, with other work running), and the Pi is about three times slower. So a pass doesn't promise that the Pi stays under 90 seconds: say so at `/release-check`.
- [x] **Step 3: Pin the demo league.** Its last season needs no change to have a champion and three clubs going down. In `test_seeds_two_seasons`: `sorted(last["table_facts"]["letters"].values()) == ["C", "R", "R", "R"]`. If the demo doesn't pass as it is, tell the lead.
- [x] **Step 4: Update the guides.**
  - `docs/pipeline.md`: the five hand-kept lists by their new names, what each column means, and how to add a points deduction: change one line, merge it, and the table is right after that night's update. To see it the same day, press **Refresh pipeline** once the page shows the new version. A change to a finished season's points also needs the same change in `tests/test_lists.py`; the failing check says so. A reason is about a club, in a few plain words, with a source. A list never changes its columns under its old name. The two new warnings, and what to do about each.
  - `docs/deployment.md`, "Rolling seasons over": ask "Have the play-off or relegation places changed?", and look for the two new warnings beside today's two.
  - `docs/deployment.md`: "The correct table and shared ratings (once, after the release that adds them)", from "Releasing and going back" below.
  - `docs/PROJECT_MAP.md`: what the page now shows, and what it still doesn't: Spain's and Italy's tie-breaks, and a new ruling until somebody adds it.
- [x] **Step 5: Run everything on the final version** and read the output: `make coverage`, `make test-site`, `make typecheck`, `make test-js`, `make test-e2e`, `make lighthouse`, `make dbt-checks` in the scratch copy, `uv run pre-commit run --all-files`, and `makemigrations --check` as in `AGENTS.md`. `make test-store` isn't needed: no storage code changes.
- [ ] **Step 6: Write `decisions.md`** with the lead's "Rulings I made" and "Deferred minors", word for word. Commit "Explain the hand-kept lists and how to release the table", push, and ask the owner to run `/release-check`.

---

## Which task proves each criterion

| Criterion | Proved in                                                                                                                                    |
| --------- | -------------------------------------------------------------------------------------------------------------------------------------------- |
| 1, 2      | Task 2, Step 7, on the real seasons, written up in `deductions.md`. Not a test in the repo: it needs 110 real seasons                        |
| 3         | Task 2: Everton, Napoli and Wigan                                                                                                            |
| 4         | Tasks 5 and 6                                                                                                                                |
| 5         | Tasks 2, 5 and 6. "Believable" means between the club's points now and those plus three for each game left                                   |
| 6         | Tasks 3, 4 and 5; Task 3, Step 4 on the real seasons                                                                                         |
| 7         | Task 1, for the first and last season of each row; Task 5 for the key                                                                        |
| 8         | Task 3                                                                                                                                       |
| 9         | Task 2; a league that we don't hold also fails the checks                                                                                    |
| 10        | Task 3 for the data, Task 5 for the page                                                                                                     |
| 11        | Golden files in Tasks 1 to 4; Task 2, Step 7                                                                                                 |
| 12        | Tasks 8 and 9 on the story, also after a reload and from a shared link; Task 7, Step 5 for the real Leeds                                    |
| 13, 14    | Task 7                                                                                                                                       |
| 15        | Task 9                                                                                                                                       |
| 16        | Task 10                                                                                                                                      |
| 17        | Task 6. The real League of Ireland is looked at after the release: Shamrock Rovers' 2026 season shows no pace                                |
| 18        | Tasks 4, 6, 8 and 9 on data from before the release and after an undo, when a finished season's tile still says "Champions"; Task 12, Step 1 |
| 19        | Tasks 5 and 9                                                                                                                                |
| 20        | Tasks 4, 6, 9, 10 and 12                                                                                                                     |
| 21, 22    | The owner, after the release                                                                                                                 |

Not automatic, and said so at `/release-check`: a real phone, a real screen reader, Safari and Firefox, the update's real time on the Pi, and the test with three people.

## Releasing and going back

**Use the steps in [docs/deployment.md](../../deployment.md#the-correct-table-and-shared-ratings-once-after-the-release-that-adds-them), also for the pull request's description.** What follows is the plan they were made from.

One pull request, after `/release-check` and the owner's approval. These steps also go in its description, because an undo takes them out of the guide. At `/release-check` the platform-engineer turns them into the full deployment plan, from [the last release's](../../releases/fixtures-widget/deployment-plan.md): its tables "If step 7 doesn't say 15" and "Which one?" are reused, with 15 changed to 17 and 12 to 15.

**Before merging,** the owner reads the words and sources of the nine lines listed in `deductions.md`.

**The Pi can't go back by itself this time,** because the release has two migrations (recorded database changes). They change no existing table, so going back by hand is safe. **There is no point of no return.**

| #   | Do this                                                                                                                      | You should see                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   | If you don't                                                                                                                                                                                                                                                    |
| --- | ---------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | Merge between 08:00 and 12:00 Spain time, on a day when you can sign in to the Pi                                            | A green tick on the merge, usually within 10 minutes                                                                                                                                                                                                                                                                                                                                                                                                                                             | A red cross: nothing has gone live. Tell Claude                                                                                                                                                                                                                 |
| 2   | Reload `itsbillw.eu/data` every few minutes                                                                                  | At the very bottom, the **Version** code of your merge. **New at once:** the card's six small changes, a pace that counts every game, and a real minus sign in goal difference. On phones also a slightly wider table, three results under Form up to 380 pixels, and "scroll for chances" above the projected finish. **Not yet:** letters, footnotes and notes, the lower points, the new coloured places, "won on the pitch", joined ratings. A finished season's tile still says "Champions" | The old code after an hour: check Telegram. Don't press Refresh yet                                                                                                                                                                                             |
| 3   | Wait 5 minutes. Sign in to the site, press **Refresh pipeline** at the top of that page, and reload when "Running" goes away | A Championship table with "Southampton \*" and a footnote                                                                                                                                                                                                                                                                                                                                                                                                                                        | Go to step 4                                                                                                                                                                                                                                                    |
| 4   | Open `itsbillw.eu/data/how-it-works`, top row of "Recent publishes"                                                          | Published after you pressed the button, **Tables: 17**                                                                                                                                                                                                                                                                                                                                                                                                                                           | Telegram says "Football publish failed": go back. It says "Football pipeline failed": the download didn't work, and going back wouldn't help, so wait 30 minutes and repeat step 3. A new row that says 15: wait 5 minutes and repeat step 3 once, then go back |
| 5   | Open the Championship 2024/25, then Leeds on the Team tab, then reload that page                                             | Leeds with C and P; one unbroken rating line, with "Championship seasons shown" under it, also after the reload                                                                                                                                                                                                                                                                                                                                                                                  | Go back                                                                                                                                                                                                                                                         |
| 6   | Open the Championship 2021/22 (Derby) and 2025/26 (Sheffield Wednesday), and move the slider through the season              | Points below zero in the table, a race that draws below zero, and no empty box on the page                                                                                                                                                                                                                                                                                                                                                                                                       | Go back                                                                                                                                                                                                                                                         |
| 7   | In Dagster, look at that update's time and its warnings                                                                      | Near 82 seconds, and no warning from the two new checks                                                                                                                                                                                                                                                                                                                                                                                                                                          | Over 90: tell Claude, no need to go back. A warning: read which line it names                                                                                                                                                                                   |
| 8   | If Task 11 was built: another morning, run `compare_points` on the Pi, as the guide runs `publish_marts`                     | A list of differences, or none                                                                                                                                                                                                                                                                                                                                                                                                                                                                   | It stops by itself and says why. Nothing on the site changes                                                                                                                                                                                                    |

**Go back at once if** the football page doesn't open, a section below the league table stays empty, or Telegram says "Football publish failed" or "a page of the site failed" with `/data` in it.

**To go back when the page opens:** press **Revert** on the pull request and merge the new one when its checks are green. When the page shows the new version code, press **Refresh pipeline**. Allow 15 to 35 minutes plus the Pi's own time. Until the refresh, the lower points show with no footnote, and the new ratings with the old caption. The two extra tables and the renamed lists stay behind, unused. Nothing anyone saved is lost.

**To go back when the page doesn't open:** follow [part 4 of "When the site is down"](../../deployment.md#4-go-back-to-the-version-before), which is quicker but needs you to sign in to the Pi. Don't start it between 23:30 and 05:00 Spain time.
