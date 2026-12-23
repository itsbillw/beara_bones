# File Store Outage, Part 1: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Football pages stay up when the file store is stuck, slow or switched off, the owner is told, and the vault never claims to have deleted a file it couldn't reach.

**Architecture:** All of the website's questions to the file store go through one new gate, `home/file_store.py`. It gives short time limits, lets at most two requests per process wait for the store, and stops asking for a minute after trouble. The badge view and the vault's storage module use the gate. The pipeline, the background worker and the commands keep calling `football.object_store` directly, with today's limits.

**Tech Stack:** Python 3.14, Django 6.1, the `minio` SDK 7.2.20 over `urllib3`, pytest. No new package, setting or migration.

**Spec:** [docs/superpowers/specs/2026-12-23-file-store-outage-design.md](../specs/2026-12-23-file-store-outage-design.md), approved by the owner on 23 December 2026.

**Approved** by the owner on 23 December 2026, after `/plan-review`. Building waits for the overnight timing (see the end).

**Lane:** standard. **Slice folder:** `docs/releases/file-store-outage/`, where `plan-review.md` says what the review changed.

## Global Constraints

- Website limits: 1 second to connect, 3 to answer, no second try. For sending files: 30 seconds for both.
- At most 2 requests at the store at once in each process. A badge gives up when no place has come free for 0.5 seconds, or when badges have been queuing for 4 seconds on end. A vault page waits up to 3 seconds.
- After trouble, no questions for 60 seconds. Then one request tries again, and the rest still get the quick reply until it succeeds.
- "No such file" is an answer. Anything else that isn't a good answer is trouble.
- Real badges are kept on the server for good, and by browsers for a day. A missing badge's initials: a day in both. Initials shown because of trouble: not on the server, and 60 seconds in browsers.
- The pipeline's limits don't change. `football/` never imports Django (AGENTS.md).
- What the gate logs names the kind of error and the store's code, never an address, a file name or a member's number.
- Exact copy, from the spec:
  - `Not deleted. The vault can't reach its files right now. Try again in a few minutes.`
  - `The file store isn't answering (14:05, Spain time). Football pages work, but some badges may show initials. Vault files can't be opened or saved. I'll tell you when the site next gets an answer from it.`
  - `The file store is answering again.`
- Test first. British English. Never remove, skip or weaken a test. The two changes to existing tests below are the only ones, and each is a decision of this plan.
- Tests marked **safeguard** pass before the change too. Every other new test must fail first, for its own reason.

## Existing tests that change, and why

1. `tests/test_football.py`, `TestSizedCrests`: two fakes raise a bare `Exception("NoSuchKey")`. The code now tells "no such file" from trouble, so the fakes must raise the real `S3Error`. The assertions stay as they are.
2. `beara_bones/data/tests/test_crests.py`: the patches move from `data.views.get_s3_client` to `football.object_store.get_s3_client`, and `_badge` raises the real `S3Error`. The assertions stay, and one gets stricter: `_badge` must find `max-age=86400`, not just `max-age`.

`test_undoing_an_import_gives_up_when_the_store_is_down` stays as it is.

## Review Focus

1. **The request whose turn it is to try again fails in an unexpected way.** The site must not wait for ever for its result. Task 2.
2. **An upload fails halfway.** What it had saved is still cleared up, although the site has just stopped asking the store. Task 5.
3. **The site restarts while the store is down,** the likeliest first repair, or two tries land in different processes. The owner still gets one message and one all-clear. Task 4.
4. **The store is healthy but busy,** with an upload under way. No badge is lost. Tasks 2 and 3.
5. **A badge is damaged, or no file store is set up,** as in the demo. Neither counts as trouble. Task 3.

## Files

