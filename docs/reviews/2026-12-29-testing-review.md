# A review of the tests

29 December 2026. This replaces the review of 21 December, which is in this file's history. Everything here was measured again on `main` at `a9c9861`, with the internet block described below, except where it says otherwise.

The first review asked why the tests took more than 15 minutes on the Raspberry Pi, whether their quality was falling as they grew in number, and how to get a set of tests with no dead weight.

## In short

- **The tests are in good shape.** All of them pass. They run 95% of the code, and the build fails below 90%.
- **They are no longer slow for their size.** There are more than twice as many as on 21 December, and they take less time, because they now run side by side.
- **Most of the first review's advice has been taken.** With this review comes one more point: no test can reach the internet.
- **The weakest spot is the same as before:** exact limits and sums, such as where a long Telegram message is cut. The code there works, but a small mistake in it could slip through.

## Then and now

|                                     | 21 December                                   | 29 December                |
| ----------------------------------- | --------------------------------------------- | -------------------------- |
| Tests, without the browser ones     | 633                                           | 1,370                      |
| Browser tests                       | 24                                            | 137                        |
| Full run, without the browser tests | 7 min 20 s, one at a time                     | 5 min 58 s, side by side   |
| Browser tests                       | 60 s                                          | 3 min 17 s, side by side   |
| Code that the tests run             | 94%, but the command always ended in an error | 95%, and the command works |
| dbt runs in one full run            | 93                                            | 148                        |
| dbt's own unit tests                | 28                                            | 34                         |

dbt is the program that works out the football tables. Times are from a cloud computer with four cores, not the Pi. On GitHub the full run without the browser tests takes 5 to 13 minutes.

A few tests are counted more than once here: one test function can run with several inputs.

## Do the tests notice mistakes?

The check makes one small mistake at a time in the code, such as `<` for `<=` or 1 for 2, and runs that part's own tests. If they still pass, the mistake was missed. A miss isn't always a fault: some of these mistakes make no difference to anybody.

| Part                                                 | 21 December | 29 December     | What still gets through                                       |
| ---------------------------------------------------- | ----------- | --------------- | ------------------------------------------------------------- |
| Team ratings (`football/elo.py`)                     | 100%        | 46 of 46 (100%) | Nothing                                                       |
| Run summaries (`data/batch_report.py`)               | 88%         | 18 of 18 (100%) | Nothing                                                       |
| Which season is current (`football/seasons.py`)      | 58%         | 16 of 17 (94%)  | Little                                                        |
| Raw downloads (`football/raw_store.py`)              | 82%         | 51 of 57 (89%)  | Little                                                        |
| Clearing out old downloads (`football/retention.py`) | 81%         | 19 of 22 (86%)  | Little                                                        |
| Downloading (`football/extract.py`)                  | 67%         | 44 of 61 (72%)  | When to warn that the supplier's allowance is nearly used up  |
| The Pi's live figures (`home/vitals.py`)             | 62%         | 29 of 40 (72%)  | Which temperature sensor to read                              |
| Telegram messages (`football/notify.py`)             | 59%         | 25 of 37 (68%)  | Where a long message is cut, and the "N more lines" count     |
| "5m ago" (`data/templatetags/pipeline_time.py`)      | 67%         | 25 of 40 (62%)  | The exact minute, hour, day or week where the wording changes |

Compare the two columns with care. The script was written again, so it doesn't make quite the same mistakes. It tried at most 70 in each part. The last part was judged by one test file only, so its real figure may be higher. Two parts of the first review went with the learning vault.

## What has been done

- **The coverage command works,** and its limit is enforced.
- **Tests run side by side,** and use a quick way to store passwords, as only tests may.
- **The full tests run on each push,** not on each commit.
- **The old data import, the `MINIO_*` settings and the old command name are gone.**
- **The football sums are tested on many made-up results,** not only on chosen examples.
- **The tests can't reach the internet.** One that tries now fails and names the address. A full run was recorded first, with every program that it started: no test tried. The block is there for the next one, because a real request would use the owner's key and allowance. See [`tests/no_internet.py`](../../tests/no_internet.py).

## What is left

In this order. None is urgent, and visitors would notice none of them.

1. **Test the exact limits** in the four weakest parts of the table above. This is the only point that makes the tests better at their job.
2. **Remove `db_counts`,** the command that helped with the move from MariaDB, with its tests. The move is finished.
3. **Remove or join up tests that add nothing:**
   - `test_ensure_bucket_creates_when_missing` is there twice, in `tests/test_football.py`.
   - `test_get_client_returns_s3_client` checks only that something came back.
   - `test_serving_marts_are_in_publish_order` repeats the start of a list.
   - `FixtureMigrationTests` guards a database change that is long done.
4. **Mend a test that depends on the computer's speed.** `test_elo_model_builds_twenty_thousand_points_in_seconds` fails if a build takes over 5 seconds, so it could fail on a busy computer.
5. **Give old names a rest.** `test_matches_legacy_elo_…` and `test_short_names_match_python` are named after code that is gone.
6. **Make fewer dbt runs, if the time starts to matter.** Most of the time still goes there: 91 of the 148 runs build every table again. Sharing builds between tests would save the most, but takes about a day, and shared data can make tests depend on each other. At 6 minutes it isn't worth it yet.

## What not to do

- **Don't chase 100% coverage.** The table above says more about quality than the last 5% would.
- **Don't replace dbt or the data checks with stand-ins.** Running the real ones is the strength of these tests.
- **Don't remove dbt's unit tests or the browser tests.** Each catches things that the others can't.

## What wasn't checked

- The Pi's own time for a full run.
- The mistakes check on the rest of the code: it covers nine files.
- Every test by eye. The lists above come from searches and from checking each point of the first review.
- The internet block doesn't see the browser, or any other program that a test starts.

## How it was measured

- **Times and counts:** `make coverage`, `make test-site` and `make test-e2e`, one after another, with the internet block on.
- **dbt runs and internet attempts:** one full run with a small recorder in every Python program. The recorder was tried on two real attempts first, and saw both. Twelve database tests couldn't start in that run, because of its settings, so `tests/test_serving.py` was recorded again by itself. The 148 counts each test once.
- **Mistakes check:** a script that changes one thing in a scratch copy, runs that part's tests, and puts it back.
