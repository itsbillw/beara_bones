# File Store Outage, Part 1: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Football pages stay up when the file store is stuck, slow or switched off, the owner is told, and the vault never claims to have deleted a file it couldn't reach.

**Architecture:** All of the website's questions to the file store go through one new gate, `home/file_store.py`. It gives short time limits, lets at most two requests per process wait for the store, and stops asking for a minute after trouble. The badge view and the vault's storage module use the gate. The pipeline, the background worker and the commands keep calling `football.object_store` directly, with today's limits.

**Tech Stack:** Python 3.14, Django 6.1, the `minio` SDK 7.2.20 over `urllib3`, pytest. No new package, setting or migration.

**Spec:** [docs/superpowers/specs/2026-12-23-file-store-outage-design.md](../specs/2026-12-23-file-store-outage-design.md), approved by the owner on 23 December 2026.

**Lane:** standard. **Slice folder:** `docs/releases/file-store-outage/`.

## Global Constraints

- Website limits: 1 second to connect, 3 to answer, no second try. For sending files: 30 seconds for both.
- At most 2 questions to the store at once in each process. A badge waits 0.5 seconds for its turn, a vault page 3 seconds.
- After trouble, no questions for 60 seconds. Then one request tries again, and the rest still get the quick reply until it succeeds.
- "No such file" is an answer. Anything else that isn't a good answer is trouble.
- Real badges are kept on the server for good, and by browsers for a day. A missing badge's initials: a day in both. Initials shown because of trouble: not on the server, and 60 seconds in browsers.
- The pipeline's limits don't change. `football/` never imports Django (AGENTS.md).
- Exact copy, from the spec:
  - `Not deleted. The vault can't reach its files right now. Try again in a few minutes.`
  - `The file store isn't answering (14:05, Spain time). Football pages work, but some badges may show initials. Vault files can't be opened or saved. I'll tell you when the site next gets an answer from it.`
  - `The file store is answering again.`
- Test first. British English. Never remove, skip or weaken a test. The three existing test changes below are the only ones, and each is a decision of this plan.

## Existing tests that change, and why

1. `tests/test_football.py`, `TestSizedCrests`: two fakes raise a bare `Exception("NoSuchKey")`. The code now tells "no such file" from trouble, so the fakes must raise the real `S3Error`. The assertions stay as they are.
2. `beara_bones/data/tests/test_crests.py`: the patches move from `data.views.get_s3_client` to `football.object_store.get_s3_client`, and `_badge` raises the real `S3Error`. The assertions stay.
3. `beara_bones/learning/tests/test_views.py`, `test_undoing_an_import_gives_up_when_the_store_is_down`: `remove_object.call_count` goes from 2 to 0. The store is known to be in trouble by then, so it isn't asked at all. The log must still name all four files.

## Review Focus

1. **The request whose turn it is to try again fails in an unexpected way.** The site must not wait for ever for its result. Task 2.
2. **The site restarts while the store is down,** the likeliest first repair. The owner still gets the all-clear. Task 4.
3. **A badge in the store is damaged.** The original shows, as now, and it doesn't count as trouble. Task 3.
4. **No file store is set up,** as in the demo. Initials show and are kept for a day, with no pause and no message. Task 3.
5. **A member deletes a document whose file is already gone.** It is deleted, as now. Task 5.

## Files

