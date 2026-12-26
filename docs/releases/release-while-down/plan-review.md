# Plan review: when the site is down

_25 December 2026. Plan: [2026-12-24-release-while-down.md](../../superpowers/plans/2026-12-24-release-while-down.md). Design: [2026-12-23-release-while-down-design.md](../../superpowers/specs/2026-12-23-release-while-down-design.md)._

| Reviewer                          | First verdict        | After the changes                                                   |
| --------------------------------- | -------------------- | ------------------------------------------------------------------- |
| Testing (qa-engineer)             | BLOCK                | BLOCK twice more, each time on less. Lifted on a condition, now met |
| Architecture (solution-architect) | BLOCK                | PASS WITH CONDITIONS; all three blocks lifted                       |
| Security (security-reviewer)      | PASS WITH CONDITIONS | Not asked again                                                     |
| Hosting (platform-engineer)       | PASS WITH CONDITIONS | Not asked again                                                     |

Only a reviewer who blocks the plan is asked again, at most twice. **Testing's last report still says BLOCK.** It names two sentences to change and says: "With that change made as written below, my verdict is PASS WITH CONDITIONS, and I don't need to see it again." Both sentences are now in the plan exactly as written there. Nobody has checked the plan since.

## Where the reviewers disagreed

They didn't. The same faults made two of them block the plan and two of them set conditions. They offered different ways to tell whether the site is back: the address `/healthz`, or asking the database first. The plan uses the football page instead, for a reason given under "What was turned down".

## What changed in the plan

- **"The site is back" now means that the football page opens.** With the database stopped, the homepage opens as if all were well, so the guide would have said that nothing more was to be done. Tried on this code, also with saved pages.
- **The message says "the football page" in two places.** This differs from the approved design, so the owner decides.
- **Going back asks the Pi whether the database changed.** The plan looked at one pull request on GitHub, but one release can hold several. A second command tells a column that was only added, which is safe, from anything else. A test runs that command.
- **Which version to go back to** comes from a small table. It covers a release that failed and was left in place, an update by hand that failed, and the cases where an older version is no answer.
- **The pause can't be reported as off while it is on.** After a dropped connection, a new sign-in starts in another folder, and the check gave a false all-clear there.
- **No more circles.** Every path ends with the site back, another part, or a stop. One circle was brought in while mending another, and testing found it.
- **Commands that need a decision in between** are no longer in one block, which a phone copies whole.
- **The private copy** listens on its own computer only, makes a new key and password at each start, holds only files that git tracks, and is removed afterwards. Its user has the same narrow rights as the guide describes.
- **The rehearsal** has a stand-in for GitHub, and two new cases: two pull requests in one release, and a change where the right answer is to stop.
- **The small fixes that wait on the branch go out first,** in a pull request of their own. Otherwise undoing this change would undo them too.
- **The deployment plan** must have the owner try the harmless commands on the real Pi, save a copy of the guide, and check that the new script ran.

## What was turned down, and why

- **`/healthz` to see whether the site is back** (testing, 1; hosting, 1). The football page showed the same trouble in the same trial, and it is a page that the owner knows.
- **Counting a changed `uv.lock` as a change of the database** (testing, 4). It changes with nearly every update of a package, so the guide would stop people for nothing. One sentence names this limit.
- **Refusing to start the private copy where there is a `.env`** (security, 2). The copy takes only what git tracks, and git doesn't track that file.
- **Adding a line to `deploys.log` after a release by hand** (architecture, 7). Writing down the live code at the start does the same with less to type.
- **A link in the messages about a failed release** (testing, 10). It is outside the approved design. The guide names those messages at its start, and the summary for users will say so.

## The owner's decisions

On 25 December 2026 the owner approved the plan and the message's two changed places. Later that day, after five AI testers had followed the guide on a private copy, the owner approved a new version of the whole message. It says to open the football page before restarting anything, and that the restart can take a minute and a half with nothing on the screen.

## What the reviewers couldn't judge

- The real Pi: which user signs in, what that user may do with `sudo`, and the names of its services. The owner tries the harmless commands before the release.
- The private copy, which isn't built yet, and whether it runs without extra rights.
- How the message and the copy buttons behave on a real phone.
- Security also asks for someone qualified in data protection to look at personal details in the logs, and at what members lose when a copy of the database is restored. Both are there today. The project map lists the second.

## The reports, word for word

Only the layout of headings and the paths on the reviewers' computer were changed.

### Testing: first report

VERDICT: BLOCK

Plan reviewed: docs/superpowers/plans/2026-12-24-release-while-down.md. The message change in Task 1 is small and sound apart from finding 5. The blocker is the guide (Task 2): as written, it can tell the owner that all is well when it isn't, and it can lead them in a circle.

