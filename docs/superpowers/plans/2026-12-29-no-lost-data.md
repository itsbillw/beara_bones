# No lost data: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Restoring a backup can't lose the live database, and a cut-short football download can't replace a full season.

**Architecture:** Two parts, two pull requests. Part A rewrites the restore guide: load beside the live database, then swap names. Tests run the guide's own commands. Part B adds one pure module, `football/comparison.py`. `football/stages.py`, the one path that every download takes, asks it before anything is loaded. A refusal is an ordinary gate failure, so the site keeps the copy in use, as it does today when a check fails.

**Tech Stack:** Python 3.14, Django, Postgres 17 (16 in the build container), dbt with DuckDB, Soda, MinIO client, plain JavaScript modules, pytest, Playwright. No new packages.

**Spec:** [the design](../specs/2026-12-29-no-lost-data-design.md), approved by the owner on 29 December 2026. Criterion numbers below are its numbers.

**Lane:** high care.

## Global Constraints

- Part A is pull request 1, and goes first. **Push no Part B commit until pull request 1 is merged.** Then restart the branch from `main` under the same name.
- No database change (migration) in either part. No new package. No new setting.
- Test first: see each new test fail for the right reason before writing the code.
- `uv` for everything, from the repo root. Never edit `tests/fixtures/marts/golden/` by hand. Never remove, skip or weaken a test.
- No secrets, personal data or real server paths in the repo. The guide keeps its placeholders `/srv/beara_bones` and `deploy`.
- Plain British English, short sentences. Every step of a guide says what you should see, and what to do if you don't.
- Limits, word for word from the design: refuse if "a game that already had a result isn't in it", "over 5% fewer games. For 380 games, 361 pass and 360 don't", or "over 5% of the games that had a result no longer have one, and that is at least three games".
- Database names: `restored_$DB` and `before_restore_$DB`, where `DB` is the live name. The front of the name differs on purpose: a paste that is cut off must never leave the live name.
- The restore commands read the live name from `.env` themselves. Nobody edits a name by hand, because a server's own names can differ from the guide's.
- Whole suite: `make test`, `make typecheck`, `uv run pre-commit run --all-files`. Local tests need `service postgresql start`.

## Review Focus

Five things that the design doesn't mention and that could catch somebody out. Each has a test in the task named.

1. **A restore step typed twice, or in the wrong order.** Nothing may change, and the answer must say so. (A2)
2. **An old page after a restore.** Browsers keep a page under the number of its publish. A restored database counts from a lower number, so a number comes back and the browser shows its old page. (A2)
3. **Refresh pressed three times in one afternoon, or a run over midnight.** That is one night, not three. (B5)
4. **`make rebuild-football` between two refused nights.** It downloads nothing, so it must not restart the count or say "is updating again". (B5)
5. **Every league refused, a run of one league, or a failed publish.** The message must not say "The other 0 leagues are fine", or call leagues fine when nothing was published. (B5)

## Files

| File                                                                                                | What it is for                                                       | Task   |
| --------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------- | ------ |
| `beara_bones/home/offsite.py`                                                                       | The restore test also looks for "dump complete"                      | A1     |
| `docs/deployment.md`, `beara_bones/home/backup.py` (notes only)                                     | The new restore guide                                                | A2     |
| `tests/test_restore_guide.py` (new)                                                                 | Runs the guide's own commands                                        | A2     |
| `docs/releases/no-lost-data/` (new files)                                                           | Trial results, deployment plans, decisions                           | A3, B8 |
| `football/comparison.py` (new)                                                                      | What a copy holds, and whether to refuse a new one. No files, no web | B1     |
| `football/stages.py`, `football/raw_store.py`                                                       | Ask the comparison; find the copy in use without reading them all    | B2     |
| `football/retention.py`                                                                             | Never delete the fullest copy                                        | B3     |
| `run_football_pipeline.py`, `compare_download.py` (new), `Makefile`, `docs/pipeline.md`             | Accept a real drop, and look first                                   | B4     |
| `beara_bones/data/refusals.py`, `beara_bones/data/run_message.py` (new), `batch_runner.py`          | Which night it is, and the message                                   | B5     |
| `pipeline_status.py`, `_pipeline_activity.html`, `_pipeline_status_chip.html`, `pipeline_status.js` | The Refresh button and the panel                                     | B6     |
| `how_it_works.py` and its two templates                                                             | The public page                                                      | B7     |

---

# Part A: the restore (pull request 1)

### Task A1: The restore test refuses a cut-short backup

**Engineer:** platform-engineer. **Criterion:** 5.

**Files:** Modify `beara_bones/home/offsite.py` (`restore_latest`). Test: `beara_bones/home/tests/test_backups.py`, class `RestoreTestTests`.

**Interfaces:** Produces `DUMP_END = "PostgreSQL database dump complete"` in `home/offsite.py`.

- [ ] **Step 1: Write the failing test.** The cut file is sound gzip, which the existing `test_a_truncated_dump_is_a_restore_failure` doesn't cover.

```python
def test_a_cut_short_dump_in_a_sound_file_is_a_restore_failure(self) -> None:
    whole = self._dump(datetime(2026, 12, 20, 4, 30, tzinfo=UTC))
    text = gzip.decompress(whole.read_bytes())
    end = text.index(b"-- PostgreSQL database dump complete")
    whole.write_bytes(gzip.compress(text[:end]))  # every table and row is there: only the last lines are not
    with self.assertRaisesMessage(OffsiteFailed, "is cut short"):
        self._restore(datetime(2026, 12, 20, 12, 0, tzinfo=UTC))
```