| File                                                                                                                                    | Change                                                                          |
| --------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------- |
| `football/object_store.py`                                                                                                              | `StoreTrouble`, `is_missing`, and an optional `http_client` for `get_s3_client` |
| `football/crests.py`                                                                                                                    | `get_sized_crest` no longer mistakes trouble for a missing file                 |
| `beara_bones/home/file_store.py`                                                                                                        | New: the gate                                                                   |
| `beara_bones/home/error_alerts.py`                                                                                                      | `tell`, and no "page failed" message for store trouble                          |
| `beara_bones/data/views.py`                                                                                                             | Badges through the gate, and how long each answer is kept                       |
| `beara_bones/learning/storage.py`, `markdown_utils.py`, `views/documents.py`                                                            | Vault files through the gate, honest deletes, no half-read sets                 |
| `beara_bones/home/tests/fake_store.py`, `test_file_store.py`                                                                            | New: a store that can be stuck, slow or off, and the gate's tests               |
| `conftest.py`                                                                                                                           | Forget store trouble between tests                                              |
| `docs/adr/0026-the-site-gives-up-on-the-file-store.md`, `docs/deployment.md`, `docs/PROJECT_MAP.md`, `docs/releases/file-store-outage/` | Decision, guide, map, rehearsal and deployment plan                             |

---

### Task 1: Tell "no such file" from trouble

**Who:** backend-engineer

**Files:**

- Modify: `football/object_store.py`, `football/crests.py:51-66`
- Test: `tests/test_football.py` (`TestObjectStore`, `TestSizedCrests`)

**Interfaces:**

- Produces, in `football.object_store`:
  - `class StoreTrouble(RuntimeError)`: the store gave no usable answer.
  - `is_missing(error: BaseException) -> bool`: true for an `S3Error` whose code is `NoSuchKey` or `NoSuchBucket`.
  - `get_s3_client(http_client: urllib3.PoolManager | None = None) -> Minio`: passes `http_client` to `Minio` only when it is given.
- `object_exists` stays as it is: the pipeline's badge download relies on it never raising.

- [ ] **Step 1: Write the failing tests**

```python
def s3_error(code: str) -> S3Error:  # beside _png, for both classes
    return S3Error(response=MagicMock(), code=code, message="", resource="", request_id="", host_id="")


# TestObjectStore
@pytest.mark.parametrize(
    ("error", "missing"),
    [
        (s3_error("NoSuchKey"), True),
        (s3_error("NoSuchBucket"), True),
        (s3_error("InternalError"), False),
        (s3_error("AccessDenied"), False),
        (OSError("refused"), False),
    ],
)
def test_only_no_such_file_means_missing(self, error, missing) -> None:
    assert is_missing(error) is missing


def test_the_caller_can_bring_its_own_time_limits(self, s3_env) -> None:
    # settings as in test_garage_settings; `pool` is a urllib3.PoolManager()
    with patch("football.object_store.Minio") as mock_minio:
        get_s3_client(http_client=pool)
    assert mock_minio.call_args.kwargs["http_client"] is pool


# TestSizedCrests
@pytest.mark.parametrize("error", [s3_error("InternalError"), MaxRetryError(None, "/", None)])
def test_trouble_is_not_mistaken_for_a_missing_copy(self, error) -> None:
    client = MagicMock()
    client.stat_object.side_effect = error
    with pytest.raises(type(error)):
        get_sized_crest(client, "football", 42, 64)
    client.get_object.assert_not_called()
```

- [ ] **Step 2: Run them and see them fail**

Run: `uv run pytest tests/test_football.py -k "missing or time_limits or mistaken"`
Expected: FAIL. `is_missing` can't be imported, `http_client` is an unexpected argument, and the last test raises nothing.

- [ ] **Step 3: Implement the three names above, and change `get_sized_crest`** to ask with `client.stat_object`: only `is_missing(error)` leads to the original, and any other error is raised. Change the two fakes in `TestSizedCrests` from `Exception("NoSuchKey")` to `s3_error("NoSuchKey")`.

- [ ] **Step 4: Run the file**

Run: `uv run pytest tests/test_football.py tests/test_stages.py`
Expected: PASS, with `test_garage_settings` unchanged.

- [ ] **Step 5: Commit** as `Tell a missing file from a file store in trouble`.

---

### Task 2: The gate

**Who:** backend-engineer

**Files:**

- Create: `beara_bones/home/file_store.py`, `beara_bones/home/tests/fake_store.py`, `beara_bones/home/tests/test_file_store.py`
- Modify: `conftest.py`

