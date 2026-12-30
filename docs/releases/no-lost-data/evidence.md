# No lost data, pull request 1: evidence for the release check

The release check of 30 December 2026, for the new restore guide (Part A of [the plan](../../superpowers/plans/2026-12-29-no-lost-data.md)). Part B, the download rule, is a later pull request and isn't judged here.

**In short:** nobody blocked the release, and the product-advisor supports it. All five criteria are met. Two conditions are left, and both can only be met once the pull request is open: its description carries the way back, and its checks are green. Nothing was tried on the real Pi.

## The tests

**Version tested:** `724a003`, on 30 December 2026 from 06:16 to 06:27 UTC. Since then, only papers in this folder and one test have changed: see [below](#after-the-pull-request-was-opened).

| Command                             | Result                                                                                                                                                                                          |
| ----------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `make coverage`                     | `1427 passed, 152 skipped, 48 warnings in 407.39s`. 96% of the code is covered. The skipped ones need a browser, a file store or a site without the pipeline: the next three commands run those |
| `make test-e2e`                     | `134 passed in 171.66s`, in a real browser                                                                                                                                                      |
| `make test-store`                   | `25 passed in 31.53s`, against a real Garage, the store of the football files                                                                                                                   |
| `make test-site`                    | `253 passed, 2 skipped in 29.61s`: the site as the web service runs it, without the pipeline's packages (run at 06:28 UTC, right after the others)                                              |
| `make test-js`                      | 76 passed, 0 failed                                                                                                                                                                             |
| `make typecheck`                    | `Success: no issues found in 179 source files`                                                                                                                                                  |
| `uv run pre-commit run --all-files` | All passed                                                                                                                                                                                      |
| `make dbt-checks`                   | **Not run:** the network here refuses its download site. GitHub runs it on the pull request                                                                                                     |

Two notes:

- The browser tests used the browser that is installed on the test machine, which is a little older than the one the project names. The first try found no browser at all and failed.
- The same commands had passed on `d82f041`, the version that the reviewers saw first: 1406, 134, 25 and 76 tests.

## The criteria

The numbers are those of [the design](../../superpowers/specs/2026-12-29-no-lost-data-design.md). "By hand" means on a private copy, never on the Pi.

| #   | What must be true                                                                                                             | Result | Proof                                                                                                                                                                                                                                 | How you can check it                                                                                                                                                                 |
| --- | ----------------------------------------------------------------------------------------------------------------------------- | ------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| 1   | The check says `WHOLE` for a good backup, and `BAD` for one that is cut, damaged, missing, or only half there in a sound file | Met    | `test_the_check_tells_a_whole_backup_from_a_bad_one` in `tests/test_restore_guide.py`, which fails when the check is weakened. Also by hand, with six bad files                                                                       | In the rehearsal on the Pi (in [the release plan](deployment-plan-1-restore.md)): your newest backup must say `WHOLE`. Then choose a file name that doesn't exist: it must say `BAD` |
| 2   | With each kind of bad backup, the steps stop before the live database is touched                                              | Met    | By hand in [the trial](restore-trial.md), and again by the qa-engineer: the live database was the same before and after. Two bad files that were loaded all the same did no harm to it                                                | After that `BAD`, the football page shows as before                                                                                                                                  |
| 3   | With a good backup, the steps work, and so do giving up and swapping back. The football page is right afterwards              | Met    | By hand in the trial, and again by three of the reviewers: a deleted account came back, and swapping back undid it. The football page had its table (seen in the trial and by the qa-engineer). Also in `tests/test_restore_guide.py` | The rehearsal does steps 0 to 5 and gives up. The whole way can only be seen in a real restore                                                                                       |
| 4   | If the swap fails, the live database still has its name                                                                       | Met    | `test_a_swap_that_fails_leaves_the_live_name`, which fails without the all-or-nothing option. Also by hand, with a window left open                                                                                                   | Not safe to try on the Pi. The green checks on the pull request include this test                                                                                                    |
| 5   | The restore test fails for a cut-short backup                                                                                 | Met    | `test_a_cut_short_dump_in_a_sound_file_is_a_restore_failure` in `beara_bones/home/tests/test_backups.py`, which fails without the new check                                                                                           | The green checks on the pull request include this test                                                                                                                               |

## What the check found, and what was mended

All four reviewers passed the first version with conditions. These were mended in `196d89a` to `724a003`, and the reviewers looked again:

- **"Give up" said that all was as before, after a swap that still stood.** Two reviewers got there by two ways. The box now refuses.
- **An intruder, a stolen Pi, and accounts that had been closed.** The guide now covers all three.
- **The release plan's way back** skipped the restart and the look at the database. It now begins with them.
- **Smaller ones:** a wrong folder looked like a running football update; a backup could be loaded twice; the plan's last column was off a phone's screen; and an error of the restore test could show a row of the database.

The small points that are left wait for pull request 2. They are in [decisions.md](decisions.md), under "Still open".

## Not checked

Gathered from all the reports:

- **The real Pi:** its real database, backups, drive and services, and how long a release, a way back or a restore takes there.
- **A real phone and terminal app.** The testers used a narrow terminal. Whether the app stays connected while you read GitHub in another one isn't known.
- **The Pi's services and the administrator's password question.** Stand-ins took their place. Only the first trial had real ones, in a container.
- **Postgres 17 in this check.** The machine has 16. The first trial used 17, and GitHub's checks do too.
- **"After losing the Pi" from beginning to end on a new server,** and the new part about a stolen Pi. Parts of it were tried or are tested.
- **Off-site storage at a real company.**
- **GitHub's own look of the pages on a phone,** its buttons, and the rules that protect `main`.
- **The way back on the Pi.** It was tried on a private copy only.
- **`make dbt-checks`,** until the pull request is open.
- **Known problems in the packages that the site uses.** This release changes none.

## Needs a human

- **You: a yes or no to ruling 21 (a)** in [decisions.md](decisions.md). A backup file that somebody has tampered with could run commands as the site's own user.
- **You: the security-reviewer's private point.** The lead puts it to you in the conversation, not here.
- **You: has anybody else ever had an account on the site?** If so, step 5 of the guide, which shows closed accounts, matters to you.
- **Somebody qualified in data protection:** what must be reported, to whom and how fast, if a Pi or a drive with accounts on it is stolen; and whether an account that was deleted because its owner asked may come back through a restore.
- **The rehearsal on the Pi is the right test with a real person.** The ux-expert asks you to notice:
  1. Does the terminal app stay connected while you read GitHub in the other app? This matters most.
  2. Can you copy a whole box, and do you know to press Enter?
  3. Is there a Ctrl key, and do you notice that you must press Ctrl and C after `LOADED`?
  4. Do the links inside the guide jump to the right place in the GitHub app?
  5. Can you type or copy a backup's long file name without a mistake?
  6. Can you tell from the list which backup is from before the trouble?
  7. The first block now fills over 20 lines of a phone's screen. Do you see that the answer is the name below it?

## After the pull request was opened

Added on 30 December 2026, after the owner had approved the rest of this page.

- **GitHub's `store` check failed on `4aa0367`:** 2 tests failed and 23 passed. Both were `test_the_restore_guide_brings_the_football_files_back`, which looked for rclone's configuration file in the usual place. GitHub's machines keep such files somewhere else (`XDG_CONFIG_HOME`).
- **The guide wasn't at fault.** It asks rclone where its file is. The platform-engineer tried its box with the file in another folder, and the football files came back.
- **The mend is `332b272`.** The test now has a configuration file of its own. The failure was repeated here first (2 failed). After the mend, `make test-store` gave 25 passed with that setting and 25 without it.
- **`make dbt-checks` passed on GitHub,** on `4aa0367`.
- **The whole suite was not run here again.** GitHub runs all of it on the pull request's newest version, and it must be green before the merge.

## The verdicts, word for word

Only the level of the headings was changed, and one link now leads to the guide. The pictures that the ux-expert names aren't in the repository. The security-reviewer also gave the lead two private points. One is mended, and one is for the owner to decide.

### qa-engineer, first look (`d82f041`)

VERDICT: PASS WITH CONDITIONS

Commit `d82f041`. All five criteria that this pull request serves are proven. I found no path in the guide's intended order that loses the live database.

Condition: before the merge, mend finding 1, or have the owner accept it knowingly. A change to the guide also means re-checking the release plan and its lasting links.

How I checked: I ran a private copy of the site with a real web server, worker, football publish and Garage file store. I pasted the guide's boxes into a 48-column terminal, with real `sudo -u postgres`, the production settings and a made-up league. `systemctl` was a stand-in. Postgres was 16, not the Pi's 17.

My own test runs: `tests/test_restore_guide.py` 67 passed, none skipped. The restore-test tests passed 11 of 11. I did not re-run the whole suite.

CRITERIA

| Criterion                                                                                                          | Result | Proof                                                                                                                                                                                                                                                                                                                                                                                                                              | How the owner can check it                                                                                                                                                                                       |
| ------------------------------------------------------------------------------------------------------------------ | ------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1. The check says `WHOLE` for a good backup, `BAD` for a cut, damaged, missing or half one                         | PASS   | By hand with a real backup: `WHOLE` for the good one. `BAD` for one cut at 97%, a damaged one, an empty one, half a backup in a sound file, one without its last lines, and a missing one. A made-up text file that ends with the right words says `WHOLE`, then `LOAD FAILED` at step 3. Test `test_the_check_tells_a_whole_backup_from_a_bad_one`: with the look for the last words removed, the half-backup case failed         | On the Pi, do steps 0 to 2 as the release plan's rehearsal says: expect `WHOLE`. Then at step 0, item 4, give a name that doesn't exist, type item 5 and step 2: expect `BAD`. Afterwards type "Give up", item 2 |
| 2. With a bad backup, the steps stop before the live database is touched                                           | PASS   | Each bad file above stopped at step 2. I then loaded two of them anyway (the text file and the half backup): both ended `LOAD FAILED`, and the row counts of the live database (sessions and lockout tables left out) were unchanged. The trial record says that a half backup can also load with `LOADED`, so step 2 is what guards this                                                                                          | Same as above: after `BAD`, reload the football page. It shows as before                                                                                                                                         |
| 3. With a good backup the steps work, and so do giving up and swapping back. The football page is right afterwards | PASS   | Full restore: a deleted account was back and could sign in, and the football page had its table. Swap back: that account was gone again and the current password worked. Giving up with the site stopped: `GIVEN UP`, services back, only the live database left. Lost-Pi path on a new empty database: old user name found, football files `COPIED` from a plain folder, "1 loaded ... published 17 tables", "Rebuild completed." | Only in part without a real restore: the rehearsal does steps 0 to 5, then gives up. The football page must show its table afterwards                                                                            |
| 4. If the swap fails, the live database keeps its name                                                             | PASS   | By hand: with a window open and the site running, step 7 said `NOT SWAPPED` and the names were unchanged. Swapping when the old name already existed: the same. Test `test_a_swap_that_fails_leaves_the_live_name`: with the all-or-nothing option removed, both cases failed                                                                                                                                                      | Not safe to try on the Pi. Check that the pull request's checks are green. The trial record lists the hand tries                                                                                                 |
| 5 (plan task A1). The restore test fails for a cut-short backup                                                    | PASS   | `test_a_cut_short_dump_in_a_sound_file_is_a_restore_failure` passes. With the new check removed from `beara_bones/home/offsite.py`, it failed ("OffsiteFailed not raised")                                                                                                                                                                                                                                                         | Not on the Pi: the release plan says the restore test isn't set up there. Check that the pull request's checks are green                                                                                         |

Two more breaks, both caught by the tests: removing the all-or-nothing option from the load, and removing the step that keeps the last copy of a backup.

FINDINGS (worst first)

1. **Medium. "Give up" says `GIVEN UP` after a swap, although the restored copy is still live.**
   - Steps to reproduce: restore up to `SWAPPED`, and start the site (step 8). At step 9, miss out item 2 (stop the site) and type item 3. It says `NOT SWAPPED BACK`. Carry on to items 4 and 5, which send you to "Give up", item 2.
   - What happened: "does not exist, skipping", then `GIVEN UP`. The pause came off and the copy of the backup was deleted. The database that the site used was still the restored one, and the original was still called `before_restore_…`. Typing "Give up" straight after `SWAPPED` runs the same box.
   - Effect: the guide says that `GIVEN UP` means "everything is as it was before you began". That is false here. The owner would think that the rejected restore had been undone.
   - It gets worse: "Where am I?" then shows the pause off, no load, and two databases. The row that fits says that `before_restore_…` "is left from an earlier restore" and sends the reader to "Later", which deletes the original. The four checks there are the only guard.
   - The words above the box do say that after a swap it doesn't bring the old database back. The box itself doesn't check.

2. **Low to medium. After a new sign-in without the first block, the football check says `BUSY` when nothing is running.**
   - Steps to reproduce: sign in, stay in your home folder, and type step 6, item 1 (or step 1, item 2).
   - What happened: "cannot open lock file ... No such file or directory", then `BUSY`.
   - Effect: the guide says to wait ten minutes, again and again, and to stop after two hours. Step 6 invites the reader to come back after 05:00, and doesn't remind them there to type the first block. Database boxes answer "type the first block again"; this one doesn't.
   - Related: `make publish-marts` at step 8, typed from the home folder, fails with "No rule to make target". No data is harmed.

3. **Low. Typing the load box again after a good load ends in `LOAD FAILED`.**
   - Steps to reproduce: get `LOADED`, press Ctrl and C, and type the same box again. A reader whose connection dropped might do this.
   - What happened: `schema "serving" already exists`, then `LOAD FAILED`.
   - Effect: nothing is harmed. But the guide then asks for a screenshot, a delete and a second load of a backup that was fine. It only says that typing the box again is harmless while the load is running.

4. **Low. The release plan's "Before" list names `stakeholder-summary.md`, which isn't in `docs/releases/no-lost-data/`.** The plan's "In plain English" part may be enough, but the line points at nothing.

The smaller points already listed as open in `docs/releases/no-lost-data/decisions.md` I have not repeated.

NOT CHECKED

- **A real Pi,** its real database and backups, and how long a restore takes.
- **Postgres 17.** I used 16.16. The trial record says 17.12 was used there.
- **Real services.** `systemctl` was my own stand-in, and Dagster was only a flag. So stopping and starting under systemd is unproven.
- **The `sudo` password question.** I ran as the administrator, so it never asked.
- **A real phone app, drive or off-site store.** I also did not try `find` or `lsblk` on a drive, or the box that installs rclone.
- **A new Pi set up from scratch.** I used a new empty database on the same copy, with the same database user.
- **A real browser.** I checked that the page had its table and that sign-in worked, not how it looks. Signing out old browsers rests on the automated test and the trial record.
- **The release, the revert, the lasting links online and GitHub's checks.** I did confirm that the guide is identical at `c54e610` and `d82f041`, that its own page anchors resolve, and that the change has no database migration in its file list.
- **The full suite, browser tests, store tests, typecheck and pre-commit.** I relied on the run reported to me for this commit.

Housekeeping: the checkout is unchanged (`git status` clean, still `d82f041`). I removed my container, databases, role, terminal session and scratch folder. One cleanup command for my own throwaway files was stopped by the built-in safety check because it used a wildcard, and did not run; I redid it naming each file in full. I used a copy of an `rclone` program that was already in the session's scratch space.

### qa-engineer, second look (`724a003`)

VERDICT: PASS WITH CONDITIONS, for `724a003`

Findings 1 to 3 are closed, the five criteria are still met, and I found no serious new fault. The one condition is finding 4: `stakeholder-summary.md` still has to be written.

**The three findings**

1. **"Give up" says `GIVEN UP` after a swap: closed.** I tried both ways by hand, with `systemctl` as a stand-in.
   - **The ux-expert's way:** swap with the site stopped, then close the terminal. Sign in again, type the first block, then "Where am I?", which showed pause on, `LOADED` and both databases. Then item 1 of "Give up", then item 2 all the same, twice. Both times it said `ALREADY SWAPPED` and `NOT GIVEN UP`. The pause stayed on, and both databases and the copy of the backup were still there.
   - **My way:** step 9 without its item 2 said `NOT SWAPPED BACK`. Items 3 and then "Give up" said `ALREADY SWAPPED` and `NOT GIVEN UP`.
   - **The proper way still works:** `SWAPPED BACK`, then `GIVEN UP`, and `GIVEN UP` again. The pause came off, only the live database was left, and the owner's newer password worked.
   - With the new look removed from the box in my own copy, five tests failed.

2. **`BUSY` from another folder: closed.** After a new sign-in in the home folder, step 6's check said `type the first block again`. With the football lock really held, it still said `BUSY`. The load box and "Give up" typed there said the same about the first block and did nothing. Step 8's answer now sends the reader to the first block; I read that and did not run `make publish-marts` again.

3. **Typing the load box again ends in `LOAD FAILED`: closed.** After `LOADED`, the same box showed `LOADED` and loaded nothing. With its new check removed, `test_a_loaded_backup_is_never_loaded_again` failed.

**The five criteria: all still met**

| Criterion                                        | Result on `724a003`                                                                                                                      |
| ------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------- |
| 1. `WHOLE` or `BAD`                              | PASS. The box is unchanged, its tests pass, and it said `WHOLE` by hand                                                                  |
| 2. A bad backup stops before the live database   | PASS. The tests pass. I did not load the bad files by hand again                                                                         |
| 3. A good backup, giving up, swapping back       | PASS. Restore to `SWAPPED` and swap back by hand. The football page rests on my run at `d82f041`, as the publishing boxes did not change |
| 4. A failed swap keeps the live name             | PASS. The swap box is unchanged, its tests pass, and a failed swap back by hand changed no name                                          |
| 5. The restore test fails for a cut-short backup | PASS. 12 restore tests passed, none skipped                                                                                              |

`tests/test_restore_guide.py`: 87 passed, none skipped.

**The other changed boxes**

- **First block:** its new lines worked in every run above.
- **Step 5 and closing an account:** the lists showed `(administrator)` and `(closed)` correctly. With no name set, with `NAME` left as it was, or with wrong capitals, the box said `NOT CLOSED`. With the right name it said `CLOSED`, and only the restored database changed.
- **The restore test's shorter errors and the `Makefile` comment:** the new test is among the 12 that passed. `check --deploy` with a database that isn't there ended with 0, so the corrected sentence is true.
- **Release plan:** it names `7dd40db`. Only papers changed after that, and the guide there is identical.

**New faults and leftovers (none blocks)**

A. **Low. `GIVEN UP` can still follow a swap, after a wrong step.**

- Steps to reproduce: swap (`SWAPPED`), then type step 3's box that creates the database again. Then type "Give up", item 2.
- What happened: `CREATED`, then `GIVEN UP`. The pause came off. The site's database was still the restored one, with the original beside it as `before_restore_…`.
- Effect: the same false "everything is as it was before". Also, "Where am I?" with all three databases calls the original a leftover from an earlier restore and sends the reader to "Later", which deletes it. That row's advice rests on the four checks there. I read that row and did not follow it.
- Nothing in the guide sends a reader to step 3 after a swap, so this needs a wrong turn. The implementer's report names it too (its point 5).

B. **Low. The box that closes an account doesn't stop you closing your own.** The guide says "not yours". Step 9 undoes it, except after losing the Pi, where step 9 isn't allowed. From reading; I did not try closing my own.

C. **Very low. `CLOSED` doesn't say which account.** If the reader forgets to set the next name and types the second box again, it says `CLOSED` for the last one (tried).

D. **Paperwork. `decisions.md` still lists as open some things that are now mended,** for example "Give up" typed from another folder.

**Not checked**

- **A real Pi,** Postgres 17, a real phone, real services under systemd, and the `sudo` password question.
- **A real site this time.** I did not run the web server, the football publishing or the file store again. My copy had no published football data, so step 4's second box said `NOT READY`; that is expected there, and the box is unchanged.
- **The new-Pi steps by hand,** including the rewritten search for football files on a drive and the advice for a stolen Pi. The automated tests cover parts of them.
- **"Give up" when the live database can't be opened.** From reading, it now refuses with `NOT GIVEN UP`, which is the safe side.
- **The release plan's new statement** that an earlier check released `d82f041` and went back both ways. I did not do that, and did not check the plan's other new rows.
- **The full suite,** which was running separately.

The checkout is unchanged (`git status` clean, `724a003`). I removed my own databases, role, terminal session and scratch folder.

### qa-engineer, on its last condition

VERDICT: PASS. My condition is met: `stakeholder-summary.md` is written. Only papers in that folder differ from `724a003` (not yet committed).

One sentence says more than I saw: "A few sentences in the guide could be clearer. They wait for pull request 2." What waits is more than wording. In one wrong order of steps, "Give up" still says `GIVEN UP` although the restored copy is live. The box that closes an account also closes your own. `decisions.md` lists these and other leftovers. Better: "Some small faults in the guide are known, most of which need a wrong step or an unusual name. They wait for pull request 2." For the same reason, I would not stand behind "none can cost data" in ruling 32 of `decisions.md`: after that wrong order, "Where am I?" points towards deleting the original, with only the four checks in "Later" to stop it (from reading, not tried).

Two claims rest on other people's runs, not mine: that the automatic tests passed apart from one group (I ran only the restore guide's and restore test's tests), and that the release can be undone without losing data (tried on a private copy, never on the Pi). I found nothing else that claims too much. I changed nothing.

### security-reviewer, first look (`d82f041`)

#### VERDICT: PASS WITH CONDITIONS

The new restore steps are safer than the ones they replace, and I found no way for a visitor to misuse anything in this release. Three gaps in the guide's words can let somebody back in after a restore, or leave stolen keys working.

**Condition:** mend findings 1 to 3 before the merge, or have the owner accept them in writing. Each is a few sentences, plus one longer query in step 5. Findings 4 to 6 can wait.

I followed the guide's own boxes at commit `d82f041`, on throwaway databases with Postgres 16.16. "Tried" below means that I ran it there.

#### FINDINGS

##### 1. If an intruder caused the damage, the restore gives them their way in back (medium)

- **Where:** `docs/deployment.md`, "Is a restore what you need?" and step 4, item 3.
- **The weakness:** the guide says to restore when accounts "were deleted or spoiled". It never asks who did it. Step 4 then says to change your password only if you have changed it since the backup, and otherwise to go on.
- **What could happen:** somebody who knows the owner's password deletes or spoils accounts. The owner restores, skips the password step as told, and the intruder signs in again as administrator.
- **How sure:** certain about the words. Tried: without that step, the password from the day of the backup opened the admin's list of users after the swap.
- **Fix:**
  - In "Is a restore what you need?", add: "You don't know who or what did it? Stop, and ask Claude first."
  - In step 4, item 3, say to change the password also when the cause isn't known.

##### 2. The steps for a lost Pi don't cover a stolen one (medium)

- **Where:** `docs/deployment.md`, "After losing the Pi" and "Restoring from off-site".
- **The weakness:** whoever has the old disk has the settings file with every key, the database, and the off-site storage's configuration if there is one. The guide has the owner use the old off-site names and passwords again. It says nowhere to change a key. I searched the deployment guide for it.
- **What could happen:** a thief could run up costs on the football data account, send messages as the site's bot, read the backups, and delete the off-site copies. The restored accounts keep passwords whose scrambled form the thief has.
- **How sure:** certain that the guide leaves it out. The harm depends on a theft, and on the disk not being encrypted, which I can't see.
- **Fix:** add an item near the top: "Stolen, or you don't know where it is? Ask Claude the same day, and change these." The list:
  - the football data key
  - the Telegram token
  - the push addresses of Uptime Kuma, the monitoring tool
  - the off-site storage's own key
  - the file store's keys
  - the database password and the site's secret key, which must be new on the new Pi
  - every account's password, before the swap

  First copy the backups to a safe place. The off-site encryption passwords are still needed to read old copies, so they can't simply be thrown away.

##### 3. Access that was taken away comes back, and step 5 doesn't show it (medium; low while the owner has the only account)

- **Where:** `docs/deployment.md`, step 4, item 3, and step 5.
- **The weakness:** a backup also brings back who may sign in and with what rights. The guide speaks only of your own password. Step 5 lists only names, and says to go on if you know them all.
- **How sure:** certain. Tried: I made a second administrator, took a backup, then closed that account and removed its rights and password. After the guide's steps, that person signed in with the old password and opened the list of users. Step 5 had shown "helper, owner" for both databases, so nothing looked wrong.
- **What else comes back:** an account that was deleted, also one deleted because the person asked for it.
- **Fix:**
  - Have step 5 show beside each name whether the account is open and whether it is an administrator.
  - Add: "Did you close or delete an account, or change somebody's password, since the backup? Do that again now, before step 6." Give a box for it that works on `restored_…`.

##### 4. A backup file that somebody changed can run programs as the site's user (low, already accepted in ruling 21a)

- **Where:** `docs/deployment.md`, step 3, the load.
- **How sure:** certain. Tried: a file changed by hand passed step 2 as `WHOLE`, said `LOADED`, and had started a program. A real backup with a harmful table name inside did not, with current database tools.
- **What limits it:** somebody must first be able to change the backup file. The load runs without administrator rights.
- **Fix:** add one sentence to step 2: "`WHOLE` means complete, not safe. Only use a file that has been in your own hands." Name 17.6 as the lowest version of the database tools under "Requirements", because older ones lack a fix for harmful names inside a real backup.

##### 5. Kept copies of a backup have no end date (low)

- **Where:** `docs/deployment.md`, `keep` in the first block, "Give up", and "After losing the Pi", item 9.
- **The weakness:** other copies go after ten backups or 90 days. Files in `~/kept-backups` stay until somebody remembers them. On a new Pi whose database has another name, the old files in `backups/` stay too: `_prune` in `beara_bones/home/backup.py` only looks at the current name.
- **What could happen:** forgotten copies of e-mail addresses and scrambled passwords, also of people whose accounts were deleted.
- **How sure:** certain, from the code and the guide. The guide does say that they hold personal data.
- **Fix:** add "set a reminder for 90 days from now" beside `GIVEN UP, COPY KEPT` and in item 9.

##### 6. A folder's name on a drive can act as a command (low)

- **Where:** `docs/deployment.md`, "After losing the Pi", item 5. The search prints a line that begins with `R=`, and the guide says to type that whole line.
- **How sure:** certain. Tried: a folder with a command in its name ran that command when the printed line was typed.
- **What limits it:** somebody must be able to name folders on the owner's own drive. They could then change the backups as well.
- **Fix:** have the box print the name in a protected form (`printf 'R=%q\n'`), or say: "A `$` or a backwards quote in the line? Stop."

#### WHAT I CHECKED AND FOUND IN ORDER

- **Permissions:** no page, address or request changes in this release.
- **Sign-outs:** sessions are kept in the database, so step 4 does sign everybody out. An existing test covers it, and I read it.
- **Administrator rights:** the database's administrator only creates, renames, deletes and lists databases. It never opens the restored one, and a test guards that.
- **Secrets:** I searched every commit of the branch and found no real key, password, e-mail address or server address. The file store's keys reach the copying program through its environment, not its command line. The settings file is now closed to other users from the start.
- **Private files:** the folders that the guide makes are closed to others. Backups are written closed, and rclone, the copying program, made its configuration file closed too (tried with version 1.60.1).
- **Errors on the screen:** a failed load by hand did not show the broken account row (tried).
- **`beara_bones/home/offsite.py`:** the new check for cut-short backups and the renamed function open nothing new.
- **Dependencies:** none added or changed.
- **Abuse and cost:** nothing new for visitors to call. If a backup was made while a football update was waiting to start, that update runs once after the restore. I saw the waiting job come back. It costs one ordinary update.

#### NEEDS A HUMAN

- **The owner:** has anybody else ever had an account on the site? If so, finding 3 matters today.
- **The owner:** ruling 21a accepts the risk in finding 4. Claude made that ruling, so it needs a yes.
- **Somebody qualified in data protection:** what has to be reported, to whom and how fast, if a Pi or a drive with accounts on it is stolen. Also, whether an account deleted on request may come back through a restore.

#### NOT CHECKED

- **The real server, its backups and its drive:** out of bounds. So I don't know whether its disks are encrypted, which version its database tools have, or which accounts exist.
- **Postgres 17:** this machine has 16.16.
- **The box that brings football files back, against a real store:** I read it and its tests, and didn't run them.
- **Off-site storage at a real company:** none was available.
- **Known problems in the existing dependencies:** this release changes none, so I ran no audit.
- **Part B, the download rule:** not built yet.

### security-reviewer, second look (`724a003`)

#### VERDICT: PASS

This is for version `724a003`. All six findings are closed, and the fix brings in no weakness that should hold up the release. I list three small new ones; each needs a sentence and can wait.

"Tried" means that I typed the guide's own boxes on throwaway databases, with Postgres 16.16. I treated the implementer's report as claims and checked the ones that matter here myself.

#### MY FINDINGS, ONE BY ONE

**1. An intruder gets their way in back: closed.** The guide now says "not yet" when nobody knows who did the damage, and sends the reader to Claude first. Step 4 says to change the password in that case too. Read, and the test for it passed.

**2. A stolen Pi: closed.** The new part names every kind of key that I found in the example settings file. It says to copy the backups first, and to change every account's password before the swap. New weakness C and concern 10 below are about its edges.

**3. Access that was taken away comes back: closed.** Tried again, with an administrator whose account was closed after the backup:

- Step 5 now shows `helper (closed)` in the live database and `helper (administrator)` in the restored one.
- The new box said `CLOSED`.
- After the swap, that person could no longer sign in, and the owner could.

**4. A backup that somebody changed can run programs: closed as far as words can.** Step 2 now says that `WHOLE` means complete, not safe.

- **Leaving out version 17.6 is acceptable.** It matters only if somebody has written to the database and the server's tools are old. The guide now stops a reader who suspects a break-in.
- **It isn't written down yet.** At `724a003` I found no mention of 17.6 in `decisions.md`. Please add it to the list there.

**5. Kept copies have no end date: closed.** A reminder for 90 days stands in both places.

**6. A folder's name on a drive acts as a command: closed.** Tried with seven hostile names, among them quotes, backwards quotes, `$(…)`, a line break and a control character. Nothing ran. A name with a line break gives a folder that doesn't exist, which does no harm.

#### THE NEW BOXES

**Can the closing box touch the live database? No.** It always puts `restored_` in front of the name.

- The live accounts were the same before and after every try.
- After the swap, when no `restored_…` exists, it said `NOT CLOSED` and the live account stayed open.
- Without the first block, or in another folder, it also said `NOT CLOSED`.

**Can a name change the database command? No.** I tried quotes with `OR true`, a colon, a percent sign, an empty name and one of the database tool's own commands. Each gave `NOT CLOSED`, and nothing changed. A name with a backslash and a colon closed only that account.

**Can a name run something in the shell? Only one with an apostrophe:** see A below.

**`left` and `unswapped`, the new functions of the first block: sound.** They only read. After a swap, "Give up" said `ALREADY SWAPPED` and `NOT GIVEN UP`, and both databases were still there. When I closed the database to the site's user, so that the look itself failed, "Give up" refused too.

#### NEW WEAKNESSES

**A. An account's name with an apostrophe in it can act as a command (low).**

- **Where:** step 5, the box `A='NAME'`.
- **How sure:** tried. I put a name like `x'; command; '` straight into the database. Typed as the list shows it, the command ran.
- **What limits it:** the site refuses such names, so somebody must already have written to the database. The reader must also take the name for one they know, as the guide says to give up at an unknown one. The existing test tries other signs, but no apostrophe.
- **Fix:** add "A name with an apostrophe (') in it? Don't type it: give up, and ask Claude."

**B. `NOT CLOSED` has no way out the second time (low).**

- **Where:** step 5, the last answer.
- **What could happen:** the box keeps refusing, the reader goes on to step 6, and the account that should be closed is open on the live site.
- **How sure:** from reading.
- **Fix:** add "If it says so again: give up, and ask Claude."

**C. Two parts of the guide disagree about a stolen Pi's file store (low).**

- **Where:** "After losing the Pi" says never to type the old file store keys again. "Object storage", in the part about Garage's own folders, says to copy them from the old settings file.
- **What could happen:** a thief's keys go on working in the new store. The guide's example has the store answer only on the Pi itself, so they would be of little use from outside.
- **How sure:** certain about the words.
- **Fix:** add to the second place: "Was the Pi stolen? Then make a new key, and delete the old one."

#### THE IMPLEMENTER'S CONCERNS

- **4, one value can still show in an error: right, and acceptable in the guide.** Tried with a row whose values stood in the wrong columns: the load's log showed one made-up scrambled password, and nothing else of the row. A backup that the site made itself shouldn't have such a row. The guide tells the reader to cut out anything personal, but gives only a name and an e-mail address as examples. Add "or a long row of letters and signs".
- **9, a backup's file name typed after `F=`: right, and acceptable.** Tried: a hostile name runs if it is typed bare. In a terminal, `ls` shows such a name in quotes, which are safe when copied along. **Don't put quotes into the box itself:** together with those from `ls` they would cancel out, and the name would run. If anything is added, let it be "A name with other signs than letters, digits, `_`, `-` and `.`? Stop."
- **10, the list of keys covers only this project: right, and worth one sentence.** A thief also gets the keys for signing in to other computers, and whatever other programs on the Pi hold. Add: "Tell Claude what else ran on the Pi, and which other computers it could sign in to." The reader is already sent to Claude the same day, so it can wait.

#### NEEDS A HUMAN

These two are still open from my first report. The fix doesn't touch them.

- **The owner:** a yes to ruling 21a, the risk in finding 4.
- **Somebody qualified in data protection:** what must be reported, and how fast, if a Pi or a drive with accounts on it is stolen.

#### NOT CHECKED

- A real Pi, a real phone and Postgres 17.
- The full suite, which was running elsewhere. I ran 22 tests that cover the mended boxes, and all passed.
- The implementer's runs by hand, beyond what I repeated here.
- The words that show rclone's configuration in `nano`: read, not tried.
- The release plan's new links, and how its tables look on a phone.

I searched all commits from `d82f041` to `724a003` for private names, addresses and keys, and found only made-up ones. No package was added or changed. My throwaway databases and my folder are gone, and the checkout is unchanged.

### platform-engineer, first look (`d82f041`)

**VERDICT: PASS WITH CONDITIONS**

This release can go live on its own, and it can be undone without losing data. The draft plan had one real fault in its way back. I have mended it in the plan.

**Conditions before the merge:**

1. The corrected plan is committed. The owner's lasting link to it must name that new commit. `d82f041` still holds the uncorrected plan.
2. The pull request's description carries the way back and the lasting links, because going back takes the plan out of the project.
3. All checks on the pull request are green. `make dbt-checks` hasn't run on this commit yet, and only GitHub can run it.

#### FINDINGS

**1. Important, mended in the plan. The way back skipped the restart and the look at the database.**

If the football page didn't open, or Telegram said "It needs you", the draft sent the owner straight to part 4 of "When the site is down". I tried both cases on a private copy:

- **The database couldn't be reached.** Part 4 ended in `FAILED`, where the guide says "stop". The site stayed down. Once the database answered again, a restart brought the site back.
- **The Pi's release failed, and so did its own way back.** Part 4 says "stop" at once. The restart in part 1 brought the site back within seconds.

This release changes nothing that the running website uses, so those two causes are the likelier ones.

- **Effect on users:** the site could have stayed down until Claude helped.
- **Fix, done:** the plan now starts at the guide's first line. If the restart and the database aren't the answer, the guide leads to part 4.

**2. Mended in the plan. Some of the Pi's messages had no answer.**

"The site isn't answering as …" is the one that comes if the site stops after the release. Two rarer ones were missing too: "self-deploys have stopped", and that it couldn't look for a new version.

**3. Minor, a known limit. There is no full way back at night.**

Between 23:30 and 05:00 Spain time, only a restart is allowed. The plan says so. A merge in the daytime avoids it, but nothing has to wait for that.

**4. Minor, older than this branch. The guide is wrong about one safety check.**

`docs/deployment.md`, under "Updating", step 2, says that `check --deploy` stops when the database can't be reached. A comment in the `Makefile` says the same. When I tried it, the check passed, and the next step (the backup) stopped the release. That is still before anything changes, so users aren't affected. Mend it with pull request 2, as a change to the guide now would move the lasting links.

**The five questions of a release review**

| Question                                 | Answer                                                                                                                                                                                                     |
| ---------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Can it go live on its own?               | Yes. I merged it into `ffbdfb3` in a private copy without conflicts, and the Pi's own script released it                                                                                                   |
| Can it be undone?                        | Yes, in both ways. Each took under 15 seconds there. The football page opened with the right version, and every table was unchanged. After a revert, the files are exactly those of `ffbdfb3`              |
| Data changes, "add first, remove later"? | It makes none                                                                                                                                                                                              |
| New settings, keys, services or costs?   | None                                                                                                                                                                                                       |
| How will anyone know that it is broken?  | The Pi checks the site after the release, goes back by itself and sends a Telegram message. It only asks whether the site and the database answer, so the plan has the owner look at the football page too |

**Also tried, and it held**

- **The rehearsal in the plan:** lines 1 to 8, with the guide's own boxes. Every answer was as the plan says, and the live database was unchanged.
- **A whole restore:** a deleted account came back. After swapping back and giving up, the live database was exactly as before.
- **The new checks can fail.** I broke five things on purpose, and each time a test failed:
  - the restore test's look for a cut-short backup
  - the guide's `WHOLE` or `BAD` check
  - the ban on deleting the live database
  - the all-or-nothing swap
  - keeping the last copy of a backup
- **The older test that this branch edits isn't weaker.** It still has to fail in the loading step.
- **The new file store test needs no database.** That matters because GitHub's `store` check has none.
- **The lasting links are right.** `c54e610` is the last commit that changes the guide. It is on GitHub, it stays in `main` after a merge commit, and every section that the plan links to exists.

#### THE WAY BACK

If the football page is well but something else is wrong, press **Revert** on the pull request and merge the new one when its checks are green. If the football page doesn't open, sign in to the Pi and follow "When the site is down" from its first line, by the lasting link in the plan.

No data is lost either way. But going back also brings back the old restore steps, which delete the live database first. If only the guide's words are wrong, mend them instead.

#### NOT CHECKED

- **The real Pi.** The private copy ran the real site, the real release script and `make deploy`. The services, the administrator's rights, GitHub's answer and Telegram were stand-ins. So nobody knows how long the release, the way back or a restore takes on the Pi.
- **The way back was never rehearsed on staging or on the Pi.** There is no staging copy. The plan leaves that box blank and says so.
- **GitHub's buttons and the rules that protect `main`.** I read the plan's words for them, but pressed nothing.
- **Postgres 17.** This machine has 16. The earlier trial used 17, and GitHub's checks do too.
- **A stopped database server.** Other reviewers were using it, so I made it unreachable for my copy only.
- **"After losing the Pi", Dagster, and Garage's own folders.** I read those parts, and didn't try them.
- **Whether Uptime Kuma watches the live site.** The project doesn't say.

#### CORRECTIONS TO THE PLAN

All in `/home/user/beara_bones/docs/releases/no-lost-data/deployment-plan-1-restore.md`. It isn't committed. The project's formatting check has tidied the file, so the changed tables show more altered lines than words.

1. **Top of the page:** the last version checked is now `d82f041`, not `5ff8c0b`.
2. **"Before", rollback rehearsed:** it now says that this check released `d82f041` on a private copy and went back in both ways. The date and time stay blank.
3. **"If something else happens":** a new row for "The site isn't answering as …".
4. **"If something else happens", the row for other messages:** it now also covers "a new version" and "self-deploys have stopped". It says "Nothing new went live, and the site runs as before" in place of "nothing is broken".
5. **"Watch for":** "The site isn't answering as …", while the football page doesn't open, now counts as a reason to go back.
6. **"Go back on the Pi", item 1:** it starts at the guide's first line, not at part 4, and says why.
7. **"Go back on the Pi", new item 2:** what to do if the guide says "you are done" before part 4. The items after it have new numbers.
8. **"Go back on the Pi", heading:** at night, the restart in part 1 is allowed. The draft allowed nothing.
9. **"Rehearsal":** it now says that an AI last did these lines with the guide as it is now.

**Left as it was:** the question about Garage's snapshots is still a question, without steps. Apart from that, the plan has every part of the template.

### platform-engineer, second look (`724a003`)

**VERDICT: PASS WITH CONDITIONS** for 724a003.

Nothing in this version stops the release. Two conditions are left, and both can only be met once the pull request is open: its description (point 5) and green checks. Nothing here was tried on the real Pi.

#### 1. My finding 4: closed

- **The guide** now says that `check --deploy` doesn't open the database, and that the backup is the first step that does.
- **The comment in the Makefile** says the same.
- **Both are true.** In my first look, with the database out of reach, the check passed and the backup then stopped the release.

#### 2. The plan's line 3 and the lasting links: right

- `7dd40db` is the last commit that changes the guide. The two commits after it change only papers in `docs/releases/no-lost-data/`.
- All five lasting links carry its full code, and every heading that they name exists there. No link to the older version is left.
- `7dd40db` is on GitHub. With "Create a merge commit", as the plan says, it also stays in `main`.
- "When the site is down" is word for word the version that I tried in my first look.

#### 3. Does the plan still hold? Yes, but for one wrong sentence, now corrected

I typed lines 1 to 8 of the rehearsal again, on a private copy with the guide's new boxes.

| What I tried                                                    | What came back                                                                                                    |
| --------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------- |
| The rehearsal on the new version                                | Every answer as the plan says, ending in `GIVEN UP`. The live database was unchanged, and nothing was left behind |
| The rehearsal on the version before, as after going back        | The same. So "They work with the version before too" also holds for the new boxes in steps 0 to 5 and "Give up"   |
| Line 7 while something still uses the restored copy             | "is being accessed by other users" and `NOT GIVEN UP`. The pause stayed on. Typed again later: `GIVEN UP`         |
| A whole restore, with "Give up" typed by mistake after the swap | `ALREADY SWAPPED`, `NOT GIVEN UP`, and nothing changed                                                            |
| Closing an account in step 5                                    | `CLOSED`. After the swap, that account was still closed                                                           |
| Swapping back                                                   | `SWAPPED BACK`, `GIVEN UP`. The live database was exactly as before the restore                                   |

#### 4. The minutes after the merge: nothing changes on the Pi

- **The Makefile:** only a comment changed. `make deploy` runs exactly the same commands as in `ffbdfb3`.
- **`offsite.py`:** only the off-site backup and the restore test use it. A release runs neither.
- **What that change does:** if a restore test fails over a broken row, its message no longer shows the whole row.
- **Tried with 724a003:** the Pi's own script released it and restarted the site. I then went back by hand with part 4, and again with a revert. The football page opened each time with the right version, and the database was unchanged.
- **The new checks can fail:** I undid the change in `offsite.py`, and then the new guard in "Give up". Each time, the tests meant for it failed.

#### 5. My three conditions

**The plan is committed: met.** I have corrected one sentence since, so that needs a commit too. The lasting link to the plan must name that new commit, not `724a003`. The links to the guide stay at `7dd40db`.

**Green checks: open.** All of them, including `dbt`, which only GitHub can run.

**The description: open.** It must hold these eight things:

1. **What changes.** Nothing for visitors, but the site restarts. For the owner, the restore guide is new, and the restore test notices a backup that was cut short.
2. **How it goes live.** Merging puts it live within minutes. Use "Create a merge commit". There is no database change, new setting, key, service, cost or step on the Pi.
3. **The version to go back to:** `ffbdfb3`.
4. **Three lasting links,** each with the full code of its commit:
   - the plan, at the commit that holds its final words
   - "When the site is down", at `7dd40db`
   - "Restore a database backup", at `7dd40db`
5. **The way back,** in these words:

   > **The football page opens, but something else is wrong:** press Revert on this pull request, and merge the new one when its checks are green. This works between 07:00 and 22:45 Spain time.
   >
   > **The football page doesn't open, or Telegram says "It needs you":** sign in to the Pi and follow "When the site is down" from its first line, by the lasting link. If it leads you to part 4, GOOD must be `ffbdfb3`, and the question about the database prints nothing. Between 23:30 and 05:00, do only the restart in part 1.
   >
   > **No data is lost either way.**

6. **The warning,** in these words:

   > Going back brings back the old restore steps, which delete the live database first. If only the guide's words are wrong, don't go back: have them mended. After going back, restore a backup only by the lasting link above.

7. **How it was tested, and what wasn't.** The way back was tried on a private copy, with stand-ins for the Pi's services, GitHub and Telegram. It was never rehearsed on staging or on the Pi, and nobody has done a restore on the Pi.
8. **No real server's folder, user, drive or database name,** and no password or key.

#### NEW FAULTS

None that affects users. Two small ones in the papers:

- **`decisions.md`, "Still open",** lists four things that are mended now: item 1 of "Give up", "Give up" from another folder, the note in the trial's record, and step 1's answer. Move them to "Mended since".
- **The plan, "Before",** says that this check released `d82f041`. That is true, but I have now done the same with `724a003`. You can name that instead. I left it, as it isn't wrong.

#### CORRECTIONS TO THE PLAN

One, in `/home/user/beara_bones/docs/releases/no-lost-data/deployment-plan-1-restore.md`, not committed:

- **Rehearsal, line 6:** "A word in brackets after it is right" is now "`(administrator)` after it is right". The guide can also show `(closed)`, which means that nobody can sign in with that account. The formatting check then changed the width of that table, so more lines look altered.

#### NOT CHECKED

- **The real Pi, a real phone and GitHub's buttons.** So the times on the Pi aren't known either.
- **Postgres 17.** This machine has 16. GitHub's checks use 17.
- **The new part about a stolen Pi, and the search on a drive.** I read both and didn't try them.
- **The full suite and `make dbt-checks`.** I ran only the restore test's own tests (12 passed) and the restore guide's tests for the parts that I broke on purpose.

### platform-engineer, after the pull request was opened (`332b272`)

**VERDICT: PASS WITH CONDITIONS** for 332b272. The mend is right, and the release plan still holds. The conditions are at the end.

1. **The cause is right, and the test proves as much as before.**
   - With `XDG_CONFIG_HOME` set, the old test failed twice here, as on GitHub, and left its file in that folder. The mended one passed with it set and without, and left nothing there.
   - It can still fail: when I made the guide's box leave a key behind in rclone's file, both cases failed.

2. **The guide holds where `XDG_CONFIG_HOME` is set.** It never assumes the usual place, but asks rclone where its file is.
   - With the file really in another folder, the guide's box brought the football files back in both cases.
   - The commands that make and find the file also pointed to the right one.

3. **The release plan still holds.**
   - Since `7dd40db`, only this test and papers have changed. Nothing that runs on the Pi is different, so the release and the way back are the same.
   - I corrected line 3 to `332b272`, uncommitted. The links to the guide stay at `7dd40db`.

**Conditions before the merge:**

- **All checks are green on the newest commit, once it is pushed.** When I looked, `check` and `e2e` were still running on the commit before.
- **Three things in the pull request's description are mended:**
  - Under "The way back", the link to the release plan can't be tapped. Stray backquote marks around its address make GitHub show it as plain text. The owner is told to save that link before merging.
  - Every link to the plan must name the commit that holds the corrected line 3.
  - "On `724a003`. Only papers … have changed since" is no longer true, as this test has changed too.

**Not checked:** GitHub's own run of the mended test, as it isn't pushed yet. I ran only the mended test, not the whole suite. The local Postgres on this machine is stopped, and its log ends before the machine's last start at 08:47 UTC. I left it alone, and this test doesn't need it.

### ux-expert, first look (`d82f041`)

**VERDICT: PASS WITH CONDITIONS**

One condition before merging: finding 1. It takes two sentences in the guide. The rest can follow later.

Can the owner do these things from a phone?

| Task                                     | Answer                                                                                                                                |
| ---------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------- |
| Finish an ordinary restore               | Yes. I followed steps 0 to 8, then 9 and 10, in a terminal 46 letters wide. The deleted account came back, and swapping back undid it |
| Notice a wrong turn                      | Yes, except in finding 1                                                                                                              |
| Find their place after a lost connection | Yes. "Where am I?" was right both times I needed it                                                                                   |
| Give up safely                           | Yes before the swap. After it, "Give up" gives a false answer                                                                         |

#### FINDINGS

**1. "Give up" says that the restore was undone when it wasn't. Fix before merging.**

_Where:_ "Where am I?" and "Give up before the swap", after step 7 has said `SWAPPED`.

_What a user would experience:_

- The connection drops after the swap, while the site is stopped. "Where am I?" says in bold that the site is down, and to start it "with item 1 of Give up, whatever else you see here".
- The link lands on the heading "Give up before the swap". Item 1 has no "now go back", and item 2, "Clear up", is right below it.
- I did both. The screen said `GIVEN UP`, which the guide explains as "everything is as it was before you began". That was false: the restored database was live, and the old one was still there as `before_restore_…`.
- It also takes the pause off, and skips building the football tables again.
- "Where am I?" then shows the row that calls `before_restore_…` "left from an earlier restore". Only a remark in brackets at the end of that row leads back to step 8.

No data was lost, and step 9 still swapped back correctly from there. The paragraph above item 1 does say that "Give up" doesn't undo a swap, but a worried reader who was sent to "item 1" can miss it. I found no automatic test for this case, and the trial's record doesn't list it.

_How many:_ the one person who restores. It needs a drop, or a change of mind, after step 7. That is when they switch apps to read step 8.

_Smallest fix:_

- At the end of item 1: "**Sent here only for this item? Go back now, and don't do item 2.**"
- At `GIVEN UP`: "If step 7 has said `SWAPPED`, this has not undone it: do step 9."
- Safer still, later: let the box refuse when `before_restore_…` exists and `restored_…` doesn't.

**2. Item 1 of "Give up" doesn't say what you should see.**

_Where:_ the same place. It is already on the list of deferred minors.

_What a user would experience:_ this is the box for when the site is down, and it has no list of answers. It also relies on names "that you wrote down in step 6". If those are lost, a Pi without one of the three services answers "Unit … not found", which only step 8 explains.

_How many:_ anyone who loses the connection in steps 6 to 8.

_Smallest fix:_ "It prints nothing. 'Unit … not found': type it again without that name." Do it together with finding 1.

**3. The guide never says to press Enter after pasting.**

_Where:_ "Good to know", and every box.

_What a user would experience:_

- GitHub's copy text for all 121 boxes on the page ends without a line break. In my terminal a pasted box waited until I pressed Enter.
- Several steps say "it prints nothing", so a box that never ran looks like one that worked.
- When I pasted two boxes without Enter between them, they ran together. The screen showed `deploys.log` and `inactive`, which step 1 reads as "the pause is on". It wasn't. I was the administrator there; an ordinary user would probably get an error instead.

_How many:_ probably few, as the owner has typed on the Pi before.

_Smallest fix:_ in "Good to know": "After pasting a box, press Enter."

**4. The release plan hides its "If you don't" column on a phone.**

_Where:_ the release steps in `deployment-plan-1-restore.md`, as it is at d82f041.

_What a user would experience:_ the table is about 450 points wide and 360 are visible. Most of the last column is off the right-hand edge, and that column holds "Don't merge". The rehearsal table is cut off slightly too.

_How many:_ the owner, at every release read on a phone.

_Smallest fix:_ one line above each table: "On a phone, slide the table sideways: the last column says what to do if it goes wrong."

_Picture:_ /tmp/claude-0/s/911630738277/scratchpad/ux_rel_7k2q/shots/plan-steps.png

**5. The table in "Where am I?" is long.**

_What a user would experience:_ it is nearly four phone screens, in two narrow columns. Two rows repeat the same long warning: the new backup in "Later" makes the Pi delete the oldest of its ten. "Later" itself, where that happens, doesn't give the warning.

_How many:_ anyone who loses their place.

_Smallest fix:_ move the warning into item 4 of "Later", and shorten those two rows.

_Pictures:_ /tmp/claude-0/s/911630738277/scratchpad/ux_rel_7k2q/shots/where1.png and /tmp/claude-0/s/911630738277/scratchpad/ux_rel_7k2q/shots/where2.png. "Give up" is in /tmp/claude-0/s/911630738277/scratchpad/ux_rel_7k2q/shots/giveup.png.

**6. After losing the Pi, the guide counts on a file that nobody was told to save.**

_Where:_ "Restoring from off-site" (read, not tried).

_What a user would experience:_ it asks for rclone's configuration "as you saved it from the old Pi". The set-up part only says to keep the passwords. There is a way round, but it means making both connections again by hand.

_How many:_ nobody today, as the off-site backup isn't set up. Everybody who sets it up later and then loses the Pi.

_Smallest fix:_ one sentence in "1. The destination": save that file in the password manager too.

**7. Small ones, each a sentence.**

- **Step 3:** the box that deletes stands between "make" and "load". The trial's tester typed it by mistake, and the answers led back. Move it to the end of the step.
- **Step 5:** `leagues` is only a number, so it can't show that a league's name or settings are back. Say that step 8 is where you see that.

#### WORKS WELL

- Every box ends in one clear word, and the live database keeps its name until step 7.
- A cut-short backup said `BAD`, a placeholder left in did no harm, and a weak password was asked for again.
- All links inside the page work, and the code and the site use the words that I compared with the guide.
- The guide is honest about what nobody has tried on the Pi.

#### TEST WITH REAL PEOPLE

The rehearsal that the release plan offers is the right test. While doing it, the owner should note:

1. Does the terminal app stay connected while you read GitHub in the other app? If not, "Where am I?" is part of every restore. **This matters most.**
2. Can you copy a whole box in the app or browser that you use, and do you know to press Enter?
3. Do you have a Ctrl key, and do you notice that you must press Ctrl and C after `LOADED`?
4. Do the links inside the guide jump to the right place in the GitHub app?
5. Can you type or copy a backup's long file name without a mistake?
6. Can you tell from the list which backup is from before the trouble?

#### NOT CHECKED

- **A real Pi, phone or terminal app.** I used a terminal as narrow as a phone's. `sudo` and the site's services were stand-ins, and Postgres was version 16, not 17. The site's code, the database steps and the building of the football tables were real, with a made-up league.
- **GitHub's own styling.** I took the finished page from GitHub, but its style files were blocked here. The pictures use a public copy of GitHub's text style, so sizes can differ a little, and I couldn't see the copy button.
- **The site in a browser after the restore.** I checked the accounts in the database instead.
- **A connection that drops during the load.** The trial's record covers it.
- **"After losing the Pi" and "Restoring from off-site".** I only read them. Setting up a whole new server alone from a phone looks unrealistic to me, but only the owner can tell.
- **"Later: delete the old database"** was read, not followed.

**Two slips of mine, both put right:**

- My made-up league was first written into the checkout's own `data/football/` folder, which Git ignores, from about 05:14:30 UTC for under a minute. The folder was empty before. I moved my files out, and it is empty again. Another reviewer's football run at that moment could have met them.
- A paste test made a stray file, `/dev/nullls`. I removed it.

My throwaway database, its user and my files are gone, except the four pictures. No file that Git tracks was changed.

### ux-expert, second look (`724a003`)

**VERDICT: PASS** for 724a003.

The condition from my first report is met: "Give up" no longer says that a restore was undone when it wasn't. What I found new is small, and none of it needs to hold the merge. Each change to the guide also moves the release plan's lasting links, so make these changes together or leave them.

I followed the changed steps in a terminal 46 letters wide, on a throwaway database, and looked at the page at phone width.

#### MY FINDINGS, ONE BY ONE

1. **"Give up" after a swap: closed.** I repeated the wrong turn: swap, lose the connection, start the site with item 1, then type item 2 all the same.
   - The screen said `ALREADY SWAPPED` and `NOT GIVEN UP`. Both databases and the copy of the backup were still there.
   - Step 9 then swapped back, "Give up" said `GIVEN UP`, and the live database had its old accounts again.
   - Item 1 now tells the reader to go back. Typed in another folder, item 2 also says `NOT GIVEN UP`.
2. **Item 1 has no answers: closed.** It covers "prints nothing" and "Unit … not found". I got the second on a stand-in server without Dagster.
3. **Press Enter: closed.** It is in "Good to know", before the first box.
4. **The plan's hidden column: closed.** The line stands above both tables that are too wide, 453 and 387 points where 358 are visible. The other three fit.
5. **"Where am I?" is long: closed.** The warning is now in "Later", item 4, before the box that it is about. The table is about a tenth shorter. It is still over three screens, but each row now says one thing.
6. **rclone's configuration: closed** (read, not tried).
7. **Small ones:**
   - Step 5, `leagues`: closed.
   - Step 3, the box that deletes: still open, on purpose. I agree with leaving it. "Skip the next box" is in bold, and the answers lead back.

#### THE CHANGED PARTS, READ AS THE WORRIED OWNER

- **Step 4, item 3:** clear.
- **Step 5:** good. Somebody with one account is sent on to step 6 by the first answer. The part for other accounts begins with "Only if other people have accounts".
- **"Give up":** two screens long, but each answer begins with the words on the screen, and the good ones come first.
- **A stolen Pi:** the bold question lets everybody else skip it. It fills about a screen before item 1.
- **"Where am I?":** it led me to the right place after the swap.

**What an owner with one account now reads for nothing: very little.** By my count, without the boxes, the guide grew by about 590 words. About 120 of them are in an ordinary restore up to step 10. I would cut one sentence.

**Cut from step 2:** "That means complete, not safe: only use a file that has always been in your own hands."

- It comes right after the good news `WHOLE`, and can stop somebody whose file is one of the Pi's own.
- It matters only for a file from somewhere else. So add it to step 0, item 3, after "copy it into `backups/` first": "Only use one that has always been in your own hands."

#### NEW FAULTS, WORST FIRST

All are small.

1. **Two answers fit the same reader** ("Is a restore what you need?").
   - Accounts that were deleted, nobody knows how, fit the first line, "yes", and also the second, "not yet". A worried reader stops at the first one that fits.
   - _Who:_ anyone who doesn't know the cause.
   - _Fix:_ begin the first line with "You know how it happened: accounts or settings were deleted or spoiled, and you can't put them right by hand". Or put the "not yet" line first.
2. **The box that closes an account also closes your own** (step 5).
   - I typed the owner's name. It said `CLOSED`, and then no account was open. The guide says "not yours", but not how to get back. After the swap you couldn't sign in. Step 9 still brings the old database back, so nothing is lost but the work.
   - _Who:_ only an owner whose site has other accounts, and who types the wrong name.
   - _Fix:_ add to `CLOSED`: "Was it your own? [Give up](../../deployment.md#give-up-before-the-swap), and begin again." Safer, later: the box refuses to close the last open administrator.
3. **`(administrator)` isn't explained** (step 5).
   - Even somebody with one account sees it after their name. Only `(closed)` is explained.
   - _Who:_ everybody who restores. It is a moment's doubt.
   - _Fix:_ "only your own, with `(administrator)` after it".
4. **After a theft, the saved off-site configuration may no longer work** (read, not tried).
   - The reader changes the key of the off-site storage. "Restoring from off-site" then has them paste the saved file, which holds the old key, and that ends in "stop".
   - _Who:_ only after a theft, and Claude is already helping then.
   - _Fix:_ add to that line: "and put the new one into your saved configuration".

#### WORKS WELL

- The load box typed a second time said `LOADED` again and loaded nothing twice.
- The football check in another folder says "type the first block again", no longer `BUSY`.
- A wrong name, or a wrong capital, gives `NOT CLOSED` and changes nothing.
- All links inside the guide work. The plan's lasting links name the guide as it is now.

#### TEST WITH REAL PEOPLE

My six questions still stand. One is new: the first block now fills over 20 lines of a phone's screen, and its text contains the words `NOTHING LEFT` and `ALREADY SWAPPED`. Does the owner see that these are part of the box, and that the answer is the name below it?

#### NOT CHECKED

- **A real Pi, phone or terminal app, and GitHub's own styling.** As before: `sudo` and the services were stand-ins, Postgres was version 16, and the page was shown with a public copy of GitHub's text style.
- **Step 8's building of the football tables, and signing in on a web page.** I looked at the accounts in the database instead.
- **"Later", the stolen Pi, the search on a drive and rclone's file:** only read.
- **The implementer's own hand runs and tests:** I didn't repeat them. What I call closed rests on what I saw, except where I say "read".
- **The full suite:** not run, as you asked.

I changed no project file, and nothing was written into the checkout's data folder. My throwaway database, its user and my files are gone, except one picture of step 5: /tmp/claude-0/s/911630738277/scratchpad/ux_rel2_m4x9/shots/step5a.png

## The product-advisor's position, word for word

**POSITION: SUPPORT**

This is about pull request 1 only: the restore guide and the stricter restore test. Nothing in it needs to change before the merge. I read the papers and the guide. I ran nothing.

**Does it deliver the outcome, or only the list of criteria?** It delivers the outcome that belongs to this part: following the guide no longer puts the live database at risk, even with a bad backup. That was shown on private copies only. Two things are easy to mistake for part of it:

- **It doesn't show that the owner's own backups are any good.** The project map calls that the most urgent job. The rehearsal on the Pi would be the first test of it.
- **The stricter restore test changes nothing today.** It tests the off-site backup (the copy kept outside the Pi), and neither of the two was set up on 29 December.

**STRONGEST ARGUMENT AGAINST**

A lot of care went into something that happens rarely, for one person, and nobody knows of a database that was lost this way. The likelier disaster is a dead disk, and this release does nothing about that. The guide is now over 550 lines long, and every change to it means checking it again, which is upkeep for one person.

I still support it. The old steps delete the only live copy before anyone knows whether the backup works, and leaving them in place is worse than a long guide.

**ASSUMPTIONS**

The first three are the riskiest.

| Assumption                                                         | Evidence                                                                                                                                                                            | Risk if wrong                                                            | Cheapest test                                                                                       |
| ------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------- |
| The real backups load on the Pi                                    | None. Every trial used made-up data                                                                                                                                                 | The guide fails on the day it is needed. The live database is still safe | The rehearsal, with the newest backup                                                               |
| There is a good backup when it is needed, also after the disk dies | Weak. The Pi keeps ten, on the same disk as the database. The design says that an external drive had the newest copies on 29 December, and that nobody has tried to restore from it | Accounts and settings are lost, whatever the guide says                  | After the rehearsal, do the same with a backup taken from the drive. Ask Claude for the steps first |
| The owner can follow the guide alone, on a phone, under stress     | Only AI testers, in a terminal as narrow as a phone                                                                                                                                 | A longer outage. Up to the swap, giving up is safe                       | The same rehearsal, with the ux-expert's seven points at hand                                       |
| The time that the site is down is acceptable                       | 20 seconds on a private copy. Unknown on the Pi                                                                                                                                     | Visitors find the site down for longer than expected                     | None that is cheap. The rehearsal times the load, but stops before the site goes down               |
| Only the owner has ever had an account                             | The project map names only the owner's account. The security-reviewer's question is still open                                                                                      | Closed accounts come back. Step 5 now shows them                         | The owner answers. Line 6 of the rehearsal lists the accounts too                                   |

**ALTERNATIVES**

- **Don't release it.** Gains: no long guide to look after. Gives up: the steps that delete the live database first stay in place. I advise against it.
- **The smallest version: take the old steps out, and write "stop, and ask Claude".** Gains: almost nothing to maintain. Gives up: the owner can't do an ordinary restore alone.
- **A shorter guide, with the site down during the load.** Gains: fewer steps. Gives up: seeing a fault before the site stops. The owner turned this down after the first review, and I see no new fact that reopens it.
- **Set up the off-site backup first.** Gains: cover for a dead disk, and the restore test starts to work. Gives up: nothing, but it doesn't replace this release. It should come next.

**STAKEHOLDERS**

These are likely reactions. I haven't met anyone.

- **The owner** will likely accept it. The reason fits in one sentence: it used to delete first, and now it checks first. They will likely object to the length, and to how often the guide says to ask Claude: it names Claude 27 times. An ordinary restore doesn't need that help, but most of the unusual cases do. They may ask first: "So are my backups good?" The honest answer is "nobody knows yet".
- **Someone looking at the owner's work** will likely value the trade-offs and the honest list of what wasn't tried. They will likely not read the evidence file, which is very long. The summary and the release plan are the pages to show them.
- **Someone who wants to learn from it or reuse it** will likely find the idea useful: load beside, compare, then swap. The trial's record of what went wrong helps them too.
- **A football follower** will likely notice nothing but a restart.

`docs/STAKEHOLDERS.md` is still thin where it matters here. It doesn't say how long an outage is acceptable, how much work by hand is too much, or whether the owner can sign in to the Pi when away.

**WHAT CHANGED DURING THE BUILD THAT THE OWNER SHOULD KNOW**

I agree with all four.

- **The guide covers more than the approved design** (ruling 28). It now deals with an intruder, a stolen Pi and closed accounts that come back. By the ux-expert's count that is about 590 more words, some 120 of them in an ordinary restore.
- **"Give up" can keep a copy of a backup** (ruling 20). The plan had it deleted every time. The copy holds personal data, and the guide says to set a reminder for 90 days.
- **A new Pi must use the old database user's name** (ruling 6), and its off-site backup waits until the restore is done (rulings 8 and 9).
- **The last small points wait for pull request 2** (ruling 32). If that one is delayed, so are they. The one I would do first is the order of the first two answers in "Is a restore what you need?". Somebody who suspects a break-in can stop at "yes" before reading "not yet". Step 4 catches it a second time, so it needn't hold this release.

**DECISIONS FOR THE OWNER**

Before the pull request:

1. **Ruling 21 (a): do you accept that a backup file which somebody has tampered with could run commands as the site's own user?** I recommend yes. The backups come from the Pi itself, the load has no administrator's rights, and the guide says to use only files that have always been in your own hands. For visitors it changes nothing.
2. **The private security point.** The evidence says that one is left for you to decide. I haven't seen it, so my support doesn't cover it. Settle it before you approve.
3. **Has anybody else ever had an account on the site?** If yes, step 5 of the guide matters to you, and so do the questions for somebody qualified in data protection.

After the release:

4. **Will you do the rehearsal on the Pi, and on which day?** I recommend yes, soon. It isn't a condition for the merge, but it gives you more than anything else on this list.
5. **Will you set up the off-site backup next?** I recommend yes. It is work on the Pi, so pull request 2 needn't wait for it. The project map has it as a risk and a question, but not on its list of put-off work, so it could be forgotten. Give it a line there.
6. **Snapshots for the football file store.** Decide this separately. The trials speak for it, but nobody has measured the room that it takes on the Pi.

**WHAT WOULD CHANGE MY MIND**

- **Towards RETHINK:** a way to lose the live database while following the guide in its order. The reviewers looked for one and found none.
- **Towards holding the merge:** a failed check on GitHub that has to do with this change, or a private security point that is serious.
- **Towards a small tool in place of written steps:** the rehearsal shows that the steps are too hard to follow on a real phone.
- **Towards the off-site backup before anything else:** the rehearsal says `BAD` for the newest backup, or the copies on the drive can't be read.

**THE SUMMARY**

I wrote `/home/user/beara_bones/docs/releases/no-lost-data/stakeholder-summary.md`. It says at the top that it is about pull request 1. The qa-engineer's last condition was that this file exists. Whether that condition is met is for the qa-engineer or the owner to say.