| File                                                                                                                                    | Change                                                                          |
| --------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------- |
| `football/object_store.py`                                                                                                              | `StoreTrouble`, `is_missing`, and an optional `http_client` for `get_s3_client` |
| `football/crests.py`                                                                                                                    | `get_sized_crest` no longer mistakes trouble for a missing file                 |
| `beara_bones/home/file_store.py`                                                                                                        | New: the gate                                                                   |
| `beara_bones/home/error_alerts.py`                                                                                                      | `tell`, and no "page failed" message for store trouble, except when saving      |
| `beara_bones/data/views.py`                                                                                                             | Badges through the gate, and how long each answer is kept                       |
| `beara_bones/learning/storage.py`, `markdown_utils.py`, `views/documents.py`                                                            | Vault files through the gate, honest deletes, no half-read sets                 |
| `beara_bones/home/tests/fake_store.py`, `test_file_store.py`                                                                            | New: a store that can be stuck, slow or off, and the gate's tests               |
| `conftest.py`                                                                                                                           | Forget store trouble between tests                                              |
| `scripts/with_garage.sh`                                                                                                                | Tell the command it runs which container is its own                             |
| `docs/adr/0026-the-site-gives-up-on-the-file-store.md`, `docs/deployment.md`, `docs/PROJECT_MAP.md`, `docs/releases/file-store-outage/` | Decision, guide, map, rehearsal and deployment plan                             |

---

### Task 1: Tell "no such file" from trouble

**Who:** backend-engineer

**Files:**

- Modify: `football/object_store.py`, `football/crests.py:51-66`
- Test: `tests/test_football.py` (`TestObjectStore`, `TestSizedCrests`)

**Interfaces:**

- Produces, in `football.object_store`:
  - `class StoreTrouble(RuntimeError)`: the store gave no usable answer. Its `sending: bool` is true if a file was being sent.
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
  - `CONNECT_SECONDS = 1`, `ANSWER_SECONDS = 3`, `SENDING_SECONDS = 30`, `AT_ONCE = 2`, `BADGE_WAIT = 0.5`, `VAULT_WAIT = 3.0`, `PAUSE_SECONDS = 60`, `BUSY_SECONDS = 5`, `QUEUE_SECONDS = 4`
  - `badge_store() -> Iterator[Minio]` and `vault_store(*, sending: bool = False, clearing_up: bool = False) -> Iterator[Minio]`, context managers. Each raises `StoreTrouble` on the way in when the store isn't to be asked, and on the way out when it gave no usable answer.
  - `reset() -> None`, for tests.
  - `_now = time.monotonic`, called as `_now()`, so that tests can move the clock of the pause. Waiting for a place uses real time.
- Produces, in `home.tests.fake_store`:
  - `fake_store(delay: float | None = 0, *, piece_delay: float = 0, files: dict[str, bytes] | None = None) -> Iterator[list[str]]`, a context manager: a real server on `127.0.0.1` with the `S3_*` variables pointing at it. It yields the list of what it was asked. It answers each question after `delay` seconds; `None` takes the call and never answers. `piece_delay` is for every `PUT` that carries a file or a piece of one, and only for those: a file under 5 MiB is sent whole, as one piece. With `files`, any other key gets a real "no such file"; without, every key holds the same 3,000 bytes. It accepts `PUT` and multi-piece uploads.
  - `store_switched_off() -> Iterator[None]`: the variables point at a port where nothing listens.
  - `s3_error(code: str, status: int = 500) -> S3Error`

**The gate's rules, in order:**

1. In trouble and the pause isn't over, or another request is already trying again: raise `StoreTrouble` at once. `clearing_up` skips this rule only.
2. Pause over: this request is the one that tries again.
3. Wait for one of the `AT_ONCE` places. Giving up raises `StoreTrouble`, but it isn't trouble with the store and starts no pause.
   - A badge gives up when no place has come free for `BADGE_WAIT` seconds, or when badges have been queuing for `QUEUE_SECONDS` on end. A queue is a new one if no badge had to wait in the last `BADGE_WAIT` seconds. After giving up, for `BUSY_SECONDS`, other badges take a free place or give up at once.
   - A vault page gives up after `VAULT_WAIT` seconds in all. The five seconds don't concern it.
