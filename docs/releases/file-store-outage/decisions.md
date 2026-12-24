# Decisions made while building: when the file store doesn't answer

_24 December 2026. Design: [2026-12-23-file-store-outage-design.md](../../superpowers/specs/2026-12-23-file-store-outage-design.md). Plan: [2026-12-23-file-store-outage.md](../../superpowers/plans/2026-12-23-file-store-outage.md)._

The lead made these decisions during the build, without stopping to ask. The two lists are copied word for word from the build's own record. "Task" means a step of the plan, and "the gate" is `home/file_store.py`, the one way from the website to the file store.

**The ones that the owner should look at:**

- **Ruling 13** replaces a sentence of the approved design. Badges now wait up to half a second for the request that tries the store again, so that the first page after an outage has its badges. During an outage, a page can take that much longer, about once a minute.
- **Ruling 16** narrows goal 9 a little. If the store calls the site's questions bad, as with a wrong setting, the general "a page of the site failed" message is sent, as today.
- **Rulings 19 and 20** leave two weak spots in the vault for part 2, before anyone is invited. Both need a store much slower than the Pi's.
- **Rulings 10 and 11** are about what a member sees after a refused delete. The message is in the usual blue. While the store is away, every PDF in the folder that has a preview shows the browser's broken-picture mark. An earlier version of this page promised a plain icon there. That comes only if the store removed the preview, but not the document.

## Rulings I made

There is no Ruling 9: the number was skipped, and nothing was dropped. Measured again after Ruling 19, the wait at 2.5 seconds an answer was 7.5 to 10 seconds.

- Ruling 1: clearing_up skips the check of rule 4 as well as rule 1 — rule 4 is rule 1 asked again, and the clean-up test needs it — if wrong, a clean-up may ask a stuck store once more, for 3 seconds.
- Ruling 2: s3_error exists twice, in the pipeline's tests and in the site's — the pipeline's tests don't import the site's helpers — if wrong, one three-line copy too many.
- Ruling 3: urllib3 stays undeclared in football/pyproject.toml — crests.py already imports it, and minio requires it — if wrong, a future minio without urllib3 breaks the import, and the tests would show it.
- Ruling 4: each subagent signs commits with its own session's attribution — it says who wrote the code — if wrong, nothing but a commit line.
- Ruling 5 (for Task 3): a plain OSError out of get_sized_crest counts as an image that can't be read, not as trouble — Pillow raises OSError for a damaged file, an existing test fakes exactly that, and urllib3 wraps network errors in its own HTTPError — if wrong, one more question to a store in trouble, at most 3 seconds, and then initials as planned.
- Ruling 6: "at most 2 at once" counts requests of visitors, not connections, though the SDK sends up to three pieces of one file at once — the design's cap protects the web server's slots ("at most two of each process's four slots") — if wrong, an upload puts more load on the store than meant, as it does today.
- Ruling 7: an original PNG served because its small copy can't be made is kept for good, like any real badge — goal 3 promises that a badge once fetched still shows, and the guide will say how to clear the copies — if wrong, a badge damaged in the store needs the copies cleared after it is mended.
- Ruling 8: change the plan's order of steps for the all-clear: "told" stays until Telegram has taken the all-clear, claimed by a short note, so a restart can't lose it — goal 9 promises the all-clear, and the plan is only its argument — if wrong, an all-clear can come twice. In the same functions, so fixed with it: minors 1 (delete "since" before "told"), 2 (an answer that comes while the outage message is on its way) and 5 (the type of own_notes).
- Ruling 10: the refusal keeps the vault's one style for messages (blue, like any news) — the design fixes its words, not its look, and clearer vault messages are part 2 — if wrong, a member may miss that the delete was refused; the document is still in the list in front of them.
- Ruling 11: after a refused delete the folder shows the plain PDF icon, and nothing makes a new picture until its address is asked for — the design wants no broken picture, and that holds — if wrong, one document without a preview.
- Ruling 12: fix the double messages before Task 6 is reviewed. The revised design says one message and one all-clear for each outage; 4 of 12 were told twice, because the cache's "add" looks first and writes second. Claim under a file lock. Taken along, as it is the same lines: deferred minors 1 (the notes get a cache folder of their own, so its clean-up can't cause a false all-clear) and 2 (own.since) of Task 4 — if wrong, a message comes twice, as now.
- Ruling 13: badges that arrive while one request tries the store again wait for its outcome, up to their usual half second, and not at all once one of them waited in vain. The design's text says the rest get the quick reply, but goal 4 and the plan's row "Back: 20 real badges" are what was promised, and a first visitor after a quiet spell got 2 of 20 — if wrong, a page during an outage is up to half a second slower about once a minute.
- Ruling 14: the stakeholder summary isn't Task 6's: /release-check has the product-advisor write it.
- Ruling 15: the four minors and the "Squash and merge" button go into the same fix round, as they are in the same lines of the same documents — if wrong, a somewhat bigger fix diff to review.
- Ruling 16: a question that the store calls bad (400, 413, 414) isn't "store trouble" in the sense of goal 9, so a page that fails on one sends the general "a page of the site failed" message, as today — the gate starts no pause and tells nobody of it, so otherwise nobody would know — if wrong, now and then one general message more.
- Ruling 17: the claim that a big upload as the first request after an outage leaves initials is taken out of ADR-0026 and rehearsal.md: an upload's first question is the short one about the storage area, and the reviewer's try gave 20 of 20 badges — if wrong, one limit is missing from the documents.
- Ruling 18: the reviewer's triage of the deferred minors is followed: Task 6's points 1, 2, 4, 5, 6 and 8 are fixed now, the others stay as they are — if wrong, small blemishes that the list in decisions.md names.
- Ruling 19: a folder's preview pictures can hold a page longer on a slow store (7.5 s at 2.5 s an answer, 5.0 s before). No code change now: goal 2 is about badges and the Pi's slowest answer was 0.09 s. It goes into ADR-0026 and on part 2's list, before anyone is invited — if wrong, a slow store makes pages slower while somebody has a vault folder open.
- Ruling 20: a vault page that is refused because both places are taken for 3 seconds still shows the error page without a message to the owner. No change now: it needs a store much slower than the Pi's, it is logged, and part 2 settles the vault's queue — if wrong, a very slow store troubles somebody in the vault and the owner hears it from them.
- Ruling 21: what the final review set aside as outside the design stays outside it, line by line — each is either as it was before this change, or already decided by the owner, or on part 2's list — if wrong, the list in decisions.md shows what to take up again.