- [ ] **Step 2: See it fail.** Run `uv run pytest beara_bones/home/tests/test_backups.py -k cut_short`. Expected: FAIL, "OffsiteFailed not raised". If the class is skipped because `pg_dump` is older than the server, that isn't a failing test: fix the machine first.
- [ ] **Step 3: Implement.** After the file is unpacked and before the scratch database is emptied, read the last 2,000 bytes of `dump.sql`. Without `DUMP_END` in them, raise `OffsiteFailed(f"{name} is cut short: it doesn't end with '{DUMP_END}'")`.
- [ ] **Step 4: Mend the wrong hint beside it.** The error for a missing scratch database says how to create it, but leaves out the comment that `_empty` insists on. Extend `test_a_missing_scratch_database_is_a_restore_failure_that_says_how_to_create_it` to expect `"beara restore test scratch"` in the message too, see it fail, and give the whole command, as `docs/deployment.md` does under "The scratch database".
- [ ] **Step 5: See all pass.** Run `uv run pytest beara_bones/home/tests/test_backups.py -n auto`. Expected: PASS, nothing skipped.
- [ ] **Step 6: Commit** "Fail the restore test for a cut-short backup", then push.

### Task A2: The restore guide

**Engineer:** platform-engineer. **Criteria:** 1, and the automated half of 3 and 4. **Before step 3,** ask the ux-expert one question: can somebody follow the draft from a phone?

**Files:** Create `tests/test_restore_guide.py`. Modify `docs/deployment.md`, `beara_bones/home/backup.py` (its notes at the top), `docs/PROJECT_MAP.md`.

**Interfaces:** Produces the guide section `## Restore a database backup`, between "When the site is down" and "Alerts", with numbered parts `### Step 1.` to `### Step 10.`, then `### Where am I?`, `### Give up before the swap` and `### After losing the Pi`.

**The commands.** Those marked ✓ were tried on 29 December on throwaway databases with Postgres 16. The builder writes the words around them. `${DB:?…}` makes a command stop and say so if the name isn't set, as after a dropped connection. Every `psql` that prints something has `-P pager=off`, or a long answer opens in a pager that a phone can't easily leave (tried).

| Step | Command                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         |
| ---- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 0    | The block at the start of "When the site is down". Then `DB=$(sed -n 's/^DB_NAME=//p' .env \| tr -d "\"'")`, the same for `DBUSER` from `DB_USER`, and `echo "$DB $DBUSER"` ✓. The first name must be the one that the files in `backups/` begin with. `ls -l backups/`, then `mkdir -m 700 -p ~/restore && cp backups/FILE ~/restore/backup.sql.gz`. After every new sign-in, this block comes first again                                                                                                                                                                                                                                                     |
| 1    | The guide's pause block. `flock -n data/football/.refresh.lock true && echo FREE \|\| echo BUSY` ✓                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              |
| 2    | `bash -c "set -o pipefail; gunzip -c ~/restore/backup.sql.gz \| tail -n 12 \| grep -q 'PostgreSQL database dump complete' && echo WHOLE \|\| echo 'BAD: do not use this file'"` ✓                                                                                                                                                                                                                                                                                                                                                                                                                                                                               |
| 3    | `df -h /var/lib/postgresql` and the live database's size: go on only with three times that size free. The guide's `CREATE DATABASE` line for `restored_$DB`, owned by `$DBUSER`. Then the load, in one block: `rm -f ~/restore/load.log`, then `sudo -v && nohup bash -c "set -o pipefail; gunzip -c ~/restore/backup.sql.gz \| sudo -n -u postgres psql -X -q -o /dev/null -v ON_ERROR_STOP=1 --single-transaction -d restored_${DB:?type the first block again} && echo LOADED \|\| echo 'LOAD FAILED'" > ~/restore/load.log 2>&1 &`, then `tail -f ~/restore/load.log` ✓. Without the `rm`, the `LOADED` of an earlier try can be taken for this one (tried) |
| 4    | `(cd beara_bones && DB_NAME="restored_${DB:?type the first block again}" DJANGO_SETTINGS_MODULE=beara_bones.settings.prod uv run --no-dev python manage.py migrate)`. Then move the publish number past any that a browser has kept: `sudo -u postgres psql -X -At -P pager=off -d "restored_${DB:?type the first block again}" -c "SELECT setval(pg_get_serial_sequence('serving.publish_log', 'id'), extract(epoch FROM now())::bigint)"` ✓                                                                                                                                                                                                                   |
| 5    | One loop over both names that prints the number of tables in `public`, of rows in `auth_user` and of rows in `data_league`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      |
| 6    | The `flock` line again: it must say `FREE`. `sudo systemctl stop beara-web beara-worker beara-dagster.target`, then `systemctl is-active` for the same three                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    |
| 7    | `sudo -u postgres psql -X -q -v ON_ERROR_STOP=1 --single-transaction -c "ALTER DATABASE \"${DB:?type the first block again}\" RENAME TO \"before_restore_$DB\"" -c "ALTER DATABASE \"restored_$DB\" RENAME TO \"$DB\"" && echo SWAPPED \|\| echo 'NOT SWAPPED'` ✓. If it says that others are using the database, one `SELECT … FROM pg_stat_activity` shows who                                                                                                                                                                                                                                                                                                |
| 8    | `sudo systemctl start` for the same three, `make publish-marts`, and only then the football page and the sign-in                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| 9    | Stop the three. Then step 7's command the other way round, ending in `SWAPPED BACK` or `NOT SWAPPED BACK` ✓. Start the three                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    |
| 10   | `rm .deploy-hold`. When happy: `sudo -u postgres dropdb "before_restore_${DB:?type the first block again}"` and `rm -r ~/restore`, because the copy holds personal data                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         |

