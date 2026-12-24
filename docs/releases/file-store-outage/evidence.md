# Evidence: when the file store doesn't answer

_Release check of 24 December 2026. [Design](../../superpowers/specs/2026-12-23-file-store-outage-design.md), [decisions](decisions.md), [deployment plan](deployment-plan.md), [rehearsal](rehearsal.md)._

**All ten goals are met, and no reviewer blocks the release.** Security and user experience passed it without conditions. Testing and the release review passed it with conditions, which are listed under "Before the merge".

## Tests

**Version tested:** commit `7f299ed`, which adds the guard described under "After the approval". Every commit after it changes only documents in this folder.

| Command                                                                  | What it covers                                                | Result                                                                                                             |
| ------------------------------------------------------------------------ | ------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| `make coverage`                                                          | The full suite, with the coverage floor of 90%                | 1,204 passed, 47 skipped, 93% covered                                                                              |
| `make test-e2e`                                                          | The site in a real browser                                    | 29 passed, 1 skipped                                                                                               |
| `make test-store`                                                        | Against a real file store (Garage)                            | 24 passed                                                                                                          |
| `make test-site`                                                         | The site with only the packages that the live site installs   | 389 passed, 2 skipped                                                                                              |
| `make test-js`                                                           | The JavaScript                                                | 16 passed                                                                                                          |
| `make lighthouse`                                                        | Speed budgets                                                 | passed                                                                                                             |
| `make typecheck`, `pre-commit run --all-files`, `makemigrations --check` | Types, style, secrets, and that no database change is missing | passed                                                                                                             |
| `make dbt-checks`                                                        | The structure of the data models                              | not run here, as it needs a website that is blocked in this environment. **Passed on GitHub**, on the pull request |

The full suite ended with:

```text
1204 passed, 47 skipped, 48 warnings in 341.09s (0:05:41)
```

- **The skipped tests** are the browser tests and those against a real file store, which run by commands of their own (above), and one that only `make test-site` runs.
- **The browser** was a slightly older Chromium than the one the project names. GitHub uses the right one.
- **`make lighthouse` needed a second try.** At the first, the browser failed to record the eighth of nine page loads ("NO_NAVSTART"), and the check stopped there. The second measured all nine, and all kept to their budgets. It passed on GitHub too.
- **Earlier runs failed** at the start of the release check, because the test database wasn't running. Two more failed because the suite was split wrongly between two databases. None of these was a fault in the code.

## The rehearsal, once more

The whole site was run again without its file store, as in [rehearsal.md](rehearsal.md), on commit `48e6ead`. It wasn't repeated after the guard, which changes nothing on a site with a file store. All 12 conditions came out as they should:

| The file store is                    | A football page took | Before this change                   | You would have been told        |
| ------------------------------------ | -------------------- | ------------------------------------ | ------------------------------- |
| Stuck                                | 0.44 s               | over 120 s, where we gave up waiting | once, and once when it was back |
| Off                                  | 0.02 s               | 36 s                                 | once                            |
| Very slow (2.5 s for each answer)    | 0.46 s               | 10 s                                 | -                               |
| Healthy, with a big upload under way | 0.19 s               | 0.23 s                               | -                               |

Two minutes after the store came back, all 20 badges were there. The old code can still read the badges that the new code saves, which matters for undoing the release.

## The ten goals

"Stuck" means that the file store takes the call and never answers. The proof is from the qa-engineer's own runs of the whole site, on commit `1c61b56`. Since then, only the guard was added to the code.

**Before you check anything with the store stopped:** that changes the live site. The vault stops for its members meanwhile. Do it only if you choose to, at a quiet time by day, and start the store again afterwards.

| Goal                                                        | Result                         | Proof                                                                                     | Automated test                                                                                                                                              | How you can check it                                                                                                                                  |
| ----------------------------------------------------------- | ------------------------------ | ----------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1. Football pages stay up with the store stuck or off       | Met                            | Stuck: slowest page 0.57 s, then at most 0.52 s. Off: 0.06 s                              | `test_a_stuck_store_holds_a_page_for_under_five_seconds`, `test_a_store_that_is_switched_off_hardly_holds_a_page`                                           | With the store stopped, open a league that you haven't opened lately. It comes within five seconds                                                    |
| 2. The same with a slow store (2.5 s for each answer)       | Met                            | 0.48 s. Only 4 of 20 badges at first, then 8, as you accepted                             | `test_a_slow_store_holds_a_page_for_under_five_seconds`                                                                                                     | Not practical on the live site                                                                                                                        |
| 3. A badge fetched once still shows                         | Met, for each size             | Store off and site restarted: 38 of 38                                                    | `test_a_real_badge_is_kept_for_good`                                                                                                                        | Open a league, stop the store, reload                                                                                                                 |
| 4. Initials give way within 5 minutes                       | Met                            | About a minute after the store's return: every badge                                      | `test_the_first_page_after_an_outage_shows_every_badge`                                                                                                     | Start the store, wait two minutes, reload                                                                                                             |
| 5. A team without a badge shows its initials for a day      | Met                            | Kept for 86,400 seconds, which is a day                                                   | `test_a_team_without_a_badge_keeps_its_initials_for_a_day`                                                                                                  | A team that never had a badge shows initials                                                                                                          |
| 6. No delete if the store doesn't answer                    | Met                            | "Not deleted…" after 3 s, and the document stayed. It could be deleted afterwards         | `test_a_document_is_not_deleted_when_the_store_does_not_answer`                                                                                             | With the store stopped, delete a test document. It has to stay                                                                                        |
| 7. A 25 MB upload, with 10 s for each piece                 | Met, narrowly                  | 5 pieces in 20.6 s, and the same when read back. If **every** answer takes 10 s, it fails | `test_an_upload_to_a_slow_store_is_saved` (with a small file)                                                                                               | Upload a 25 MB PDF. That shows the size, not the slowness                                                                                             |
| 8. The vault gives up quickly, and keeps no half-read notes | Met                            | Error page after 3 s, or 0.1 s in the pause. All notes were there afterwards              | `test_a_note_that_cannot_be_reached_fails_quickly`, `test_a_half_read_set_of_notes_is_not_kept`                                                             | With the store stopped, open a note: the error page comes within seconds. Start the store and reload after a minute                                   |
| 9. You are told, and told again when it is over             | Met, as changed on 24 December | One message with the right time, and one all-clear                                        | `test_trouble_that_lasts_is_told_once_with_the_time_it_began`, `test_the_owner_hears_when_it_is_back`, `test_failures_more_than_an_hour_apart_are_separate` | With the store stopped, open a document, wait 70 seconds, and open it again: a message comes. Start the store, wait, and open it again: the all-clear |
| 10. Nothing changes with a healthy store                    | Met                            | 20, 40 and 60 badges at once: all real. 30 vault previews: all there. No message          | `test_a_healthy_store_shows_every_badge`, `test_a_healthy_store_sends_nothing`                                                                              | Use the site as usual. All badges show, and Telegram stays quiet                                                                                      |

By the builders' reports, the new tests failed before the code was written, except a few that guard what already worked. The qa-engineer didn't check that, but broke the features on purpose, in copies, at both looks. Tests failed each time.

## What the release check changed

The first reports found faults that the build had missed. Each fix has a test, and the reviewer who raised it has looked again.

| Found by        | What was wrong                                                                                   | Now                                                                                       |
| --------------- | ------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------- |
| Security        | One damaged file paused the store for everybody, and the owner might not hear                    | Only that file fails. The owner is told when somebody opens it. **Approved by the owner** |
| Testing         | Two short failures days apart were told as an outage                                             | More than an hour apart, they are separate. **Approved by the owner**                     |
| Security        | One member could make the vault unavailable to others for a minute at a time                     | Closed. It was never live                                                                 |
| Security        | After a delete, a picture of a PDF's first page could stay behind                                | Closed, but for one very rare case that the log names                                     |
| Security        | The timing script suggested using full rights on the server                                      | It names the site's own user                                                              |
| Testing         | A missing storage area looked like teams without a badge, for a day                              | Initials for a minute only                                                                |
| User experience | The guide and the plan promised a plain icon, and left out what members see after a short hiccup | Corrected, with the way out for each case                                                 |
| Release         | With the site down, undoing the release waited for GitHub                                        | The old version comes back on the Pi first                                                |

## After the approval: the code scan

The owner approved this evidence on 24 December, and the pull request was opened. GitHub's code scan then reported two findings of high severity, on neighbouring lines. They came with a fix of the release check: the site might remove a file outside the vault's folder if somebody changed the address of the delete page.

**It was a false alarm.** The address only accepts a document's random id, and only its owner can delete it. Twelve changed addresses were tried on the real page. All got "page not found", and no file was touched. The live site doesn't use those lines at all, as it has a file store.