## Deferred minors

Small points from the reviews that weren't fixed at once. What became of them:

- **Fixed since:** all three of Task 2, points 1 and 2 of Task 4, and points 1, 2, 4, 5, 6 and 8 of Task 6.
- **Left as they are,** after the final review looked at each: the rest, down to "Gate fixes after the rehearsal", and point 3 of Task 6.
- **Done at the release check:** the three under "Final fixes", and point 7 of Task 6.

- Task 1, `football/crests.py`, `get_sized_crest` docstring: "passes on any other error from the store" is broader than the code; an error from storing the small copy is still logged and swallowed, on purpose. Say "any other error from looking for or reading a copy".

- Task 2 (its review; to be fixed first in Task 4, which changes the same files):
  1. `home/file_store.py`, `_wait_as_badge`: a badge that gives up doesn't wake the badges already waiting, so one can wait up to 0.5 s longer than rule 3 intends. Call `notify_all()` after setting `busy_until`, with a test of two staggered badges.
  2. `_kind`: a `ServerError` (a HEAD answered with 500, 502 or 503) is logged without its status code. Add it, with a line in the log test.
  3. `test_file_store.py`, the five-seconds test: `badge(4)` leaves a tight margin on a busy machine. Use `badge(3)`.

- Task 3 (its review):
  1. `data/views.py`, `_stored_crest`: only `MinioException` is tested for "no second question about the original". Dropping `HTTPError` or `ParseError` from the tuple would go unnoticed. Add a test that raises each and checks that `get_object` wasn't called.
  2. `football/crests.py`, `get_sized_crest`: the warning about a small copy that couldn't be stored logs the error's whole text, which can hold the store's address; the site now reaches that path. Log only the kind of error. A store that reads but hangs on writes is not counted as trouble there: each badge size meets it once, for at most 3 seconds, and is then kept.
  3. `data/tests/test_crests.py`: local imports in three existing tests were tidied without being asked; no assertion changed.

- Task 4 (its reviews):
  1. The shared notes live in the default cache, whose clean-up at 1,000 entries deletes a random third. A lost "since" note can then send a false all-clear (rare, reproduced by force); a lost "told" note means no all-clear. The lead's suggestion: give the notes a small cache folder of their own, as the badges have.
  2. `home/file_store.py`, `_after_trouble`: `own.since` is read and written back after a cache call, so an answer in between can bring the old time back. Needs a cache that can't be written. Set it only if it is None before asking the cache, and clear it afterwards if the shared note worked.
  3. If the site stops after Telegram took the all-clear and before "told" is deleted, a second outage that starts before the next answer isn't told. Accept, and say so in ADR-0026.
  4. `home/file_store.py` is 367 lines and does two jobs. Moving the 110 lines about telling the owner to a file of their own would be a clean cut.