"Where am I?" lists which of the three names exist, whether the three services run and whether the pause is on, with a table that says what each combination means and where to go. "Give up before the swap" is `sudo -u postgres dropdb --if-exists "restored_${DB:?type the first block again}"`, start the three, `rm .deploy-hold`: it is harmless after the swap, because that name is gone by then.

- [ ] **Step 1: Write the failing tests.** Take the commands out of the guide, as `_blocks` in `tests/test_self_deploy.py` does. Put a stand-in `sudo` first on `PATH` that drops `-u postgres`, `-n` and `-v`, give `psql` the test server through `PG*` variables, and run them in a temporary folder whose `.env` says `DB_NAME="zz_restore_guide"`, so no real database is ever named.

```python
@pytest.mark.parametrize("kind, answer", [
    ("good", "WHOLE"), ("cut", "BAD"), ("damaged", "BAD"), ("missing", "BAD"), ("empty", "BAD"),
    ("half a backup in a sound file", "BAD"),
])
def test_the_check_tells_a_whole_backup_from_a_bad_one(kind, answer, tmp_path): ...
    assert run_step(2, home=tmp_path).stdout.startswith(answer)

def test_the_load_ends_in_one_clear_word(...):       # step 3: "LOADED"; with a dump cut in the middle, "LOAD FAILED"
def test_the_swap_and_the_swap_back_change_the_names(...):  # steps 7 and 9, by asking which marker row each name holds
def test_a_swap_that_fails_leaves_the_live_name(...):       # no restored_ database: "NOT SWAPPED", live still there
def test_a_step_typed_twice_changes_nothing(...):           # 7, 7: second says NOT SWAPPED; 9, 9 the same; give-up after 7 drops nothing
def test_without_the_name_every_database_command_refuses(...): # DB not set: no database is made, renamed or deleted, and
                                                            # the load's log doesn't say LOADED from an earlier try
def test_the_publish_number_never_comes_back(...):          # after step 4's line, the next publish_log id > 1_700_000_000
def test_no_command_in_any_guide_deletes_the_live_database():  # in docs/**/*.md, dropdb and DROP DATABASE only
                                                               # name restored_, before_restore_ or the restore test's own
```

- [ ] **Step 2: See them fail.** Run `uv run pytest tests/test_restore_guide.py`. Expected: FAIL, because the section doesn't exist, and the last one because the old steps delete the live database.
- [ ] **Step 3: Write the guide.** Also cover, from the design: when not to restore; what it costs; which backup to take (names are in UTC); not between 23:30 and 05:00; after `BAD`, the next older backup; the timers are left alone; after losing the Pi there is no live database, so that part has a short list of its own: steps 2, 3 and 4, one rename of `restored_$DB` to `$DB`, and step 8.
- [ ] **Step 4: Remove every other copy of the old steps.** Replace them under "Operations → Backups" by one line and a link. Correct the notes in `beara_bones/home/backup.py`, "Restoring from off-site", and in `docs/PROJECT_MAP.md` the lines on undoing a release that removed things, on what was never rehearsed, and in the table on how well backups are tested. `grep -rn "dropdb" docs beara_bones README.md` may only find the spare names.
- [ ] **Step 5: See them pass.** Run `uv run pytest tests/test_restore_guide.py tests/test_self_deploy.py -n auto`. Expected: PASS.
- [ ] **Step 6: Commit** "Restore a backup beside the live database, then swap", then push.

### Task A3: Try the guide by hand, and plan the release

**Engineer:** platform-engineer, but **not the one who wrote the guide**. **Criteria:** 2, 3, 4.

**Files:** Create `docs/releases/no-lost-data/restore-trial.md`, `docs/releases/no-lost-data/deployment-plan-1-restore.md` (from `docs/templates/deployment-plan.md`) and `docs/releases/no-lost-data/decisions.md`.

- [ ] **Step 1: Set up a private copy** in the scratch folder: a non-root user with `sudo`, a live-like database from `make backup-db` of the made-up demo season, **under another name than the guide's own examples**, the real site (Granian) against it, and a stand-in for `systemctl` that starts and stops it. Use Postgres 17 if the container can fetch it into the scratch folder (conda-forge has it). If not, use 16 and write that down.
- [ ] **Step 2: Follow the guide literally,** as somebody who knows nothing else, and write down each command, its answer and where you hesitated:
  - all ten steps with a good backup; the football page in a browser afterwards, with a screenshot (criterion 3)
  - each of the five bad backups: where the steps stop, and that the live database is untouched, by comparing its row counts before and after (criterion 2)
  - a swap while something is connected for longer than ten seconds, and one with a wrong name (criterion 4)
  - giving up before the swap, and swapping back after it
  - closing the terminal in the middle of the load, and signing in again