**The owner chose to add a guard all the same.** The code now refuses any path outside the vault's folder (`test_a_key_that_points_outside_the_folder_is_refused`, which failed before). GitHub's scan finds nothing new since. The security-reviewer looked at the guard and passed it.

## Before the merge

- [ ] All checks on the pull request are green. They were on `7f299ed`; look once more before the merge.
- [ ] The two new lines under "Before" in the [deployment plan](deployment-plan.md) are ticked: you can sign in to the Pi, and a Telegram test arrives.
- [x] The corrected deployment plan is committed.
- [x] [stakeholder-summary.md](stakeholder-summary.md) is written. The ux-expert has read it, and its changes are in.

## Not checked

**On the Pi, and around it**

- The Pi itself: its speed with this code, and how long a release takes there.
- Real Telegram. The messages were read in the site's log, or caught in a file.
- Whether the live web server (NGINX) lets a 25 MB upload through.
- The nightly backup or football update running during an outage.
- Undoing the release on the Pi. Both ways were tried on a stand-in on another computer, with GitHub and the Pi's program starter faked.
- The names of GitHub's buttons in the plan, and when the 04:00 backup ends. "About 05:00" is a guess.

**In the store and the site**

- A store that sends its answers in a slow trickle.
- A badge folder that is full (2,000 pictures), after which some saved badges are thrown away.
- Damage to the store's own database as a whole. Damage to one file's record there was tried: it still pauses the store.
- What the nightly off-site copy does with a damaged file, and putting a single file back from it.
- A real hour passing. The clocks were moved instead.
- Browsers other than Chromium, and a real screen reader.
- Known faults in packages, on this version. That check runs daily on `main`, and on a pull request only if a package changes. None does here. It last passed on 23 December, with the same packages.

**What was promised**

- Whether this is what stakeholders were promised. There is no `docs/STAKEHOLDERS.md` and no project brief, so the reviewers had only the design and the project map.

## Needs a human

**Somebody qualified in data protection,** before anyone is invited to the vault: deleted files stay in backups, a deleted note's text can stay among the site's saved copies, and members aren't told. Both are older than this change.

**To try with real people,** from the ux-expert:

- After a failed save, do members think of pressing Back, or believe that the text is gone? **This matters most.**
- After "Not deleted", do they notice it, and what do they do next?
- Can they read and act on the message about a refused zip before it goes?
- Football followers: shown a table with 16 initials and 4 badges, do they think that something is broken?
- The owner: talk through the deployment plan once as far as "Undo on the Pi", without typing the commands. And what would you do first when the outage message comes?

## The product-advisor's position

**SUPPORT.** Its concerns are for the owner to decide on. Word for word:

<details>
<summary>The product-advisor's report</summary>

**Release check of finished work: product view.** I read the design, evidence, decisions, deployment plan, rehearsal, ADR-0026 and the code for saving, deleting and telling the owner. I ran nothing. The summary is written: `/home/user/beara_bones/docs/releases/file-store-outage/stakeholder-summary.md`

## POSITION: SUPPORT

It delivers the intent, not only the list of goals. Someone who came for the league table keeps it: about half a second with a stuck store, against over two minutes before. "Document deleted" is honest about the vault's own file. My main worry at the first review was that a 3-second limit might be too tight. It was measured on the Pi: 44,160 badge reads, the slowest 0.09 seconds, none failed.

Nothing below needs a code change before release.

## STRONGEST ARGUMENT AGAINST

Nobody has seen this freeze on the live site, so members pay a certain price for protection against something that may never happen. After even a short hiccup, the vault refuses to open or save for up to a minute, where the old code would often have worked. The member sees a general error page that doesn't say their text can be recovered, and the owner isn't told.

I still support it: a frozen site hurts everybody, and the Pi's timings suggest that hiccups are rare.

## WHAT THE OWNER SHOULD DECIDE

1. **Accept that one thing gets worse.** A save in the minute after a hiccup now fails. This follows from the approved pause, but the design doesn't spell it out. I recommend accepting it.
2. **Accept what the outage message has become.** Goal 9 was narrowed several times, each time for a good reason. Together: a message needs two failed tries, between a minute and an hour apart, with no success in between. Refused saves send nothing, and neither does trouble that affects only badges. So silence doesn't prove that the store is well.
3. **Be content to tell members about copies of deleted files.** The summary says that a deleted note's text can stay on the server, and deleted files in backups. Without that line, "Document deleted" would promise too much.
4. **Choose the day.** Nothing on record makes this urgent. Release when somebody can watch for 24 hours and the person under "Who to ask for help" can be reached. That line is still blank.

## ASSUMPTIONS

| Assumption                                          | Evidence                                                              | Risk if wrong                                   | Cheapest test                                                                                                                       |
| --------------------------------------------------- | --------------------------------------------------------------------- | ----------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------- |
| A healthy store on the Pi rarely triggers the pause | Strong for reading badges. Saving and vault files weren't timed there | Saves fail and initials show for no good reason | After two weeks, count the log lines with "The file store gave no usable answer". Do it before a restart, as older logs may be gone |
| Members will press Back after a failed save         | It works in Chromium. Nobody has watched a member do it               | Lost writing, and lost trust                    | Ask one person to save a note on a test copy with the store stopped, and say nothing                                                |
| The owner can undo the release with the site down   | Tried on a stand-in only                                              | A long outage                                   | Talk through "Undo on the Pi" once before release day                                                                               |

Also unproven: whether the live web server accepts a 25 MB upload. The summary makes no promise about size.

## ALTERNATIVES

- **Release as it is (my pick).** Gains the football protection now. Gives up clear vault messages for a while.
- **Release, then add one sentence to the error page.** For example: "If you were typing, press Back: your text may still be there." It reaches people at the moment they need it, which a summary can't. It gives up nothing, but should be a small change of its own after the 24 hours, so that this release can still be undone by itself. Ask the ux-expert about the words.
- **Hold it until part 2 is ready.** Members would get everything at once. Football pages would stay exposed for the sake of the smaller group.
- **Don't release.** Avoids the worse minute for saving. Keeps the freeze and the false "Document deleted".

## STAKEHOLDERS

There is no `docs/STAKEHOLDERS.md` and no brief. I assumed these groups from the design and the project map. The reactions are my guesses.

- **Football followers:** likely won't notice, which is success. Some may take a table full of initials for a fault. They needn't be told in advance.
- **Vault members:** likely ask first, "Is my note safe?" They will likely welcome "Not deleted", and object to an error page that explains nothing.
- **The owner:** likely welcomes the message, and will object if it comes while the store is well. That would be the clearest sign of failure.
- **People invited later:** they will likely judge the vault by part 2, not by this.

**Needed for a stakeholder list:** who uses the vault besides the owner, what they were promised about saving and deleting, how long an outage is acceptable, and who can help on release day.

## DECISIONS MADE DURING THE BUILD

- **Rulings 13 and 16** changed the approved design a little. Both are sensible.
- **Rulings 19 and 24** matter before anyone is invited. On a slow store, a folder of previews can hold up other pages for longer than before. A note whose file has gone can't be deleted by its member.
- **Part 2 has grown to 15 points.** I would require five before inviting anyone:
  - a failed save keeps the text
  - notes and PDFs show a clear message
  - failed uploads are headed as failed
  - a deleted note's text goes from the saved copies
  - previews no longer hold up other pages

  The rest can follow. The advice on data protection is also due before then.

- **I would prove the backups before part 2.** The project map calls that the most urgent job. This release adds a reason: the way out for a damaged file is the off-site copy. The map found no sign that it has run, and there are no steps for putting back a single file.
- **Past deletions are an open question.** The old code could say "Document deleted" while the file stayed. I found no record of it happening, and no sign that anyone has looked. A read-only comparison of files and documents would settle it.

## OUTCOME

- **It worked** if two weeks pass with no outage message while the store is running, and no healthy league shows mostly initials. The plan's 24 hours are enough to decide on undoing, not to judge success.
- **It failed** if members meet error pages while the store is well.

## CORRECTIONS TO THE EVIDENCE PAGE

- **"How you can check it"** tells the owner to stop the store, but the qa-engineer's warning is only in the folded reports. Put it above the table: these checks change the live site, so do them only by choice and at a quiet time. They also stop the vault for members.
- **The stakeholder summary was ticked as written before it existed.** It exists now, but the ux-expert and the qa-engineer, who asked for it, haven't read it. Ask the ux-expert to read it before it is sent.

## WHAT WOULD CHANGE MY MIND

