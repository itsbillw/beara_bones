# Evidence: when the site is down

_Release check of 26 December 2026. [Design](../../superpowers/specs/2026-12-23-release-while-down-design.md), [decisions](decisions.md), [deployment plan](deployment-plan.md), [rehearsal](rehearsal.md)._

**All five goals are met, and no reviewer blocks the release.** All four passed it at first with conditions. What they asked for in the guide, the tests and the private copy is done. What is left stands under "Before the merge" and "Told to the owner" (corrected).

**Nothing here has run on the real Pi or on a phone.** Everything was tried on a private copy of the server, by AIs.

## Tests

**Version tested:** commit `0a5c354`. Every commit after it changes only documents in this folder.

| Command                              | What it covers                                              | Result                                |
| ------------------------------------ | ----------------------------------------------------------- | ------------------------------------- |
| `make coverage`                      | The full suite, with the coverage floor of 90%              | 1,282 passed, 48 skipped, 94% covered |
| `make test-e2e`                      | The site in a real browser                                  | 30 passed, 1 skipped                  |
| `make test-site`                     | The site with only the packages that the live site installs | 423 passed, 2 skipped                 |
| `make test-js`                       | The JavaScript                                              | 21 passed                             |
| `make lighthouse`                    | Speed budgets                                               | passed, 9 page loads                  |
| `make typecheck`                     | Types                                                       | no issues in 205 files                |
| `uv run pre-commit run --all-files`  | Style, secrets and spelling of the files                    | passed                                |
| `makemigrations --check`             | That no database change is missing                          | No changes detected                   |
| `make test-store`, `make dbt-checks` | The file store and the data models                          | Not run here. GitHub does             |

The full suite ended with:

```text
1282 passed, 48 skipped, 48 warnings in 255.56s (0:04:15)
```

- **The skipped tests** are the browser tests, those against a real file store, and one that only `make test-site` runs. The first and the last have commands of their own, above.
- **Four of these ran on `3b140e1`,** before the release check's fixes: the browser tests, `make test-site`, `makemigrations --check` and, on `b010a25`, `make lighthouse`. What changed after them touches only the guide, its tests and the private copy.
- **`make test-site` failed the first time,** with 5 tests. They ran on a spare test database that wasn't set up for all kinds of letters. On the right one, all passed.

## The five goals