- [ ] **Step 3: Mend what went wrong in the guide,** and repeat the part that failed. Run Task A2's tests again.
- [ ] **Step 4: Write the deployment plan.** No live setting changes. The Pi restarts the site, as after every merge. It offers the owner a rehearsal on the Pi of steps 0 to 5 and the give-up block, which leave the live database alone. The way back: revert the pull request, which brings back the steps that delete the live database first, so mend them instead if you can.
- [ ] **Step 5: Save "Rulings I made" and "Deferred minors"** word for word in `decisions.md`. Commit "Record the trial of the restore steps", then push.
- [ ] **Step 6: Run everything on the final version:** `make coverage`, `make typecheck`, `make dbt-checks`, `make test-js`, `uv run pre-commit run --all-files`. Then ask the owner to run `/release-check`.

---

# Part B: the download (pull request 2)

### Task B1: The rule

**Engineer:** backend-engineer. **Criteria:** 7, 8, 9, 16.

**Files:** Create `football/comparison.py`, `tests/test_comparison.py`. Modify `tests/test_dbt_marts.py`.

**Interfaces:** Produces (only the standard library and `football.gates.GateFailure` are imported, because the web service reads the names too, ADR-0020):

```python
TOOL = "comparison"
FEWER_GAMES, RESULTS_MISSING, RESULTS_GONE = "Fewer games than before", "Games with a result are missing", "Results have gone"
EMPTY, UNREADABLE, UNDER_ACCEPTED = "An empty answer", "Our copy couldn't be read", "Fewer than you accepted"

@dataclass(frozen=True)
class Contents:
    games: frozenset[int]
    results: frozenset[int]    # the games with a result, as int_matches calls a game "played"

@dataclass(frozen=True)
class Accept:
    games: int
    results: int | None = None

def contents(pages: list[dict[str, Any]]) -> Contents
def refuse(new: Contents, ours: Contents | None, accept: Accept | None = None) -> GateFailure | None
def unreadable(new: Contents, why: str, accept: Accept | None = None) -> GateFailure | None
def missing_by_club(new: list[dict[str, Any]], ours: list[dict[str, Any]]) -> list[tuple[str, int, int]]  # club, missing, of
```

One refusal is one `GateFailure`: the first name that fits, in the order `EMPTY`, `FEWER_GAMES`, `RESULTS_MISSING`, `RESULTS_GONE`. Its `detail` is whole sentences, which the message, the button and the panel show unchanged:

| Case                    | `detail`                                                                                                                                                  |
| ----------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 12 games instead of 380 | `The new download has 12 games, and ours has 380. 158 games with a result are missing.` ("1 game with a result is missing."; no second sentence for none) |
| Results gone            | `The new download has 80 games with a result, and ours has 160.`                                                                                          |
| Empty                   | `The new download is empty, and ours has 380 games.`                                                                                                      |
| Unreadable              | `Our copy couldn't be read (<why>). The new download has 380 games, 160 of them with a result.`                                                           |
| Under what was accepted | `The new download has 160 games, and you accepted no fewer than 171.` The same for results                                                                |
| Results not named       | `The new download has 80 games with a result, and ours has 160. To accept that, add ACCEPT_RESULTS=80.`                                                   |

With `accept`: at least `accept.games` games must come. If the download has fewer games with a result than ours, or ours can't be read, `accept.results` must be given and met. An empty answer is refused whatever is accepted. With `ours` None or without games, only `accept` counts.

- [ ] **Step 1: Write the failing tests** in `tests/test_comparison.py`. `_copy(games, results)` makes `Contents` with games 1 to n, the first `results` of them with a result.

```python
@pytest.mark.parametrize(
    "new, ours, refused_for",
    [
        (_copy(361, 0), _copy(380, 0), None),  # exactly 5% fewer
        (_copy(360, 0), _copy(380, 0), FEWER_GAMES),
        (_copy(12, 3), _copy(380, 161), FEWER_GAMES),
        (_without(_copy(380, 160), 1), _copy(380, 160), RESULTS_MISSING),  # one game with a result
        (_without(_copy(380, 160), 380), _copy(380, 160), None),  # one unplayed game
        (_copy(380, 0), _copy(380, 380), RESULTS_GONE),
        (_copy(380, 361), _copy(380, 380), None),  # 19 results: exactly 5%
        (_copy(380, 360), _copy(380, 380), RESULTS_GONE),
        (_copy(380, 9), _copy(380, 10), None),  # one of ten: over 5%, but under three
        (_copy(380, 7), _copy(380, 10), RESULTS_GONE),  # three of ten
        (_copy(0, 0), _copy(380, 160), EMPTY),
        (_copy(0, 0), _copy(0, 0), None),
        (_copy(0, 0), None, None),
        (_copy(12, 3), None, None),
    ],
)
def test_what_is_refused(new, ours, refused_for): ...


def test_the_sentences_name_both_numbers(): ...  # every row of the table above, whole string
def test_accepting_needs_at_least_the_numbers_named(): ...  # 171 of 171 passes, 170 not; results 80 and 79; results not named; empty; unreadable
def test_a_game_twice_or_without_a_number_counts_once_or_not_at_all(): ...
def test_missing_by_club_tells_a_club_that_left_from_a_cut_short_answer(): ...
```