4. With a place, check rule 1 again: trouble may have come while waiting.
5. `urllib3.exceptions.HTTPError`, `MinioException`, `OSError` and `xml.etree.ElementTree.ParseError` from the body are trouble, unless `is_missing`. Start the pause, log a warning with the error's type and code only, and raise `StoreTrouble` from it. An `S3Error` with status 400, 413 or 414 is about this one request: raise `StoreTrouble`, but start no pause.
6. A body that ends well, or with `is_missing`, is an answer: the trouble is over. An `is_missing` error is raised unchanged. A question asked before the trouble began changes nothing, however it ends.
7. Any other error, and `ObjectStoreNotConfigured`, passes through unchanged. It is neither trouble nor an answer. If this request was the one trying again, the next one tries instead.
8. The place is always given back, and so is the turn to try again, also when rule 3 found no place.

Rule 3 comes from the review. In a model of one process, a page behind 20 or 40 badges waited 0.5 seconds with a stuck or slow store, and never more than 4 at any speed. Every badge showed up to 0.2 seconds for each answer with 20 badges, and 0.08 with 40.

The client gets a `urllib3.PoolManager` with `Timeout(connect=…, read=…)`, `Retry(total=0)`, and the certificates the SDK uses by default: `cert_reqs="CERT_REQUIRED"` with `SSL_CERT_FILE`, else `certifi.where()`.

- [ ] **Step 1: Write the fake store and the failing tests** in `class GateTests(SimpleTestCase)`. `ask()` below is `with badge_store() as client: client.stat_object("football", "k")`. Tests that move the clock patch `home.file_store._now`. "Refused at once" means `StoreTrouble` in under 1.5 seconds from `vault_store()`, which would otherwise wait 3: a tighter limit could fail on a busy machine.

```python
def test_a_stuck_store_is_given_up_after_three_seconds(self):
    # fake_store(None): StoreTrouble, after 2.5 to 4.5 seconds
def test_a_store_that_is_switched_off_is_given_up_at_once(self):
    # store_switched_off(): StoreTrouble in under 1.5 seconds
def test_after_trouble_the_store_is_left_alone_for_a_minute(self):
    # client from a patched get_s3_client raises MaxRetryError once
    # at +59 s: StoreTrouble, and get_s3_client.call_count is still 1
    # at +61 s: the client is asked again; it answers, and so does the next request
def test_only_one_request_tries_again(self):
    # at +61 s, a first request is held inside the body by a threading.Event
    # a second is refused at once; once the first ends well, a third is let in
def test_a_try_that_fails_starts_another_minute(self): ...  # +61 s fails; +100 s refused; +122 s asked
def test_an_unexpected_error_in_the_try_lets_the_next_request_try(self):  # Review Focus 1
    # at +61 s the body raises KeyError: KeyError comes out; the next request is let in at the same time
def test_an_answer_from_before_the_trouble_does_not_end_it(self):
    # a first request is held inside the body; a second fails; the first then ends well
    # at +59 s: still StoreTrouble
def test_no_such_file_is_an_answer(self):
    # fake_store(files={}): S3Error NoSuchKey comes out of ask(), and the next request is let in
def test_an_error_from_the_store_is_trouble(self):  # S3Error InternalError, then refused at once
def test_a_request_the_store_calls_bad_starts_no_pause(self):
    # subTest over 400, 413, 414: StoreTrouble, and the next request is let in
def test_a_store_that_is_not_set_up_is_not_trouble(self):
    # no S3_* variables: ObjectStoreNotConfigured, twice
def test_clearing_up_is_let_in_during_the_pause(self):
    # in trouble: vault_store() is refused at once, vault_store(clearing_up=True) is let in
def test_a_badge_gives_up_when_no_place_comes_free(self):
    # two threads hold both places: StoreTrouble after 0.4 to 2 seconds
    # once a place is free, the next badge is let in: nothing was paused
def test_a_busy_store_loses_no_badge(self):  # Review Focus 4
    # 8 threads ask at once and each holds its place for 0.2 s: all 8 are let in, the last after 0.6 s
def test_a_long_queue_of_badges_is_cut_short(self):
    # 40 badges from a ThreadPoolExecutor(4), each holding its place for 0.4 s: 8 s of queuing without a limit
    # all are done in under 6 s
def test_a_vault_page_waits_its_turn_although_a_badge_gave_up(self):
    # both places held, a badge has just given up; a place comes free 1 s later: vault_store() is let in
def test_the_limits_and_the_certificates(self):
    # patch get_s3_client and read pool.connection_pool_kw:
    # timeout connect 30 and read 30 with sending=True, else 1 and 3; retries.total == 0
    # cert_reqs == "CERT_REQUIRED", and ca_certs == certifi.where() or SSL_CERT_FILE when set
def test_a_file_sent_in_pieces_to_a_slow_store_is_saved(self):
    # fake_store(piece_delay=3.5): put_object of 6 MiB, so two pieces, with sending=True doesn't raise
def test_the_log_does_not_name_the_file(self):
    # stat_object("learning", "users/7/private-name.pdf") on a store that is off:
    # assertLogs finds the error's type, and neither "private-name", "users/7" nor "127.0.0.1"
```