| #   | Goal                                                                                                                       | Result | Proof                                                                                                                                                                                                                                                                                                                                                                                | How you can check it                                                                                    |
| --- | -------------------------------------------------------------------------------------------------------------------------- | ------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------- |
| 1   | The message says that the site is down, gives the command that restarts it, says what the Pi does next, and has a link     | Met    | The real script on the copy sent the approved words. After the restart, its next look released the waiting version, as the message says. A test compares the message word for word. No message comes at night, during a pause or when the Pi is off, and another one can come instead when the Pi notices something else first, such as a full disk (corrected)                      | Read the message in the [design](../../superpowers/specs/2026-12-23-release-while-down-design.md#goals) |
| 2   | The guide says how to restart, tell site from database, release a fix, and go back                                         | Met    | All four were walked on copies, by testers who hadn't seen the guide and again by the reviewers                                                                                                                                                                                                                                                                                      | Open [the guide](../../deployment.md#when-the-site-is-down) on your phone and look through parts 1 to 4 |
| 3   | The steps that change the version begin with the pause and end by taking it off. A dropped connection doesn't stop them    | Met    | The connection was cut in the middle of a release: it went on to `FINISHED`. The Pi's next look then released by itself again. Tests hold the order of the commands                                                                                                                                                                                                                  | Parts 3 and 4 begin with `touch .deploy-hold` and end with `rm .deploy-hold`                            |
| 4   | Somebody follows the message and the guide on a private copy, and brings back a stuck, a crashing and a database-less site | Met    | 16 runs by AI testers: the site came back in all 12 where it could ([rehearsal](rehearsal.md)). In 3 of those 12, a fix was waiting and the testers went back to an older version instead, with the pause left on. The guide then changed, and only two testers who weren't told the fault have walked the new rule (corrected). The qa-engineer brought all three back on `3b140e1` | On a computer with Docker, `./start.sh stuck`, as the [rehearsal](rehearsal.md#how-to-do-it-again) says |
| 5   | The message comes once for each problem. When the Pi releases, refuses and goes back is as before, and the old tests pass  | Met    | A second look on the copy sent no second message. The script's diff changes only the message, one line of its log and small helpers. With the message sent at every look on purpose, 16 tests failed                                                                                                                                                                                 | Nothing to do: you would notice a second message                                                        |

## What the release check changed

- **A mistyped code is no longer a reason to stop.** In part 4 of the guide, the owner puts a version's code into a command by hand. A slip there said "stop", though nothing had changed, and the site would have stayed down.
- **The deployment page points to the guide in its first line,** in case the message's link opens the page at its top.
- **The pause can't be made in the wrong folder unseen,** and whoever leaves part 4 for the morning reads how to come back, and when not to wait.
- **Tests hold the guide's riskiest rules:** all 27 answers that must be a stop, the changes of the database that are safe to go back from, and the version that each case goes back to. Before, a careless edit of these would have passed.
- **The private copy** refuses old encryption, which would probably have turned a check on GitHub red, and takes its two images by fingerprint.
- **The sentence about the password** no longer promises full protection.

**After the approval** on 26 December, one sentence was added to the guide: whoever stops with the pause on sets a reminder on the phone. The product-advisor had asked for it, and the owner agreed. The full suite ran again after that.

What was found and left for later is in [decisions.md](decisions.md#at-the-release-check).

## Before the merge

1. The owner tries the guide's harmless commands on the real Pi, from the phone, and opens the guide's link there. The [deployment plan](deployment-plan.md#try-the-guides-commands-on-the-pi) has the steps. If an answer differs: don't merge.
2. The pull request's text has the link to the guide at its exact version, and to the deployment plan.
3. All checks on GitHub are green.

**Told to the owner:** the security-reviewer's findings 1 and 2, in the lead's report of this check. Both are older than this change, and both are follow-up work (corrected).

## Not checked

- **The real Pi:** its user, folder, password rights, Postgres 17 (the copy has 16), NGINX, the background jobs, the football update, and how long a release or going back takes there.
- **A real phone and a person.** Whether the message's link jumps to the right place, how GitHub's pages look there, and whether pasting and changing a command is easy. All testers were AIs.
- **GitHub's own Revert button** and what its checks say about this pull request. The copy has a stand-in.
- **Telegram:** how the message looks there.
- **A night,** with its football update and backup.
- **The last words of the guide.** Some answers changed after the last tester. The [rehearsal](rehearsal.md) says which.
- **Answers that nobody met on a copy,** such as a database that doesn't start again or takes long.
- **The deployment plan as a whole.** Its commands were run on a copy, but nobody has followed the page from top to bottom.
- **The tests of the second round** were tried by the one who wrote them, not by the qa-engineer again.

## Needs a human

- **The owner, on the phone, by day,** as the ux-expert asks. The first is the most important:
  1. Does the link open at the right heading?
  2. Does GitHub's list show a code of seven characters and a mark?
  3. Can you paste a grey box into the SSH app, and change a word in the middle before you press Enter?
  4. Can you copy only the command out of the Telegram message?
  5. After a jump to "Start here", do you find your step again?
  6. Can you tell which row of the table in part 4, step 2 fits?
- **Somebody who knows Linux servers:** how the site's programs are kept apart from the rest of the Pi.
- **A question of data protection:** whether screenshots of the site's log, which can hold members' details, may be shown to an AI service, and what members should be told. The guide says to cut such details out, or to describe the error instead.

## The product-advisor's position

_Word for word. What it asks the owner to decide goes to the owner. What it found wrong on this page is corrected above, each time with "(corrected)"._

**POSITION: SUPPORT WITH CHANGES**

All five goals are met on a private copy. The intent, that the owner can bring the site back from the message on a phone, is likely but not shown: no person has tried. When the Pi releases stays the same, and the change can be undone. I ask for one sentence in the guide before the merge, and corrections to this page. The script needs nothing.

**STRONGEST ARGUMENT AGAINST**

This outage has never been seen live, and a restart often ends it, yet the guide has about 3,900 words. It makes the pause a normal part of repairs, and a forgotten pause silently holds back every later update, security fixes included. Six of 16 test runs ended with it on.

**ASSUMPTIONS**

| Assumption                                | Evidence                    | If wrong               | Cheapest test                                                                                                                |
| ----------------------------------------- | --------------------------- | ---------------------- | ---------------------------------------------------------------------------------------------------------------------------- |
| The owner can follow the guide on a phone | AI testers only             | Longer outage          | Before the merge, paste the first command of part 4, step 2 with the live code, and find its row in the table. It only reads |
| A pause is remembered                     | None                        | Fixes never go live    | None: add the sentence below                                                                                                 |
| Claude can be reached at a "stop"         | None; 27 answers rest on it | The site can stay down | Decide now what to do then                                                                                                   |

**FOR THE OWNER TO DECIDE**

1. **Add to "What stop means": "If the pause is on, set a reminder on your phone."** The security-reviewer advised this until the Pi reminds you itself. It is in neither the guide nor decisions.md. I recommend yes, before the merge.
2. **Build the Pi's own reminder next?** I recommend yes, before the other follow-up work.
3. **Link the guide in the failed-release messages too?** They say "It needs you", yet this isn't on the follow-up list. I recommend yes, as a later change.
4. **What members are told about pictures of the log.** The summary says that this is unsettled. Agree to that paragraph before sharing it.

**ALTERNATIVES**

- **Merge with the sentence (my pick).** Closes the gap cheaply. Costs another run of the checks and a new saved link.
- **Merge as it is.** Quicker, but the gap stays until another release.
- **A smaller guide:** restart, check the database, then "show Claude". Much less to read, and no pause. The owner couldn't release or go back alone.
- **Don't merge.** No new risk, but the message still wouldn't say what to do.

**STAKEHOLDERS**

My guesses: docs/STAKEHOLDERS.md is missing. It should say what people were promised and how long an outage is acceptable.

- **Owner:** likely welcomes the clear first step and dislikes the length. Likely asks, "Will I always be told?" No: not at night, during a pause, or if the Pi is off.
- **Football visitors:** likely notice nothing, and care only how long an outage lasts.
- **Members:** likely ask who sees their details in the log.

**DECISIONS THAT DESERVE ATTENTION**

- **The night rule.** From 23:30 to 05:00 only a restart is allowed, so the site can stay down for over five hours. It was in the approved plan, but decisions.md doesn't list it among those to look at.
- **Rulings 13, 18 and 21, and a fix that changes the database.** Safe, but the site can stay down until Claude is asked.
- **Rulings 28 and 36.** The site is up, but updates stay paused.
- **Ruling 32 is sound.** Three of four testers couldn't tell whether the new version was the fix. Trying it costs minutes.

**WRONG OR MISSING ON THIS PAGE**

- **Goal 4** leaves out that 3 of the 12 runs ended on an older version, with the fix waiting and the pause on. Only two testers who weren't told the fault have walked the new rule.
- **Goal 1** doesn't say when no message comes, or another one instead.
- **"What is left stands under 'Before the merge'"** isn't right: telling the owner about security findings 1 and 2 isn't there.
- **The qa-engineer's row** called the summary done before it existed. The ux-expert should read it now.
- **The six tries on the phone:** the deployment plan has no step for changing a word in a command, finding your step again, or the table.

**WHAT WOULD CHANGE MY MIND**

- **Towards RETHINK:** the Pi's answers differ from the guide, or the owner gets lost in part 4.
- **Towards plain SUPPORT:** the sentence is in, and the owner's try goes well.

## The verdicts

| Reviewer          | Verdict                                                                                                                                                                                | On        |
| ----------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------- |
| qa-engineer       | **PASS WITH CONDITIONS:** write the summary, and say that nothing has run on the real Pi or a phone. Both are done. The summary was written after this verdict (corrected)             | `9def226` |
| security-reviewer | **PASS WITH CONDITIONS:** save the list of follow-up work, which is done, and tell the owner about findings 1 and 2, which the lead does in the report. "With both done, it is a PASS" | `9def226` |
| platform-engineer | **PASS WITH CONDITIONS:** the check on GitHub, which is mended, the two links, the summary, and the owner's try on the Pi: see "Before the merge"                                      | `3b140e1` |
| ux-expert         | **PASS.** The one condition, a sentence about security fixes, is met. The two changes to the summary are in, with the exact words                                                      | `7a0c85e` |

The platform-engineer didn't look again after the fixes, which touch the guide, its tests and the private copy, and nothing that the release itself uses.

The reports follow word for word. Sentences that the security-reviewer marked as not for the public are left out, with a note in their place, and the paths of files are shortened.

### qa-engineer, first look, `3b140e1`

VERDICT: PASS WITH CONDITIONS

All five goals are met on commit 3b140e1. I found no blocker. The conditions are about what a private copy can't show.

**Conditions**

1. The deployment plan and the plain summary for the owner should say that nothing here has run on the real Pi or on a phone.
2. After the merge and before relying on the guide, the owner should tap the message's link once on the phone. It points at `main`, so it only works after the merge. On the real Pi, the owner should also try the harmless commands: the "Start here" block and `pg_isready`.
3. Recommended, not blocking: add a test for the guide's database rule (finding 1).

**CRITERIA**

I ran private copies built from this commit, using the guide's own commands over SSH. It was about 00:30 to 01:10 Spain time on 26 December. **I ignored the night rule on the copies.** Nothing touched the live site.

| Goal                                                                                                 | Result | My proof                                                                                                                                                                                                                                                                                                                                                                         | How the owner can check it                                                         |
| ---------------------------------------------------------------------------------------------------- | ------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------- |
| 1. Message says the site is down, gives the restart command, says what happens next, links the steps | Pass   | The real script on copies sent the approved words, with `sudo systemctl restart beara-web` and a link ending `docs/deployment.md#when-the-site-is-down`. "Release what is waiting at my next look" was true: after the restart in the `stuck` case, the next look released the waiting version (7d2229f to 6ebea01). See finding 2 for when a different message is sent instead. | Read the message in the design, then tap the link after the merge.                 |
| 2. Guide has restart, site or database, release a fix, go back                                       | Pass   | All four walked on copies (rows under goal 4, plus going back below).                                                                                                                                                                                                                                                                                                            | Open "When the site is down" and see parts 1 to 4.                                 |
| 3. Version changes start with the pause and end it; a dropped connection doesn't stop them           | Pass   | `fix` case: I killed the SSH connection during `make deploy`. It still ended `FINISHED`, the football page opened on 6b9b998, then `rm .deploy-hold` and the Pi's look said "6b9b998 is the newest". `back` case: paused, reset, released, reverted #44 and #43, unpaused, and the Pi released b11605f by itself.                                                                | Parts 3 and 4 each begin with `touch .deploy-hold` and end with `rm .deploy-hold`. |
| 4. Stuck, crashing and database-stopped sites brought back from message and guide                    | Pass   | `stuck`: the restart took 1m30s and the page came back. `fix` (crash at start): restart failed, database fine, newer version tried, page back. `database`: page showed error 500, `pg_isready` said `no response`, restarting postgresql brought it back.                                                                                                                        | Run `./start.sh stuck`, `fix` or `database`, as in `rehearsal.md`, or read my row. |
| 5. Message sent once per problem; release, refuse and go-back unchanged; existing tests pass         | Pass   | A second failed look left the message count at 1 (`fix` and `database` copies). The script diff changes only the message, one log line and two small helpers. `tests/test_self_deploy.py`: 143 passed on port 5432. On 5433, one migrations test failed because that database is SQL_ASCII. I did not rerun the full suite.                                                      | One message per outage in Telegram.                                                |

I also started the `back-refused` copy and ran the guide's database check. It printed `migrations.RemoveField`, so the reader is told to stop. That is correct.

**Breaking it on purpose** (in a throwaway clone)

Caught by the tests:

- Removing the restart command from the message (4 tests failed).
- Sending the message on every look (16 failed).
- Never clearing "already told" (1 failed).
- A wrong link anchor (5 failed).
- Removing the pause from part 3 (2 failed).
- Releasing without `nohup` (2 failed).

**FINDINGS** (worst first; none blocks)

1. **Minor, test gap: the guide's most dangerous rules are not pinned by any test.** All 143 tests still passed after each of these changes, one at a time:
   - `docs/deployment.md:1017`: adding `migrations.RemoveField` to the list of "safe" database changes. A later edit like this would tell the owner to go back after data was removed. `tests/test_self_deploy.py:1221` checks what the command prints, not which names the guide accepts.
   - `docs/deployment.md:840`: a wrong service name in the command that starts the database.
   - `docs/deployment.md:834`: deleting the "database is stopped" branch.
   - `docs/deployment.md:988`: a wrong "go back to" version in part 4's table.

   The text is correct today.

2. **Minor, existing behaviour: a different message can replace the "site is down" one.** If a newer version is waiting and something else is wrong (disk nearly full, changed files, wrong branch, sudo), `scripts/self_deploy.py:141` refuses before the site is checked at line 147.
   - **Reproduced** with a test fixture: site down, new commit, disk full. The only message was "93cc6e1 is not deployed: the server's disk is nearly full."
   - **Effect:** a full disk is a plausible cause of an outage, and the owner would get no restart command and no link.
   - The design didn't promise to change this. It is worth adding to "what this doesn't do yet".

3. **Minor, rare, read from the guide and code but not run: going back can re-release a version that already failed.**
   - **Steps:** version B fails and the Pi goes back to A. B stays merged on GitHub. A later goes down. Part 2 (`docs/deployment.md:875-883`) sees that the Pi had B and sends the reader to part 4.
   - Step 6 (line 1045) lists only A's pull requests, not B. After those reverts, the newest version on GitHub still contains B.
   - Removing the pause releases it. It should fail and the Pi should go back again.
   - **Effect:** a second short outage. Line 1077 says the page "should show that code", but it would show the older one, and the guide doesn't say what that means.

**NOT CHECKED**

- **The real Pi:** its Postgres 17 (the copy has 16), NGINX, background jobs, the football update, sudo rules and folder names.
- **A phone or a person:** I am an AI typing in terminals 60 and 100 columns wide, and I already knew what was broken. Goal 4 is shown to work, not shown to be easy.
- **GitHub and Telegram:** the copies use stand-ins. I didn't see the link or anchor on real GitHub, or how Telegram displays the message.
- **Guide paths I did not walk:** part 5, `halfway`, `no-fix`, a `FAILED` release, a red cross, a refused revert, a full disk. The rehearsal says no tester walked the round 4 changes. My three goal 4 runs and the `back` run used the final text, but did not reach most of those new answers.
- **The full suite and other checks:** I relied on your 1270 passed. I did not run mypy, pre-commit or the browser tests.
- **A file that is not in the commit:** `docs/releases/release-while-down/deployment-plan.md` is untracked in the checkout. I didn't write it and didn't review it.

**Clean-up:** I removed all my copies by name, my clones and my scratch folder, and no containers are left. I left the `beara-private-copy` image because others may use it. I edited no project files.

### qa-engineer, second look, `9def226`

**1. Tests** (clone of 9def226, port 5440): 147 passed. My four earlier changes are now each caught (1 failure each). Of four new ones, all four still pass all 147 (`docs/deployment.md`):

- A failed go-back says "go to step 6" instead of stop.
- "Stop" says remove `.deploy-hold`.
- Part 5, codes differ with the pause on, says release (part 3) instead of stop.
- Part 2's version check sends "anything else" to part 3, so it would release a database change.

The text is correct today. Not blocking.

**2. Goal 3 holds.** In a wrong folder the line printed "No such file" and created nothing; the guide says what to do. In the right folder it created the pause.

**3. Deployment plan:**

- **Condition 2 is met:** commands on the Pi before merge, the link tapped after.
- **Condition 1 is only partly met.** It says the rollback wasn't rehearsed on the Pi and lists commands to try there. "What it doesn't do yet" (line 16) doesn't say the guide has never run on the real Pi or a phone.
- Line 30 relies on `stakeholder-summary.md`, which doesn't exist yet.

**4.** I agree: no code change. Both are accurately in `decisions.md`.

**Not checked:** full suite, private copy at 9def226, the other guide wording changes, the plan's claim that an AI rehearsed its rollback.

Clone removed.

**Verdict on 9def226: PASS WITH CONDITIONS.** Before the merge, write the summary and say, there or in the plan, that nothing has run on the real Pi or a phone.

### security-reviewer, first look, `3b140e1`

**VERDICT: PASS WITH CONDITIONS**

I found no new way into the site, the database or members' data. The changed message leaks nothing, and the private copy is closed off properly. Both conditions concern the guide and need no change to the script:

1. Correct the reassuring sentence at `docs/deployment.md:800` (finding 1).
2. Tell the owner about findings 1 and 2, and write both down as follow-up work.

Commit 3b140e1 against 46ee181. The checkout is unchanged.

#### FINDINGS (worst first)

**1. The guide says the password rule protects the Pi from a fault in the site. It only partly does. Medium. The setup is older than this change; the sentence and most of the password prompts are new.**

- **Where:** `docs/deployment.md:800` ("Don't change this rule: a fault in the site could then take over the whole Pi"). Line 774 has the reader sign in as the user that runs the releases, which in the documented setup also runs the site (`User=deploy`, line 185). Password prompts can come at lines 840, 851, 867 and 1120.
- **How it could be misused:** [left out: not for the public page]
- **What I tried, in my own private copy:**
  - Without the password, `deploy` can't use `sudo` for anything but the restarts. That part of the rule works.
  - [left out: not for the public page]
  - [left out: not for the public page]
- **How sure:** [left out: not for the public page]
- **Fix now:** Reword line 800, for example: "Don't change this rule: without it, a fault in the site could take over the whole Pi at once. It is not full protection, as the site runs as the same user."
- **Fix later, as its own change:** Run the site as a user that nobody signs in as, or let its services write only to their own data folders. [left out: not for the public page]

**2. A forgotten pause silently stops security fixes, and monitoring stays green. Low to medium. Older behaviour, but this guide makes it more likely.**

- **Where:** `scripts/self_deploy.py:89-92`. [left out: not for the public page] The guide leaves the pause on after a stop (`docs/deployment.md:791`). In the rehearsal, 6 of 16 runs ended with it on (D, I, J, L, M, N).
- **What could happen:** The owner stops, the site works, and the pause is forgotten. A later fix for a known hole is merged but never goes live, and nobody is told. [left out: not for the public page] The pause also hides a site that is down from this script.
- **How sure:** Sure, from the code. The guide says so honestly (lines 787 and 1068), and `decisions.md` lists "no message comes while the pause is on" as set aside.
- **Fix:** Follow-up: one Telegram message when the pause has been on for a day. Until then, the owner sets a phone reminder at every stop.

**3. Screenshots of the site's log can carry members' details to an outside service. Low.**

- **Where:** `docs/deployment.md:793`, `867` and `870`.
- **What could happen:** [left out: not for the public page] [left out: not for the public page] Screenshots may also be copied to the phone's cloud photo store.
- **How sure:** "Possible". I read this from the code and didn't provoke it. In my copy's crash the log showed only program lines. The guide already says twice to cut such details out.
- **Fix:** Add "If you can't tell, don't send it; describe it instead", and "Delete the screenshot afterwards".

**4. The private copy takes its Docker images by name, not by fingerprint. Low.**

- **Where:** `docs/releases/release-while-down/private-copy/Dockerfile:7` and `:37`; `start.sh:48`.
- **What could happen:** If somebody took over the `astral/uv` or `ubuntu` name on Docker Hub, their program would run on the computer that builds the copy. Behind a proxy the build shares that computer's network (`--network host`). The Pi and the live site aren't involved. Dependabot isn't set up for Docker, so nothing watches these two. The project's public Scorecard rating may drop a little (not checked).
- **How sure:** Sure that they aren't pinned; an attack is unlikely. The final review set this aside knowingly.
- **Fix:** Add the fingerprints. As I saw them today: `ubuntu:24.04@sha256:541f4bc68ba6724c7bbf055e3f8e9fd1be134f690a5521a22e7904249ed82f09` and `astral/uv:0.11.32@sha256:df4cae8f3a96d175e2e5f992e597550000edbe78fdc2594d5cd8de1a217f504c`.

**5. `stop.sh` without a name removes every copy and the image. Low, a nuisance only.**

- **Where:** `private-copy/stop.sh:11-13` and `32-42`.
- **What could happen:** `./stop.sh $COPY` with an empty variable counts as "no name", and ends other people's rehearsals on a shared computer. Nothing outside the copies is touched.
- **How sure:** Read from the script, not run. An unknown name and a quoted empty name are both refused (tried).
- **Fix:** Ask for `--all` to remove everything.

**6. The Pi's message has the owner paste a `sudo` command from Telegram. Low, "possible".**

- **Where:** `scripts/self_deploy.py:200-207`. `beara_bones/home/error_alerts.py:141` already did this before.
- **What could happen:** [left out: not for the public page] I found no way for a visitor to put text into these two messages.
- **What would confirm it:** Who can write in that chat.
- **Fix:** One line in the guide: "The Pi only ever asks you to restart a service or to read a log. If a message asks for anything else, stop."

#### Checked, and in order

- **The message:** It holds only a version code, the service's name and `owner/name` of the repository. A token inside `origin`'s address doesn't reach it (tested by the project). The health address now goes to the Pi's own log instead of Telegram, which is an improvement.
- **When the Pi releases, refuses or goes back:** unchanged in the diff.
- **Secrets:** A pattern search of every line added in the 32 commits found no real keys, passwords, private addresses or personal details. The new lines don't name the live site's address.
- **A release by hand:** In my copy I went back a version with the guide's commands. The database password, Django key and bot token weren't in `~/deploy.log`, `deploys.log` or the system log. Database copies are readable only by their owner.
- **The private copy:** SSH listens on 127.0.0.1 only, with a new key and passwords for each copy. It has no extra Docker capabilities and no shared folders. GitHub's and Telegram's names point back to the copy itself. The proxy's address and certificate don't stay in the image.
- **Dependencies:** No Python or JavaScript packages changed.
- **Tests:** `tests/test_self_deploy.py`: 142 passed, 1 failed. `test_the_migrations_are_read_from_the_database` isn't in this diff. It failed because the Postgres on 5434 is set to `SQL_ASCII`, so names come back as bytes. The guide creates the Pi's database as UTF8. I didn't rerun it on a UTF8 database, so run it there before calling the suite green.

#### NEEDS A HUMAN

- **Accounts on the Pi (finding 1):** somebody who knows Linux servers should decide how to separate the site's user from the one that signs in.
- **Personal data:** whether log screenshots with members' details may go to an AI service, and what members must be told. This is a data-protection (GDPR) question.
- **GitHub:** whoever can merge to `main` can run code on the Pi (ADR-0023). [left out: not for the public page]

#### NOT CHECKED

- **The real Pi and live site:** real users, `sudo` rules, SSH settings and file permissions. Off limits.
- **GitHub's settings and check results** for this commit: my query returned nothing usable.
- **CodeQL on the new `outside.py`:** not run. Bandit gave only low-level notes, of kinds the project already skips.
- **Breaking out of the container:** I looked at its settings and didn't attack it.
- **The rest of the site** (logins, permissions, uploads): unchanged here, so not reviewed again.
- **The full test suite:** only the one file above.

I removed my own copy by name. The image `beara-private-copy` is still there, because four other copies were running.

### security-reviewer, second look, `9def226`

**Second look at 9def226**

- **Condition 1:** closed (`docs/deployment.md:802`).
- **Condition 2:** open. The follow-up list is only in the uncommitted `decisions.md`, and the owner still has to be told. Its wording gives an attacker nothing useful.
- **Finding 3:** closed (line 795).
- **Finding 4:** closed. Both fingerprints match Docker Hub today.
- **Minimum TLS version:** closed by reading. I didn't rebuild the copy.
- **Findings 5 and 6:** not taking them is fine.

**New, low:** part 4, step 6 says undoing "can wait until morning" before the list that shows whether a security fix is affected. Somebody who leaves there never reads "don't leave this for later". Move the permission below the list.

The guide now names the live address, which the README already did.

**Tests:** `tests/test_self_deploy.py`: 146 passed. The database test couldn't run, as Postgres on 5434 now refuses connections.

[A list of sentences to leave out here is left out.]

**VERDICT: PASS WITH CONDITIONS.** Commit the follow-up list and tell the owner about findings 1 and 2. With both done, it is a PASS.

### platform-engineer, first look, `3b140e1`

**VERDICT: PASS WITH CONDITIONS**

The change can go live on its own and can be undone, and it needs no new setting, key, service or cost. It touches only `scripts/self_deploy.py`, tests and documents: no migration, no `uv.lock`, no Makefile, no site code.

The deployment plan is written and passes pre-commit: `docs/releases/release-while-down/deployment-plan.md`. I didn't commit it.

**Conditions**

1. Fix finding 1 before the pull request is opened.
2. Put two links in the pull request's text: the guide at an exact commit (one after its last change), and the deployment plan. Fill in the guide's link at the top of the plan too; I left it blank. The plan tells the owner that both links are there.
3. `stakeholder-summary.md` must exist and say that messages about a failed release have no link yet. It doesn't exist now.
4. The owner tries the commands on the real Pi before merging. The plan makes this a tick box with "don't merge" if an answer differs.

#### What I tried

I used a private copy running the live version (46ee181, plus the copy's own two made-up pull requests). I put this change on it, without the `docs/releases` and `docs/superpowers` papers, which the copy leaves out.

| Step                                                                    | Result                                                                                                           |
| ----------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| The old script releases this change                                     | Live, football page opens, no message                                                                            |
| The new script's first look                                             | `inactive`, "… is the newest"                                                                                    |
| Database stopped, under the new script                                  | The new message arrives with the right link and service name                                                     |
| Undo on GitHub (stand-in)                                               | The new script released the undo; the old script was back and looked normally                                    |
| Script broken on purpose (a bad import)                                 | Site fine, service `failed`, a Traceback in the log, **no Telegram message**, and the Pi could not take the undo |
| Undo of that by hand: revert, then "Start here" and part 3 of the guide | `FINISHED`, right code on the page, pause off, old script looking normally                                       |

The script's notes file (`.self-deploy.json`) caused no trouble in either direction.

#### FINDINGS, worst first

**1. The pull request will probably show a failed security check, so the owner would stop at step 2.**

- **Where:** `docs/releases/release-while-down/private-copy/outside.py:52`, `ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)`.
- **What:** I ran CodeQL (the scanner GitHub uses here) with its default rules on this commit. It reports `py/insecure-protocol`, severity 7.5 (high), because old TLS versions are allowed.
- **Effect:** pull requests here show a separate "CodeQL" check, which passed on #96. By GitHub's default it fails on a new high finding. It isn't among the required checks, so merging would still work, but "All checks have passed" would not appear. Visitors notice nothing.
- **Fix:** add `context.minimum_version = ssl.TLSVersion.TLSv1_2` on the next line. With that line, the scan of this file finds nothing.
- The scan's other two findings are in files that this change doesn't touch.

**2. Undoing this release removes the guide while somebody is following it.**

- **Where:** `docs/deployment.md:1045-1058` (part 4, step 6).
- **What:** if this release is the one being undone, `git reset` removes the page from the Pi, and the revert removes it from `main` before step 7, "Take the pause off". I saw both on the copy.
- **Effect:** the owner could lose the page with the pause still on.
- **Fix:** it only concerns this release, so the guide needs no change. The plan has the owner save the link first and says not to use the page on `main`. This is why condition 2 matters.

**3. If the new script can't start, nothing tells the owner.**

- **Where:** `docs/deployment.md:733`. This was so before this change.
- **What:** only an Uptime Kuma push monitor would notice, after 10 hours, and nobody knows whether one is set up.
- **Fix:** step 6 of the plan checks the first look, and the watch repeats it the next morning. The same box shows "Uptime Kuma push not configured" if the monitor is missing.

**4. Two lines in the build plan's list would have misled the owner. I corrected both in the deployment plan.**

- **`docs/superpowers/plans/2026-12-24-release-while-down.md:473`:** before the merge, the three-line check prints `46ee181`, not nothing as the guide expects, because no newer version waits. The deployment plan says to expect that.
- **Same file, line 475:** `-n 5` just fits on the copy. One or two more lines from the real Pi's system could push "is the newest" out of view, so I used `-n 10`.

**5. A small wrong time in the last release's record.**

- **Where:** `docs/releases/file-store-outage/deployment-plan.md:154` says that `46ee181` "went live at 16:15".
- **What:** it was merged at 16:15, and its checks finished at 16:24 Spain time, so it went live later. "The last four hours" was then about three and a half.
- **Fix:** write "was merged at 16:15".

I found no fault in `scripts/self_deploy.py`. Only the message and its log line change, plus small helper functions. No condition, limit or order of steps does.

#### THE WAY BACK

On GitHub, press **Revert** on this pull request and merge the new one when its checks are green; the Pi puts the old script back by itself, in about 40 minutes by day, and nothing that members saved is lost. If it hasn't after an hour, sign in to the Pi and follow "Start here" and part 3 of the guide from the saved link.

#### NOT CHECKED

- **The real Pi:** its user, folder, `sudo` rights, password, Postgres 17, NGINX, background jobs, and how long a release or an undo takes there. No way back has been rehearsed on it, and the plan says so.
- **GitHub itself:** the real Revert button, and whether the CodeQL check really turns red. I know the scan's result and GitHub's default, not this repository's setting for it.
- **A real phone:** whether the link jumps to the section (in the browser or the GitHub app), and whether the copy buttons work. The owner tries this before merging.
- **Whether `46ee181` is the last "Deployed" line on the Pi.** I took it from the documents.
- **The full test suite, type check and browser tests.** I didn't run them; your notes say they passed on this commit.
- **The night:** the football update and the backup after this release.
- **Nobody but me has followed the deployment plan's words.** I ran its commands (the log box typed as `docker exec` on the copy, `-n 10` only once), not the whole page as a reader.

I read public information about this repository from GitHub without signing in. My copy, its image and the scanner are removed; the three other private copies still running aren't mine.

**PASS WITH CONDITIONS**

### ux-expert, first look, `3b140e1`

VERDICT: PASS WITH CONDITIONS

The message and the guide do their job. I followed both on a private copy, in a real sign-in on a terminal 48 characters wide. The site came back from a crash (parts 1, 2 and 4, to the end) and from a stopped database. A version that somebody had pulled but never released also went live (part 5, then part 3). A connection that I cut in part 4 did no harm.

**Conditions before merging**

1. Fix finding 1. It changes two lines of the guide.
2. Fix finding 2 with one line at the top of the guide, and have the owner try the link on the real phone. The draft deployment plan already asks for that try (`docs/releases/release-while-down/deployment-plan.md:38`, not committed yet when I looked).

The rest is advice. All line numbers are in `docs/deployment.md` at 3b140e1. Some tests pin the guide's words, so run `tests/test_self_deploy.py` after any change.

#### FINDINGS, worst first

**1. Part 4, step 4: a harmless typing slip ends in "stop" while the site is down (line 1027). Medium to high. Tried.**

- **What happens:** the owner pastes `git reset --keep GOOD` and forgets to replace GOOD, or swaps two digits. The answer is "fatal: ambiguous argument … unknown revision", and the guide says stop. The site then stays down until Claude is asked, perhaps all night.
- **Why it is needless:** nothing has changed. I made both slips, then typed the right code. It worked, and step 6 still had its list. Step 3 (line 1009) already treats the same slip kindly.
- **How likely:** anyone who gets to part 4 on a phone must edit this command by hand.
- **Words instead of line 1027:**
  > - "unknown revision" in the answer: the code is mistyped, and nothing has changed. Type it again. If it says so again: [stop](#what-stop-means).
  > - Any other "error" or "fatal": [stop](#what-stop-means).

**2. The message's link depends on a jump that nobody has seen on a phone (lines 1-3). High if the jump fails; how likely is unknown.**

- **What happens:** the section starts about 39 phone screens down a page of about 77. If the GitHub app or a slow page opens at the top, the owner sees "Deployment", a diagram and "Requirements". Nothing there mentions a site that is down.
- **Words to add straight under the title:**
  > **Is the site down, or did the Pi send you here?** Go to [When the site is down](#when-the-site-is-down).
- **On the phone, also:** tap one link inside the section, and use one copy button.

**3. Part 4, step 6: coming back later ends in a needless stop (line 1051). Medium. Tried.**

- **What happens:** step 6 is the natural place to break off, as the site is up again. After a new sign-in without the first block, the command says "fatal: not a git repository", and the guide says stop. The pause then stays on, and nothing new goes live, security fixes included. Step 7 reminds the reader of the block; step 6 doesn't.
- **Words instead of line 1051:**
  > - "fatal": type [the block at the start](#start-here), then this one again.
  > - It lists nothing, or says "fatal" again: [stop](#what-stop-means). The site goes on working as it is.

**4. "Go back to it" is harder than it sounds (line 780). Medium.**

- **What happens:** 16 links lead to "Start here", and the reader must then return to their step. In Chromium, for somebody who arrived by the message's link, Back went to the last heading and not to the step. From part 4, step 7, that was up to 20 screens away. I couldn't try this on GitHub itself or in Safari.
- **Words instead of line 780:**
  > 3. If a part sent you here, go back to the step you were at, such as "part 4, step 5". Your browser's Back button may only take you to the top of that part. Otherwise go to [part 1](#1-restart-the-site).

**5. At night, nobody says "you may go to bed" (lines 1089 and 1045). Medium for somebody who is worried.**

- **Part 5** says that the next look is at 07:00, but not what to do until then. **Add to line 1089:**
  > The site is up, so leave it for tonight, and go on from here after 07:15.
- **Part 4, step 6** starts a long job without saying that the emergency is over. Each undo waits for its own checks. **Put this first in line 1045, after the bold title:**
  > The site is up again, so this can wait until morning. Allow about ten minutes for each pull request.

**6. The football page has no link (line 784). Low to medium.**

- **What happens:** the owner opens it at nearly every step, but gets `https://example.com/data` and must work out the address. The section already links to this project's own list on GitHub, so it is no longer neutral.
- **Words:**
  > **The football page opens** when [itsbillw.eu/data](https://itsbillw.eu/data) shows its league table. (On another server, use its own address.)

**7. The rule about the four names is hard to read on a phone (line 1017). Low to medium.** `migrations.Migration` stands there twice in a row, and "there is more than … alone" needs a second reading. The real answer is two short lines. **Words:**

> - You see at least one of `migrations.AddField`, `migrations.AddIndex` and `migrations.CreateModel`, and nothing else except `migrations.Migration`: things were only added, and the old version can work with that. Go to step 4.

**8. "Open it" doesn't say where (line 1058). Low.** A merged pull request isn't in GitHub's list of open ones. **Words:** "open it (tap its number in GitHub's list), press **Revert** …"

**9. Small ones. Low.**

- **Line 1008:** the owner can't act on the part in brackets about packages. Line 1077 already says what to do if saving or some pages give errors. Cut the brackets.
- **Lines 894 and 963:** without the first block, `touch .deploy-hold` makes the pause file in the wrong folder and says nothing. I haven't tried this; it follows from the command. `ls deploys.log && touch .deploy-hold` would show it.
- **Line 1089:** somebody sent here from part 3 or 4 has the pause on, so they wait 15 minutes for a look that can't come. Add: "If you have just put the pause on, go on to step 3."

**The Telegram message (`scripts/self_deploy.py:199-207`): change nothing.** It fits on one phone screen, and the command stands on a line of its own. The link does stand between "if it opens" and "if it doesn't", but the owner approved that, and the last sentence points back to it.

#### WORKS WELL

- All internal links in the section land on their heading; I followed each one. No page or table is wider than a 390-pixel screen.
- Each answer on the copy matched the guide's words, wrong-folder answers included. "If the connection drops, the release goes on" is true.
- Marks are named by shape as well as colour (tick, dot, cross). The tables stay usable at double text size, with sideways scrolling.
- When a restart is enough, the owner reads only about two or three screens.

#### TEST WITH REAL PEOPLE (the owner, by day, on the real phone)

1. Does the link in Telegram open at the right heading, in the GitHub app or the browser? **Most important.**
2. Does GitHub's list of versions show a seven-character code and a mark on the phone? Parts 2 to 4 depend on both.
3. Can they paste a grey box into the SSH app and change LIVE or GOOD in the middle before pressing Enter?
4. Can they copy only the command out of the Telegram message?
5. After a jump to "Start here", do they find their step again?
6. Can they tell which row of the table in part 4, step 2 fits?

#### NOT CHECKED

- **GitHub's real pages on a phone.** Its style files are blocked from here, so I used its public stylesheet and a similar renderer. A web search found nothing certain about the GitHub app, only a [report about heading links on the website](https://www.github.com/orgs/community/discussions/46856).
- **Telegram itself.** My picture of the message is an imitation, and its preview card is a guess.
- **The real Pi:** its user, password rights, folder and Postgres 17. The live site: not touched.
- **Cases that I didn't walk:** `stuck`, `fix`, `no-fix`, `back-refused`, a release that says `FAILED`, a red cross, and the table in part 5. I tried only the check before part 3, with a harmless version waiting: it printed nothing, as the guide says.
- **The two-minute waits:** I cut them short. I also ignored the night rule, as you said.
- **`docs/STAKEHOLDERS.md`** doesn't exist, so I judged against the owner as you described them.

I removed only my own copy (`beara-copy-mdyqS1`) and changed nothing in the repository.

[A list of pictures on the test computer is left out.]

PASS WITH CONDITIONS

### ux-expert, second look, `9def226`

**1. My nine findings, in `docs/deployment.md` at 9def226**

All are closed except the real-phone try in finding 2, which the deployment plan covers. The bracket about packages stays, as you explain. All links inside the section still land on their heading.

**2. Did the cuts hurt?**

- **Step 6, security warning: yes. This is the condition.** The opening says "this can wait until morning". The exception now comes after the list, when a tired reader has already left. It is rare, but an undone security fix could then stay undone overnight. Delete "If one of them closed a security hole, don't leave this for later." and replace the opening's first sentence. The word count stays the same:
  > The site is up again. Look at the list below: if nothing in it closed a security hole, the rest can wait until morning.
- **Step 6, the note (advice):** say where to go on. Instead of "make a note that the pause is on", use: write down "pause on, part 4, step 6".
- **"Start the database", `rejecting connections` (advice):** "the list above" can be read as the list the reader is in. Use: "it is starting. Do as the first list of part 2 says."
- **Part 5, step 2:** good. The pause sentence comes before the night sentence, so the two don't clash.
- **"No such file":** good. In the wrong folder no pause file was made, and the answer shows that. `failed` appears below it, but the guide lists "No such file" first.
- The other cuts do no harm.

**3. Walked on a private copy, 48 characters wide**

- **Typing slips in step 4:** I left GOOD in, then mistyped the code. The right code then worked. Both times the screen broke "unknown revision" in two ("unknown revisi / on"). "ambiguous argument" stayed whole on the first line, so quote that instead (advice; my own words caused this).
- **Breaking off at step 6:** I signed out, and the Pi looked twice. I signed in anew without the block and got "fatal". The block mended it, and the list was intact.
- **Coming back by the message's link:** part 5 led to the row "On hold", and that led back to step 6.
- **To the end:** two undos, pause off, and the Pi released GitHub's newest version. The football page showed its code.

I removed my copy, `beara-copy-ma414f`, by name.

**Not checked:** a real phone, GitHub's own pages, a real night, and "fatal" a second time.

**New, on untouched text:** the Pi's log says "On hold: remove .deploy-hold to deploy again", which tempts the reader to skip step 6; the guide's row says otherwise, so this can wait.

**Verdict on 9def226: PASS WITH CONDITIONS.** The one condition is the security sentence in step 6. With those exact words, I don't need another look.

### ux-expert, last look, `7a0c85e` and the summary

**Part 4, step 6:** confirmed. `docs/deployment.md:1050` at 7a0c85e has my exact words, and the old sentence after the list is gone. My other three suggestions are in too. I compared the words and didn't walk them again. The guide and script are the same at b010a25, the newest commit.

**The summary:** clear for all three readers, and what I checked matches the guide and the script. Two changes:

1. **Line 27 (condition), "The guide was changed after that, and the last two runs ended well."** This sounds as if the final guide was tested. It changed again afterwards, and the rehearsal says that not every change was walked. Use:

   > The guide was changed after that, and the last two runs ended well. Some answers have changed again since, and not all of those have been tried.

2. **Line 23 (advice), "Whether that is enough is still to be settled."** It worries a member without saying who settles it, and leaves out that the pictures are deleted. Use:
   > It says to cut them out first, or to describe the error instead, and to delete the pictures afterwards. The owner still has to find out whether data-protection rules ask for more.

**Verdict on the summary: PASS WITH CONDITIONS** (line 27). With those words, I don't need another look.

**Final verdict on 7a0c85e: PASS.** The try on the real phone, before merging, stays in the deployment plan.