- **Towards waiting:** saves or vault files on the Pi taking close to 3 seconds to answer, or nobody able to sign in to the Pi on release day.
- **Towards doing part 2 at once:** a member losing text, or more than a few hiccups in the first two weeks.

## NOT CHECKED

The running site, the tests, the Pi, GitHub and Telegram. I took the results from the evidence page. I also couldn't confirm that every commit after `48e6ead` changes only documents.

</details>

The two corrections that it asked for are made on this page.

## The verdicts

| Reviewer          | Verdict                                                                                                           | On                                     |
| ----------------- | ----------------------------------------------------------------------------------------------------------------- | -------------------------------------- |
| qa-engineer       | **PASS WITH CONDITIONS:** add the stakeholder summary, and run the full suites on the final commit. Both are done | `1c61b56`                              |
| security-reviewer | **PASS**                                                                                                          | `dd239b0`, and `7f299ed` for the guard |
| platform-engineer | **PASS WITH CONDITIONS:** the four under "Before the merge"                                                       | `5508633`                              |
| ux-expert         | **PASS**                                                                                                          | `6d2cade`                              |

The platform-engineer didn't look again after the fixes. They add no database change, no setting, no package and no script that the release uses.

The reports follow word for word, the first looks included. Passages that the reviewers marked as not for the public are left out, and one private detail is replaced in square brackets.

<details>
<summary>Testing (qa-engineer), first look, on 5508633</summary>

VERDICT: PASS WITH CONDITIONS

I reviewed commit 5508633 against `origin/main` (afde050). All ten goals held in my own runs, within the limits noted in the table. I found no way to stop the football page.

Conditions before release:

1. The owner accepts finding 1 (the outage message can arrive when the store is fine), or has it changed first.
2. The owner is told about findings 2 to 4.
3. The release documents are finished, committed and checked again (finding 5).

**How I tested.** I ran a copy of the commit as the site runs on the Pi: the same web server (two processes of four threads), production settings, a throwaway Garage (the file store) and the demo league. My own relay sat between site and store to slow it or make it fail. Telegram was replaced by a file that recorded each message. A real browser checked the football page and a refused delete.

**The existing tests.** I read the full-suite output supplied for this commit and did not repeat it:

| Run                                    | Passed | Skipped |
| -------------------------------------- | ------ | ------- |
| Main suite, two halves                 | 1,169  | 42      |
| Site without the data-loading packages | 356    | 2       |
| Browser tests                          | 28     | 1       |
| Tests against a real store             | 20     | 0       |

Coverage was 93%. I re-ran the four most relevant test files: 143 passed, none skipped.

**Do the tests notice a broken feature?** In a separate copy I broke it on purpose, and each time tests failed:

| What I broke                                           | Result                                                              |
| ------------------------------------------------------ | ------------------------------------------------------------------- |
| Let four requests use the store at once instead of two | At least 12 tests failed, including the slow-store five-second test |
| Removed the one-minute pause                           | Tests failed                                                        |
| Let a delete go ahead despite store trouble            | 4 to 5 tests failed (two different ways of breaking it)             |
| Kept badges for one day only, not for good             | 1 test failed                                                       |

CRITERIA

"Stuck" means the store takes the call and never answers. Checks that need the store stopped or stuck change the live site, so do them only if you choose to, at a quiet time.

| Goal                                               | Result                     | Proof from my runs                                                                                                                                                                                                                              | How you can check it                                                                                                                         |
| -------------------------------------------------- | -------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------- |
| 1. Pages stay up, store stuck or off               | Pass                       | Stuck, 20 badges: slowest page 0.68 s, then at most 0.51 s over 36 rounds in the next 80 s. Off: 0.26 s, then at most 0.08 s. With 8 vault notes being opened too: 0.59 s. In a browser, a stuck store: page loaded in 3.3 s, initials showing. | Stop the store for a few minutes, open a league not viewed lately, count to five.                                                            |
| 2. Slow store, 2.5 s per answer                    | Pass                       | Page 0.55 s. Only 4 of 20 badges at first, 8 on the next visit (the owner accepted this).                                                                                                                                                       | Not practical on the live site. Rely on this run and the rehearsal.                                                                          |
| 3. A badge fetched once still shows                | Pass, per size             | Store off and site restarted: 38 of 38 still showed, with no questions to the store. A badge seen only small shows initials when first wanted large (0 of 10 large, 10 of 10 small).                                                            | View a league, stop the store, reload.                                                                                                       |
| 4. Initials give way within 5 minutes              | Pass                       | 62 s after the store returned (stuck, and separately off), the first visit had 20 of 20. Browsers keep trouble initials for 60 s.                                                                                                               | Start the store again, wait two minutes, reload.                                                                                             |
| 5. Team with no badge: initials for a day          | Pass                       | Removed one badge from a real store: initials, kept 86,400 s (one day).                                                                                                                                                                         | A team that never had a badge shows initials.                                                                                                |
| 6. No delete if the store doesn't answer           | Pass                       | Stuck: after 3 s, the exact message, and the document stayed. Also two deletes at once, a store that refuses changes, and a real browser. After recovery: "Document deleted." See finding 3.                                                    | With the store stopped, delete a test document. It should stay, with "Not deleted...".                                                       |
| 7. 25 MB upload, 10 s pause per piece              | Pass, narrowly (finding 6) | 5 pieces, 20.5 s, read back identical, preview made. A small one-piece file with a 10 s pause also saved. The automated test uses 1 MB, not 25 MB.                                                                                              | Upload a 25 MB PDF on the live site. That proves size, not slowness.                                                                         |
| 8. Vault gives up quickly; no half-read notes kept | Pass                       | Stuck: note pages gave the error page in about 3 s, or 0.1 s during the pause. One unreadable note: error page; after the pause, all notes were there.                                                                                          | Stop the store, open a note: error page within seconds. Start it, wait a minute, reload.                                                     |
| 9. Owner told, and told when over                  | Pass, with finding 1       | Each real outage gave one message with the Spain time and one all-clear, not two. No "page failed" message for stuck-store errors.                                                                                                              | Stop the store, open a document, wait 70 s, open it again: a Telegram message. Start the store, wait a minute, open it again: the all-clear. |
| 10. Healthy store: nothing changes                 | Pass                       | 20, 40 and 60 badge requests at once: all real, no messages. 30 vault previews at once: all loaded.                                                                                                                                             | Browse as usual. All badges show and Telegram stays quiet.                                                                                   |

FINDINGS (worst first)

**1. You can be told the store is down when it is working.** Medium.

- Steps: make one badge request slow (3.6 s), leave the store healthy with nobody asking it anything for 75 s, then make one more request slow.
- Result: "The file store isn't answering (17:13, Spain time)... Vault files can't be opened or saved." The store was healthy in between.
- Effect: two one-off hiccups, even days apart, count as one long outage, and the message carries the first one's date and time. No all-clear follows until somebody next asks the store for something. Badges are now kept for good, so the site asks far less often, which makes both more likely.
- The design says one slow moment doesn't send a message. That is true, but two unrelated ones do. The decision record (ADR-0026) and the deployment guide mention it. The "ones the owner should look at" list in the decisions file does not.

**2. One damaged file in the store takes other files with it for a minute.** Medium to low. Today only that one badge would fail.

- Steps: the store answers "internal error" for one team's badge and is fine for everything else. Load 20 badges.
- Result: only 12 of 20 showed. Five seconds later, 2 of 10 other teams' badges still showed initials.
- Effect: each time someone asks for the bad file, badges not yet saved and the vault can be unavailable for 60 s in that process. If other requests succeed in between, no message is sent.

**3. After a refused delete with the store really down, the vault shows broken-picture icons.** Low, but visible.

- Steps: stick the store, open a PDF, delete it, look at the folder.
- Result: the correct message, but both documents showed a broken image, not a plain icon. Screenshot: `/tmp/claude-0/s/984864133305/scratchpad/rc/qa/run/browser/delete.png`.
- The decisions file (Rulings 11) describes a plain icon and "no broken picture". That covers only the case where the preview was removed and the file was not. The message also looks like ordinary news, not an error (Rulings 10).

**4. If the store says the whole badge storage area is missing, initials stay for a day and nobody is told.** Low.

- Steps: the store answers "no such bucket" (a bucket is a named storage area) to badge requests, then recovers.
- Result: 0 of 20, still 0 of 20 after recovery, no message. Browsers also keep these initials for a day.
- Effect: a wrong setting or a lost storage area looks like "these teams have no badge". The design says only "no such file" should mean that. Mending it would need the site's saved badges cleared.

**5. The release documents are not finished at this commit.**

- The deployment plan asks you to use `stakeholder-summary.md`, which is not in the commit.
- The decisions file lists three wording fixes to the guides as "still to do before the release".
- While I was reviewing, uncommitted edits appeared in `docs/deployment.md` and `docs/releases/file-store-outage/deployment-plan.md`. I did not make them and have not reviewed them.