**Interfaces:**

- Consumes: Task 1's three names, always called as `object_store.get_s3_client(...)`, so that existing patches of `football.object_store.get_s3_client` still work.
- Produces, in `home.file_store`:
  - `CONNECT_SECONDS = 1`, `ANSWER_SECONDS = 3`, `SENDING_SECONDS = 30`, `AT_ONCE = 2`, `BADGE_WAIT = 0.5`, `VAULT_WAIT = 3.0`, `PAUSE_SECONDS = 60`, `BUSY_SECONDS = 5`
  - `ask_store(wait: float, *, sending: bool = False) -> Iterator[Minio]`, a context manager. It raises `StoreTrouble` on the way in when the store isn't to be asked, and on the way out when it gave no usable answer.
  - `reset() -> None`, for tests.
  - `_now = time.monotonic`, called as `_now()`, so that tests can move the clock.
- Produces, in `home.tests.fake_store`:
  - `fake_store(delay: float | None = 0) -> Iterator[None]`, a context manager: a real server on `127.0.0.1` with the `S3_*` variables pointing at it. It answers each question after `delay` seconds; `None` takes the call and never answers. It holds a 3,000-byte body for any key, and accepts `PUT` and multi-piece uploads, pausing `delay` for each piece.
  - `store_switched_off() -> Iterator[None]`: the variables point at a port where nothing listens.
  - `no_such_key() -> S3Error`

**The gate's rules, in order:**

1. In trouble and the pause isn't over, or another request is already trying again: raise `StoreTrouble` at once.
2. Pause over: this request is the one that tries again.
3. Wait up to `wait` seconds for one of the `AT_ONCE` places. No place: raise `StoreTrouble`, but this isn't trouble with the store and starts no pause. For the next `BUSY_SECONDS`, others take a free place or give up without waiting. Without this, 20 badges on one process held a page for 4.5 seconds in a model; with it, 0.5.
4. With a place, check rule 1 again: trouble may have come while waiting.
5. `urllib3.exceptions.HTTPError`, `MinioException`, `OSError` and `xml.etree.ElementTree.ParseError` from the body are trouble, unless `is_missing`. Start the pause, log a warning with the error, and raise `StoreTrouble` from it.
6. A body that ends well, or with `is_missing`, is an answer: the trouble is over. An `is_missing` error is raised unchanged.
7. Any other error, and `ObjectStoreNotConfigured`, passes through unchanged. It is neither trouble nor an answer. If this request was the one trying again, the next one tries instead.
8. The place is always given back, and so is the turn to try again, also when rule 3 found no place.

The client gets a `urllib3.PoolManager` with `Timeout(connect=…, read=…)`, `Retry(total=0)`, and the certificates the SDK uses by default: `SSL_CERT_FILE`, else `certifi.where()`.

- [ ] **Step 1: Write the fake store and the failing tests** in `class AskStoreTests(SimpleTestCase)`. `ask()` below is `with ask_store(BADGE_WAIT) as client: client.stat_object("football", "k")`. Tests that move the clock patch `home.file_store._now`.