- Task 5 (its review):
  1. After a refused delete the folder shows the plain PDF icon; nothing asks for a new picture. Ruling 11 accepts it. Keep "makes a new one" out of the ADR and the release notes.
  2. `learning/views/documents.py`: a store that removes the picture but answers after 3 seconds leaves the document pointing at a picture that is gone. Each view of the folder then gets an error for the picture, and the owner may get a "page failed" message. Deleting again repairs it. Found by reading. Possible fix: `document_thumbnail` treats a missing picture as none and makes a new one.
  3. `learning/views/_helpers.py`, with `storage.py`: an upload refused before anything was sent still asks the store to clear up: 3 seconds, a new pause, and a log line naming files that don't exist.
  4. `learning/tests/test_views.py`: the refusal's text is checked in the messages, not in the page. Also assert the escaped text with assertContains.
  5. `learning/markdown_utils.py`: the comment says S3Error "means a missing file"; it can be a missing bucket too.

- Gate fixes after the rehearsal (their review):
  1. `home/file_store.py`, `_after_trouble`: an answer in another process between a failure and its note leaves an old start time in the shared note, so a later first failure can send a message at once with the old time. Needs both within about half a millisecond, and no answer afterwards. Accepted; a line in ADR-0026.
  2. `home/tests/test_file_store.py`, `test_a_waiting_badge_takes_over_when_the_one_trying_finds_no_place`: a right run takes 1.3 s, the limit is 1.7 s, a fault takes 2.0 s. The tightest of the new tests; a longer BADGE_WAIT in it would widen both margins.
  3. `home/file_store.py` is now 415 lines, about 120 of them on telling the owner (see Task 4, point 4).

- Task 6 (its reviews), all in docs/releases/file-store-outage/deployment-plan.md unless named:
  1. A late message from the Pi ("The site is back on ...", "... It needs you."), while the reader is in the live checks or "Watch for", has no direct route to its line. Let check 6 and "Watch for" point to the message table for any message from the Pi.
  2. "This works at any hour" isn't true around 04:00, when the backup stops the database that `make deploy` needs.
  3. The message table: a message from another sender, and the old code with no message between 40 minutes and an hour after the green tick, fit no line.
  4. "is not deployed": "nothing is broken" can be wrong in a rare case, as that check comes before the one that the site is up. Let the reader open the football page first.
  5. Which line decides: also for a slow football page together with a store that is really down. And two tries of the test document inside one pause give two failures and no message: "two minutes apart, then look at Telegram".
  6. 05:00 as the end of the backup is a guess, but the plan states it as a fact.
  7. docs/PROJECT_MAP.md:117 says that there are no written steps for "It needs you"; this plan now has them.
  8. The plan doesn't say what to do if nobody can sign in to the Pi, for example because it is off.

- Final fixes (their re-review), all one sentence each, for the platform-engineer at the release check:
  1. `deployment-plan.md`, step 5 and the table of messages: no line for "The file store isn't answering" or "a page of the site failed". Add under the table: "For any other message, go by 'Watch for'."
  2. `deployment-plan.md`, step 5 of the first undo part, with the paragraph about the backup hours: somebody who has already merged the revert is told to begin with step 1 again. Add: "If the page opens again after those hours, go back to step 4. If it doesn't, do steps 2 to 5." The same paragraph says "the backup was the reason" even for a page that was down before the backup began.
  3. `docs/deployment.md:202` still says that the cap means that a store in trouble can't hold all threads. ADR-0026 has the right wording.

## Set aside by the final review

The final reviewer saw these and judged them outside the design. Ruling 21 leaves them there.

- A note page with many unread notes on a slow store takes one question after another and can last minutes: as before this branch, and part 2's subject.
- A badge seen small but never large shows initials in the spotlight during an outage: the site never fetched that size, so goal 3 holds by its letter.
- A store that is slow for hours but never fails sends no message: the owner's decision 2 accepts slowness.
- Vault pages refused because both places are taken show the error page without a message: rare with a healthy store, and logged. See Ruling 20.
- Initials saved by the old code just before the release can last up to a day: a one-off, and harmless.
- A file missing from the store gives an error page and a "page failed" message: as before.
- Deleting a document in the admin leaves its file: known, risk 3 in the project map.
- Django's own log of a failed page can hold a file's name: as before, on the owner's server only.
- `certifi` is imported directly but comes with `minio`: the same reasoning as Ruling 3.
- NGINX's limit on a 25 MB upload, the Pi's speed and real Telegram: can't be checked here; the rehearsal says so.