**6. Goal 7 holds only if the pauses are in the file pieces.** Low.

- Steps: delay every answer from the store by 10 s and upload a small PDF.
- Result: an error page after 6 s, nothing saved. The site's first, short question to the store gives up after 3 s.
- This follows the design's limits, but "a store that is slow but alive can take an upload" is broader than what works.

**7. Smaller points.**

- Just after an outage, several vault requests at once can partly fail: one of four parallel uploads gave an error page in 0.2 s although the store was healthy again. The design intends this (one request tries first).
- With the store stuck, "New note" and "Save" give the general error page, and typed text may be lost. This is already on the list for part 2.

NOT CHECKED

- The Pi itself, its web front end (NGINX, including its upload size limit), real Telegram, and the 04:00 backup or nightly update running at the same time.
- A store that sends answers in a slow trickle.
- A full badge cache (2,000 entries), after which some saved badges are thrown away. Goal 3 relies on staying below that.
- Undoing the release, the deployment plan's steps, and the Pi timing script (`store_timing.py`): I read them but did not run them.
- The build's own rehearsal script: I did not re-run it, and used my own tests instead.
- Whether each new test failed before the change. I broke the features in a copy instead.
- The full suites were not re-run by me. Other reviewers shared the machine, so my timings may be slightly slow.
- There is no `docs/STAKEHOLDERS.md` or project brief, so nothing was checked against written promises beyond the design and project map.

I changed nothing in the repository and committed nothing. The containers, site processes and test databases I started are gone. My scripts and their output are in `/tmp/claude-0/s/984864133305/scratchpad/rc/qa/h/`.

</details>

<details>
<summary>Testing (qa-engineer), second look, on 1c61b56</summary>

VERDICT: PASS WITH CONDITIONS (second look)

All ten goals held in new runs on this version. The three findings you asked about are closed, within the limits you described. I found nothing that the changes broke.

Conditions before release:

1. Add `stakeholder-summary.md`. The deployment plan asks you to use it and it is not there yet.
2. Run the full suites once on the final commit (you said you will).

**Which version.** I tested the code at `1c61b56`. A later commit, `6d2cade`, arrived during testing and changes documents only. I read it, and ran the healthy-store check on it. The repository was clean at the end.

**Tests.**

- The changed test files: 359 passed.
- The tests against a real store: 24 passed.
- The new browser test for a refused zip: passed.
- In a separate copy I broke five things on purpose: two-at-once limit, one-hour rule, damaged-file rule, missing-bucket rule, refused delete. Tests failed each time.

CRITERIA

"Stuck" means the file store takes the call and never answers. Checks that stop or stick the store change the live site, so do them only if you choose to, at a quiet time.

| Goal                                               | Result                     | Proof from this round                                                                                                                                                                                          | How you can check it                                                                                             |
| -------------------------------------------------- | -------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| 1. Pages stay up, store stuck or off               | Pass                       | Stuck, 20 badges: slowest page 0.57 s, then at most 0.52 s over 36 rounds. With 8 notes being opened too: 0.51 s. Off: 0.05 s, then 0.06 s. In a browser: loaded in 3.2 s.                                     | Stop the store, open a league not viewed lately, count to five.                                                  |
| 2. Slow store, 2.5 s per answer                    | Pass                       | Page 0.48 s. 4 of 20 badges at first, then 8 (accepted earlier).                                                                                                                                               | Not practical on the live site.                                                                                  |
| 3. A badge fetched once still shows                | Pass, per size             | Store off, site restarted: 38 of 38. Seen only small, then wanted large while stuck: 0 of 10 large, 10 of 10 small.                                                                                            | View a league, stop the store, reload.                                                                           |
| 4. Initials give way within 5 minutes              | Pass                       | First visit about a minute after the store returned: 19 of 19 (was off), 20 of 20 (was stuck).                                                                                                                 | Start the store, wait two minutes, reload.                                                                       |
| 5. Team with no badge: initials for a day          | Pass                       | Initials, kept 86,400 s (one day).                                                                                                                                                                             | A team that never had a badge shows initials.                                                                    |
| 6. No delete if the store doesn't answer           | Pass                       | "Not deleted..." after 3 s, document kept. Also two deletes at once, a store that refuses changes, a missing bucket, and a real browser. After recovery it deleted.                                            | With the store stopped, delete a test document. It should stay.                                                  |
| 7. 25 MB upload, 10 s pause per piece              | Pass, same limit as before | 5 pieces, 20.6 s, read back identical. A small file also saved. If every answer is 10 s late, it still fails after 6 s (now written down).                                                                     | Upload a 25 MB PDF. That proves size, not slowness.                                                              |
| 8. Vault gives up quickly; no half-read notes kept | Pass                       | Stuck: note pages failed in about 3 s, or 0.1 s during the pause. One unreadable note: error page, and all notes were there afterwards.                                                                        | Stop the store, open a note, then start it and reload after a minute.                                            |
| 9. Owner told, and told when over (changed)        | Pass                       | Real outage: one message with the right start time and one all-clear. A failure over an hour old no longer counts. One 50 minutes old still does. I simulated the elapsed time by back-dating the site's note. | Stop the store, open a document, wait 70 s, open it again: a message. Start it, wait, open again: the all-clear. |
| 10. Healthy store: nothing changes                 | Pass                       | 20, 40 and 60 badge requests: all real. 30 vault previews: all loaded, also at 0.08 s and 0.3 s per answer. No messages; no warnings in the log.                                                               | Browse as usual. All badges show and Telegram stays quiet.                                                       |

YOUR THREE FINDINGS

| Finding                                  | Status                      | What I did                                                                                                                                                                                                                                                                                                                                                             |
| ---------------------------------------- | --------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1. Told the store is down when it works  | **Closed as agreed**        | Failures over an hour apart sent nothing. Two slow moments 75 s apart still send the message, as you accepted.                                                                                                                                                                                                                                                         |
| 2. One damaged file takes others with it | **Closed for damaged data** | I emptied files on a real Garage's disk. A damaged badge: 19 of 20 showed, the other 10 all showed 5 s later, no message. A damaged note: it failed, the other notes opened, one "page failed" message. A damaged PDF: it failed, a sound PDF opened, badges were unaffected. A plain "internal error" still pauses the whole store (8 of 20), as the design now says. |
| 4. Missing storage area                  | **Closed**                  | With both buckets really removed: initials kept 60 s, no outage message, delete refused, note page sent "page failed". Badges came back as soon as the buckets did.                                                                                                                                                                                                    |

The other findings:

- **3 (broken pictures):** the documents now say what happens. The picture is on part 2's list.
- **5 (release documents):** committed, apart from the summary in condition 1.
- **6 and 7:** written down.

BROKEN BY THE CHANGES

Nothing that I found. I also checked the new claims that matter:

- Zip names with hidden characters, or longer than 255 characters, are refused by name and nothing is imported. Names with emoji or wide spaces still import.
- A PDF deleted while its preview was being made left no picture behind (tried in the first run of this round, through my relay).
- The plan says that after a failed save, pressing Back keeps your text. It did, with the Save button in Chromium. I did not try other browsers.

FINDINGS (all low; none blocks release)

