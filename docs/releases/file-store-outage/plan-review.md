# Plan review: the site when its file store is in trouble

_23 December 2026. Plan: [2026-12-23-file-store-outage.md](../../superpowers/plans/2026-12-23-file-store-outage.md). Design: [2026-12-23-file-store-outage-design.md](../../superpowers/specs/2026-12-23-file-store-outage-design.md)._

| Reviewer                          | First verdict        | After the changes                             |
| --------------------------------- | -------------------- | --------------------------------------------- |
| Testing (qa-engineer)             | BLOCK                | PASS WITH CONDITIONS; all three blocks lifted |
| Architecture (solution-architect) | PASS WITH CONDITIONS | Not asked again                               |
| Security (security-reviewer)      | PASS WITH CONDITIONS | Not asked again                               |
| Hosting (platform-engineer)       | PASS WITH CONDITIONS | Not asked again                               |

Only a reviewer who blocks the plan is asked again.

## Where the reviewers disagreed

**What to do about clearing up after a failed upload.** The plan stopped the clean-up while the site leaves the store alone, and changed a test to match. Testing found the change accurate, but it lost some protection. Architecture asked to write the cost down. Security asked to let the clean-up through, because a member's file could stay behind where they can't see it. The plan now does what security asked, so that test stays as it is. The cost that is left, a store still down when the site clears up, goes in ADR-0026.

**How a badge should give up its turn.** Architecture and hosting each measured that the plan's rule hid real badges with a healthy store, and offered different rules. The plan combines them: a badge gives up only when no place has come free for half a second, and the rule doesn't touch the vault. In a small model, a page then waited 0.5 seconds with a stuck or slow store, and a vault request got its turn after 1.8 seconds.

## What changed in the plan

- **Tests that proved nothing, or couldn't pass,** are repaired: the four busy-page tests, the half-read notes and the slow uploads. More tests go through the real store library.
- **Messages:** the site's processes share their notes. Each outage sends one message and one all-clear, however long it lasts, and also if Telegram refuses the first try or the site restarts.
- **Vault:** the clean-up above. A refused delete leaves no broken picture. "Document deleted" also isn't said when the whole storage area is missing.
- **Privacy:** the new log line names the kind of error, never a file or a member.
- **Rehearsal:** it can't touch a live site, runs on real files, and now covers the messages and going back.
- **Deployment plan:** checks that look past saved pages, numbers that call for a rollback, and what to do if the site doesn't answer.

## The second round

Testing lifted all three blocks and raised five smaller points. All five led to a change:

- The second half of the healthy-store test now asks the store again.
- **A long queue of badges** could still hold a page: 7.6 seconds in the reviewer's model. The limit they suggested, 3 seconds for each badge, would not help, because each badge waits only briefly and it is the queue that lasts. The plan limits the queue instead, to 4 seconds on end. In the model, no page then waited longer than that at any speed.
- The time of the trouble uses the calendar clock, and the tests move both clocks.
- The message gives the date when the trouble began on another day. ADR-0026 will record the other effect, repeated messages from a store that keeps failing and recovering.
- The pretend store delays every file being sent, whole or in pieces.

## What was turned down, and why

- **Refusing file names over 255 bytes or with unprintable characters** (security, 3). A real Garage took a 1,100-byte name and names with control characters, so the pause that this was to prevent doesn't happen. Long names in Chinese or Japanese, which the store takes, would be refused. The other half was kept: if the store calls one request bad, that starts no pause.
- **A test in the suite with 0.2 or 0.3 seconds for each answer** (testing, 4; hosting, 1). On a busy machine it would fail at random, and the Pi doesn't release a version with a failed check. The rehearsal has 0.15 and 0.3 seconds instead.
- **Clearing a deleted note's saved copies here** (security, 6). It is an older fault outside this design. The owner decided to fix it in part 2, before anyone is invited.

## The owner's decisions

The owner approved the plan on 23 December 2026 and agreed to all three recommendations. They are in the design, under "Changes from the plan review". Security also asks for someone qualified in data protection to look at deleted files that stay in backups. That is already on the project map's list of risks.

## The reports, word for word

### Testing

**VERDICT: BLOCK.** Two planned tests would pass with the feature broken or missing.