```python
def test_a_stuck_store_is_given_up_after_three_seconds(self):
    # fake_store(None): StoreTrouble, after 2.5 to 4.5 seconds
def test_a_store_that_is_switched_off_is_given_up_at_once(self):
    # store_switched_off(): StoreTrouble in under 1 second
def test_after_trouble_the_store_is_left_alone_for_a_minute(self):
    # client from a patched get_s3_client raises MaxRetryError once
    # at +59 s: StoreTrouble, and get_s3_client.call_count is still 1
    # at +61 s: the client is asked again; it answers, and so does the next request at once
def test_only_one_request_tries_again(self):
    # at +61 s, a first request is held inside the body by a threading.Event
    # a second gets StoreTrouble in under 0.2 s; once the first ends well, a third is let in
def test_a_try_that_fails_starts_another_minute(self): ...  # +61 s fails; +100 s refused; +122 s asked
def test_an_unexpected_error_in_the_try_lets_the_next_request_try(self):  # Review Focus 1
    # at +61 s the body raises KeyError: KeyError comes out; the next request is let in at the same time
def test_no_such_file_is_an_answer(self):
    # the body raises no_such_key(): S3Error comes out, and the next request is let in
def test_an_error_from_the_store_is_trouble(self):  # S3Error InternalError, then refused
def test_a_store_that_is_not_set_up_is_not_trouble(self):
    # no S3_* variables: ObjectStoreNotConfigured, twice
def test_a_third_request_waits_its_turn_and_then_gives_up(self):
    # two threads hold both places: StoreTrouble after 0.4 to 1.5 seconds
    # a fourth, straight after: under 0.2 seconds
    # once a place is free, the next request is let in: nothing was paused
def test_sending_gets_thirty_seconds_for_both_limits(self):
    # patch get_s3_client: pool.connection_pool_kw["timeout"] is connect 30, read 30 with sending=True, else 1 and 3
    # and pool.connection_pool_kw["retries"].total == 0 for both
def test_a_big_upload_to_a_slow_store_is_saved(self):
    # fake_store(3.5): put_object of 6 MiB with sending=True doesn't raise
```

- [ ] **Step 2: Run them and see them fail**

Run: `uv run pytest beara_bones/home/tests/test_file_store.py`
Expected: FAIL with `No module named 'home.file_store'`.

- [ ] **Step 3: Implement `beara_bones/home/file_store.py`** by the rules above, with one lock for the notes and one `threading.BoundedSemaphore(AT_ONCE)`. Nothing slow happens while the lock is held. In `conftest.py`, add an autouse fixture that calls `home.file_store.reset()` before each test.

- [ ] **Step 4: Run the tests, then the type check**

Run: `uv run pytest beara_bones/home/tests/test_file_store.py && make typecheck`
Expected: PASS. Run the tests five times in a row: no failures.

- [ ] **Step 5: Commit** as `Give the site a gate to the file store that gives up quickly`.

---

### Task 3: Badges through the gate

**Who:** backend-engineer. **Goals:** 1, 2, 3, 4, 5, 10.

**Files:**

- Modify: `beara_bones/data/views.py:16-17, 39, 184-225`
- Test: `beara_bones/data/tests/test_crests.py`

**Interfaces:**

- Consumes: `ask_store`, `BADGE_WAIT`, `StoreTrouble`, `is_missing`, `fake_store`, `store_switched_off`, `no_such_key`.
- Produces: `crest_serve` with the same address and answers. `CREST_CACHE_SECONDS` stays 86,400, and `TROUBLE_CACHE_SECONDS = 60` is new.

- [ ] **Step 1: Write the failing tests.** In `MonogramTests`, first move the patches and use `no_such_key()` as set out above. Then add:

```python
def test_a_real_badge_is_kept_for_good(self):
    # get_sized_crest returns b"RIFF": Cache-Control is "public, max-age=86400"
    # 400 days later (patch time.time) and with the store switched off, the same bytes come back
def test_initials_shown_in_trouble_are_not_kept(self):
    # switched off: 200, image/svg+xml, "public, max-age=60", and caches["crests"] holds nothing for the team
def test_the_real_badge_is_back_after_the_pause(self):
    # in trouble: initials. At +61 s on home.file_store._now with fake_store(): image/webp
def test_a_team_without_a_badge_keeps_its_initials_for_a_day(self):
    # no_such_key(): "public, max-age=86400", and the cache holds them
def test_an_error_from_the_store_is_not_a_missing_badge(self):  # S3Error InternalError: max-age=60, nothing kept
def test_a_damaged_badge_shows_the_original_and_starts_no_pause(self):  # Review Focus 3
    # get_sized_crest raises OSError("cannot identify image file"): image/png; the next badge asks the store
def test_without_a_file_store_initials_are_kept_for_a_day(self):  # Review Focus 4: no S3_* variables
```