- [ ] **Step 2: Write the failing agreement test** in `tests/test_dbt_marts.py` (criterion 16). Build marts from one page with a game for every status in `('1H','HT','2H','ET','BT','P','SUSP','INT','LIVE','CANC','ABD','FT','AET','PEN','AWD','WO','NS','TBD','PST','', None)`, each with both goals, one goal and none. Expected: the ids with `state = 'played'` in `main.int_matches` equal `comparison.contents([page]).results`. The page skips Soda, so the odd combinations reach the table.
- [ ] **Step 3: See them fail** (`ModuleNotFoundError: football.comparison`), implement, and see them pass: `uv run pytest tests/test_comparison.py tests/test_dbt_marts.py -n auto`. Compare whole numbers (`missing * 100 > 5 * total`), never fractions.
- [ ] **Step 4: Commit** "Work out when a new download has lost games or results".

### Task B2: Refuse it in the one path

**Engineer:** backend-engineer. **Criteria:** 6, 10, 15.

**Files:** Modify `football/stages.py`, `football/raw_store.py`. Create `docs/adr/0031-a-shrunken-download-is-refused.md` (and its line in `docs/adr/README.md`), `beara_bones/data/tests/test_refused_download.py`. Test: `tests/test_stages.py`, `tests/test_raw_store.py`.

**Interfaces:**

- Consumes: `contents`, `refuse`, `unreadable`, `Accept` from B1.
- Produces: `run_league_season(…, accept: Accept | None = None)` and `run_or_raise(…, accept: Accept | None = None)`. `write_outcome(…, results: int | None = None)`, which adds `"results"` to the outcome file when given. `latest_passed_pull` keeps its signature.

- [ ] **Step 1: Write the failing test of the whole path** in `test_refused_download.py`: the real command, the real loading, dbt, Soda and publish. Only the supplier (`httpx.MockTransport`), the file store (`tests.fakes.FakeMinio`), Telegram and Uptime Kuma are stand-ins. Two leagues, 39 and 140, each with 380 games, 161 of them with a result.

```python
def test_twelve_games_do_not_replace_380(self) -> None:
    self.download({39: self.full(39), 140: self.full(140)})
    changed = self.full(140, one_more_result=True)
    with self.assertRaisesMessage(CommandError, "1 league-season(s) failed"):
        self.download({39: self.full(39)[:12], 140: changed})
    self.assertEqual(self.served(39), (380, 161))  # games and results that the site reads
    self.assertEqual(self.served(140), (380, 162))  # the other league went on
    self.assertEqual(self.copy_in_use(39), self.first_pull)
    self.assertEqual(self.newest_outcome(39)["status"], "failed")


def test_a_download_after_the_data_file_is_lost(
    self,
) -> None: ...  # delete the DuckDB file: 12 games still refused, 380 load
```

- [ ] **Step 2: Write the failing unit tests** in `tests/test_stages.py` with `Chain` and `Harness`:
  - `test_a_shrunken_download_is_refused_before_it_is_loaded`: no `dlt`, `dbt` or `soda` call; outcome `failed`; `result.rows` is the number of games that came; `result.timings` has `pull`
  - `test_an_empty_answer_is_refused_only_when_our_copy_has_games`: refused after a full copy; still `empty` with no copy, and with a passed copy of no games
  - `test_a_copy_that_cannot_be_read_refuses_the_download_and_says_why`: a page deleted from the store; accepted with both numbers named
  - `test_a_rebuild_is_never_compared`: `Source.RAW` loads the newest accepted copy, although an older one is fuller
  - `test_check_only_says_what_would_be_refused_and_writes_nothing`
  - `test_a_first_download_needs_no_copy`
  - `test_the_outcome_counts_the_games_with_a_result`

  In `tests/test_raw_store.py`: `test_the_copy_in_use_is_found_without_reading_every_old_one`, with 90 copies of which the newest two failed, reads three outcome files at most.

- [ ] **Step 3: See them fail.** `uv run pytest tests/test_stages.py tests/test_raw_store.py beara_bones/data/tests/test_refused_download.py -n auto`.
- [ ] **Step 4: Implement.** Compare straight after the download, for `Source.API` only, before the "no fixtures" branch and before `load_pull`. A refusal takes the path of any other failure: `write_outcome(status="failed")`, a warning in the log, returned in `failures`. Its time counts as `pull`. Catch every error while finding or reading our copy, and pass its text to `unreadable`. `latest_passed_pull` lists the keys once, then reads outcomes from the newest until one says `passed`.
- [ ] **Step 5: Write ADR-0031.** The decision and its limits; why the comparison comes first and reads the file store, not DuckDB; why "a game with a result" is written a second time in Python although football facts are dbt models (ADR-0006), and which test holds the two together; that accepting is by hand, with numbers; that only the 90-day clean-up deletes (ADR-0003); what isn't covered, from the design.
- [ ] **Step 6: See them pass,** with `tests/test_real_store.py`'s target too, as storage code changed: `make test-store` (needs Docker; if it can't run here, write "not checked" in `decisions.md` and say so to the owner). Commit "Refuse a download that has lost games or results".

### Task B3: Keep the fullest copy for ever

**Engineer:** data-engineer. **Criterion:** 14.