**CRITERIA** (planned proof; nothing is built yet. "Rehearsal" means Task 6's run on the real site, whose results table you can read)

| Goal                  | Result    | Proof                  | How you can check           |
| --------------------- | --------- | ---------------------- | --------------------------- |
| 1 Stuck or off        | BLOCK     | F1                     | Rehearsal: Stuck, Off       |
| 2 Slow                | BLOCK     | F1                     | Rehearsal: Slow             |
| 3 Fetched badges stay | Adequate  | "kept for good" test   | Rehearsal: seen, then stuck |
| 4 Real badge returns  | Adequate  | "back after the pause" | Rehearsal: Back             |
| 5 No badge, initials  | Condition | F5                     | A team without a badge      |
| 6 Honest delete       | Adequate  | "not deleted" test     | Stop a test store, delete   |
| 7 Slow upload         | BLOCK     | F3                     | Rehearsal: Upload           |
| 8 Vault gives up      | BLOCK     | F2                     | Open a note, store stopped  |
| 9 Telegram            | Condition | F6                     | Not in the rehearsal        |
| 10 Healthy, no change | Condition | F4                     | Rehearsal: Healthy          |

**FINDINGS**, worst first

**F1, BLOCK. Task 3, `BusyPageTests`: all four pass on today's code.** I ran them with a stand-in store: 4 passed in 2.5 seconds. The healthy test runs first and saves badges 1 to 20. The others then read the saved copies and never ask the store. Run alone, the stuck test hangs.
Change: in `setUp`, clear `caches["crests"]` and call `file_store.reset()`. Run each test alone and together.

**F2, BLOCK. Task 5, `test_a_half_read_set_of_notes_is_not_kept`: it uses the wrong error.** With a lost connection (`MaxRetryError`), today's code already keeps nothing. With an error answer from the store (`InternalError`), today's code keeps 2 of 3 notes, even after recovery. I ran both. The test would fail today only because the error's name differs.
Change: use `s3_error("InternalError")`, expect `StoreTrouble`, then all three after the pause.

**F3, BLOCK. Task 5, `test_a_big_upload_to_a_slow_store_is_saved`: it cannot pass as written.** The fake delays every answer by 3.5 seconds. Saving first checks the bucket (the store's top-level folder) with a 3-second limit, which fails. I confirmed that check fails.
Change: the fake delays only the file pieces. Use 10 seconds, as goal 7 says, in Task 2 or Task 5.

**F4, condition. Goal 10, Tasks 2 and 3: a slightly slow store gives mostly initials.** With a rough version of the plan's gate, 0.08 seconds per answer showed all 20 badges. At 0.3 seconds, 18 of 20 showed initials, five runs out of five. A badge waits only 0.5 seconds for its turn. Today all would show. Reloading would fill them in gradually.
Change: add a 0.3-second test. Then either lengthen the wait, or ask the owner to accept this. The same "busy" rule can give a vault page an immediate error for 5 seconds. Add tests that a vault page waits 3 seconds, even just after a badge gave up.

**F5, condition. Task 3: "no such file" is only faked.** The fake store always finds the file.
Change: let it answer "not found", and test `crest_serve` through the real store library. Also test a first-time badge, where no small copy exists yet.

**F6, condition. Task 4: a second outage within an hour is not reported until the hour is up,** and never if it ends first. Goal 9 has no such exception.
Change: ask the owner, or clear the hourly block when sending "answering again". Add a test where Telegram fails to send. Add the two messages to the rehearsal, with sending faked.

**The three changes to existing tests**

1. **`TestSizedCrests`: fair.**
2. **`test_crests.py`: fair, with one condition.** `_badge` only checks for "max-age", so trouble initials (60 seconds) would pass. Require `max-age=86400`.
3. **Undo-import count, 2 to 0: accurate, but it loses protection.** It no longer proves the clean-up stops at the first failure.
   - Add a test: `delete_file` raises `StoreTrouble`, and is called once for four files.
   - Tell the owner of a new cost. After one brief failure, the three earlier files stay in the store. Today they are removed.

**Other conditions**

- Task 3 step 2 and Task 5 step 2: some tests are safeguards that should pass today (healthy store, no file store, damaged badge, no badge, file already gone). Label them so.
- Task 2: add a case where a request already under way succeeds after another has found trouble. As written, it ends the pause early and can send "answering again".

**What could break:** other vault and badge behaviour is covered by existing tests, apart from the clean-up above.

**NOT CHECKED**

- The full test suite and database tests: no Postgres was answering on port 5432, and I did not start one.
- A real Garage store, the Raspberry Pi, the overnight timing, browsers and Telegram.
- F4 used my own rough gate, so the built one may differ.

No repository files were changed. My experiments are in `/tmp/claude-0/s/984864133305/scratchpad/plan-qa/`. There is nothing private to add.

### Architecture

**VERDICT: PASS WITH CONDITIONS.** The approach holds. In a throwaway build of the plan's rules, a page waited about 0.5 seconds behind 20 badges, with the store stuck or slow. Write conditions 1 to 7 into the plan before building.

"Gate" means the new `home/file_store.py`. "Place" means one of its two turns per process.

#### FINDINGS

**1. Task 5 contradicts itself.**

- `fake_store(3.5)` delays every answer, but saving first checks the bucket with the 3-second limit. Tried: `save_file` failed after 3.0 seconds, so `test_a_big_upload_to_a_slow_store_is_saved` can't pass. A builder might loosen the limit to make it pass.
- **Change:** add `piece_delay` to `fake_store` (Task 2), and use `fake_store(0, piece_delay=3.5)` here. Tried: saved in 3.6 seconds. The rehearsal's upload stand-in (Task 6) must also delay only the pieces.

**2. The tests for goals 1 and 2 can pass without asking the store.**

- pytest runs these tests alphabetically, so "healthy" goes first and keeps badges 1-20 for good. Tried: the slow test and the stuck test's first round then asked the store nothing.
- **Change (Task 3, `BusyPageTests`):** clear `caches["crests"]` in `setUp`, and assert that the fake store was asked.

**3. The 5-second rule hurts a healthy store (Task 2, rule 3; goal 10).**

- Once one badge gives up, everyone else stops waiting. Tried with 0.08-second answers and one upload running: 75 of 100 badges became initials.
- It also catches the vault, which the design says waits 3 seconds. Tried: a vault request was refused at once, although a place came free 1.5 seconds later. Someone pressing Save then would lose their typing.
- **Change:** "The rule applies to badges only, and starts only if no answer came back while that badge waited." Tried: 25 initials instead of 75, the vault got in, and pages still waited 0.5 seconds. Add a test for each half, and an upload to the rehearsal's "Healthy" row.

**4. A long outage repeats its message every hour (Task 4; goal 9 allows two of each).**

- `_is_new` forgets after an hour (`beara_bones/home/error_alerts.py:26`). Tried: 8 identical messages in 8 hours from one process.
- **Change:** don't call `tell` while `file-store-told` is set. Set that note only once Telegram has accepted the message, so a failed send is retried. Test a 3-hour outage.

**5. If saving fails but reading works, nobody is told (Task 4).**

- A full disk could do this. Each good read ends the "trouble", and `_report` ignores `StoreTrouble`. Tried: 20 failed saves, no messages. Today the first would send one.
- **Change:** `_report` stays silent for `StoreTrouble` unless it came from `sending=True`. A stuck store is normally caught by the bucket check first, so it stays silent. This narrows goal 9, so **the owner must agree**.

**6. A refused delete can break the preview (Task 5, Step 3).**

- `document_delete` removes the preview picture first (`beara_bones/learning/views/documents.py:303-305`). If the store fails between the two, the document stays but points to a missing picture. Tried: the preview then raises an uncaught error, so the folder shows a broken picture and the owner gets alerts.
- **Change:** after deleting the picture, save `thumbnail_key=""` before deleting the file. The existing code can then make a new one. Test it.

**7. Task 6 leaves gaps.**

- `scripts/with_garage.sh` doesn't pass on the container's name, which `docker pause` needs. Its port is random, so it may change after `docker stop`. **Change:** export the name, and run "Off" last or in a fresh container.
- `docs/PROJECT_MAP.md:170` (risk 3) still says a member sees "Document deleted" when the store is down. `docs/deployment.md:803` says badges are kept "a day each". **Change:** update both.
- After a failed import, the clean-up is now refused during the pause, so whole files can stay behind, not only hidden pieces. **Change:** say so in ADR-0026.

**Minor: a mistyped store setting.** Tried with an invalid bucket name: the badge raised an error, where today it shows initials. In `crest_serve`, treat any other error like trouble: initials for 60 seconds, nothing kept, and a logged error.

**Coverage and order:** every goal has a task. Tasks can be built and undone in the order given. I found no simpler approach that meets goals 1 and 2.

#### CHECKED

- **Read:** the plan, design, trio review, project map, ADRs 0023 and 0025, the named code and tests, test settings, deployment guide, and the installed `minio` 7.2.20.
- **Confirmed:** `minio` reports "no such file" as the plan assumes, and deploying doesn't clear the badge cache.
- **Ran:** a private prototype of the gate, badges, messages and vault storage, against a fake store.

#### NOT CHECKED

- The Pi, its night-time speed, and real Garage. My 0.08 seconds is the slowest daytime reading, so finding 3 should be rarer live.
- The rehearsal and `make test-store`: Docker wasn't running here, and `rclone` isn't installed.
- The full test suite, type check and browser tests.
- Whether the live web server accepts 25 MB uploads. The project map doubts it, so goal 7 may not hold live.

### Security

**VERDICT: PASS WITH CONDITIONS**

"Tried" means I ran the plan's gate rules as a prototype against a stand-in store.

**FINDINGS** (1 to 6 are conditions)

1. **A failed upload can leave a private file behind.** Task 5, `undo_files`; "Existing tests", item 3.
   - A failure starts the pause, and the pause then blocks the clean-up. The PDF stays, and the member can't see or delete it.
   - Sure, tried: one 3.5-second answer before the preview was saved left the whole PDF. Today's code completed that upload.
   - **Change:** give `ask_store` a `clearing_up=True` option that skips the pause but still takes a place and keeps the short limits. Only `undo_files` uses it, and it still stops at the first failure. Tried: nothing was left. By my reading, `call_count` then stays 2, so drop test change 3. Add a test for this case.

2. **The rehearsal could touch the live site.** Task 6, step 1.
   - `scripts/with_garage.sh:12,35` never tells the script it runs which container is its own, so "pause" and "stop" could pick the wrong store.
   - Settings missing from the environment are filled from `.env` (`settings/base.py:14`), including the database and Telegram. Demo data can't be removed from a live database.
   - Possible: it depends on how the script is written and where it is run.
   - **Change:** export `TEST_STORE_CONTAINER` from `with_garage.sh`, and act only on that name. `rehearse.py` must refuse to start if `.env` exists. It must use its own database and cache folder, blank Telegram settings, 127.0.0.1 only, and a random password for its made-up member.

3. **One member's file name could pause the store for everyone.** Task 2, rule 5; `learning/forms.py:192`.
   - A name the store refuses counts as "trouble". Uncached badges and all vault files then stop for a minute in that process. Repeating it could send the owner a false alarm.
   - The pause: sure, tried. The false alarm: from reading. Real Garage's response: not checked.
   - **Change:** in `validate_upload_file`, refuse names over 255 bytes or with unprintable characters, using the existing "Invalid filename." In rule 5, a 400, 413 or 414 reply concerns that one request: no pause. Badges still show one-minute initials. Test both.

4. **"Document deleted" can still be untrue.** Task 1, `is_missing`; Task 5, `delete_file`.
   - `NoSuchBucket` (the whole storage area is missing or misnamed) counts as "already gone". The record goes while the file may remain.
   - Sure, tried. Unlikely, but it breaks goal 6.
   - **Change:** `delete_file` accepts only `NoSuchKey` as gone. `NoSuchBucket` gives the "Not deleted" message. Add a test.

5. **The new warning would log private file names.** Task 2, rule 5.
   - The error's text holds the store's address, the member's number and the file name. Logs get pasted when asking for help.
   - Sure, tried. Today's error traces already hold this; the plan adds another copy.
   - **Change:** log only the error's type and the store's code, as `what_happened` in `store_timing.py` does. Test that a file name never appears in that line.

6. **A deleted note's text stays on the server.** `learning/markdown_utils.py:249-272`, which Task 5 edits.
   - Deleting never clears the cache (saved copies). An expired copy stays on disk until the cache fills up.
   - Sure, tried: still there a simulated week later. This exists today.
   - **Change:** keep one entry per member and one per document, under fixed names, and delete both in `document_delete`. Otherwise the owner accepts it, and Task 6 adds it to risk 3 in the project map.

**Smaller, not conditions**

- Certificate checks hold: an unknown certificate was refused (tried). No planned test protects this, so assert `ca_certs` and `cert_reqs` in Task 2's limits test.
- `deployment-plan.md` will be public. Leave out names, the exact release time, server addresses and the title of the note used for checking.

**Held, from reading:** the Telegram texts carry no personal details. Checks that a document belongs to the member are unchanged. Visitors can request badges only for known teams, and I found no way for them to start a pause on a healthy store.

**NEEDS A HUMAN**

- Someone qualified in data protection: deleted files stay in off-site backups (ADR-0015), and members aren't told.
- The owner: decide finding 6.

**NOT CHECKED**

- Real Garage (not available here), the Pi, and live web server settings.
- Full pages with a database: I called the vault's code directly.
- Git history for secrets, and known faults in packages. The plan adds no package.

I found nothing that needs a private section.

### Hosting

**VERDICT: PASS WITH CONDITIONS**

The site can release this itself: no new setting, package, database change or step on the server. Conditions 1 to 5 go into the plan before building. I built the plan's rules privately and ran them with two web processes of four slots each.

**FINDINGS**

**1. A healthy store can still show initials (Task 2, rule 3, line 157). Breaks goal 10.**
One badge missing its half-second turn stops all waiting for five seconds.

- At 0.08 seconds an answer, one early run lost 2 and then 8 of 20 badges. Eleven later rounds of 20 lost none.
- With 40 badges at once, two of three rounds lost some.
- On a busy machine, all ten runs lost some. At 0.005 seconds, none did.

`test_a_healthy_store_shows_every_badge` would therefore fail at random, and the Pi refuses a version with a failed check (`scripts/self_deploy.py:211`).

_Change rule 3 to:_ "Give up only when no place has come free for `wait` seconds. Only that starts the five seconds without waiting." With this, no healthy run lost a badge. With a stuck or 2.5-second store, the page took 0.5 seconds. Add a test at 0.2 seconds an answer: every badge shows, page under 5 seconds (I measured 4.0).

**2. One test can't pass (Task 5, lines 343 and 365).**
The bucket check allows 3 seconds, but the pretend store answers after 3.5. Tried: it gives up at 3.0.
_Change:_ give `fake_store` a separate `piece_delay`, used only for upload pieces. Use it in both big-upload tests.

**3. The owner may hear nothing, or the same thing every hour (Task 4, lines 291–292).**

- Each process counts failures alone. Two tries by one member can reach different processes: in one of five trials, no message went. The general "page failed" message is off for store trouble too.
- A long outage repeats the first message hourly (tried with a shortened hour).
- "Told" is noted before Telegram accepts the message.

_Change:_

- Keep the start time in the shared cache (files both processes read), as `file-store-since`.
- A failed question in any process, 60 seconds or more later, sends the message, unless `file-store-told` exists.
- Set `file-store-told` only once Telegram accepts.
- Every answer deletes both notes. If "told" was there, send the all-clear, and put the note back if sending fails.

Apart from the Telegram-acceptance parts, I tried this: one message and one all-clear in all seven trials. Add tests for two processes failing once each, an outage over an hour, and Telegram refusing.

**4. The rehearsal can't run as written (Task 6, Steps 1–2).**

- `scripts/with_garage.sh` doesn't pass on the container's name, which `docker pause` needs. Add `export TEST_STORE_CONTAINER="$container"`, and list the file.
- After `docker stop` and `start`, the store's address changed (port 32768 became 32769). Run "Off" last.
- The pretend store always returns the same 3,000 bytes, so "opens again" proves nothing. Put a slowing relay in front of Garage and compare the file.
- `main` lacks the new test files. Unpack it with `git archive` into a temporary folder, and let `rehearse.py` take that folder.
- Messages aren't rehearsed. Add a row with `ERROR_ALERTS` on and no Telegram settings: the log shows each text. Count them.
- Add "Going back": `main`'s code with this branch's saved badges. One badge worked when I tried.

**5. The deployment plan is too thin (Task 6, Step 3).**

- `/data` proves little: old copies last up to a day. Check a league nobody opened that day, then save, open and delete a small test document.
- Roll back if a football page takes over 5 seconds twice running, the test document fails twice, or "isn't answering" arrives while the store is running.
- Say that a revert goes live only after its checks pass, at a 15-minute look between 07:00 and 22:45. Merge by early evening.
- If the site isn't answering, the Pi refuses the revert too (`self_deploy.py:191`). Give the by-hand steps: `touch .deploy-hold`, `git pull && make deploy`, `rm .deploy-hold`.

**6. Smaller points.**

- Task 2's 0.2-second limits may fail on a busy machine. Ask with a 3-second wait and require under 1.5.
- `docs/deployment.md:803` still says badges are kept "a day each".
- New waits add roughly 40 seconds, run twice on GitHub (estimate). Acceptable.

**THE WAY BACK**

Press Revert on the pull request in GitHub and merge it; the Pi puts the old version back once the checks pass, and nothing is lost. If the site isn't answering at all, someone must sign in to the Pi and follow the by-hand steps.

**NOT CHECKED**

- The Pi itself, and the store at night.
- The full site with its database: my trial used a simple page.
- How long GitHub's checks take, so how long a revert takes.
- Real Telegram delivery.
- Whether the live web server accepts 25 MB uploads.
- No rollback has been rehearsed.

### Testing, second round

**VERDICT: PASS WITH CONDITIONS.** All three BLOCKs are lifted. This is a check of the plan's text; nothing is built yet.

**The three BLOCKs**

1. **Busy-page tests reading saved badges: lifted.** The badge cache (saved copies) is cleared before each test, and each test checks the store was asked.
2. **Half-read notes using the wrong error: lifted.** `InternalError` is the case today's code gets wrong.
3. **Slow upload that could not pass: lifted.** Only file pieces are now delayed, for 10 seconds as goal 7 says.

**New problems, worst first**

1. **Task 3, `test_a_healthy_store_shows_every_badge`: its second half can pass without the feature.** The first round saves all 20 badges. "And again while another thread holds a place" then never asks the store.
   Change: clear `caches["crests"]` again or use teams 21-40, and check the store was asked.

2. **Task 2, rule 3: no upper limit on a badge's wait.** While places keep coming free, badges keep queuing and hold up pages. In my model of the rule, at 0.2 seconds an answer, 20 badges held a page for 3.5 seconds and 40 badges for 7.6. The design's "pages stay quick" does not hold there.
   Change: add an overall limit, such as 3 seconds, and a test with 40 badges. Or tell the owner.

3. **Task 4: the plan does not say which clock `file-store-since` uses.** It must be the calendar clock (`time.time`). The pause's clock (`_now`) restarts when the machine restarts, so a saved time could stop the message being sent.
   Change: say so, and have the tests move both clocks. As written, moving only `_now` would not make the trouble look 60 seconds old.

4. **Task 4: two effects the owner should know.**
   - A store that fails and recovers repeatedly sends a new pair of messages each time.
   - Badges are now kept for good, so the store may rarely be asked. Two brief faults days apart, with no answer between, send "isn't answering" with the old time and no date.

   Change: add the date when it is not today, and record both effects in ADR-0026 (the decision record).

5. **Task 2, `fake_store`: "pieces of a file" is unclear.** A 1 MiB upload (Task 5) is sent whole, not in pieces. A fake that delays only multi-part pieces would let the test pass without the longer sending limit. The plan's step 2 check should catch this.
   Change: say any file upload counts as a piece.

**NOT CHECKED**

- No new tests were run against built code, and I did not rerun the full suite.
- Problem 2 comes from my own small model, not the site.
- A real store, the Raspberry Pi, the overnight timing, browsers and Telegram.

No repository files were changed by me, and I created no database. Experiments are in `/tmp/claude-0/s/984864133305/scratchpad/plan-qa/`. There is nothing private to add.