- [ ] **Step 2: Run them and see them fail**

Run: `uv run pytest beara_bones/home/tests/test_file_store.py`
Expected: FAIL with `No module named 'home.file_store'`.

- [ ] **Step 3: Implement `beara_bones/home/file_store.py`** by the rules above, with one `threading.Condition` that guards the count of free places, when one last came free, and the notes on trouble. Nothing slow happens while it is held. In `conftest.py`, add an autouse fixture that calls `home.file_store.reset()` before each test.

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

- Consumes: `badge_store`, `StoreTrouble`, `is_missing`, `fake_store`, `store_switched_off`, `s3_error`.
- Produces: `crest_serve` with the same address and answers. `CREST_CACHE_SECONDS` stays 86,400, and `TROUBLE_CACHE_SECONDS = 60` is new.

- [ ] **Step 1: Write the failing tests.** In `MonogramTests`, first move the patches and use `s3_error("NoSuchKey", 404)` as set out above. Then add the tests below. `PNG` is a small real image made with Pillow.

```python
def test_a_real_badge_is_kept_for_good(self):
    # fake_store(): Cache-Control is "public, max-age=86400"
    # 400 days later (patch time.time) and with the store switched off, the same bytes come back
def test_a_badge_shown_for_the_first_time_gets_its_small_copy(self):  # safeguard, through the real client
    # fake_store(files={the original's key: PNG}): image/webp, and the store was sent the small copy
def test_initials_shown_in_trouble_are_not_kept(self):
    # switched off: 200, image/svg+xml, "public, max-age=60", and caches["crests"] holds nothing for the team
def test_the_real_badge_is_back_after_the_pause(self):
    # in trouble: initials. At +61 s on home.file_store._now with fake_store(): image/webp
def test_a_team_without_a_badge_keeps_its_initials_for_a_day(self):  # safeguard, through the real client
    # fake_store(files={}): "public, max-age=86400", and the cache holds them; the next badge asks the store
def test_an_error_from_the_store_is_not_a_missing_badge(self):  # s3_error("InternalError"): max-age=60, nothing kept
def test_a_damaged_badge_shows_the_original_and_starts_no_pause(self):  # Review Focus 5; safeguard
    # fake_store(files={the original's key: b"not an image"}): image/png; the next badge asks the store
def test_without_a_file_store_initials_are_kept_for_a_day(self):  # Review Focus 5; safeguard: no S3_* variables
def test_a_mistake_in_the_store_settings_shows_initials(self):
    # S3_FOOTBALL_BUCKET="x": 200, image/svg+xml, "public, max-age=60", nothing kept, and an error in the log
```