And a new `class BusyPageTests(SimpleTestCase)`, with no database: `_known_team` patched to `True` and `_team_name` to `"Queens Park"`. `_load(teams)` sends one `crest_serve` request for each team, then one trivial job (the page), to a `ThreadPoolExecutor(4)`. It returns how long the page waited, and the content types.

```python
def test_a_stuck_store_holds_a_page_for_under_five_seconds(self):
    # fake_store(None), teams 1-20: page < 5 s. Then teams 21-40: page < 1 s
def test_a_store_that_is_switched_off_hardly_holds_a_page(self):  # both rounds < 1 s
def test_a_slow_store_holds_a_page_for_under_five_seconds(self):  # fake_store(2.5): page < 5 s
def test_a_healthy_store_shows_every_badge(self):
    # fake_store(0.08), the slowest answer measured on the Pi: no image/svg+xml among 20
```

The fake says that every small copy exists, so a healthy badge comes back as `image/webp`.

- [ ] **Step 2: Run them and see them fail**

Run: `timeout 90 uv run pytest beara_bones/data/tests/test_crests.py`
Expected: FAIL, or cut off after 90 seconds: today the stuck test waits for many minutes. Run the others alone, with `-k "not BusyPage"`, to see each fail for its own reason.

- [ ] **Step 3: Change `_load_crest` and `crest_serve`.** One `with ask_store(BADGE_WAIT)` covers both the small copy and the original. Inside it, store errors and `is_missing` go straight out; any other error from `get_sized_crest` means the image can't be read, and leads to the original. Then: a real badge is stored with `timeout=None`; a missing one, or `ObjectStoreNotConfigured`, stores the initials for `CREST_CACHE_SECONDS`; `StoreTrouble` stores nothing.

- [ ] **Step 4: Run the site's data tests**

Run: `uv run pytest beara_bones/data && make test-site`
Expected: PASS.

- [ ] **Step 5: Commit** as `Keep football pages up when the file store is in trouble`.

---

### Task 4: Tell the owner

**Who:** backend-engineer. **Goal:** 9, and the "no message" half of 10.

**Files:**

- Modify: `beara_bones/home/error_alerts.py`, `beara_bones/home/file_store.py`
- Test: `beara_bones/home/tests/test_error_alerts.py`, `beara_bones/home/tests/test_file_store.py`

**Interfaces:**

- Produces, in `home.error_alerts`: `tell(text: str, key: str | None = None) -> bool`. It sends `text` from a thread of its own and says whether it is being sent. It is `False` outside production (`ERROR_ALERTS`), and when `key` was sent in the last hour by any process. It never raises. `_report` uses it.

**Rules:**

- When the request that tries again fails, call `tell` with the first message and the key `file-store-trouble`. The time in it is when the trouble began, in `Europe/Madrid`, as `%H:%M`. If it is being sent, note `file-store-told` in the default cache with `timeout=None`.
- On an answer that ends trouble, and on the first answer in the life of a process: if `cache.delete("file-store-told")` is true, call `tell` with the second message and no key. The delete makes sure that one process sends it.
- All of this happens outside the gate's lock. A fault in it is logged and never reaches the page.
- `_report` sends nothing for a `StoreTrouble`.

- [ ] **Step 1: Write the failing tests** in `class StoreMessageTests(SimpleTestCase)` with `ERROR_ALERTS=True` and `home.error_alerts.notify` patched. Call `error_alerts.wait()` before reading what was sent.