1. **A later outage can go unannounced.** If you got "isn't answering" but no all-clear yet (nobody had asked the store since it recovered), a separate outage more than an hour later sends no new message. I reproduced it with the back-dated note. You would still believe the store is down, and the all-clear comes at the next success. I found this in none of the documents.
2. **A sound PDF opened with a damaged note beside it gives the error page.** Steps: damage a note, open a PDF with that note in the side panel. The PDF on its own opens. The guide says "Everything else keeps working", which is slightly too broad.
3. **A damaged note or PDF:** the owner has no written steps yet to restore one file. The guide says to ask for help (on part 2's list). A damaged note's page fails, so a member can't delete it from there.
4. **Just after an outage, a folder of previews can partly fail.** 15 of 30 showed broken pictures on the first visit, while one request tried the store. The decision record says some vault pages can fail then.
5. **A store that is slow, with several uploads at once:** at 2.5 s per piece, one of four parallel uploads failed because both places were taken. This is the three-second wait in the design, not new.

NOT CHECKED

- The Pi itself, its web front end (NGINX), real Telegram, and the backup or nightly update running at the same time.
- A real hour passing, for the one-hour rule.
- Damage to Garage's own database, as opposed to a file's data.
- A store that answers in a slow trickle, and a full badge cache.
- Releasing or undoing by the plan's steps. The timing script was only checked to parse, not run.
- Whether the new tests failed before their changes. I broke the features in a copy instead.
- The full suites, as you asked. Another reviewer shared the machine.

I changed nothing in the repository. The containers, site processes and test databases I started are gone. My scripts and output are in `/tmp/claude-0/s/984864133305/scratchpad/rc/qa/h2/`.

</details>

<details>
<summary>Security (security-reviewer), first look, on 5508633</summary>

**VERDICT: PASS WITH CONDITIONS**

Reviewed: commit 5508633 against `origin/main` (afde050).

1. **Before release:** fix the silence in finding 1, or the owner accepts it in writing.
2. **Before anyone is invited to the vault:** fix findings 2 and 3. Both are small enough to do now.

I found no way for one person to see, change or delete another's files. I found no passwords or keys in the branch.

"Tried" means that I ran it on this commit with a throwaway Garage (the file store the live site uses) and my own database.

## FINDINGS

### 1. One damaged file can stop the vault for everyone, and the owner may never be told (medium)

- **Where:** `_ask` and `_NO_ANSWER` in `/home/user/beara_bones/beara_bones/home/file_store.py`, and `_report` in `/home/user/beara_bones/beara_bones/home/error_alerts.py`.
- **The path:**
  1. If the store has lost part of one file, it breaks off its answer (`ProtocolError`).
  2. The site takes that as "the whole store is down" and asks for nothing for a minute, for anybody.
  3. The next good answer clears the note of when the trouble began, so the trouble never counts as lasting and no outage message goes out.
  4. The general "a page of the site failed" message is now switched off for store trouble, so that doesn't go out either.
- **What could happen:** a disk fault damages one note. Each time its owner opens any note, the vault stops for a minute for all members in that web process. On `main`, the first failed page sends a message. Now a sign of lost data can go unnoticed.
- **How sure:** tried, in one process. I removed one note's data and opened a sound note five times, 90 seconds apart by a simulated clock. Both members got an error page all five times, and no message was sent. A lost badge with no small copy does the same: after one request for it, a member's file gave an error page. That `main` would send a message is from reading.
- **How likely:** low, as it needs a damaged file. The live site has two processes, so some requests would still work until both had met the file.
- **Fix:** treat an answer that breaks off midway as being about that one file. Raise it with `untold=True`, so the general message goes out, and preferably start no pause. A store that has really crashed refuses the next question, which starts the pause anyway. Add a test with one unreadable note among sound ones.

### 2. One member can stop the vault for the others (low today, medium once others are invited)

- **Where:** the `bad_request` check in `_ask` (`/home/user/beara_bones/beara_bones/home/file_store.py`), and `validate_upload_file` in `/home/user/beara_bones/beara_bones/learning/forms.py`.
- **The path:**
  - The build decided that a question the store calls bad (400, 413 or 414) starts no pause.
  - The code recognises such a refusal only if it comes as an `S3Error`. For one of the three, the real Garage sends an empty reply, which arrives as `InvalidResponseError` and counts as an outage.
  - The tests miss this because their pretend store sends the tidy form.
  - Ordinary uploads can't trigger it, because Django shortens and cleans their names. Zip imports skip that step.
- **What could happen:** a signed-in member can make vault files unavailable to others, and new badges show initials, for a minute at a time and repeatedly. No data is exposed or lost. On `main`, only that member's own import fails.
- **How sure:** tried, through real requests. The other member's file went from opening normally to an error page, and their delete was refused. Repeated over four simulated minutes, the block held throughout. The owner got one general message.
- **Correction:** the plan review raised this and `plan-review.md` turned it down, saying that the pause "doesn't happen". That is wrong for this case.
- **Fix:** count an `InvalidResponseError` with status 400, 413 or 414 as a bad request. Also refuse over-long names in `validate_upload_file`, which both routes use. A limit of 255 characters, not bytes, keeps long Chinese and Japanese names working. Test it against the real Garage in `make test-store`.

### 3. A picture of a deleted PDF's first page can stay behind (low, new on this branch)

- **Where:** `document_delete` in `/home/user/beara_bones/beara_bones/learning/views/documents.py`.
- **The path:** the delete now removes the preview picture and clears its name before it removes the document. If the same member's browser asks for that picture in between, the site makes a new one and stores it. The document then goes, and nothing points to the picture any more.
- **What could happen:** the page says "Document deleted", but a picture of page 1 stays in the file store. Members can't see it, and nothing cleans it up.
- **How sure:** tried, by forcing the timing. The picture stayed on this branch and not on `main`. The gap is normally a fraction of a second, and up to about 3 seconds with a slow store.
- **Fix:** after `document.delete()`, remove the picture once more under its fixed name (`build_thumbnail_key`), ignoring "not there". Add a test.

### 4. The timing script suggests running the site's own code with full control of the server (low)

- **Where:** lines 70 and 90 of `/home/user/beara_bones/docs/releases/file-store-outage/store_timing.py` say "Try again with sudo in front".
- **What could happen:** the script then runs the project's Python and code as the server's administrator. If someone had already broken into the site's account, this would hand them the whole server.
- **How sure:** from reading. It needs an earlier break-in.
- **Fix:** suggest `sudo -u` with the site's own account.

## What held

- **Permissions (tried):** a second member was refused all seven times: viewing, downloading, the preview, editing, deleting, uploading into and importing into the first member's folder. Opening the delete address as a plain link is refused too.
- **Deleting:** a refused delete keeps the document and says so.
- **Logs and Telegram:** the new log line names only the kind of error. The new messages hold no personal details. Django's own error log can still hold a file's name, as before.
- **Encryption:** the site still checks the store's certificate, and tests now protect that.
- **Visitors without an account:** they can ask only for badges of known teams. I found no way for them to start a pause on a healthy, undamaged store.
- **`rehearse.py` (from reading):** it refuses to start beside a settings file, listens only on the local computer, uses random passwords, and removes only what it made.
- **`store_timing.py` (from reading):** it only reads badges, and prints no address, name or key.
- **What the branch publishes:** I searched all added lines, commit messages and author details, and found no secrets, private addresses or email addresses of real people. One point for the lead is below.
- **Packages:** none added or changed.

## NEEDS A HUMAN

- **The owner:** accept or fix finding 1 before release. It follows from goal 9 as approved, but the design doesn't mention this silence.
- **Someone qualified in data protection:** deleted files stay in backups, a deleted note's text can stay among the site's saved copies, and members aren't told. Both are older than this branch, and the second is planned for part 2.

## NOT CHECKED

- **Known faults in packages:** the fault database is blocked here. The branch changes no package, so the check on GitHub still applies.
- **The live server:** its web server settings, folder permissions, disk and real Telegram.
- **Two web processes at once:** my tests used one. The rehearsal used two.
- **Secrets in history before this branch.**
- **Sign-in, password reset and lockout:** this branch doesn't change them.
- **The full suites:** I read the totals (no failures) and didn't repeat them.

</details>

<details>
<summary>Security (security-reviewer), second look, on f2495bd</summary>

**SECOND LOOK: findings 2, 3 and 4 are closed.** The fixes opened nothing serious. There are three small leftovers below, and none needs to hold the release.

My overall verdict stays **PASS WITH CONDITIONS**, because finding 1 is still open. I repeated its tests, and nothing has changed: one damaged file still stops the vault for others, and the owner gets no message.

**What I tested:** exact copies of 4dafcdd and f2495bd, on a real throwaway Garage. f2495bd ("Say which file of a zip was refused") landed in the same lines while I was testing, so I repeated everything on both. The results below are the same for both, apart from the wording of the refusal.

## Finding 2, one member could stop the vault for others: closed

- **The original case (tried):** the import is now refused with a clear reason. The other member's file still opens and their delete works. Repeated over four simulated minutes, nobody was blocked and no message was sent.
- **At the gate itself (tried):** I skipped the new name check and asked the real store directly. Saving, opening, deleting and clearing up were each refused without starting a pause. A refusal also doesn't end a real pause early.
- **Ordinary names still work (tried):** 255 Chinese characters and the Japanese wide space are accepted; 256 characters are refused.
- **Missing bucket, db221dc (tried):** opening and deleting a vault file now both count as trouble without a pause. A file that is only missing still counts as missing. I didn't try the badge half myself.

## Finding 3, a picture left behind after a delete: closed

- **Tried in both orders:** the picture asked for during the delete, and the picture ready only after the document had gone. None was left.
- **Tried with real threads:** 160 requests for pictures during 40 deletes left no picture and no document, in each of two runs on fixed copies.

## Finding 4, the timing script suggested plain sudo: closed

- **Tried:** both messages now give a command for the site's own user. If the folder belongs to the administrator, the script says so in words and doesn't suggest that account. Odd paths are quoted safely.
- The script can now print one account name, and its opening text says so.

## Anything new in the lines touched

1. **A picture can still stay behind if two rare things coincide (tried, by forcing it).** A new picture has to be made during the delete, and the store has to get into trouble just before the last step. The member reads "Document deleted", and the log says that a picture was left but not which one. Adding the document's ID to that line would let the owner find it.
2. **A few unusual characters still get past the name check (tried).** For a file over 5 MB, the import then fails with an error page and a general message to the owner. The clean-up ends the pause at once, and the other member's file opened normally afterwards.
3. **A picture asked for at the wrong instant during a delete gives an error page (tried).** That was 3 to 6 of the 160 requests in each run. The cause is a missing file, which the vault's pages don't expect from the real store. From reading, `main` does the same. The commit message of 64e5957 says "no page failed", which was not so in my runs.

**The newer commit, f2495bd:** the refusal now shows a name taken from the zip. From reading, all three places that show it treat it as plain text, so a name can't act as code in the page. It is also cut to 40 characters. I didn't run its new browser test.

**Members' files are still kept apart (tried):** all seven attempts on another member's folder and document were refused again.

## Not checked

- The full suites on the final version. I ran the related tests in the shared checkout (250 passed), but files changed during that run, so don't count it as evidence for either commit.
- The live server, and two web processes at once.

</details>

<details>
<summary>Security (security-reviewer), last look, on dd239b0</summary>

**VERDICT: PASS**

Finding 1 is closed, and so are both leftovers. None of my conditions remain. This is the security view only: I haven't seen the full suites run on the final version, so read those before the merge.

I tested an exact copy of dd239b0 with a real throwaway Garage. The one commit after it changes only documents. "Tried" means that I ran it there.

## Finding 1, one damaged file could stop the vault, and the owner might not hear: closed

- **Nobody else is affected (tried).** I damaged a note and a PDF in four ways: data lost, emptied, cut short or changed. In all eight cases the store wasn't paused, and the other member's file opened. A lost badge no longer blocks the vault either.
- **The owner is told (tried).** Opening the damaged file sent the general "a page of the site failed" message each time.
- **The member's other notes still open (tried).** The link preview came back as soon as I put the file back. The damaged note's own page and an export of its folder fail with an error, so nothing is left out silently. The member can still delete the file.
- **A store that is really down is still noticed (tried).** When reading a file, each of these still starts the pause:
  - no answer at all
  - an answer that gets stuck halfway
  - an answer that makes no sense
  - an error 500
- **A damaged file doesn't hide a real outage (tried).** When it was the first thing asked for after a pause, the site still remembered the outage, and the next good answer ended it.

## The two leftovers: closed (tried)

1. The log now names the deleted document whose picture stayed behind. It gives only a random ID, not a title or a member.
2. The two unusual characters are refused with a clear reason. Five others that I tried were either refused or saved normally, and none paused the store.

## Outages more than an hour apart (b29cb0b): works as approved

Tried with a simulated clock and two stand-ins for the site's processes:

- Failures a minute apart sent one message and one all-clear.
- Two failures three hours apart sent nothing. A third, a minute later, sent a message with the new time.
- Failures every 50 minutes counted as one outage, with one message.

## Anything new

Nothing that needs to hold the release. One point for part 2:

- **A damaged note can go unnoticed until somebody opens it (low, tried).** Opening the member's other notes skips it. Only the log records that; neither the member nor the owner is told. I opened a sound note five times over six minutes, and no message went out. The guide says that the message comes "once a member opens it", so this is documented. But early notice matters if the only good copy is in a backup that gets replaced over time. **Fix:** send the general message, at most once an hour as now, when a damaged note is skipped too.

**Accepted by the owner, and correctly described in the documents:**

- Damage to Garage's own database still counts as trouble with the whole store. That includes most short notes. I didn't try this case.
- On a very quiet day, the outage message can come late or not at all.

**My earlier tests, repeated:** members' files are still kept apart (all seven attempts were refused), the over-long name still blocks nobody, and 160 picture requests during 40 deletes left no picture behind.

## NEEDS A HUMAN

- Someone qualified in data protection, before anyone is invited to the vault: deleted files stay in backups, a deleted note's text can stay among the site's saved copies, and members aren't told. Both are older than this change.

## NOT CHECKED

- The full suites on the final version.
- The live server, real Telegram, and two real web processes at once.
- Known faults in packages: the fault database is blocked here. This change adds no package.

</details>

<details>
<summary>Security (security-reviewer), on the guard, 7f299ed</summary>

**VERDICT: PASS**

I checked commit 7f299ed on `claude/gifted-goldberg-t2rf1y`. I read the code and ran the storage functions on scratch files outside the repository. I did not run the project's tests or CodeQL.

**1. Was it a false alarm? Yes.**

- The delete page's address only accepts a UUID (a fixed-format id of hex digits and hyphens). Django turns it into a UUID object, and the document's owner is checked before anything is removed. An id like that can't form a path.
- I followed every other place where the site reads, writes or deletes a vault file. The key is always read from the document's own database row or built by the site.
- The only part of a key a member influences is the file name, from an upload, a zip or a new note's title. It is cut to its last part, and a random id is put in front of it. Names that climb out of a folder, or contain hidden characters, are also refused.
- I found no way for a member to point a key, on disk or in the object store, at something that isn't theirs.

**2. Does the guard do what it says? Yes.**

| Case                                                        | Result                                                                                                                |
| ----------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------- |
| Key that climbs out of the folder                           | Refused                                                                                                               |
| Sibling folder whose name begins the same                   | Refused                                                                                                               |
| Absolute key outside the folder                             | Refused                                                                                                               |
| The folder itself, or an empty key                          | Refused                                                                                                               |
| Reading, writing and deleting                               | All three go through the guard. I ran reading and deleting with outside keys; writing I confirmed by reading the code |
| `MEDIA_ROOT` relative, empty, `/`, or with a trailing slash | Works; same file as before for every kind of key the site builds                                                      |
| Keys already stored                                         | The format hasn't changed since the vault was added, so they still work                                               |

- With the previous version of the file, the same outside keys were opened and the outside file was deleted. With this one, both are refused and the file stays.
- **Symbolic links** (shortcuts to another place on the disk) are not resolved. That is acceptable here: the site never creates them, so someone would need access to the machine. A `learning` folder that is itself a link still works.
- **One small change:** an empty key used to count as "no such file" and is now refused. No caller passes one.

**3. Does it change a site with an object store? No.** Saving, opening, overwriting and deleting never reached the guard when a store was set up (run with a stand-in store).

**FINDINGS**

1. **Low, already there before this commit, doesn't block: administrators can type a file's key by hand.**
   - Where: `/home/user/beara_bones/beara_bones/learning/admin.py`, `LearningDocumentAdmin`. The storage and thumbnail keys are ordinary editable fields.
   - What could happen: a mistake there could attach the wrong file to a document. Members can't reach this page, and accounts made from an invite get no admin rights.
   - How sure: confirmed by reading the code, not tried in a browser.
   - Fix: make both fields read-only, in a later change.

**NEEDS A HUMAN**

- Nothing new from this commit.

**NOT CHECKED**

- Whether CodeQL now stops reporting the two lines. The lead runs that scan.
- The full test suite, which is running separately.
- The live site's settings. That it uses an object store is taken from the commit message. If it had none, it would use the local folder and the guard would apply.
- The rest of the branch, which my earlier review covered.

</details>

<details>
<summary>Release and undo (platform-engineer), on 5508633</summary>

**VERDICT: PASS WITH CONDITIONS**

The release can go live by itself and can be undone. It has no database change, no new setting or key, no new service and no new cost.

Before merging:

1. All nine required checks are green on the pull request. None has run on GitHub for commit 5508633 yet.
2. The corrected deployment plan is committed.
3. The person releasing has ticked the two new lines under "Before": they can sign in to the Pi, and a Telegram test message arrives.
4. stakeholder-summary.md exists. The plan refers to it.

**What I tried.** I built a stand-in for the Pi on this computer. It had a real copy of the project, the real `make deploy` and self-deploy script, a real database and a real Garage file store. GitHub's answer, `sudo` and `systemctl` (which starts and stops programs on the Pi) were faked. This is not a rehearsal on the Pi or on staging, so the plan leaves that box empty and says so.

| Tried on the stand-in                                                                    | Result                                                                                                      |
| ---------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| Release from `afde050` to a squash of this branch                                        | Live; the page footer and `/healthz` show the new code; 20 of 20 badges                                     |
| Undo by reverting, with the site up                                                      | The old version came back by itself                                                                         |
| Undo by hand, with the site stopped                                                      | The old version came back, and the revert went live afterwards                                              |
| Undo by hand after a release and the automatic way back had both failed ("It needs you") | The same                                                                                                    |
| Site down and the revert already merged                                                  | The Pi refuses to release it, so somebody must sign in, as the plan says                                    |
| File store stuck for over a minute, then running again                                   | One outage message. A vault document failed to open at first, opened a minute later, and one all-clear came |
| The reads and report of the timing script, with the store healthy, stuck and off         | The wording matches the plan                                                                                |

**FINDINGS**

_Fixed in the plan, worst first_

1. **With the site down, the undo waited for GitHub.** The old steps needed a revert, about 10 minutes of checks and a merge before anyone touched the Pi. A check that kept failing would have left visitors without a site.
   - The new steps bring the site back on the Pi first (`git reset --keep afde050 && make deploy`) and revert on GitHub afterwards.
   - The order matters. When I removed `.deploy-hold` before the revert was merged, the next look put the undone release live again. The plan says this in bold.
2. **Nothing said when to undo if badges go missing.** That is the most likely visible fault of this release, and the plan only said "ask for help". There is now a line for it: more than half the teams without a badge, twice, at least two minutes apart.
3. **Silence could look like success.** The plan counts "no Telegram message" as healthy but never checked that messages arrive. One command before the release now does.
4. **The plan would vanish when needed.** Reverting also removes the plan from the project. The reader is now told to keep a copy that opens without GitHub.
5. **The three open points in decisions.md are done.**
   - Any message that isn't in the table now has a route.
   - After the backup hours, the reader goes on where they were, whether or not the revert is merged.
   - docs/deployment.md no longer says that the cap alone keeps the site's threads free.
6. **Smaller gaps closed.**
   - An error page now counts as "doesn't open".
   - A slow football page before the release means: don't release today.
   - A failed check is run again once before asking for help.
   - Between 30 minutes and an hour without the new version, the reader now has an instruction.
   - Nothing else is merged for 24 hours, so that this release can still be undone by itself.

The plan is about 7% shorter, even with these additions.

_Open, not blocking_

7. **A mistake in the site's own badge code would tell nobody.** `_load_crest` in `beara_bones/data/views.py` logs it and shows initials, but sends no message. Visitors would see initials where badges should be. Today's code is silent too, so this is no worse. The new line in the plan covers the first day. Later fix: send the general "a page of the site failed" message for it.
8. **The Pi calls a release a success once `/healthz` answers and its background services stay up.** It doesn't look at any page. This is known and unchanged, and it is why the live checks matter.
9. **Two documents are now out of date.** I may not change them.
   - decisions.md still lists the three points as "to do before the release".
   - docs/PROJECT_MAP.md still says that there are no written steps for "It needs you".

**Test results that I read, but didn't repeat**

- Main suite in two halves: 1,169 passed, 42 skipped.
- Site without the pipeline: 356 passed, 2 skipped.
- Browser: 28 passed, 1 skipped.
- Real file store: 20 passed. JavaScript: 16 passed.
- An earlier full run in the same folder (`coverage.txt`) shows 1 failure and 607 errors. The errors I looked at say that the database refused connections. The two halves add up to the same 1,211 tests, and none failed there.

**THE WAY BACK**

If the football page still opens, press **Revert** on the pull request in GitHub and merge it when the checks pass; the Pi puts the old version back by itself, by day in about 15 to 35 minutes plus its own time. If the page doesn't open, sign in to the Pi and follow "Undo on the Pi" in the plan, which brings the old version back first and tidies up GitHub afterwards; nothing that members saved is lost.

**NOT CHECKED**

- **The Pi itself:** how long `make deploy` takes there, its real `systemctl` and `sudo` rules, and its speed with this code. The stand-in's times say nothing about it.
- **An undo on the Pi or on staging.** Neither has been rehearsed.
- **GitHub's buttons.** The names in the plan (Squash and merge, Revert, Re-run failed jobs) come from knowledge, not from clicking them.
- **Real Telegram.** Messages were read in the site's log. The test command ran here, where Telegram isn't set up.
- **When the 04:00 backup ends.** The plan says "about 05:00", which is a guess. The owner may know better.
- **The first part of the timing script,** which finds the project and reads its settings. I tried only what comes after it.
- **The database structure checks (`dbt`), `lighthouse` and the CodeQL scan.** I saw no local result for them, so the pull request will be their first run on this code.
- **Why the 42 tests in the main suite were skipped.**

**Files changed, not committed**

- /home/user/beara_bones/docs/releases/file-store-outage/deployment-plan.md
- /home/user/beara_bones/docs/deployment.md (one paragraph)

`pre-commit` passes on both. Everything I started is stopped, and my database and the project copies are removed. My small test scripts are still in /tmp/claude-0/s/984864133305/scratchpad/rc/platform/.

</details>

<details>
<summary>User experience (ux-expert), first look, on 5508633</summary>

## Usability

**VERDICT: PASS WITH CONDITIONS**

Football visitors get what was promised. The conditions are four small corrections to the documents and to part 2's list (findings 1 to 4). None needs a code change before release, and all concern the vault[, which has few accounts today].

I ran the whole site with a made-up league, a real file store (Garage) and a made-up member. I used Chromium at desktop size and at phone widths of 390 and 320 pixels. "Tried" means I saw it there.

**FINDINGS**

1. **A note can be left in the list that nobody can open or delete.**
   - **Tried:** I deleted a note at the moment the store froze. The page said "Not deleted… Try again in a few minutes." When the store thawed, it carried out the old request, so the file went but the note stayed listed.
   - **What the member sees:** opening or editing the note gives the error page every time. The Delete button is only on the note's own page, so they can't try again. Exporting the folder fails too, and the owner gets a "page failed" message.
   - **How often:** rare. It needs a store that freezes and recovers, a note rather than a PDF, and the first request to meet the trouble. In a separate try with a paused Garage, 2 of 3 files were deleted late. From reading the code, the old version would have removed the note from the list.
   - **Smallest fix now:** record it in ADR-0026 with the way out, which is that the owner deletes the note in the admin (not tried).
   - **For part 2:** when a note's file is missing, its page should say so and still offer Delete.

2. **After a short hiccup, saving a note fails for up to a minute.**
   - **Tried:** the store froze for 4 seconds while badges were loading, and the member pressed Save 20 seconds later. The new version gave "Something broke on the Pi" at every try for about 40 seconds. The old version saved at once.
   - **The text wasn't lost in Chromium:** Back brings it back, even after "Back to the homepage" (press Back twice). The page doesn't say so.
   - **The owner wasn't told:** no message came for these refused saves. Goal 9 reads as if one would.
   - **Who is affected:** anyone writing a note at that moment. The approved design accepts the pause, but this effect isn't spelled out for the owner.
   - **Smallest fix now:** one line in the stakeholder summary and in "What it doesn't do yet": "If saving a note shows the error page, press Back. Your text should still be there. Wait a minute and save again."

3. **The all-clear can come before the vault works again.**
   - **Tried:** for about 15 seconds after "The file store is answering again.", roughly half of the vault's requests still failed. Each of the site's two processes ends its own pause, so it could last up to a minute. The owner may think the message was wrong.
   - **Smallest fix:** in "Alerts", step 3, add: "For up to a minute after that message, some vault pages can still fail. Wait and try again."

4. **The owner is told to expect a plain icon, but sees broken pictures.**
   - The summary at the top of decisions.md says that after a refused delete there is "a plain icon where the preview picture was".
   - **Tried:** after every refused delete, all PDFs in the folder showed the browser's broken-picture mark. The plain icon appears only in a narrower case. After one thaw, a single PDF's picture stayed broken, which is already on the deferred list.
   - **Smallest fix:** correct that sentence before the owner approves. Add "show the PDF icon when a preview can't load" to part 2's list, where it is missing.

5. **The message about a full disk doesn't look like one about the file store.** It says "a page of the site failed" and "StoreTrouble in …file_store.py". Add to "Good to know": "If it says StoreTrouble, it is about the file store." This affects only the owner.

6. **A failed upload is still headed "1 upload complete"** and disappears after five seconds. On a phone, the red "Upload failed" pop-up covers Retry. This is known and on part 2's list. For the release, add to live check 3: "Go by the list, not by the pop-up."

7. **The refusal looks the same as good news.** I agree with Ruling 10 for now: the sentence starts with "Not deleted", and it is easy to read (contrast 12 to 1 in light mode, 16 to 1 in dark). But nothing marks it for a screen reader, and the page title doesn't change. For part 2: mark it as an alert.

8. **The outage message doesn't say where to look.** The "page failed" message gives a command, but this one gives no next step. The owner approved the wording, so this is only a suggestion for later: "What to do: docs/deployment.md, Alerts."

9. **A team can show its badge in the table and its initials in the spotlight.** I saw this during an outage. It is known and harmless.

**WORKS WELL**

- **Speed:** with the store stuck, the league table was there within 0.9 seconds on every visit, on desktop and phone.
- **Initials:** they look deliberate, not broken, and the team's name or code stands beside them in the table.
- **Recovery:** about a minute after the store came back, returning and new visitors both had every real badge.
- **Messages:** in two outages of over a minute, the owner got one message and one all-clear each.
- **Honest deleting:** the refusal is short, blames nobody and says what to do. It also fits at 320 pixels.
- **Deployment plan:** I read the version being corrected during this check. It is clearer than the committed one: two named ways to undo, and what to do for each message. A test upload appeared in the list by itself, as live check 3 says.

**TEST WITH REAL PEOPLE**

- Football followers: show a table with 16 initials and 4 badges. Do they think something is broken, or not notice?
- Vault member: after "Not deleted", do they notice it, and what do they do next?
- Vault member: after a failed save, do they think of Back, or believe the text is gone? **This matters most.**
- The owner: could you follow the plan as far as "Undo on the Pi" without help, with the site down? Talk it through once before release day, without typing the commands.
- The owner: on receiving the outage message, what would you do first?

**NOT CHECKED**

- The Pi, the live site, its web server (NGINX) and real Telegram. I read the messages in the site's log.
- Other browsers. That Back keeps typed text is only shown for Chromium.
- A real screen reader. I looked only at the page's structure.
- The GitHub steps and the commands on the Pi, including the timing script, which needs the live settings.
- The "Version" line in the footer. My copy had no version code to show, so I only read the template.
- The stakeholder summary, which doesn't exist yet, and docs/STAKEHOLDERS.md, which is missing. So I can't say whether this matches what people were promised.

</details>

<details>
<summary>User experience (ux-expert), second look, on 70622f8 and the documents</summary>

## Usability, second look

**VERDICT: PASS WITH CONDITIONS.** Findings 2, 3 and 4 are closed. Finding 1 needs one more sentence, and both new messages need other words. I read the staged corrections and commit 70622f8, but ran nothing this time.

**FINDINGS 1 TO 4**

| Finding                            | Status                                                                                                           |
| ---------------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| 1. A note without its file         | **Not closed in "Good to know"**: see below. ADR-0026 and part 2's list are right.                               |
| 2. Saving fails for up to a minute | **Closed.** The stakeholder summary should carry the same advice, and say that no Telegram message comes for it. |
| 3. The all-clear can come early    | **Closed.** Step 3 is clear.                                                                                     |
| 4. Broken pictures                 | **Closed.** The summary now says what I saw.                                                                     |

**Finding 1: the guide could make the owner delete a healthy note.** It says that a note which gives the error page every time should be deleted in the admin. During an outage, every note gives that page, though its file is safe. Replace the last two sentences with:

> Opening the note then gives the error page every time, also when other notes open again. The log says `NoSuchKey` for it. Only then, delete it in the admin, under **Learning documents**. While the store is in trouble, every note gives the error page, and its file may be safe.

**FINDINGS 5 TO 9**

- **5:** right, but the sentence is hard to read. Better: "If the message "a page of the site failed" says `StoreTrouble`, it is about the object store too."
- **6 and 7:** fine.
- **8 and 9:** setting them aside is fine.

**THE TWO NEW MESSAGES: not fine as they are**

By the code, the message appears beside the name of the **zip**, and again in a pop-up without any name. So "File name too long" reads as if the zip's own name were too long, and "Rename the file" sends people to rename the zip. That wouldn't help.

Both messages can only come from a file inside a zip, because Django already shortens and cleans the name of a direct upload. So they can say so:

- "Nothing was imported. A file in the zip has a name longer than 255 characters. Shorten it and try again."
- "Nothing was imported. A file in the zip has a hidden character in its name. Rename that file and try again."

**Which file it is:**

- A zip can hold 500 files, and nobody can spot a hidden character by eye. So the second message can't really be acted on without the name.
- The import code has the name at hand when it refuses. I'd add it to both messages: the first 40 characters or so, with "?" for the hidden character.
- If that is too much now, put it on part 2's list for every refusal: "A refused import says which file it means." It needn't hold up the release, as such an import failed before too, with less explanation.

**TEST WITH REAL PEOPLE:** after a refused import, does the member know what to change, and that nothing was imported?

**NOT CHECKED**

- The two messages on a real screen. I only read the code that shows them.
- A **folder** name in a zip that is too long or has a hidden character. The new check covers file names only, so I'd expect the general "Could not import zip file." there.
- The stakeholder summary, which doesn't exist yet.

I changed nothing and started no servers.

</details>

<details>
<summary>User experience (ux-expert), last look, on 1c61b56</summary>

## Usability, last look

**VERDICT: PASS WITH CONDITIONS**, on commit `1c61b56`. One new sentence in the guide could lead the owner to overwrite newer notes. No code needs to change.

**THE TWO OPEN POINTS**

1. **Finding 1, the note without its file: closed.** Its lines, and the one for finding 5, are clear.
2. **The messages for a refused zip: fine.** I tried both on a phone-sized screen, and the hidden-character one on a desktop-sized screen too. They are readable, name the file, and say that nothing was imported.
   - **A correction to my second look:** I said the message appears beside the zip's name. It doesn't. For a zip on its own, the list of uploads stays hidden, so the pop-up is all that people see.
   - **It goes after five seconds.** That is short for about 27 words and a file name to remember. Nothing is lost, as they can import again. It is already on part 2's list ("stays on screen until dismissed"). If you want it sooner, `duration: 0` for this pop-up in `learning.js` keeps it until it is closed.

**THE NEW LINES IN "GOOD TO KNOW"**

1. **A damaged file: the way back would mislead. This is the condition.**
   - "Put the file back from the off-site copy" links to a section that has steps only for losing the whole Pi. They copy the whole storage area back.
   - By rclone's usual rules (rclone is the copying tool), that would also replace every note edited since the last nightly copy with its older version. I read this and didn't try it.
   - Replace that sentence with:

   > Put back only that one file from the off-site copy. The document's id is in the page's address, and in the file's name in the `learning` bucket. Don't use the steps for losing the whole Pi: they can replace newer notes with older copies. There are no steps for a single file yet, so ask for help.

2. **Failures more than an hour apart: right, but hard to follow.** This is optional. Replace its first two sentences with:

   > The first message needs two failed tries, at least a minute and at most an hour apart, with no answer in between. So silence doesn't prove that the store is well: if hardly anyone visits, the message can come late or not at all. The time in it is when the site first noticed, not when the store stopped.

3. **The plan promises a little too much.** Under "What changes" it says that a message comes "when the trouble has lasted a minute". Better there, and in the stakeholder summary: "when visitors have met the trouble twice, at least a minute apart".

**TEST WITH REAL PEOPLE**

- After a failed save, do members think of pressing Back? This still matters most.
- Can they read and act on the zip message before it goes?

**NOT CHECKED**

- The two approved changes in the running site. I read the code and documents for them, but damaged no file and waited out no hour.
- Putting a single file back from an off-site copy, or whether such a copy exists yet.
- The stakeholder summary, which doesn't exist yet. The plan tells the owner to use it before the release.

I changed nothing in the repository and stopped everything that I started.

</details>

<details>
<summary>User experience (ux-expert), confirmation, on 6d2cade</summary>

**VERDICT: PASS**, on commit `6d2cade`. My condition is met. I read the changed sentences in the guide, the plan and part 2's list, and found nothing wrong in them.

Still to come: the stakeholder summary, which the plan tells the owner to use before the release. I haven't seen it. It should say to press Back after a failed save, and that no Telegram message comes for one refused during the pause.

</details>

<details>
<summary>User experience (ux-expert), on the stakeholder summary</summary>

**VERDICT: PASS.** The summary is clear, matches what I saw, and carries both of my points. I only read it. I'd change two sentences before it is sent, and neither needs another look from me.

1. **It promises slightly too much.** A note page can still take minutes if the store is slow rather than stuck (it is in decisions.md, under "Set aside by the final review").
   - Now: "A page that can't get its file gives up within seconds, and no longer leaves you waiting."
   - Better: "A page that can't get its file normally gives up within seconds, instead of leaving you waiting."

2. **"That minute" isn't explained until the next section.** Someone who has just lost a save won't know which minute is meant.
   - Now: "The owner gets no message about a save that failed in that minute. If saving still fails after a few minutes, please tell them."
   - Better: "The owner may not hear that your save failed. If saving still fails after a few minutes, please tell them."

**Optional:** after "nothing was imported", add "The message goes after about five seconds; import the zip again to see it once more."

</details>