**Files:** Modify `football/retention.py`, `beara_bones/data/management/commands/prune_raw.py` (its texts), `docs/pipeline.md` ("How long pulls are kept"), `docs/deployment.md` ("Retention"), `.env.example` (the comment). Test: `tests/test_retention.py`.

**Interfaces:**

- Consumes: `"results"` in the outcome file (B2), `contents` (B1).
- Produces: `plan_prune(pulls, today, retention_days, *, fullness: Callable[[PullInfo], tuple[int, int] | None]) -> list[PullInfo]`. `fullness` gives (games with a result, games), or None if the copy can't be read.

- [ ] **Step 1: Write the failing tests.** `_info` gains `size=(results, games)`.

```python
def test_the_fullest_accepted_copy_is_kept_however_old(): ...  # old (160, 380), newest (3, 12): nothing deleted
def test_results_count_before_games_and_newest_wins_a_tie(): ...  # (160, 380) beats (150, 384); two equal: the older goes
def test_a_later_fuller_copy_replaces_the_old_fullest(): ...  # both past the limit: only the smaller goes
def test_a_copy_that_cannot_be_counted_is_kept(): ...  # its fullness is None; and if the newest is None, all accepted ones stay
def test_only_copies_that_might_go_are_counted(): ...  # 90 copies inside the limit: fullness is asked for 0 of them
def test_old_outcomes_without_a_results_count_are_counted_from_their_pages(): ...  # through prune_raw
```

- [ ] **Step 2: See them fail.** `uv run pytest tests/test_retention.py`.
- [ ] **Step 3: Implement.** For each league and season with an accepted copy past the limit, count those copies and the newest accepted one. Keep the newest, and the largest by (results, games, time). The rest go. Copies inside the limit needn't be counted: they stay anyway, and are compared when they reach it. Counting reads the outcome file, and the pages only if that lacks `"results"`. Existing tests pass a `fullness` that gives every copy the same size, and must still hold.
- [ ] **Step 4: See them pass,** correct every sentence that says only the newest is kept, and commit "Never delete the fullest copy of a season".

### Task B4: Accept a real drop, after looking first

**Engineer:** backend-engineer. **Criterion:** 13.

**Files:** Modify `beara_bones/data/management/commands/run_football_pipeline.py`, `beara_bones/data/batch_runner.py`, `Makefile`, `docs/pipeline.md`. Create `beara_bones/data/management/commands/compare_download.py`. Test: `beara_bones/data/tests/test_run_command.py`, `beara_bones/data/tests/test_compare_download.py` (new), `tests/test_makefile.py`.

**Interfaces:**

- Consumes: `run_or_raise(…, accept=…)` (B2), `Accept`, `missing_by_club` (B1).
- Produces: `BatchRunner.accept: Accept | None = None`, passed to every stage call. Options `--accept-games N` and `--accept-results N`. `make compare-download LEAGUE=357 SEASON=2026`. The guide section `## When a download is refused` in `docs/pipeline.md`.

- [ ] **Step 1: Write the failing tests.**
  - `test_accepting_needs_one_league_and_one_season`: `CommandError` "To accept a smaller download, type both the league and the season: make pipeline LEAGUE=357 SEASON=2026 ACCEPT_GAMES=171" without `--league`, without `--season`, with two of either, or with `--all-seasons`. The supplier is never asked
  - `test_accepting_does_not_mix_with_other_kinds_of_run`: refused with `--from-storage`, `--check-only` and `--scheduled`; `--accept-results` alone; 0 or a negative number
  - `test_the_numbers_reach_the_stage`: `run_or_raise` is called with `accept=Accept(171, 80)`
  - `test_an_accepted_download_still_passes_the_other_checks`: in `tests/test_stages.py`, a duplicate game in an accepted download fails
  - in `test_makefile.py`, through `make -n`: `pipeline` alone keeps `--league 39`; `pipeline ACCEPT_GAMES=171` has no `--league`, so the command refuses; all four values arrive
  - `compare_download`: names our copy and the refused one with their dates, games and results; lists each club as `Dundalk: 36 of 36 missing`; ends with the exact `make pipeline … ACCEPT_GAMES=… ACCEPT_RESULTS=…` line, or for an empty answer "An empty answer can't be accepted."; says "Nothing was refused: our copy is the newest download." when that is so; asks the supplier nothing and writes nothing
