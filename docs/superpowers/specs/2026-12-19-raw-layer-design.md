# Project C: an immutable raw layer, loaded by dlt, flattened by dbt

_Design, 19 December 2026. Cut from `main` at `b5b4f76` (after PR #56). Background: `docs/reviews/2026-12-18-repo-review.md`, sections 3.7, 5.2, 5.3 and 9, and Project A's design (`2026-12-19-pipeline-gates-design.md`), whose stage function this project rebuilds._

## Intent

Project A made Soda and dbt real gates. But the data they check still comes from Python. `football/transform.py` flattens the API response into rows. Those rows are copied into a scratch DuckDB table so the gates can see them, and the same Python rows are then loaded into the site. The raw response is one file per league-season, overwritten on every good run, and its pages are merged before saving. So you can't answer "what did the API say last Tuesday?".

Project C makes the first half of the drawn pipeline true:

```
API-Football ──▶ extractor ──▶ RAW pulls in S3 (immutable: exact pages + manifest)
                                   │
                                   ▼
                       dlt ──▶ DuckDB warehouse (every pull, every league and season)
                                   │
                                   ▼
                       dbt staging (the flattening, in SQL) ──▶ Soda + dbt tests ──✗──▶ stop, alert
                                   │ ✓
                                   ▼
                       the site's database (rows read from dbt staging)
```

Every stage does real work as soon as it ships. Nothing is built that nothing reads.

The audience is everyone: a README reader sees named, current tools in the right places; a data engineer sees byte-exact raw data, a manifest, retries and SQL flattening with tests; a site visitor sees no change at all.

## Goals

1. **A hand-built extractor** fetches one league-season from API-Football with `httpx`. It follows pagination, retries transient failures with backoff, honours rate limits and treats API-Football's in-body errors as failures.
2. **Immutable raw pulls.** Each pull is written once to its own prefix in S3: every page exactly as the API sent it, plus a manifest. Nothing in a pull is ever overwritten.
3. **dlt loads raw pulls into a persistent DuckDB warehouse** that holds every pull it has loaded, for every league and season, with load metadata.
4. **dbt staging does the flattening.** `stg_fixtures` turns the dlt tables into the flat fixtures shape (today's `fixtures_table.COLUMNS`). `football/transform.py`'s flattening is deleted.
5. **The gates check, and the site loads, exactly the rows of the pull under test**, read from dbt staging.
6. **Retention:** keep every pull for 90 days, plus, for ever, the last passed pull of each finished season, plus the last passed pull of every league-season whatever its age.
7. **Existing history survives:** the current raw files are imported once as the first pulls.
8. **The site doesn't change.** The new chain produces the same rows as the old one, and this is proven on the Pi before any load.

## Non-goals (later projects)

- dbt marts with the football logic, and the site reading marts (D). In C the site still loads the flat `Fixture` rows through `load_fixtures`, just from a new source.
- Dagster, schedules, a heartbeat, or deploy on merge (E). Retention runs from the existing commands, not a scheduler.
- A uv workspace split. dlt resolves next to Soda's pins on Python 3.14 (checked: dlt 1.33.0, duckdb 1.5.6, requests 2.33.1).
- DuckLake or Iceberg. A DuckDB file on the Pi's disk is the warehouse.
- Loading every retained pull into the warehouse in one go (a history backfill command). Ordinary runs and the rebuild fill it.
- The "How this works" page (F), though the manifest and outcome files are written with it in mind.

## Anti-goals: these would make C a failure even if it "works"

- **The site changes** because the SQL flattening differs from the Python one: a timezone shift, a dropped row, a null that used to be a value.
- **A failed or check-only pull becomes "the latest good data"**, for a rebuild or for the site.
- **Any object in a pull is modified after it is written.** "Immutable" must be literally true.
- **Retention deletes the only good copy** of a league-season.
- **An API error comes back as a successful empty pull.** API-Football returns HTTP 200 with an `errors` object for things like quota and plan problems.
- The API key, or any secret, lands in a manifest or a log.
- The warehouse becomes something that must be backed up: it's derived and can always be rebuilt from raw.

## Approaches considered

1. **dbt staging reads dlt's tables, and the gates and the site use it (chosen by the user).** One flattening, in SQL, and every stage is load-bearing from day one. C and D overlap a little: staging moves into C.
2. **dlt fills the warehouse, but the gates and the site keep the Python flattening until D.** Smaller, but the warehouse would be built and never read, which is the problem the review called out.
3. **dlt fetches from the API itself**, with its REST source, replacing the hand-built extractor. Ruled out: the user chose both a hand-built extractor and dlt (review, question 3).

## The design

### 1. Raw layout

```
s3://football/raw/api_football/fixtures/league=39/season=2025/pulled_at=20261219T060000Z/
    page-001.json        ← the response body, byte for byte
    page-002.json
    _manifest.json       ← written after the last page
    _outcome.json        ← written once, when the gates decide (absent for check-only and unfinished pulls)
```

- **Pull id:** the prefix after `fixtures/`, for example `league=39/season=2025/pulled_at=20261219T060000Z`. Every command that writes or deletes pulls takes `PipelineLock`, including `ingest_football`, `make ingest` and retention (today the ingest commands don't), so only one writer exists at a time. Second resolution is enough. If a prefix already exists, the extractor fails rather than write into it.
- **Immutability is enforced by the code, not the store (my call).** Garage has no S3 Object Lock, and the code writes each key once and never rewrites it. Only retention deletes, and only whole pulls. Separate credentials for writing and deleting are out of scope.
- **Write order:** pages, then the manifest. A pull without a manifest is incomplete: readers ignore it, and retention treats it like a failed pull.
- **`_manifest.json`** (format version 1):
  - `pull_id`, `run_id` (the `PipelineRun` id when there is one, else a UUID), `league`, `season`
  - `endpoint` (`/v3/fixtures`) and request `params`, with no headers and no key
  - `started_at`, `finished_at` (UTC, ISO 8601)
  - `pages`: for each page, its number, key, HTTP status, byte length, SHA-256, `results` count, the attempt count, and when it was received
  - `quota`: the rate-limit headers from the last response, if present (for example `x-ratelimit-requests-remaining` and `x-ratelimit-requests-limit`)
  - `extractor_version`, and `legacy_import: true|false` (see 6)
- **`_outcome.json`:** `{"status": "passed" | "failed", "decided_at", "run_id", "rows", "failures": [...]}`. Written once by the stage function, after the gates. It isn't part of the pull's data, so writing it doesn't break immutability. Nothing ever rewrites it.
- **"The latest good pull"** for a league-season is the newest pull whose `_outcome.json` says `passed`. It's found by listing the prefix. There is no "latest" key to overwrite.
- `raw/_pending/` goes. The outcome file does its job.

### 2. The extractor

A new module (`football/extract.py`; the name is the builder's call) replaces `RapidAPIIngest`, `ManualUploadIngest`, `get_ingest_adapter`, `fetch_raw` and `put_raw`.

```python
def pull_fixtures(league: int, season: int, *, run_id: str, client, bucket: str) -> Pull: ...
```

- **HTTP:** one `httpx.Client` per pull. Base URL and host header as today (`api-football-v1.p.rapidapi.com`), key from `RAPIDAPI_KEY`. No key means a clear error before any request.
- **Timeouts:** 10 s connect, 30 s read.
- **Retries:** on connection errors, timeouts, HTTP 429 and 5xx. Exponential backoff with jitter, starting at 1 s, at most 5 attempts per page. Honour `Retry-After` on 429, capped at 60 s. Any other 4xx fails at once. Whether to use `tenacity` or a small loop is the builder's call.
- **In-body errors:** if a page's JSON has a non-empty `errors` (a list or an object), the pull fails with that text. Retry it only if it says the rate limit was hit.
- **Pagination:** read `paging.total` from page 1, fetch pages 2..total, and check each page's `paging.current`. A mismatch fails the pull.
- **Bytes:** each page is written exactly as received (`response.content`), before any parsing beyond the checks above.
- **Quota:** log a WARNING when the remaining-requests header is under 10% of the limit.
- **Failure:** if any page fails, the extractor writes no manifest and raises. The pages already written stay as an incomplete pull, for diagnosis, and retention removes them.
- **Logging:** never log the request headers.
- Returns a `Pull` (pull id, manifest, and the pages' parsed JSON, so the caller doesn't read them back).

### 3. The warehouse and dlt

- **File:** `FOOTBALL_DUCKDB_PATH` (default `data/football/football.duckdb`, as now). It now persists between runs and holds every loaded pull. It's derived data: deleting it loses nothing, because a rebuild reloads it from raw (see 7).
- **dlt pipeline:** name `api_football`, destination DuckDB at that file, dataset `raw_api_football`. Pipeline state lives under `data/football/dlt/`. Telemetry is off.
- **What dlt reads:** the pull's pages, **read back from S3** through the existing client, so the warehouse always comes from the stored raw data. The same code path serves a fresh API pull and a rebuild.
- **Resource:** `fixtures`, one record per item in each page's `response`, with `_pull_id`, `_league`, `_season` and `_page` added. `write_disposition="append"`. dlt adds `_dlt_load_id`. Nested objects become columns (`fixture__id`, `teams__home__name`, `score__halftime__home` and so on). Any lists become child tables, which staging can ignore.
- **The columns staging reads are declared on the resource, as text (my call).** These are the 20 source fields behind `COLUMNS`. Declaring them matters for two reasons. First, dlt creates a column only once it sees a non-null value, so a season with no referee or no goals yet would otherwise be missing columns. Second, dlt's ISO-timestamp detection would otherwise convert `fixture.date` before dbt sees it. Landing them as text keeps the raw value as the API sent it. dbt does all the typing with `try_cast`, so a malformed value becomes null, exactly as `_to_int` and `_to_utc_datetime` do today. That is what keeps parity.
- **Idempotent per pull:** if `_pull_id` is already in the table, skip the load. A rebuild reloading a pull must not duplicate it.
- **Schema contract (my call):** new columns may appear (`evolve`, logged). For the other, undeclared columns, a change of type is refused (`freeze`). That refusal is a gate failure (`tool="dlt"`), so the pull fails and alerts like any other check. The declared text columns can't trigger it.
- **A `pulls` table:** dlt also loads each manifest, one row per pull with its outcome added when known, in the same dataset. dbt reads it to know which pulls passed. How the outcome reaches the table (a second resource, or a small table the stage function writes) is the builder's call. The rule: the warehouse must know which pulls passed without listing S3.
- **Retention reaches the warehouse:** when a pull is deleted from S3, its rows are deleted from the warehouse too.

### 4. dbt

- **Source:** `raw_api_football.fixtures` and `raw_api_football.pulls` replace the `main.fixtures` source. The scratch table and `football/warehouse.stage_rows` go.
- **The existing models are rewritten, not repointed.** Today's `stg_fixtures` outputs `fixture_date` as a date, and `fct_fixtures` depends on it.
- **`stg_fixtures`:** one row per fixture per pull. It selects, renames and casts to exactly `fixtures_table.COLUMNS` (`date` as `TIMESTAMPTZ` in UTC, ids and goals as `BIGINT`), plus `pull_id`, `pulled_at`, `league`, `season`. It reproduces `clean()`: rows with a null `fixture_id` are dropped, and full-duplicate rows within a pull are collapsed to one.
- **The pull under test:** dbt is invoked with a var `pull_id`. A model (`fixtures_under_test`; the name is the builder's call) holds only that pull's rows, as a table so Soda reads a stable thing. Without the var, it's empty.
- **`fixtures_current`:** the rows of the latest passed pull per league-season. It isn't read by the site in C. It's the warehouse's "now", and D's marts build on it. It's tested like the rest.
- **`fct_fixtures`** keeps its current meaning (finished fixtures with a result), rebuilt on `fixtures_current`.
- **What a run builds and tests (my call).** The warehouse keeps failed pulls for 90 days, so tests over every pull would make one bad pull fail every later run. So:
  - Tests on staging apply only to the pull under test (a `where` config on the tests, using the var).
  - `fixtures_current` is built only from passed pulls, so its tests and those on `fct_fixtures` see only good data.
  - `stg_fixtures` is a view, so its size doesn't matter. `fixtures_current` and `fct_fixtures` are tables, rebuilt each run; at a few thousand rows per league-season that is cheap. Incremental models are left to D if they're ever needed.
- **Developer targets:** `make dbt-build` with no var builds everything, and `fixtures_under_test` is empty. `make soda-check` needs `PULL_ID=...`, builds `fixtures_under_test` for that pull and verifies it.
- **Tests:**
  - `unique` and `not_null` on `fixture_id` in `fixtures_under_test`; `unique` on `(pull_id, fixture_id)` in `stg_fixtures`.
  - The existing `fct_fixtures` tests.
  - **dbt unit tests** on `stg_fixtures`, with hand-made input rows: a `+01:00` kick-off becomes UTC, a missing referee stays null, a null fixture id is dropped, a full duplicate collapses, half-time scores are read from `score.halftime`.
- **Where dbt runs:** `run_dbt` gains the `pull_id` var. Everything else in `football/gates.py` stays.

### 5. The stage function

`run_league_season` keeps its result type. `Source` is reduced to `API` and `RAW`. The signature gains `run_id: str | None` (a UUID when None) and loses `upload_processed`. `run_with_pipeline_run` passes the `PipelineRun` id through, which means `execute` takes the run id as an argument. Steps:

1. **Get the pull.**
   - `API`: `pull_fixtures(...)` writes a new pull.
   - `RAW`: find the latest passed pull. If there's none, raise `FileNotFoundError`. The rebuild treats that as "skip with a warning", as it does today when nothing is stored, and never wipes the site's rows.
2. **dlt** loads it into the warehouse (skipped if it's already there). A schema refusal becomes a `GateFailure` and skips to step 5.
3. **dbt build** with `--vars {pull_id: ...}`: builds the staging models and runs the tests. Failures become `GateFailure`s, as now.
4. **Soda** verifies its contract against `fixtures_under_test`. The contract is unchanged, apart from the dataset name. Soda runs even if dbt failed, so the report is complete. (Soda now runs after dbt, because it checks a dbt model.)
5. **Decide:**
   - **Check-only** (`load=None`): write no outcome. Return.
   - **Any failure:** write `_outcome.json` with `failed` and the failures (only for `API` pulls: a `RAW` re-check must not change an old pull's recorded outcome). Return.
   - **All passed:** read the rows from `fixtures_under_test` in `COLUMNS` order. Write `_outcome.json` with `passed` (for `API` pulls). Update the warehouse's `pulls` table. Sync crests from the pages. Call `load(rows, league, season)`.

**The outcome is written before the site load (my call).** If the outcome were written after a load that then crashed, a passed pull would look unfinished. If it's written first and the load then fails, the pull is still good data, the run is recorded `FAILED` as today, and the next rebuild loads it. The site keeps its old rows in either case, because `load_fixtures` is one transaction.

**Processed Parquet goes (my call).** It's read only by the rebuild, as a faster copy of raw. With immutable raw and a warehouse, it's a third copy with its own schema-drift code (`from_parquet_bytes`). So `Source.PROCESSED`, `football/processed.py`, the upload, and `--from-raw` on the rebuild are removed. The existing `processed/` objects are left in the bucket; deleting them is a later step the user decides. If D wants a Parquet export of the marts, it can add one.

### 6. Importing today's raw files (one-off)

A management command (`import_legacy_raw`; the name is the builder's call), run once on the Pi:

- For each `raw/league_X_season_Y.json`, write a pull at `pulled_at=<the object's last-modified time>`, with the file as `page-001.json`, a manifest with `legacy_import: true`, `pages[0].http_status: null`, and the SHA-256 of the file, and an `_outcome.json` of `passed`. These files are what the site was built from.
- It is idempotent: a league-season that already has a legacy pull is skipped.
- The old files are left in place. Removing them, and `raw/_pending/`, is a later decision for the user (as with MariaDB).
- The manifest says plainly that these pages were merged in memory before saving, so they aren't byte-exact.
- **Seasons stored only as processed Parquet (my call).** A league-season with a `processed/` file but no raw file gets no pull. Parquet isn't API data. The import lists every such league-season. Those seasons keep their current rows on the site, and their `processed/` file stays in the bucket. The next API refresh or backfill (`run_football_pipeline --season ...`) gives them a first real pull. Rollout step 3 shows whether there are any.

### 7. Entry points

- **`run_football_pipeline`:** unchanged flags. `--from-storage` uses `Source.RAW`. After a run that wasn't check-only, it runs retention (see 8).
- **`rebuild_football_from_storage`:** for each league-season, `Source.RAW` on the latest passed pull. `--from-raw` is removed (raw is now the only source). `--check-only` stays. Because dlt skips pulls already loaded, rebuilding into an empty warehouse refills it.
- **Check-only reports a diff (my call):** with `--check-only`, both commands print, for each league-season, the rows that would be loaded against what's in the database now: counts, and the number of fixtures added, removed and changed. The comparison is done in the command (Django side). This is how the rollout proves the site won't change, and it stays useful afterwards.
- **`ingest_football` / `make ingest`:** a diagnostic pull. It writes a pull with no outcome, which nothing loads and retention removes.
- **`FOOTBALL_INGEST_SOURCE`** is removed from code and `.env.example`. Stored data is reached only through `--from-storage` or the rebuild.

### 8. Retention

A function in `football` (`prune_raw`), taking `finished_seasons: set[int]` and `today`, so the `football` package still never imports Django. The commands pass the seasons not flagged `is_current` in Admin.

For each league-season, **keep**:

- every pull from the last 90 days (`FOOTBALL_RAW_RETENTION_DAYS`, default 90)
- the newest passed pull, whatever its age, so a league-season never loses its last good data
- for a finished season, its newest passed pull, for ever (the same pull as the line above, called out because it's the policy)

**Delete** everything else, whole pulls only: failed, unfinished, check-only and superseded passed pulls older than 90 days. Delete the warehouse rows of each deleted pull in the same step.

- `make prune-raw` runs it, with `--dry-run` to list what would go. It takes `PipelineLock`, because it deletes warehouse rows and DuckDB allows one writer.
- It runs at the end of every `run_football_pipeline` that wasn't check-only. A prune failure is logged and alerted, but it doesn't fail the run: the data loaded fine.
- Garage's own lifecycle rules can't express "keep the last passed pull", which is why this is code.

### 9. Dependencies

- Add `httpx` and `dlt[duckdb]` to `[project].dependencies`. The builder may add `tenacity`.
- `requests` stays while anything else uses it (the Telegram notifier, crests). Moving those to `httpx` is the builder's call.
- Set `RUNTIME__DLTHUB_TELEMETRY=false` in-process before dlt is imported, as with Soda.

### 10. Testing

Write the tests first.

- **Extractor, with `httpx.MockTransport` (no network):**
  - pagination over 3 pages, with exact bytes stored
  - a 429 with `Retry-After`, then success
  - a 500 that retries until it gives up
  - a 401 that fails at once
  - a 200 with an `errors` object fails
  - a `paging.current` mismatch fails
  - a failed page writes no manifest
  - an existing prefix is refused
  - the key never appears in the manifest or the logs
- **Retention:** a table of cases over a fake bucket. The newest passed pull survives at any age. A finished season's final pull survives. Failed, unfinished and check-only pulls older than 90 days go. Warehouse rows go with their pull. Dry run deletes nothing.
- **Flattening parity, before `transform.py` is deleted:** for each raw fixture in `tests/fixtures/` (real shapes, including a `+01:00` date, nulls and a duplicate), assert that `fixtures_under_test` returns exactly what `transform_raw` returns. Then delete `transform.py`, and keep the expected rows as the fixture's golden output.
- **Real-chain integration**, extending A's: a fake S3, then a pull, dlt, DuckDB, dbt, Soda and a recording loader. It must pass and load. A duplicate id and a finished match with no score must each fail, write a `failed` outcome, and not load. A failed API pull must not become the latest passed pull. A rebuild into an empty warehouse refills it without duplicates.
- **Commands:** `--check-only` prints the diff and writes no outcome. A legacy import is idempotent.
- **CI:** the integration test runs in the main `check` job, as now. dlt needs no network for DuckDB.

### 11. Rollout on the Pi

The PR description must include these steps, written for `bill@itsbillw.eu` and `~/website/beara_bones`.

1. Deploy (`git pull && make deploy`).
2. `manage.py import_legacy_raw`, which imports today's raw files as the first pulls.
3. `manage.py rebuild_football_from_storage --check-only`. Every league-season with a pull must pass, and the diff must show 0 added, 0 removed and 0 changed. Any difference is a flattening bug, fixed in a follow-up commit before step 4. League-seasons listed as having no raw file (see 6) are noted, and they are backfilled from the API afterwards if wanted.
4. `manage.py rebuild_football_from_storage`, which loads through the new chain and fills the warehouse.
5. Trigger one refresh from the admin. Confirm that a new pull appears with a `passed` outcome and that the site is unchanged.
6. `make prune-raw --dry-run` (or its equivalent) lists nothing to delete yet.

## Left to the builder

- Module, function, model and command names.
- `tenacity` or a hand-written retry loop.
- How the outcome reaches the warehouse's `pulls` table.
- Whether `fixtures_under_test` is a table or a view Soda can read safely (it must hold only the var's pull).
- Test fixture layout, and how to trim real responses for `tests/fixtures/`.
- Whether `requests` is replaced by `httpx` elsewhere.

## Done means

- Every pull is a new, immutable prefix with a manifest, and the gates and the site load read the pull under test through dbt staging.
- `football/transform.py`'s flattening, `football/processed.py`, `ManualUploadIngest`, `get_ingest_adapter`, `raw/_pending/`, `stage_rows` and `FOOTBALL_INGEST_SOURCE` are gone.
- The parity test proved the SQL flattening matches the Python one before the Python was deleted.
- `make check` and CI pass, including the real-chain test.
- The README pipeline section and diagram, `docs/deployment.md` (rollout and retention) and `.env.example` describe the new behaviour.

## Amendments after the rollout (19 December 2026)

- **Empty pulls.** A pull whose pages hold no fixtures, with no API errors, is the API saying it has no data for that league-season (for example league 357 before 2019, or a season before its fixtures are published). It gets an `empty` outcome, skips dlt and the gates, loads nothing and sends no alert. The commands count it as `empty`. This replaces the original rule that an empty response fails the "not empty" check (Review Focus 4 in the plan). Legacy pulls imported as `passed` with no fixtures are reported as empty on a rebuild; their outcome files are not rewritten.
- **Awarded results.** The Soda rule "half-time goals do not exceed full-time" skips matches with status `AWD` or `WO`, whose full-time score is awarded rather than played (Ligue 1 2013, Nantes v Bastia: 1–0 at half-time, awarded 0–3).