```python
def test_a_short_wobble_sends_nothing(self):  # trouble, then at +61 s an answer: []
def test_trouble_that_lasts_is_told_once_with_the_time_it_began(self):
    # trouble at 13:05 UTC on 23 December; tries at +61, +122 and +183 s fail
    # exactly one message: the first text above, word for word, with "14:05"
def test_the_owner_hears_when_it_is_back(self):  # then an answer: "The file store is answering again.", once
def test_the_all_clear_comes_after_a_restart_too(self):  # Review Focus 2
    # told, then reset() stands in for a new process: its first answer sends the second message
def test_a_second_outage_within_the_hour_is_told_once_the_hour_is_up(self):
def test_a_cache_that_cannot_be_used_does_not_reach_the_page(self):
    # cache.set and cache.delete raise OSError: ask_store still answers
def test_a_healthy_store_sends_nothing(self):
# in ErrorAlertTests:
def test_store_trouble_is_not_sent_as_a_failed_page(self):  # a view that raises StoreTrouble: 500, []
```

- [ ] **Step 2: Run them and see them fail**

Run: `uv run pytest beara_bones/home/tests/test_file_store.py beara_bones/home/tests/test_error_alerts.py`
Expected: the new tests that expect a message FAIL with none sent, and the last one FAILS with one sent.

- [ ] **Step 3: Implement the rules above.**

- [ ] **Step 4: Run both files again.** Expected: PASS, the existing alert tests unchanged.

- [ ] **Step 5: Commit** as `Tell the owner when the file store stops answering, and when it is back`.

---

### Task 5: The vault through the gate, and honest deletes

**Who:** backend-engineer. **Goals:** 6, 7, 8.

**Files:**

- Modify: `beara_bones/learning/storage.py`, `beara_bones/learning/markdown_utils.py:249-272`, `beara_bones/learning/views/documents.py:296-308`
- Test: `beara_bones/learning/tests/test_storage.py`, `test_markdown.py`, `test_views.py`

**Interfaces:**

- Consumes: `ask_store`, `VAULT_WAIT`, `StoreTrouble`, `is_missing`, `fake_store`.
- Produces: `delete_file(storage_key: str) -> None` raises `StoreTrouble` when the store doesn't answer, and is content if the file is already gone. `_remove` goes: `undo_files` calls `delete_file`.

**Decisions:**

- Saving first makes sure of the bucket with the normal limits, then sends with `sending=True`. So a stuck store is found in 3 seconds, not 30.
- `get_user_markdown_raw_contents` lets `StoreTrouble` through and stores nothing. The page then shows the general error page. Carrying on with some notes would also leave a page without its previews in the second cache, `learning:md:…`, for an hour.
- A file that the store says is missing behaves as it does today everywhere.

- [ ] **Step 1: Write the failing tests**

```python
# test_views.py
def test_a_document_is_not_deleted_when_the_store_does_not_answer(self):
    # client.remove_object raises MaxRetryError; post to document_delete with follow=True
    # the page contains "Not deleted. The vault can't reach its files right now. Try again in a few minutes."
    # it doesn't contain "Document deleted.", and the document is still in the folder's list
    # at +61 s with a client that answers, the same post deletes it
def test_a_document_whose_file_is_already_gone_is_deleted(self):  # Review Focus 5: remove_object raises no_such_key()
def test_a_note_that_cannot_be_reached_fails_quickly(self):
    # fake_store(None), raise_request_exception=False: status 500 in under 5 s
# test_markdown.py
def test_a_half_read_set_of_notes_is_not_kept(self):
    # three notes; the second read raises MaxRetryError: StoreTrouble
    # at +61 s all answer: all three come back
# test_storage.py
def test_a_big_upload_to_a_slow_store_is_saved(self):
    # fake_store(3.5): save_file of 6 MiB returns its key
def test_a_stuck_store_is_found_before_the_file_is_sent(self):
    # fake_store(None): save_file raises StoreTrouble in under 5 s
```

- [ ] **Step 2: Run them and see them fail**

Run: `timeout 90 uv run pytest beara_bones/learning -k "not_deleted or already_gone or quickly or half_read or slow_store or stuck_store"`
Expected: FAIL. The first says "Document deleted.", and the stuck ones are cut off after 90 seconds. Run the others alone too, to see each fail for its own reason.