CRITERIA (the design's five goals)

| Criterion                                                                                                      | Result                                                    | Proof                                                                                                                                  | How a non-engineer can check it                                                                                                                                                                     |
| -------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1. The message says the site is down, gives the restart command, says what happens next and links to the steps | Fails as planned: no test that the link is in the message | I applied Task 1 to a throwaway copy with the message using the bare file path instead of a web link. All 120 tests passed (finding 5) | Read the real message on the private copy and tap the link                                                                                                                                          |
| 2. The guide has the section and its steps                                                                     | Fails as planned                                          | Findings 1 to 4 and 6. The only planned test checks that the heading exists, so an empty section passes                                | Follow each part and reach an end every time                                                                                                                                                        |
| 3. Pause first, release the pause last, survive a dropped connection                                           | Fails as planned                                          | Findings 3 and 7                                                                                                                       | After a dropped connection, finish the steps, then confirm the pause file is really gone                                                                                                            |
| 4. Stuck, crashing and database-stopped are each brought back on a private copy                                | Cannot pass as planned                                    | Findings 1, 6 and 8. "Alone and on a phone" has no test at all                                                                         | Rewrite as: "A fresh follower who has only the message, the guide and an SSH login brings back each case without outside help. The owner reads the guide on their phone and can copy each command." |
| 5. Sent once per problem; release decisions unchanged                                                          | Testable, not yet built                                   | The existing 116 tests in tests/test_self_deploy.py pass today. With my stand-in for Task 1, 120 pass                                  | Break the site on the copy, run two looks, get one message                                                                                                                                          |

FINDINGS, worst first

**1. With the database stopped, the site still "opens", so the guide says all is well.**

- Tried on a copy with the database unreachable (development settings). The home page answered 200 (normal) and showed the version in its footer. `/healthz`, the address the Pi uses to check the site, answered 503 (broken).
- Part 1 says "If it opens, there is nothing more to do: the Pi releases what is waiting". That is false here.
- Part 5 then compares the footer code, finds it the same, and concludes "the Pi asks at the wrong address". Also false.
- Effect: the owner stops with the database still down and nothing releasing.
- The plan's fair-test step ("after each `break.sh`, `visit` fails") would also be false for this case, unless `visit` asks `/healthz`, which is not what a visitor sees.
- Fix: run the database check (`pg_isready`) first, or make every "is it back?" step ask `/healthz`.

**2. A release that added to the database sends the reader round in a circle.**

- Part 4 says: if the pull request has a `migrations` folder (a database change), go to part C of the project map.
- Part C (docs/PROJECT_MAP.md) says: "It only added things: use B."
- Task 2 replaces part B with a link to part 4. So part 4 leads to C, C to B, and B back to part 4.
- For changes that remove data, part C says "work out the full steps with Claude first". The plan's own rule is that no step rests on asking somebody else.
- Effect: the site stays down with no next step.

**3. After a dropped connection, the guide can report the pause removed while it is still on.**

- Part 3 says to sign in again and type only the `tail` line. A new sign-in starts in the home folder, not the project folder.
- Then `git rev-parse` errors, `rm .deploy-hold` fails, and `ls .deploy-hold` says "No such file". That last message is exactly what the guide calls success.
- Reproduced with stand-in folders: all three messages appeared and the pause file was still in the project.
- Effect: releases stay paused for good, and nothing reminds the owner.
- Fix: repeat the `cd` line after reconnecting, and check with the full path.

**4. Part 4's database safety check and "version before" can both be wrong.**

- The Pi releases only the newest commit, so one release can carry several pull requests (`test_only_the_newest_commit_is_deployed`). Checking "the pull request of the version to undo" can miss a database change in another one. The same happens after part 3 pulls several merges and fails.
- A package upgrade can change the database with no file in this repository's `migrations` folders.
- `deploys.log` is written only by the Pi's own releases. After any release by hand, its last "Deployed BAD (was GOOD)" line is stale, and `git reset --keep GOOD` can go back further than one version.
- `tail -n 3` may show only failure lines, or nothing useful.
- Effect: old code meets a newer database, and pages fail while the Pi may still call it a success. This is the plan's own Review Focus 5.
- Fix: compare the two versions directly on the Pi (for example `git diff --stat GOOD HEAD -- '*/migrations/*' uv.lock`) and check `GOOD` against `git log`.

**5. No test proves the message carries the web link.**

- `_down()` in the plan defaults to the bare constant, and the test repository is not on GitHub. `_guide()` is only tested on its own.
- Proven by the mutation under criterion 1: 120 passed.
- Effect: the owner could get `docs/deployment.md#...`, which can't be tapped, with every test green.
- Fix: add a test that stubs `_repository()` to return `some/site`, runs `pi.check()` with the site down, and expects the full `https://github.com/...` link in the message.

**6. Several commands may be refused, and the guide doesn't say who signs in.**

- The documented password-free rule covers only restarting `beara-web` and `beara-worker`. `sudo systemctl restart postgresql` and `sudo journalctl` need a password and full admin rights.
- Task 3 builds its `deploy` user with exactly that rule, so the database case would stall in the rehearsal. The builder might add rights the real Pi doesn't have.
- Signed in as a different user (for example the system's default admin), `git` and `make deploy` run in a folder that user doesn't own.
- Fix: name the user, and have the owner confirm on the Pi what that user may run with `sudo -l`.

**7. Part 5 releases without pausing, and part 3 ignores the nightly jobs.**

- Part 5's "run the last two lines of part 3" skips `touch .deploy-hold` and `rm`. This breaks goal 3, and the Pi's own release could run at the same time.
- A release by hand also restarts the worker and Dagster. It can kill the 23:45 football refresh, which the Pi's own releases deliberately wait for.
- The 04:00 backup stops the database. Part 2 says "wait for its end if it is that time" without saying what time. The repository's other plan says about 03:30 to 05:00 (the end time is itself a guess).

**8. The rehearsal cannot exercise part of what it claims.**

- The copy has no GitHub. "Check the pull request for migrations" and "revert it and wait until merged" can't be done. No stand-in or person is named to do the revert. Without one, "stays after the pause is taken off" fails.
- `deploys.log` gets a "Deployed BAD (was GOOD)" line only if the Pi's script released the faulty version. `start.sh` isn't told to do that.
- Never rehearsed: part 5, a database-changing rollback, a failed release in part 3, a stopped database with a fix waiting.

**9. Dead ends.**

- Part 2 "Still nothing" gives two commands to look, then nothing to do (full disk, for example).
- Part 4 reuses part 3's "At FAILED, go to part 4", so a failed rollback loops back to itself.
- There are no words for when `git pull --ff-only` or `git reset --keep` refuses.

**10. Smaller gap.** When a release has already failed and the Pi left it in place (its "broken" note), the new message is never sent. The owner gets the old "It needs you" message with no restart command or link. This is existing behaviour, but goal 1's "from that message alone" doesn't cover it. Say so in the stakeholder summary, or decide to add the link there too (a change of scope for the owner to decide).

**Tests to add for Task 2**, beyond the heading check:

- The section contains the message's restart command.
- In every block that changes the version, `touch .deploy-hold` comes before `git pull` or `git reset`, and `rm` comes after.
- Each such block, and the reconnect instruction, includes the `cd` line.

**What existing behaviour could break:** only the wording of one message and the guide. The existing tests cover the release decisions. Nothing automated covers the edits to the three places that link into the guide, or part B of the project map.

**What needs the owner:** findings 2 and 10 may change what was approved (no asking others; which messages link to the guide). Finding 6 needs one check on the real Pi by the owner.

NOT CHECKED

- The real Pi, its users and `sudo` rights, NGINX, Telegram, and the live site.
- A real phone.
- The private copy: it doesn't exist yet, and I built no container. So I did not check the plan's four "what was tried" claims (systemd and `pg_isready`, the dropped connection, `journalctl`, the `cd` line), or how long a stuck site takes to stop.
- Whether a crash-looping service accepts `systemctl restart` after systemd's limit on repeated starts.
- The full test suite, type check and pre-commit: I ran only tests/test_self_deploy.py, as asked.
- What stakeholders were promised: there is no docs/STAKEHOLDERS.md.

The repository was left unchanged (`git status` was clean). I started the local Postgres service for the tests and left it running. My throwaway copy is in (scratch folder)/planrev.GwSk.

### Testing: second report

VERDICT: BLOCK. It is a narrow one: two places in the guide give a wrong instruction, and each fix is a sentence or two. The message and its tests are now sound.

WHAT I RAN, on throwaway copies, with a stand-in for Task 1 and a skeleton of the guide's command blocks

- The plan's tests can all pass: 127 passed.
- A message with the bare file path instead of the link now fails 4 tests.
- Putting `rm .deploy-hold` too early fails the order test.
- With the database unreachable, the homepage answered 200 with a version, the football page `/data` answered 500 with none, and `/healthz` answered 503.

TEN EARLIER FINDINGS

| #   | Finding                                          | Now                                                  | How I checked                                                   |
| --- | ------------------------------------------------ | ---------------------------------------------------- | --------------------------------------------------------------- |
| 1   | Database stopped looks like success              | Resolved, if the owner accepts the new wording       | The run above                                                   |
| 2   | Circle between part 4 and part C                 | Resolved                                             | Text: additive changes go on in part 4, others stop             |
| 3   | Pause reported removed from the wrong folder     | Resolved                                             | In the wrong folder, `ls` does not list `deploys.log`           |
| 4   | Database check and "version before" can be wrong | Partly                                               | The whole-range `git diff` is right. New problems A and C below |
| 5   | No test that the message has the link            | Resolved                                             | Mutation above                                                  |
| 6   | Who signs in, and `sudo` rights                  | Resolved in the text; the real Pi is still unchecked | The deployment plan has the owner try it                        |
| 7   | Part 5 without the pause; nightly jobs           | Partly                                               | The pause is fixed. The night rule has a dead end (D)           |
| 8   | Rehearsal could not exercise its claims          | Mostly resolved                                      | A GitHub stand-in and five cases. The case in A is not covered  |
| 9   | Dead ends                                        | Partly                                               | See D                                                           |
| 10  | Failed-release messages have no link             | Resolved as a stated limit                           | Start of the guide and the summary for users                    |

BLOCKING

**A. Part 4 says something false to people arriving from "It needs you".**

- The start of the guide sends those messages here. When the Pi leaves a failed release in place, `deploys.log` says "Deploying BAD failed: …", never "Deployed BAD".
- Tried with the real script in the test setup: the search for "Deployed BAD" found nothing.
- The guide then says "BAD was put there by hand. Stop."
- Effect: a wrong explanation, and the site stays down, even when the change only added a column and going back was safe.
- Smallest change: add to part 4 "If `deploys.log` has a line 'Deploying BAD failed' instead, GOOD is the code straight after 'Deployed' on the last 'Deployed' line". Add this case to the builder's checks in Task 3.
- If you would rather not, say instead "the Pi left this release in place after it failed: stop". That is truthful but leaves the site down.

**B. Part 5 can hardly be reached, so part 1 can say "nothing more to do" when the Pi is still stuck.**

- The message tells someone whose football page already opens to "see the same page". The link lands at the start, which leads to part 1.
- Part 1 restarts the site. After a restart the site shows the code in the project folder, which is BAD. So the reader gets "nothing more to do, the Pi releases what is waiting".
- With a wrong `DEPLOY_HEALTH_URL` that is false, and the Pi goes on refusing.
- Part 1 only sends the reader to part 5 if the code differs from BAD, which needs a release to have happened in between.
- This is from reading the text and the code, not tried on a running site.
- Smallest change: one line at the start, before part 1: "If the football page already opens, don't restart. Go to part 5."

SHOULD FIX BEFORE BUILDING (conditions, not blocking alone)

**C. The check stops safe changes that link to a user.** Django writes `migrations.swappable_dependency(...)` in such files, and the guide's `grep` picks it up as "anything else". I ran the `grep` over the repository's migrations: four show it, including one that adds a column. It errs on the safe side. Fix: list `swappable_dependency` as harmless. Also worth one sentence: an `AddField` without a database default (`db_default`) can still stop the old code from saving rows. The project's rule requires that default, but the guide's check cannot see it.

**D. Branches with no end**, against the plan's own rule:

- From 23:30 to 05:00 the reader may do part 1 only, but a failed part 1 says "part 2". Add "if it doesn't come back, wait until 05:00 and start again".
- `rejecting connections` says wait and ask again, with no limit. Add "after ten minutes, stop".
- Part 5 lists three results. The Pi's log can also say "On hold" (the pause was left on), "failed before: waiting", "checks haven't finished", "Could not look" or "is not deployed: …". Add "On hold: the pause is on; run the last block of part 3" (only after checking the site is back) and "anything else: stop".

**E. Smaller points**

- Part 4 says to revert "each pull request in the list". `GOOD..FETCH_HEAD` can include newer merges that were never part of the bad release.
- After "going back failed too", the live version is already the older one, so part 4 goes back a second step.
- No test checks that the guide's first block has the `cd` line.

THE OWNER'S DECISION (the two changed places in the message)

I recommend yes. With the approved words ("If it answers", "If the site opens for you") a stopped database looks like success from the homepage. The plan's "after a no" route would bring part of finding 1 back in the message.

CRITERIA

| Design goal                                  | Result                     | Proof                                              | How a non-engineer can check it                                        |
| -------------------------------------------- | -------------------------- | -------------------------------------------------- | ---------------------------------------------------------------------- |
| 1. The message says what to do               | Planned tests are adequate | 127 passed; bare-link mutation fails 4             | Read the message on the private copy                                   |
| 2. The guide's section                       | Blocked by A and B         | Above                                              | Follow each route to an end                                            |
| 3. Pause first, release last, survive a drop | Testable                   | Order test catches an early `rm`; `ls` check holds | Reconnect during a release on the copy                                 |
| 4. Followed on a private copy                | Testable, not yet built    | Five cases with clear end points                   | Read `rehearsal.md`. A real phone stays untested, and the plan says so |
| 5. Once per problem, same decisions          | Testable                   | Existing tests pass with the stand-in              | Two looks, one message                                                 |

NOT CHECKED

- The real Pi, its `sudo` rights, Telegram, the live site, a real phone.
- The private copy does not exist yet, so none of its steps were run.
- The guide's prose is not written yet: I judged the commands and answers the plan fixes.
- The full test suite, type check and pre-commit: I ran only the self-deploy tests.

The repository is as I found it (only your uncommitted plan shows as changed). My copies are in (scratch folder)/round2.dCOx. I started no service in this round. In the first round I ran the Postgres start command. The main Postgres on port 5432 was still running just now, started at 13:19 UTC; I can't tell whether that was my command or another reviewer's, so I left it.

### Testing: third report

VERDICT: BLOCK, on one thing that a two-line wording change lifts. With that change made as written below, my verdict is PASS WITH CONDITIONS, and I don't need to see it again.

BLOCKING: the new "go to part 5" line creates a circle and cuts off two normal routes

- The beginning now says "If the football page already opens, don't restart anything. Go to part 5."
- Parts 3 and 4 open with "Do the beginning of this page first".
- So anyone sent to part 3 or 4 while the football page opens is sent on to part 5:
  - **From part 5:** "somebody pulled and didn't finish" says do part 3. Part 3 says do the beginning. The beginning says go to part 5. That is a circle.
  - **A routine update by hand:** "Updating" points to part 3, which leads to part 5, which says "nothing to do". The update never happens.
  - **A bad release that is live but running:** project map part B points to part 4, which leads to part 5. The version is never taken back.
- I found this by following the text. It needs no running site.
- **Smallest change:**
  1. Make the bold line: "If you came here from a message and the football page already opens, don't restart anything. Go to part 5."
  2. Make parts 3 and 4 open with: "Sign in and type the block at the start of this page first, and read the night rule there."

YOUR FIVE POINTS

| Point                                          | Now                                                                             | What I checked                                                                 |
| ---------------------------------------------- | ------------------------------------------------------------------------------- | ------------------------------------------------------------------------------ |
| A. "It needs you" told it was released by hand | Resolved, with one small gap (condition 2)                                      | Ran the script in its test setup and read the real log lines against the table |
| B. Part 5 hardly reachable                     | Partly: it is reachable, but the new line causes the circle above               | Text                                                                           |
| C. Check stopped on links to a user            | Resolved                                                                        | The new command passes its test and ignores `swappable_dependency`             |
| D. Branches with no end                        | Resolved: night, ten-minute limit, "anything else", "On hold" (see condition 3) | Text                                                                           |
| E. Revert list, going back twice, `cd` test    | Resolved                                                                        | `HEAD..ORIG_HEAD` and the new row "stop"                                       |

CONDITIONS (fix while building; none blocks)

1. **From part 5 into part 3, the "version that worked" is wrong.**
   - There, the code written down as LIVE is the pulled, unfinished one, not what the site is running.
   - If that release fails, the table's first row says GOOD is LIVE. Going back then goes nowhere.
   - Tried: the project folder stayed on the same commit and the list of undone changes was empty.
   - Fix in part 5's row: "first write down the code at the bottom of the football page, and use that as LIVE".

2. **The table of versions has gaps.**
   - If git itself could not move back, the log says "Deploying LIVE failed … Going back to X failed too". No row matches.
   - If the Pi was cut off again and again while going back, its search finds an older "Deployed LIVE" line. It would then go back one version too far.
   - Fix: add "Any other line, or the message said 'I keep being cut off': stop".
   - Say also "take the first row that fits". After a routine update, the first two rows both match.

3. **"On hold" can undo a stop.** After a "stop", or while waiting for a revert, someone arriving on a later day is not "in the middle of part 3 or 4". Removing the pause then lets the Pi release the bad version again. Fix: "Only if you haven't stopped, and GitHub's newest isn't a version you took out."

4. **One planned test line fails the project's style check.** The `added = …` line in `test_going_back_sees_a_removed_column…` is 126 characters; the limit is 120. Split it.

5. **A database change that shows only the name `Migration` is passed as safe.** That is what a change made of custom operations looks like. The only such file here is empty, so the risk is small. Fix: "`Migration` on its own: stop".

6. **The rehearsal has no case for going back from a release that is running**, or for a routine update that succeeds. Those are the routes the circle broke. Add both to the builder's checks in Task 3.

THE NEW TESTS OF TASK 2

With a skeleton of the guide and a stand-in for Task 1, all the plan's tests passed (129 in total). I wrote the `commit` helper the plan leaves to the builder. These tests check the order of commands, not where the written directions lead, so they cannot catch the circle.

CRITERIA

| Design goal                                  | Result                             | Proof                                                            | How a non-engineer can check it                     |
| -------------------------------------------- | ---------------------------------- | ---------------------------------------------------------------- | --------------------------------------------------- |
| 1. The message says what to do               | Planned tests adequate             | They pass with the stand-in; last round, a missing link failed 4 | Read the message on the private copy                |
| 2. The guide's section                       | Blocked until the two lines change | The circle above                                                 | Start at parts 3, 4 and 5 and follow each to an end |
| 3. Pause first, release last, survive a drop | Testable                           | Order test passes                                                | Reconnect during a release on the copy              |
| 4. Followed on a private copy                | Testable, not yet built            | Five cases with clear end points                                 | Read `rehearsal.md`                                 |
| 5. Once per problem, same decisions          | Testable                           | Existing tests pass with the stand-in                            | Two looks, one message                              |

NOT CHECKED

- The real Pi, its `sudo` rights, Telegram, the live site and a real phone.
- The private copy, which does not exist yet.
- The guide's prose, which is not written yet.
- The full test suite, type check and pre-commit. I ran the self-deploy tests, and the style check on that one test file.

The repository is as I found it; only your uncommitted plan shows as changed. My copy is in (scratch folder)/round3.To3p. I started no service in this round, and left the Postgres that was already running.

### Architecture: first report

VERDICT: BLOCK

The approach is right, and Task 1 is sound: I tried it. The block is about wording in Task 2, where the plan says "the commands are decided here". Findings 1 to 3 lift it, and each needs only a few changed lines. The rehearsal as planned has no case that would show 1, 2a or 3.

FINDINGS

**1. BLOCK. The database check in part 4 looks at one pull request, but one release can hold several.** (Plan, Task 2, part 4; Review Focus 5)

- The Pi releases only the newest commit, so "Deployed BAD (was GOOD)" can span several merges. `test_only_the_newest_commit_is_deployed` pins this.
- It is realistic here. On 22 December, seven pull requests were merged between 02:49 and 03:11, when the Pi doesn't look.
- I checked it on real history. Pull request 69 has no migration, but going back from it to `120ecb3` crosses two (`0010`, `0011`).
- For users: the owner sees "no migrations", goes back, and old code meets a changed database. The project map says that pages can then fail while the Pi calls it a success.
- Smallest fix: ask git, not GitHub. After `tail -n 3 deploys.log`, and before the reset, run `git diff --name-only GOOD HEAD -- '*/migrations/*'`. If it prints anything, stop. This also covers a fix pulled in part 3 that then failed. The step that reverts on GitHub must also say "every pull request since GOOD".

**2. BLOCK. Goal 3 isn't met in two places.** (Task 2, parts 3, 4 and 5)

- **a. Part 5 releases without pausing.** "Run the last two lines of part 3" starts `make deploy` with no `.deploy-hold`. Goal 3 says that steps that change the version start with the pause and end by lifting it. Fix: "do part 3 without the `git pull` line".
- **b. After a dropped connection, the check on the pause gives a false all-clear.** A new sign-in starts in the home folder, and the plan only says to type the `tail` line again. From there `rm .deploy-hold` fails, and `ls .deploy-hold` says "No such file", which is the answer the plan calls good. I ran this, and the real pause file was still there.
  - For users: releases stay off, nothing reminds the owner, and Uptime Kuma is told "up" (`scripts/self_deploy.py:86-89`).
  - Fix: after signing in again, type the `cd` line first. Start parts 3 and 4 with it too, because the project map and "Updating" will link straight to them.
  - The rehearsal cuts the connection once, so it might catch this one.

**3. BLOCK. For a release that only added to the database, the guide goes in a circle.** (Task 2, part 4 and Step 3)

- Part 4 says to stop and go to part C of the project map. Part C says "It only added things: use B". Task 2 turns B into a link to part 4.
- For users: with the site down, the owner has no way on for the milder kind of database change, so goal 2 (going back by hand) isn't met for it.
- Smallest fix: part C says "It only added things: go on with part 4, past the database check", and part 4 says the same.

**4. Condition. Part 3 is one block of five commands with a decision after the second.**

- GitHub's copy button takes the whole block. On a phone, all five then run, even if the second says `activating`, meaning the Pi is releasing. A failed `git pull` doesn't stop `make deploy` either.
- For users: two releases could run at once.
- Fix: three blocks. Pause and ask; pull, and stop on an error; release and follow.

**5. Condition. Task 3 can't be carried out as written.**

- **Who does it:** the platform-engineer may not start other agents (`disallowedTools: Agent` in `.claude/agents/platform-engineer.md`), but the task needs fresh followers. Split it: the platform-engineer builds and checks the copy, the lead sends the followers, and the platform-engineer mends the guide and writes up.
- **No GitHub to look at:** parts 3 and 4 ask the follower to see a green tick, look at a pull request, and revert and merge it. The copy replaces only the script's question to GitHub. Add a small command in the copy that shows and does these.
- **`break.sh` doesn't set up "also waiting on GitHub",** though `crash` needs it both ways.
- **`deploys.log`:** only the script writes it. The faulty version must be released by the script over a clean one, or part 4 has no GOOD to find.
- **Sudo:** the documented line allows only two restarts. `sudo systemctl restart postgresql` and `sudo journalctl` need more. Give the copy's user ordinary sudo with a password, and have the guide say that a password will be asked for. Otherwise the database case can't pass, or the copy hides the prompt.
- **Add one case:** a crash where the version to undo has a migration. Nothing else tests findings 1 and 3.

**6. Condition. Part 5 can blame the address when the site has simply recovered.**

- The message comes once and may be read hours later. If the codes match, the plan concludes that the Pi asks at the wrong address.
- For users: the owner could change a correct setting, and later releases would then be refused.
- Fix: read the log first. If the last look says "is the newest" or "Deployed", there is nothing to do. Only if it still says "isn't answering" is the address the suspect.

**7. Smaller points, one sentence each in the guide**

- `FINISHED` doesn't mean that the site is up. `beara-web` is a plain service, so a restart can succeed and the site crash a second later. That is why the script checks health separately (`_attempt`). Say: if the site isn't open after two minutes, leave the pause on and go to part 4. Say also where to go when part 4 itself fails.
- `pg_isready` has a third answer, `rejecting connections`, while the database starts or recovers. Say: wait a minute and ask again.
- A release by hand isn't written to `deploys.log`, so the next reader's last line can name an older pair. Have parts 3 and 4 add a line, or compare BAD with `git rev-parse --short HEAD`.
- A release by hand can cut off the 23:45 football update, and the 04:00 backup stops the database. The last deployment plan warned of both.

**The other checks**

- **Goals:** 1 and 5 are covered by Task 1, and 4 by Task 3 once it is mended. 2 and 3 are covered by Task 2 only after the fixes above.
- **Fit:** it fits how the project works. Task 1 reuses the "say it once" logic and adds no second way of doing anything.
- **Simpler approach:** none that keeps to the approved design. One script for the steps by hand would avoid most copy-and-paste traps, but it is a new design, and it can't help when the checkout itself is broken.
- **Outside services:** if Telegram is down, the message waits and is sent later, as today. If GitHub is down, parts 3 and 4 can't finish, and the pause stays on safely.
- **Ten times the users or data:** makes no difference here.
- **Order and undoing:** Tasks 1 and 2 can each be built and undone alone. Between them the link leads nowhere, which is harmless on the branch.

CHECKED

- **Read:** the design, plan and project map; `scripts/self_deploy.py`; `tests/test_self_deploy.py`; the `Makefile`; `football/notify.py`; the `/healthz` view and `release.py`; ADR-0023; the agent and review-skill files. In `docs/deployment.md`, everything but the end of "Operations". In part: the trio review, and the last release's plan, plan review and deployment plan.
- **Ran, in a scratch copy, since deleted:** the plan's Task 1 and 2 tests against a trial version of Task 1. 119 passed. The only failure was the link test, for the reason the plan predicts. I left out one test that needs the shared database.
- **Also ran:** the pause check from the wrong folder, and the suggested `git diff` on real history.
- **Confirmed:** no condition in the script needs to change, and the one changed test does get stricter.

NOT CHECKED

- The private copy, and the 24 December results (`is-active`, the dropped connection, `journalctl`). Docker isn't running here, and I didn't start it.
- The real Pi: its service names, whether its user has sudo with a password, its SSH server, and its Postgres port.
- How the message and the copy buttons behave on a real phone.
- `docs/STAKEHOLDERS.md` doesn't exist, so I couldn't compare the plan with anything promised.

### Architecture: second report

**Second round: the block is lifted. All seven findings are resolved in substance.** The conditions below are one or two lines each, all in Task 2. I walked every branch of the five parts and ran the plan's tests.

**The seven findings**

| #                                              | Status   | Why                                                                                                                                                              |
| ---------------------------------------------- | -------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1. Several pull requests in one release        | Resolved | Part 4 now asks git, over the whole stretch from GOOD, and lists every pull request to revert. The extra command that sorts the changes has a fault: condition 1 |
| 2a. Part 5 released without pausing            | Resolved | It now uses part 3 with its pause                                                                                                                                |
| 2b. False all-clear after a dropped connection | Resolved | `cd` is typed again after each sign-in, and `ls .deploy-hold deploys.log` shows a wrong folder. One gap for readers who arrive by a link: condition 4            |
| 3. Going in a circle                           | Resolved | Every path now ends. Two of them stop somebody who could go on: conditions 1 and 3                                                                               |
| 4. One block with a decision inside            | Resolved | Five blocks, and a test holds their order                                                                                                                        |
| 5. Task 3 couldn't be carried out              | Resolved | The split is right: one builder, then the lead sends the followers. The stand-in for GitHub, `deploys.log`, sudo and the migration cases are all there           |
| 6. Blaming the address too soon                | Resolved | Part 5 waits for the next look first. One answer is missing: condition 5                                                                                         |
| 7. Smaller points                              | Resolved | All four are in                                                                                                                                                  |

**FINDINGS: conditions, worst first**

**1. The command that lists database changes can miss a removal, and stops for harmless ones.** (New. Part 4)

- **It misses:** the pattern only sees lines that begin with `migrations.`. I tried an older pull request that adds a column and a newer one with `operations = [migrations.RemoveField(...)]` on one line. It printed only `AddField`, so the guide says "go on". None of the project's 17 migrations is written that way today, which is why this isn't a block.
- **It stops too often:** it also prints `swappable_dependency`, which isn't a change. `learning/0004` only adds an index, but would mean "stop".
- For users: in the first case, old code meets a database that lost a column. In the second, the owner is stuck with the site down for no reason.
- Fix, tried on both: `git diff GOOD HEAD -- '*/migrations/*' | grep '^+' | grep -oE 'migrations\.[A-Z]\w+' | sort -u`. It always prints `migrations.Migration` too, so add that to the harmless names.

**2. A routine update by hand that fails goes back one version too far.** (Parts 3 and 4, and Step 3's links. It was in the first version too, and I missed it.)

- "Updating" and "You can still deploy by hand" now lead to part 3 while the site is healthy. "Undoing it" does so too. At a red cross or `FAILED`, part 3 says "go to part 4", which goes to the version before BAD. But here BAD was the healthy live version.
- I tried it: with `live` running well and `new` failing, part 4 chose the version before `live`, and listed both for reverting.
- For users: a good version is taken off the site, and the owner is told to undo good work.
- Fix, one sentence at the start of part 4: "If the site was working before you began part 3, the version to go back to is the one you wrote down. Use that code as GOOD and skip the `grep`."

**3. After "It needs you", part 4 gives a wrong reason and always stops.** (New. The beginning, part 4, and project map part A)

- These messages now lead here. But for a release that failed, `deploys.log` says "Deploying BAD failed", not "Deployed BAD". I tried it: the `grep` finds nothing, and the guide says "BAD was put there by hand. Stop."
- For users: the stop is safe, but the reason is false, and it also stops for a column that was only added, which Review Focus 5 rules out.
- Fix: "If the log says 'Deploying BAD failed' and that it left BAD in place, GOOD is the code in the last line that says 'Deployed'. Go on with the check of the database."

**4. Links straight to parts 3 and 4 skip the beginning.** (Step 3)

- Readers from "Updating" and the project map miss the `cd` line and the code to write down. It fails safely, because `git pull` or `grep` gives an error, but they would be puzzled.
- Fix: parts 3 and 4 open with "Do the beginning of this page first".

**5. Part 5 has no line for other answers in the log.** The Pi can also say "On hold", "its checks haven't finished", "failed before", "A pipeline run is under way", or refuse for another reason.

- Fix: "Anything else: the site is fine, and the line says why nothing is released. 'On hold' means that `.deploy-hold` is still there."

**6. Small, for whoever builds it**

- The new tests use `re`, which `tests/test_self_deploy.py` doesn't import.
- `_blocks` fails if the guide's commands are indented inside a numbered list, as elsewhere in `docs/deployment.md`. Remove the indent in the test, or keep the blocks at the margin.
- Followers need a real terminal for the sudo password, `tail -f` and the cut connection. `tmux` is installed here, so say that they should use it.

**For the owner's decision on the message:** I recommend yes. With the database out of reach, the homepage opened (200), the football page failed (500) and `/healthz` said 503. "If the site opens" would mislead in exactly that case. The new words cost nothing to build and commit the project to nothing later.

**CHECKED**

- **Read:** the whole revised plan, against the design, `scripts/self_deploy.py`, its tests, and all the project's migrations.
- **Ran, in a scratch folder, since deleted:** the plan's tests for Tasks 1 and 2, against a trial version of the script and a guide section with the plan's commands. 126 passed, once `re` was imported. I left out one test that needs the shared database.
- **Also ran:** the listing command on real and made-up changes; the paths in conditions 2 and 3 on the test suite's stand-in for the Pi; three pages with the database out of reach.
- **Codes:** `git rev-parse --short` gives seven characters here, so the `grep` matches the log.
- I started no service, and the repository is as I found it.

**NOT CHECKED**

- The private copy itself, including whether it runs without `--privileged`. Docker isn't running here, and I didn't start it.
- The real Pi, a real phone, and GitHub's Revert button on several pull requests in a row.

**VERDICT: PASS WITH CONDITIONS.** Nothing is still blocking. Conditions 1 to 3 should be in the plan before building, because the plan fixes the commands and the answers. Conditions 4 to 6 can be settled in Task 2.

### Security

**VERDICT: PASS WITH CONDITIONS**

The change to the site's own code is safe. It alters the wording of one message, and adds no new way in, setting, package or permission. My conditions are about the guide's by-hand steps (findings 1, 3 and 4) and the private copy (findings 2 and 5). All can be fixed in the plan's text before building. Findings 6 to 8 are optional, one sentence or one test each.

I read the plan, the design, `scripts/self_deploy.py`, its tests, the Makefile, the deployment guide, the project map and ADRs 0023 and 0025. The private copy doesn't exist yet, so findings 2 and 5 are about what the plan leaves open.

**FINDINGS, worst first**

**1. The "did it change the database?" check can miss a change. Medium. Sure: traced in the code and documents.**

- **Where:** Task 2, part 4. It tells the reader to look at "the pull request of the version to undo", meaning one pull request.
- **A release can hold several pull requests.**
  - The Pi always jumps to the newest version (`_look`, line 133). The existing test `test_only_the_newest_commit_is_deployed` confirms it.
  - Pull requests 89, 90 and 91 were merged between 22:36 and 23:47 UTC on 22 December, after the Pi's last look of the day. They would go live as one release.
- **A failed fix can change the database too.** `make deploy` changes the database before its last two steps. If part 3 says `FAILED` after that point, part 4 still sends the reader to the older pull request.
- **The guide then goes in a circle.**
  - Part 4 says "if it has migrations, stop and go to part C".
  - Part C of the project map says "It only added things: use B".
  - Under this plan, B becomes a link back to part 4. A lone person with the site down is likely to ignore the stop.
- **What could happen:** old code runs on a changed database, so pages fail. The remedy is restoring a copy, which loses whatever members added since.
- **Fix:**
  - Ask the Pi instead of GitHub. After finding GOOD, run `git diff --name-only GOOD HEAD -- '*/migrations/*'`. No output means it is safe to go on. I tried this form of command here: it listed a known database change, and printed nothing when there was none.
  - Put it before `git reset`. It covers every pull request in between, and a failed fix.
  - Reword part C so that it doesn't point back to part 4.
  - Say that `deploys.log` lists only automatic releases. After a release by hand, its last line can name the wrong pair of versions.

**2. The private copy could give others on the network control of the computer it runs on. Medium. Possible: the plan is silent, and the files don't exist yet.**

- **Where:** Task 3, Step 1. It runs a container (a small sealed-off computer) with `--privileged`, which removes most of the seal. It has an SSH server and a user who can become administrator.
- **How it could happen:**
  - Docker opens published ports to the whole network unless told otherwise.
  - The plan doesn't say which address to use, how the sign-in is made, or that the copy is removed afterwards.
  - A fixed password in `start.sh` would also be public, as the repository is.
- **Private files could be copied in.** There is no `.dockerignore` file, so a plain "copy the project" step would take in vault uploads (`beara_bones/media/`), `data/`, and any `.env`. "Nothing reads a `.env`" doesn't prevent that.
- The last rehearsal script (`docs/releases/file-store-outage/rehearse.py`) guarded against most of this: it listens on this computer only, refuses to start where there is a `.env`, and removes what it makes. This plan drops those guards.
- **Fix:** write these into Task 3:
  - Publish SSH on `127.0.0.1` only.
  - Make a new key and password on each start, and never commit them.
  - Refuse to start if a `.env` exists.
  - Copy in only files that git tracks, for example with `git archive`.
  - Remove the container at the end.
  - Try without `--privileged` first. If it is needed, use a throwaway machine, never the Pi.
- **What would confirm it:** `docker port` on the finished copy, and a look at what the image contains.

**3. Releasing by hand skips two protections of the automatic release. Low to medium. Sure about the path; harm is unlikely.**

- **Where:** Task 2, part 3.
- **The version may not be the one that was checked.** The script releases only the exact version whose checks passed (line 152). The guide says to look for a green tick, then `git pull` takes whatever is newest, which may still be under test or have failed.
- **The wait can be skipped.** All five commands are in one block. Copied together on a phone, `systemctl is-active` prints "activating" and the next commands run anyway. The pause file doesn't stop a release under way, as it is read only at the start (line 86). Two releases could then run at once.
- **Fix:**
  - Split the block after `systemctl is-active`, and again after `git pull`.
  - After the pull, compare `git rev-parse --short HEAD` with the version that has the tick on GitHub, before `make deploy`.

**4. The guide needs administrator rights that the documented setup doesn't promise. Low to medium. Possible.**

- **Where:** Task 2, parts 2 and 5: `sudo systemctl restart postgresql` and `sudo journalctl`.
- The documented rule lets the `deploy` user restart only the site and the worker without a password. ADR-0023 says "and nothing more". (Dagster has a similar rule of its own.)
- **What could happen:** somebody stuck at a password prompt may widen that rule. The website runs as the same user, so a flaw in the site could then become full control of the Pi. A password-free `journalctl` is especially risky, because its page viewer can open an administrator's command line.
- **Fix:**
  - Say in the guide which commands ask for a password, and that the rule must not be widened.
  - Give the private copy the same narrow rule and a real password. Give the follower that password. Otherwise the rehearsal hides this problem.
- **What would confirm it:** the owner running `sudo -l` on the Pi.

**5. The deliberate faults and the fake "all checks passed" must never reach the real code. Low. Possible.**

- **Where:** Task 3, Step 1. The copy needs a site that hangs when `/tmp/stuck` exists, and a stand-in that says every GitHub check passed.
- **What could happen:** anything merged goes live within minutes. A hang switch in the site, or a setting that skips the checks, would be a serious weakness.
- **Fix:** state that both exist only inside the container, and that `self_deploy.py` gets no setting to skip or redirect the checks. Before the pull request, confirm that `git diff --stat main...` lists only the files in the plan's table.

**6. The site's log can hold personal details. Low. Sure that the log can hold them; sharing is possible.**

- **Where:** Task 2, part 2 shows the last 30 lines of the log. ADR-0025 says that errors there can hold personal details or an invite's token (the secret part of an invite link).
- **What could happen:** a stuck reader pastes them into a chat.
- **Fix:** one sentence: "These lines can contain members' details or invite links. Don't share them without removing those."

**7. Going back can bring back a security hole, and a forgotten pause blocks security fixes. Low. Sure.**

- While paused, the script still reports "up" to the monitoring tool (line 88), so nothing warns the owner.
- **Fix:** add a sentence to part 4: if the undone version fixed a security problem, releasing that fix again is urgent. The plan's check that `.deploy-hold` has gone is good; keep it.

**8. Two small points about the message. Low.**

- **Passwords in the repository address:** the link is now built from that address, which can contain a password or token. I tried the existing pattern on made-up addresses with tokens, and it left them out. Add one such case to `test_the_guide_is_linked_on_github` to keep it so.
- **The fallback text:** Telegram may turn "deployment.md" into a link to a stranger's website, as `.md` is a real web ending (possible, not tried). Plain words such as "the section 'When the site is down' in the deployment guide" avoid it. The real Pi should get the GitHub link instead.

**Checked, with nothing found**

- **Message contents:** it no longer includes the site's internal address, which is an improvement.
- **Release log:** I found nothing that would put a password in `~/deploy.log`.
- **Dependencies:** no new package for the site.
- **Repeated messages:** the once-only rule isn't touched.
- **The guide's link:** it relies on GitHub's `main`, but whoever controls `main` can already run code on the Pi.

**NEEDS A HUMAN**

- **The owner, on the Pi:** which user signs in, whether `sudo -l` matches the guide, and whether that user has a password for the other commands.
- **The owner:** which computer runs the private copy, if `--privileged` stays.
- **The owner:** who can read the Telegram chat that gets these messages.
- **Someone qualified in data protection:** personal details in the logs, and the loss of members' data if a database copy is restored. Both exist today; this plan makes them more likely to matter.

**NOT CHECKED**

- **The private copy:** not written yet. I didn't start Docker, and don't know whether it works without `--privileged`.
- **The plan's "what was tried" results:** I didn't repeat them.
- **Tests:** I read them but didn't run them, as other reviewers share this computer and its test database.
- **The real Pi, live site, GitHub's settings and Telegram:** out of bounds, so everything about them comes from the documents.
- **Known faults in existing packages:** not looked at, as the plan adds none to the site.

### Hosting

**VERDICT: PASS WITH CONDITIONS**

The script change is safe to release and can be undone. The guide isn't ready to build as written: in three cases it would send one person on a phone the wrong way. Write conditions 1 to 7 into the plan first.

**Checked against the code:**

- **Goes live on its own:** yes. It needs no setting, migration, service or cost.
- **Task 1:** I built it in a throwaway copy. Before the change, 5 tests failed and the log test passed, as the plan says. After it, all 120 passed.
- **Telegram:** the message is sent as plain text and is far below the length limit.

**FINDINGS, worst first**

**1. A stopped database looks like a healthy site (Task 2, parts 1 and 5; Task 3).**

- I ran the site with production settings and no database:

| Page                      | Result                                      |
| ------------------------- | ------------------------------------------- |
| Front page, not signed in | Opens, with the right version at the bottom |
| Front page, signed in     | Error                                       |
| Football page             | Error                                       |
| `/healthz`                | 503, `"database": "error"`                  |

- _Effect:_ part 1 says "If it opens, there is nothing more to do" while football is down. Part 5 then finds matching codes and blames the address, so the owner may change a correct live setting (`DEPLOY_HEALTH_URL`).
- _Fix:_ wherever the guide says "open the site", use `https://example.com/healthz`. It must say `"status": "ok"` and show the expected version. `"database": "error"` leads to part 2. `visit` must check this too.
- _Part 5 also:_ if `/healthz` is ok and the codes match, the site has probably just recovered. Wait for one more look. Suspect the address only if the log repeats the refusal.

**2. The check for database changes looks at one pull request, but going back can cross several (part 4).**

- The Pi releases only the newest commit, so "Deployed BAD (was GOOD)" can cover several merges. After a failed part 3, it covers the fix too.
- _Effect:_ old code can meet a changed database, which Review Focus 5 is meant to prevent.
- _Fix:_ before `git reset`, run `git diff --name-only GOOD HEAD -- '*/migrations/*'`. If it prints nothing, go on. In a small test repository, it found a migration that the last pull request alone didn't show.
- Say that every pull request in between may need reverting.
- State one limit: `axes` and `django_tasks_db` bring their own database changes, so a package update can change the database without a file in this repository.

**3. The guide goes round in circles (part 4 and the project map).**

- Part 4 sends any release with a migration to part C. Part C says "It only added things: use B". Task 2 turns B into a link to part 4.
- Part 4 is also "the same as part 3", whose `FAILED` says "go to part 4".
- _Effect:_ the site is down and there is no next step.
- _Fix:_ tell readers sent from part C to skip the check. When part 4 fails, say: leave `.deploy-hold`, change nothing more, show Claude the last lines.

**4. `FINISHED` doesn't mean that the site is up (parts 3 and 4).**

- `make deploy` ends once the restart command returns. A fix that crashes as it starts should still say `FINISHED` (read from the service file, not run). The plan gives no branch for this, and its next command removes the pause.
- If `git pull` fails, the next line releases the old code and can also say `FINISHED`.
- _Fix:_ `/healthz` must be ok with the new code within two minutes. Otherwise keep `.deploy-hold` and go to part 4. If `git pull` or `git reset` says "error" or "fatal", stop. The last deployment plan already had that second rule.

**5. The guide never says which user to sign in as, or what rights are needed.**

- ADR-0023 lets the deploy user restart the services without a password, "and nothing more". Part 2 also needs `sudo` for Postgres and the logs.
- As a different user, git refused to work in the folder (tried: "dubious ownership"). `make deploy` in the background might also wait for a password that nobody can type (expected, not run).
- _Fix in the guide:_ begin with `id -un`, which must match `systemctl show -p User --value beara-self-deploy`. Then `pwd` must show the project folder, because an empty answer to the `cd` line leaves you where you were without an error. Say that `sudo` may ask for a password.
- _Fix in the copy:_ its user needs ordinary `sudo` with a password as well. With only the documented line, the `database` case can't succeed.
- _Before merging:_ the owner tries the harmless commands on the real Pi, from the phone: the two above, `pg_isready`, `systemctl is-active beara-self-deploy`, `tail -n 3 deploys.log` and `sudo journalctl -u beara-web -n 3 --no-pager`. This is the only proof available on the Pi itself.

**6. "Revert the pull request" would undo much more than this.**

- The branch has 12 commits that aren't on `main`. Nine are other work on the vault, football and settings.
- _Effect:_ undoing this message would also bring back the fault where one odd note header breaks a member's notes.
- _Fix:_ release the other work first, in its own pull request, then open this one. I found no migrations in those commits. The last release asks for no merges before 20:00 Spain time today.

**7. If the new script can't start, nobody is told.**

- The old script performs this release, and the new one first runs at the next look. If it can't start, no Telegram message goes out and later releases stop silently. Only the optional Uptime Kuma monitor would notice.
- _Fix, in the deployment plan:_ wait until the first look after the release has finished. Then `systemctl is-active beara-self-deploy` must say `inactive`, and `sudo journalctl -u beara-self-deploy -n 5 --no-pager` must show "(new code) is the newest". `failed` means undo.

**8. The way back deletes its own instructions.**

- After the revert, the section is gone from `main` and from the Pi, so the link leads nowhere.
- _Fix:_ the deployment plan has the owner save a copy, or a link to the exact commit. "Undoing it" should name part 3, which needs no GOOD code, once the revert is merged.

**9. Smaller points**

- **Night hours:** give times, as the last plan did. Do nothing by hand from 03:30 to 05:00, because restarting Postgres during the backup could spoil the backup. A release by hand can cut off the 23:45 football update.
- **`pg_isready` has a third answer,** `rejecting connections`: the database is starting or recovering. Wait, don't restart it.
- **Part 5 runs `make deploy` without the pause,** against the design's goal 3. Use all of part 3 except `git pull`.
- **Failed-release messages** that say "The site may be down. It needs you." have no link. Name them at the top of the section, and link to it from part A of the project map. The script needn't change.
- **Other service names:** if the message names another service, `make deploy` needs `SYSTEMCTL_SERVICE=...` too.
- **Building the copy:** use `git archive HEAD`. There is no `.dockerignore`, so copying the whole folder would take in `.env` and any backups.
- **Case 3 of the rehearsal** needs stand-ins for the green tick and for reverting on GitHub. Otherwise the follower can't finish it.
- **Honest wording:** part 5, the database-change branch and `FAILED` aren't in the rehearsal table. The guide's opening line must say so.

**THE WAY BACK**

On GitHub, open this pull request, click **Revert** and merge it when its checks are green; the Pi then puts the old script and guide back by itself, usually within an hour between 07:00 and 22:45, and no data is lost. If it hasn't after an hour, the script itself may be broken: sign in to the Pi and follow part 3 from the copy of the guide that you saved before the release.

This has not been rehearsed. It undoes only this change if condition 6 is met.

**NOT CHECKED**

- **The private copy, and the four results under "What was tried before writing this":** Docker wasn't running and I didn't start it. I also ran nothing under a real systemd.
- **The real Pi:** its user, `sudo` rights, service names, how long `make deploy` takes, and whether the Uptime Kuma monitor is set up.
- **What the 04:00 backup does and when it ends.** The project map lists this as an open question.
- **How the message looks on a phone.**
- **`make test`, `make typecheck` and pre-commit.** I ran only `tests/test_self_deploy.py`.
- **Whether a `.env` file exists here.** My command naming it was refused, and I left it alone.

I changed nothing in the repository, and nothing I started is still running. My test files are in `(scratch folder)/plan-hosting/`.