- [ ] **Step 2: See them fail,** implement, and see them pass: `uv run pytest beara_bones/data/tests/test_run_command.py beara_bones/data/tests/test_compare_download.py tests/test_makefile.py tests/test_stages.py -n auto`.
- [ ] **Step 3: Write "When a download is refused"** in `docs/pipeline.md`, for somebody who comes from the message on a phone: what happened and that visitors see nothing of it; wait up to three nights; sign in ([the block at the start](../../deployment.md#start-here)); look first; one club missing everywhere suggests that it left, games missing from every club suggest a cut-short answer; accept, or don't; a past season isn't tried again by itself, so download it again; an empty answer can't be accepted, so after three nights ask Claude; after accepting by mistake, download again, and if that is still short, stop and ask Claude, because the full copy is kept. Add both commands to the table under "Commands".
- [ ] **Step 4: Commit** "Accept a smaller download by naming its size".

### Task B5: The message

**Engineer:** backend-engineer. **Criterion:** 11.

**Files:** Create `beara_bones/data/refusals.py`, `beara_bones/data/run_message.py`. Modify `beara_bones/data/batch_runner.py`, `beara_bones/data/management/commands/run_football_pipeline.py`. Test: `beara_bones/data/tests/test_run_message.py` (new), `beara_bones/data/tests/test_batch_runner.py`.

**Interfaces:**

- Consumes: `comparison.TOOL`, `comparison.EMPTY`; `PipelineRun.failures`, `.pull_id`, `.started_at`.
- Produces:

```python
# refusals.py
def reason(run: PipelineRun) -> str            # the comparison's sentences, or "" if it didn't refuse this run
def nights_refused(league: int, season: int, pull_id: str) -> int
# run_message.py
GUIDE = "https://github.com/itsbillw/beara_bones/blob/main/docs/pipeline.md#when-a-download-is-refused"
def refused_message(refused: list[Refused], *, others: int, fine: bool, nightly: bool) -> str
def over_message(pairs: list[Pair]) -> str     # "Premier League 2026/27 is updating again." one line each
```

`Refused` holds the league and season, the check, the sentences and the night. `BatchRunner` gains `nightly: bool = False`, which `--scheduled` sets.

**Counting nights.** Take this season's refused runs whose `pull_id` is later than that of the last successful run before `pull_id`, and up to `pull_id` itself. Pull ids of one season sort by time. Count the different nights among their start times, where a night runs from noon to noon in Spain. A rebuild reuses an old `pull_id`, so it changes nothing.

**The words.** One season, first night, is the design's text exactly:

```text
Premier League 2026/27 wasn't updated. The other 6 leagues are fine.

The new download has 12 games, and ours has 380. 158 games with a result are missing. The site still shows ours.

Nothing to do tonight: it tries again tomorrow. If a club has really left the league, or this goes on for three nights: <GUIDE>
```

| Case                  | The last paragraph                                                                                                                                                               |
| --------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Second night          | `This is the second night. It tries again tomorrow. If a club has really left the league, or it goes on tomorrow: <GUIDE>`                                                       |
| Third night and later | `This is night 3. Please look at what is missing: <GUIDE>`                                                                                                                       |
| Not the nightly run   | `Nothing to do: tonight's update tries again. If a club has really left the league: <GUIDE>`                                                                                     |
| A past season         | `It isn't tried again by itself. What to do: <GUIDE>`                                                                                                                            |
| An empty answer       | `Nothing to do tonight: it tries again tomorrow. An empty answer can't be accepted. After three nights, ask Claude.` From the third night: `This is night 3. Please ask Claude.` |

- [ ] **Step 1: Write the failing tests.** Whole texts, not parts of them:
  - every row above, and the League of Ireland's label (`2026`, not `2026/27`)
  - `others`: "The other league is fine." for one, nothing for none, "The other 101 seasons are fine." when the run has several seasons of a league, nothing if anything else failed or the publish failed (Review Focus 5)
  - several refused: one message, a paragraph for each, at most five and then "And 3 more.", the web address once, and under Telegram's 4,096 characters
  - a refusal and another failure in one run: one message, with today's `alert_text` for the other failure after it, unchanged
  - `test_three_refreshes_in_one_afternoon_are_one_night`, `test_a_run_over_midnight_is_one_night` (Review Focus 3)
  - `test_a_rebuild_between_two_nights_changes_nothing` (Review Focus 4)
  - `test_it_says_once_when_it_is_over`: refused, refused, loaded, loaded gives three messages, and the last is `over_message`
  - `test_the_message_links_to_a_section_that_exists`, as in `tests/test_self_deploy.py`
  - a refused nightly run still ends in `CommandError`, so Uptime Kuma gets `down`; the same through Dagster in `beara_bones/orchestration/tests/test_recording.py`
- [ ] **Step 2: See them fail,** implement, and see them pass: `uv run pytest beara_bones/data/tests/test_run_message.py beara_bones/data/tests/test_batch_runner.py beara_bones/data/tests/test_run_command.py beara_bones/orchestration -n auto`. `finish()` sends at most one message about failures and one that something is over. A check-only run sends none.
- [ ] **Step 3: Commit** "Say what was refused, which night it is and when it is over".

### Task B6: The Refresh button and the panel

**Engineer:** frontend-engineer. **Criterion:** 12.

**Files:** Modify `beara_bones/data/pipeline_status.py`, `beara_bones/data/templates/data/_pipeline_activity.html`, `beara_bones/data/templates/data/_pipeline_status_chip.html`, `beara_bones/data/static/data/js/pipeline_status.js`. Test: `beara_bones/data/tests/test_pipeline_status.py`, `beara_bones/e2e/test_refresh_button.py` (new).

**Interfaces:**

- Consumes: `refusals.reason` (B5).
- Produces in the status: `"last_batch"`: None while a run goes on or before any run, else `{"id": str, "outcome": "success" | "partial" | "failed", "refused": [{"league_name", "season_label", "reason"}]}` for the newest batch. Each run in `"recent_runs"` gains `"refused"`: the reason or "". The refused runs of the last batch come first, then the newest others, five in all or as many as were refused. `"batch_outcome"` goes, with the template branches that could never show.

| Refused | The passing notice, which stays until it is closed                                                                   | The small label by the button |
| ------- | -------------------------------------------------------------------------------------------------------------------- | ----------------------------- |
| One     | `Premier League 2026/27 wasn't updated. The new download has 12 games, and ours has 380.` and the rest of the reason | `1 league not updated`        |
| Several | `3 leagues weren't updated. Pipeline activity says why.`                                                             | `3 leagues not updated`       |

- [ ] **Step 1: Write the failing tests.** In `test_pipeline_status.py`: the shape of `last_batch` for each outcome; None while running; the order of `recent_runs` with one refused among seven; an interrupted run; runs without a batch id. In the browser: signed in as staff, press "Refresh pipeline", with the start replaced by one that writes the finished runs:
  - a refused league: notice, label, and the panel's first line with the reason under "Not updated"
  - a refresh that is still running at the first look, and one that is over before it (the page asks every 2.5 seconds)
  - a refresh without trouble still says "Pipeline refresh complete. Dashboard updated."
  - after a refusal, the page reloads the tables of the leagues that did update
  - a league called `<b>x</b> & y` shows as those letters in the label, the notice and the panel
  - the reason can be reached by keyboard, and the page has no accessibility faults (as in `test_accessibility.py`)
- [ ] **Step 2: See them fail,** implement, and see them pass: `uv run pytest beara_bones/data/tests/test_pipeline_status.py -n auto`, `make test-e2e`, `make test-js`. The script now tells a new run by `last_batch.id`, not by the first of `recent_runs`, whose order has changed. Put new text in with `textContent`.
- [ ] **Step 3: Look at it yourself** at 375 and 1,280 pixels wide, light and dark, and keep the screenshots for `/release-check`.
- [ ] **Step 4: Commit** "Show what a refresh refused, and why".

### Task B7: The public page

**Engineer:** frontend-engineer.

**Files:** Modify `beara_bones/data/how_it_works.py`, `beara_bones/data/templates/data/how_it_works.html`. Test: `beara_bones/data/tests/test_how_it_works.py`.

- [ ] **Step 1: Write the failing tests.** A refused run is "Blocked" and names `Fewer games than before`, without a tool in front; soda and dbt keep theirs. The thirty-day line says `1 blocked by the comparison with our copy`. The number of games that came is shown. Neither the reason nor any error text is on the page (ADR-0016). A new step "Compare" stands between "Keep" and "Load", tool "Python", ADR-0031, with the words: `The pull is compared with the copy in use. One that has clearly lost games or results stops here.`
- [ ] **Step 2: See them fail,** implement, and see them pass: `uv run pytest beara_bones/data/tests/test_how_it_works.py -n auto`, and the browser tests of the page.
- [ ] **Step 3: Commit** "Name the comparison on the public page".

### Task B8: Documents, release plan and the last run

**Engineer:** platform-engineer.

**Files:** Modify `docs/pipeline.md` ("What happens in a run", "When something fails", "When there is nothing to load"), `docs/deployment.md` ("Alerts"), `docs/PROJECT_MAP.md` (the cut-short answer is no longer accepted). Create `docs/releases/no-lost-data/deployment-plan-2-download.md`. Extend `docs/releases/no-lost-data/decisions.md`.

- [ ] **Step 1: Correct the documents.** `grep -rn "nothing to load\|isn't checked, loaded or alerted\|cut-short" docs` must find nothing untrue.
- [ ] **Step 2: Write the deployment plan.** No setting has to change for the release. After it: the next nightly run, or one press of Refresh, ends without a refusal; if a league is refused that first time, look first. The way back, in this order: set `FOOTBALL_RAW_RETENTION_DAYS=3650` in the Pi's `.env`, restart the worker and Dagster, then revert the pull request. Without the first step, the old clean-up could delete copies that the new rule kept.
- [ ] **Step 3: Try the way back on a private copy:** the old code's `make prune-raw DRY_RUN=1` with that setting lists nothing. Save the answer in the plan.
- [ ] **Step 4: Run everything on the final version:** `make coverage`, `make test-site`, `make typecheck`, `make dbt-checks`, `make test-js`, `make test-e2e`, `uv run pre-commit run --all-files`. Write the counts down.
- [ ] **Step 5: Save rulings and deferred minors,** commit "Plan the release of the download rule", push, and ask the owner to run `/release-check`.

---

## Where each criterion is proved

| Criterion | Task        | Criterion | Task   |
| --------- | ----------- | --------- | ------ |
| 1         | A2          | 9         | B1     |
| 2         | A3, by hand | 10        | B2     |
| 3         | A3, and A2  | 11        | B5     |
| 4         | A3, and A2  | 12        | B6     |
| 5         | A1          | 13        | B1, B4 |
| 6         | B2          | 14        | B3     |
| 7         | B1          | 15        | B2     |
| 8         | B1          | 16        | B1     |

## Small things that the design doesn't spell out

These are the plan's proposals. Approving the plan approves them.

1. **Looking first is a small new command,** `make compare-download`. The design only says that the guide has such a step.
2. **A copy that can't be read can be got past** by naming both numbers. Otherwise that league would stand still for ever.
3. **Accepting needs `ACCEPT_RESULTS` whenever there are fewer results than before,** also when a club has left in mid-season. The look-first command prints the whole line to type.
4. **The restore moves the publish number up,** so that no browser shows an old page afterwards.
5. **The restore test's hint is corrected** where it leaves out half of what it asks for.
6. **The restore commands fill in the database's name themselves,** because a server's own name can differ from the guide's.