And a new `class BusyPageTests(SimpleTestCase)`, with no database: `_known_team` patched to `True` and `_team_name` to `"Queens Park"`. `setUp` clears `caches["crests"]`: real badges are now kept for good, so one test could otherwise answer for the next. `_load(teams)` sends one `crest_serve` request for each team, then one trivial job (the page), to a `ThreadPoolExecutor(4)`. It returns how long the page waited, and the content types. Each test also asserts that the fake store was asked.

```python
def test_a_stuck_store_holds_a_page_for_under_five_seconds(self):
    # fake_store(None), teams 1-20: page < 5 s. Then teams 21-40: page < 1.5 s
def test_a_store_that_is_switched_off_hardly_holds_a_page(self):  # both rounds < 1.5 s (nothing to be asked)
def test_a_slow_store_holds_a_page_for_under_five_seconds(self):  # fake_store(2.5): page < 5 s
def test_a_healthy_store_shows_every_badge(self):  # safeguard, Review Focus 4
    # fake_store(0.08), the slowest answer measured on the Pi: no image/svg+xml among 20
    # then, with fake_store(0.04), the badge cache cleared and another thread holding a place as an upload does:
    # the same for teams 21-40, and the store was asked again
```

The fake says that every small copy exists, so a healthy badge comes back as `image/webp`. Slower stores, 0.2 and 0.3 seconds for each answer, are in Task 6's rehearsal: here they would fail at random on a busy machine, and the Pi doesn't release a version with a failed check.

- [ ] **Step 2: Run them and see them fail**

Run: `timeout 90 uv run pytest beara_bones/data/tests/test_crests.py`
Expected: FAIL, or cut off after 90 seconds: today the stuck test waits for many minutes. Run the others alone, with `-k "not BusyPage"`, to see each fail for its own reason. Run each `BusyPageTests` test by itself too.

- [ ] **Step 3: Change `_load_crest` and `crest_serve`.** One `with badge_store()` covers both the small copy and the original. Inside it, store errors and `is_missing` go straight out; any other error from `get_sized_crest` means the image can't be read, and leads to the original. Then: a real badge is stored with `timeout=None`; a missing one, or `ObjectStoreNotConfigured`, stores the initials for `CREST_CACHE_SECONDS`; `StoreTrouble` stores nothing. Any other error is logged with `logger.exception` and then treated like `StoreTrouble`, so a badge never becomes an error page.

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

- Produces, in `home.error_alerts`: `tell(text: str, then: Callable[[bool], None]) -> None`. It sends `text` from a thread of its own, then calls `then` with whether Telegram took it. Outside production (`ERROR_ALERTS`) it does nothing. It never raises. `_report` uses it.

**Rules.** Two notes in the default cache, both with `timeout=None`, are shared by the site's processes and outlive a restart: `file-store-since`, the time the trouble began, and `file-store-told`. The time comes from the calendar clock (`time.time`): the clock of the pause starts again when the machine does.