- [ ] **Step 3: Implement the decisions above.** In `document_delete`, `StoreTrouble` gives `messages.error` with the exact copy and goes back to the folder; the document's row stays. Change `call_count` in `test_undoing_an_import_gives_up_when_the_store_is_down` to 0, and its comment.

- [ ] **Step 4: Run the vault's tests and the whole suite**

Run: `uv run pytest beara_bones/learning && make test`
Expected: PASS.

- [ ] **Step 5: Commit** as `Don't say a vault file is deleted when the store never answered`.

---

### Task 6: Rehearse it on the real site, and write it down

**Who:** platform-engineer

**Files:**

- Create: `docs/releases/file-store-outage/rehearse.py`, `rehearsal.md` and `deployment-plan.md` (from `docs/templates/deployment-plan.md`), `docs/adr/0026-the-site-gives-up-on-the-file-store.md`
- Modify: `docs/adr/README.md` if it lists the records, `docs/adr/0025-alerts-for-site-errors.md` (one line pointing at 0026), `docs/deployment.md`, `docs/PROJECT_MAP.md:185`

**Interfaces:**

- Consumes: everything above; `scripts/with_garage.sh`, which runs a real Garage.

- [ ] **Step 1: Write `rehearse.py`.** It starts the site as `docs/deployment.md` does (Granian, `--workers 2 --blocking-threads 4`) on the demo data, with made-up badges in a real Garage. For each condition it empties the badge cache, asks for 20 badges and `/data` together, asks for them again, and prints how long `/data` took and how many badges were real. It finishes within two minutes for each condition, and stops only what it started. Conditions:

  | Condition                      | How                                                | Must be true                               |
  | ------------------------------ | -------------------------------------------------- | ------------------------------------------ |
  | Healthy                        | Garage                                             | 20 real badges                             |
  | Stuck                          | `docker pause`                                     | `/data` under 5 s, then as fast as healthy |
  | Off                            | `docker stop`                                      | the same                                   |
  | Slow                           | a stand-in that answers after 2.5 s                | `/data` under 5 s                          |
  | Badges seen before, then stuck | cache kept                                         | 20 real badges                             |
  | Back                           | `docker unpause`, wait 2 minutes                   | 20 real badges                             |
  | Upload                         | 25 MB through the vault, 10 s pause for each piece | saved, and opens again                     |

- [ ] **Step 2: Run it on `main`'s code, then on this branch.** Give up on a condition after 2 minutes on `main`. Put both tables in `rehearsal.md`, with the commit of each and what wasn't checked: the Pi itself.

- [ ] **Step 3: Write the documents.**
  - ADR-0026: the limits, the cap, the pause and why badges are kept for good; the three approaches; what it costs. If a big upload fails partway, hidden pieces can stay in the store.
  - `docs/deployment.md`: under "Web server", keep `AT_ONCE` at about half of `--blocking-threads`. Under "Alerts", the two messages and what to do. Under "Operations", replacing a badge by hand means clearing `beara_bones/cache/crests` too.
  - `docs/PROJECT_MAP.md`, risk 9: what is fixed, and that the vault's messages are still to come.
  - `deployment-plan.md`: no setting, migration or step on the Pi. The way back is **Revert** on GitHub; badges kept by then stay, and the old code reads them as its own. Live checks: `/healthz`, `/data` with its badges, one vault note.

- [ ] **Step 4: Run every check**

Run, side by side where they don't share a database: `make coverage`, `make test-site`, `make test-js`, `make test-store`, `make test-e2e`, `uv run pre-commit run --all-files`
Expected: all PASS, with coverage at or above the floor.

- [ ] **Step 5: Commit** as `Record how the site copes without its file store`.

---

## Before the build starts

- The owner approves this plan, after `/plan-review`.
- The overnight timing from the Pi is in. By day, 2,000 reads took 0.08 seconds at most. If any answer comes near 3 seconds at night, or the store stops for the 04:00 backup while the site is up, go back to the design first.