- Trouble that starts a pause adds `file-store-since` if it isn't there. If it is 60 seconds old or more, and there is no `file-store-told`, send the first message with that time, in `Europe/Madrid`, as `%H:%M`, or `22 December, 14:05` if it began on another day. Set `file-store-told` only once Telegram has taken it. `cache.add("file-store-telling", True, 60)` keeps two processes from sending it together.
- Every answer (the gate's rule 6) deletes both notes. If `file-store-told` was there, send the second message, and put the note back if Telegram doesn't take it.
- So each outage gets one message and one all-clear for the whole site, however long it lasts. There is no hour's quiet.
- If the notes can't be used, log it and go by this process's own memory. A fault here never reaches the page.
- All of this happens outside the gate's lock.
- `_report` sends nothing for a `StoreTrouble`, unless its `sending` is true: if reading works and saving fails, as with a full disk, the outage message would never come. The owner agreed to this on 23 December 2026.

- [ ] **Step 1: Write the failing tests** in `class StoreMessageTests(SimpleTestCase)` with `ERROR_ALERTS=True` and `home.error_alerts.notify` patched. `setUp` clears the default cache. Call `error_alerts.wait()` before reading what was sent. `reset()` stands in for another process, or for a restart. A helper moves both clocks together, `home.file_store._now` and `time.time`.

```python
def test_a_short_wobble_sends_nothing(self):  # trouble, then at +61 s an answer: []
def test_trouble_that_lasts_is_told_once_with_the_time_it_began(self):
    # trouble at 13:05 UTC on 23 December; then a failed try every 61 s for 3 hours
    # exactly one message: the first text above, word for word, with "14:05"
def test_trouble_that_began_on_another_day_is_told_with_its_date(self):  # "(22 December, 14:05, Spain time)"
def test_two_processes_that_fail_once_each_are_enough(self):  # fails, reset(), fails at +61 s: one message
def test_the_owner_hears_when_it_is_back(self):  # then an answer: "The file store is answering again.", once
def test_the_all_clear_comes_after_a_restart_too(self):  # Review Focus 3
    # told, then reset(): the first answer sends the second message
def test_a_second_outage_is_told_too(self):  # told, back, and 5 minutes later the same again: four messages
def test_a_message_telegram_did_not_take_is_tried_again(self):
    # notify returns False once: the next failed try sends it. The same for the all-clear
def test_notes_that_cannot_be_used_do_not_reach_the_page(self):
    # every cache call raises OSError: the store's answer still comes back, and lasting trouble sends one message
def test_a_healthy_store_sends_nothing(self):  # safeguard
# in ErrorAlertTests:
def test_store_trouble_is_not_sent_as_a_failed_page(self):  # a view that raises StoreTrouble: 500, []
def test_a_file_that_cannot_be_saved_is_sent_as_a_failed_page(self):  # StoreTrouble with sending=True: one message
```

- [ ] **Step 2: Run them and see them fail**

Run: `uv run pytest beara_bones/home/tests/test_file_store.py beara_bones/home/tests/test_error_alerts.py`
Expected: the new tests that expect a message FAIL with none sent, and `test_store_trouble_is_not_sent_as_a_failed_page` FAILS with one sent. The last one passes already, by today's general rule; it must still pass afterwards.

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

- Consumes: `vault_store`, `StoreTrouble`, `fake_store`, `s3_error`.
- Produces: `delete_file(storage_key: str, *, clearing_up: bool = False) -> None`. It raises `StoreTrouble` when the store doesn't answer, and also for `NoSuchBucket`: the whole storage area missing says nothing about the file. It is content with `NoSuchKey`. `_remove` goes: `undo_files` calls `delete_file(key, clearing_up=True)`, and still stops at the first failure.

**Decisions:**

- Saving first makes sure of the bucket with the normal limits, then sends with `sending=True`. So a stuck store is found in 3 seconds, not 30.
- `get_user_markdown_raw_contents` lets `StoreTrouble` through and stores nothing. The page then shows the general error page. Carrying on with some notes would also leave a page without its previews in the second cache, `learning:md:…`, for an hour.
- Clearing up after a failed upload doesn't wait for the pause to end. Otherwise the failure itself would stop the clean-up, and a member's file would stay behind where they can't see or delete it.
- `document_delete` removes the preview picture first, and then saves `thumbnail_key=""` before it removes the file. If the file can't be removed, the document has no picture rather than a broken one, and the site makes a new one.
- A file that the store says is missing behaves as it does today everywhere.

- [ ] **Step 1: Write the failing tests**

```python
# test_views.py
def test_a_document_is_not_deleted_when_the_store_does_not_answer(self):
    # client.remove_object raises MaxRetryError; post to document_delete with follow=True
    # the page contains "Not deleted. The vault can't reach its files right now. Try again in a few minutes."
    # it doesn't contain "Document deleted.", and the document is still in the folder's list
    # at +61 s with a client that answers, the same post deletes it
    # subTest: the same with s3_error("NoSuchBucket", 404)
def test_a_document_whose_file_is_already_gone_is_deleted(self):  # safeguard: s3_error("NoSuchKey", 404)
def test_a_refused_delete_leaves_no_broken_picture(self):
    # remove_object answers for the picture and raises for the file: the document stays, with thumbnail_key ""
    # and the folder's page and the picture's address both answer
def test_an_upload_that_fails_at_the_preview_leaves_no_file(self):  # Review Focus 2
    # put_object: the PDF is saved, the preview raises MaxRetryError; remove_object answers
    # remove_object was asked for the PDF's key although the store is paused, and no document is left
def test_a_note_that_cannot_be_reached_fails_quickly(self):
    # fake_store(None), raise_request_exception=False: status 500 in under 5 s
# test_markdown.py
def test_a_half_read_set_of_notes_is_not_kept(self):
    # three notes; the second read raises s3_error("InternalError"): StoreTrouble
    # (today: two of the three come back, and stay so for an hour)
    # at +61 s all answer: all three come back
# test_storage.py
def test_an_upload_to_a_slow_store_is_saved(self):
    # fake_store(piece_delay=10), as goal 7 says: save_file of 1 MiB returns its key
def test_a_stuck_store_is_found_before_the_file_is_sent(self):
    # fake_store(None): save_file raises StoreTrouble in under 5 s
```

- [ ] **Step 2: Run them and see them fail**

Run: `timeout 90 uv run pytest beara_bones/learning -k "not_deleted or already_gone or broken_picture or at_the_preview or quickly or half_read or slow_store or stuck_store"`
Expected: FAIL. The first says "Document deleted.", and the stuck ones are cut off after 90 seconds. Run the others alone too, to see each fail for its own reason. The slow upload and the clean-up after a failed preview may already pass: today's limits are long and there is no pause. Check that they fail without `sending=True` and without `clearing_up=True`.

- [ ] **Step 3: Implement the decisions above.** In `document_delete`, `StoreTrouble` gives `messages.error` with the exact copy and goes back to the folder; the document's row stays.

- [ ] **Step 4: Run the vault's tests and the whole suite**

Run: `uv run pytest beara_bones/learning && make test`
Expected: PASS.

- [ ] **Step 5: Commit** as `Don't say a vault file is deleted when the store never answered`.

---

### Task 6: Rehearse it on the real site, and write it down

**Who:** platform-engineer

**Files:**

- Create: `docs/releases/file-store-outage/rehearse.py`, `rehearsal.md` and `deployment-plan.md` (from `docs/templates/deployment-plan.md`), `docs/adr/0026-the-site-gives-up-on-the-file-store.md`
- Modify: `scripts/with_garage.sh`, `docs/adr/README.md` if it lists the records, `docs/adr/0025-alerts-for-site-errors.md` (one line pointing at 0026), `docs/deployment.md`, `docs/PROJECT_MAP.md:170, 185`

**Interfaces:**

- Consumes: everything above; `scripts/with_garage.sh`, which runs a real Garage.

- [ ] **Step 1: Write `rehearse.py`.** First, `scripts/with_garage.sh` gets `export TEST_STORE_CONTAINER="$container"`. The script takes the folder of the code to run. It starts that code as `docs/deployment.md` does (Granian, `--workers 2 --blocking-threads 4`) on the demo data, with made-up badges in the Garage of `with_garage.sh`.

  It must not be able to touch a live site:

  - It refuses to start if the folder or the repository has a `.env`.
  - It uses a database, a cache folder and a media folder that it makes and removes itself, and listens on 127.0.0.1 only.
  - It pauses and stops only the container named in `TEST_STORE_CONTAINER`.
  - Its made-up member has a random password. Telegram's settings are empty, so messages go to the log, where it counts them.

  Before each condition it empties the badge cache, then asks for 20 badges and `/data` together, twice. It prints how long `/data` took and how many badges were real. Each condition ends within two minutes. A small relay in front of Garage does the slowing, so that the files are real. "Off" comes last, because Garage comes back at another address.

  | Condition                         | How                                                         | Must be true                                            |
  | --------------------------------- | ----------------------------------------------------------- | ------------------------------------------------------- |
  | Healthy, with an upload under way | relay, no delay                                             | 20 real badges, no message                              |
  | Rather slow                       | relay, 0.15 s for each answer                               | 20 real badges, `/data` under 5 s                       |
  | Slower                            | relay, 0.3 s                                                | `/data` under 5 s; count the real badges                |
  | Slow                              | relay, 2.5 s                                                | `/data` under 5 s                                       |
  | Upload                            | 25 MB through the vault, relay adds 10 s to each piece only | saved; opened again, the same bytes                     |
  | Stuck for over a minute           | `docker pause`                                              | `/data` under 5 s, then as fast as healthy; one message |
  | Badges seen before, then stuck    | cache kept                                                  | 20 real badges                                          |
  | Back                              | `docker unpause`, wait 2 minutes                            | 20 real badges; one all-clear                           |
  | Going back                        | `main`'s code with this branch's cache folder               | 20 real badges                                          |
  | Off                               | `docker stop`                                               | `/data` under 5 s, then as fast as healthy              |

- [ ] **Step 2: Run it on `main`'s code, then on this branch.** Unpack `main` with `git archive` into a temporary folder. Give up on a condition after 2 minutes. Put both tables in `rehearsal.md`, with the commit of each and what wasn't checked: the Pi itself, real Telegram, and whether the live web server lets a 25 MB upload through.

- [ ] **Step 3: Write the documents.**
  - ADR-0026: the limits, the cap, the pause and why badges are kept for good; the three approaches; what it costs. When answers take longer than about 0.1 seconds each, again and again, pages stay quick and badges fill in over several visits. A store that fails and recovers over and over sends two messages each time. Two faults with no question between them count as one, so the time in the message can be old. If a big upload fails partway, hidden pieces can stay in the store, and whole files too if the store is still down when the site clears up.
  - `docs/deployment.md`: under "Web server", keep `AT_ONCE` at about half of `--blocking-threads`. Under "Alerts", the two messages and what to do. Under "Operations", replacing a badge by hand means clearing `beara_bones/cache/crests` too; line 803 no longer says "a day each" for badges.
  - `docs/PROJECT_MAP.md`, risk 9: what is fixed, and that the vault's messages are still to come. Risk 3: "Document deleted" is now true, but a deleted note's text can stay among the site's saved copies on the server until part 2.
  - `deployment-plan.md`: no setting, migration or step on the Pi. It names no person, address, exact time or document.
    - **Live checks:** `/healthz`; the badges of a league that nobody opened that day, because pages can be up to a day old; then save, open and delete a small test document in the vault.
    - **Roll back if** a football page takes over 5 seconds twice running, the test document fails twice, or "isn't answering" arrives while the store is running.
    - **The way back:** **Revert** on GitHub. It goes live once its checks pass, at one of the Pi's looks every 15 minutes between 07:00 and 22:45, so merge by early evening. Badges kept by then stay, and the old code reads them as its own. If the site isn't answering at all, the Pi refuses the revert too: `touch .deploy-hold`, `git pull && make deploy`, `rm .deploy-hold`.

- [ ] **Step 4: Run every check**

Run, side by side where they don't share a database: `make coverage`, `make test-site`, `make test-js`, `make test-store`, `make test-e2e`, `uv run pre-commit run --all-files`
Expected: all PASS, with coverage at or above the floor.

- [ ] **Step 5: Commit** as `Record how the site copes without its file store`.

---

## Before the build starts

- Done: the owner approved this plan on 23 December 2026, and agreed to the three recommendations that it is written for.
- The overnight timing from the Pi is in. By day, 2,000 reads took 0.08 seconds at most. If any answer comes near 3 seconds at night, or the store stops for the 04:00 backup while the site is up, go back to the design first.
