# Plan review: no lost data

29 December 2026. The solution architect, QA engineer, security reviewer and platform engineer each reviewed the [plan](../../superpowers/plans/2026-12-29-no-lost-data.md) as it stood at commit `4e33707`, without seeing each other's reports.

**The result:** all four approve with conditions. Nobody blocked, so there was no second round. The conditions are written into the plan, and nobody has reviewed the changed plan. They don't contradict each other: where they mend the same fault in different ways, the table says which way was taken.

**The owner's decisions:** yes to all four questions at the end of the plan, and the plan is approved.

**One number changed later:** the decision record that the reports call ADR-0031 is ADR-0033 since 1 January 2027, as another one had taken its number on main. It is the only change to the reports' words.

## What changed in the plan

Q is the QA engineer, A the architect, S the security reviewer and P the platform engineer, with the number of the finding.

| Finding        | What was wrong                                                                                                    | What the plan says now                                                                                                 |
| -------------- | ----------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------- |
| Q1, A1, P1     | The load could freeze on a password question, or show an error while it worked                                    | The load needs no `sudo` at all. Pasting it twice does no harm                                                         |
| S1             | The backup ran with the administrator's rights                                                                    | Everything that opens the restored database runs as the site's own user. The owner agreed to this change of the design |
| S2             | Old passwords and signed-in browsers came back                                                                    | Everybody is signed out before the swap, and the guide says to change the password again. The owner agreed             |
| P2             | A password question swallowed the next line                                                                       | Nothing comes on a line after `sudo`. The trial user's `sudo` asks for a password                                      |
| Q2, A8, S3, P7 | The archived MariaDB guide still deletes the live database                                                        | That part goes. The test reads every guide, but not plans and records                                                  |
| Q3, A2, P8     | "After losing the Pi" got stuck twice                                                                             | Set up the new Pi first, then the normal steps, with `make rebuild-football` at the end                                |
| Q4, S4         | Copies of the backup stayed behind, and an old one could fool the check                                           | The old copy goes first, the check names its file, and every ending removes the copy                                   |
| P4             | The step that can't be undone wasn't marked                                                                       | "Point of no return", with four conditions                                                                             |
| Q5, A5, P3     | The new tests would disturb each other                                                                            | Names of their own for each test, and they never skip on GitHub                                                        |
| S5, S6         | A broken row or a long error could fill the screen or the message                                                 | Both are cut short                                                                                                     |
| S7             | The tests' stand-in for `sudo` let everything through                                                             | It runs two database tools and nothing else                                                                            |
| A3             | After the football data file is lost, a refused league could leave the site while the message said that it hadn't | Our stored copy is loaded again                                                                                        |
| Q6, A4         | "Is updating again" could be sent wrongly or not at all, and the cases overlapped                                 | One rule for when it is over, and one table with an order                                                              |
| A6, Q9         | The reason for "Results have gone" could make no sense, and no test told "which" from "how many"                  | It says how many games lost their result, with a test for it                                                           |
| A7, P9         | The clean-up would read about 100 old copies at every update                                                      | A season's only copy isn't counted                                                                                     |
| Q7             | The Refresh button could show an old result as new                                                                | It shows only a run that began after the page was opened                                                               |
| Q8             | "Look first" didn't say which download was refused                                                                | The newest one that the rule still refuses                                                                             |
| P5, P6         | No clear signal for going back, and a rehearsal that proved nothing                                               | A table of signals, the way back in the pull request too, and a rehearsal with two copies                              |
| P9             | Start only what ran; begin early; Part B could be lost                                                            | All three are in the plan. "By about 21:00" is a guess                                                                 |
| Q10            | Two loads at once; Uptime Kuma after accepting                                                                    | Both are in the plan                                                                                                   |

## What was not taken over, and why

| Finding | Suggestion                                                          | Why not                                                                                                                                                  |
| ------- | ------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Q10     | Add a task for the stakeholder summary                              | `/release-check` already has one: the product advisor writes it                                                                                          |
| S8      | Compare with the fullest copy as well                               | It changes the approved design, and after an accepted drop it would refuse every night. The limit goes in ADR-0033, and the owner agreed to leave it out |
| A3      | Also mend past seasons leaving the site after the data file is lost | Already so today, and a bigger job. The owner agreed to leave it out                                                                                     |
| A3      | Or only change the message                                          | Then the site would lose the league, which the design rules out                                                                                          |
| Q6      | Look at "not the nightly run" before the number of nights           | From the third night, "please look" helps more than "nothing to do", whoever started the run                                                             |
| P9      | Push Part B to a second branch                                      | It starts after the merge instead, so there is one branch                                                                                                |

## Tried after the reviews

On throwaway databases with Postgres 16, all deleted afterwards:

- The load as the site's user went on after the terminal was closed in the middle of it, and ended in `LOADED` with every row. Pasted twice, it did no harm.
- The new "create the database" line copies the live one's owner and language. Its first version said `CREATED` without having created anything when the name wasn't set. The version in the plan says `NOT CREATED`.
- The reworded check said `WHOLE` for a good file, and `BAD` for one that was cut, damaged, half there, empty or missing.
- Signing everybody out, the publish number, the comparison and the list of names work through `manage.py dbshell`.

**Not tried:** Postgres 17, the Pi, the live settings, a whole restore from start to end, and "After losing the Pi".

## The reports

Word for word. Only the size of the headings was changed. The security reviewer also sent a short private note, which went to the owner.

### QA review

VERDICT: APPROVE WITH CONDITIONS

The plan is sound in outline and matches the design closely. Fix findings 1 to 6 in the plan before building. Findings 7 to 10 are smaller, but each is a line or two to settle now.

What held when I tried it on throwaway databases (Postgres 16, the database software): the backup check says `WHOLE` for a fresh backup, the load works, the publish number moves up, the swap works, and a second swap says `NOT SWAPPED`.

#### FINDINGS, worst first

**1. The load command can freeze and load nothing (restore step 3).** Tried, with a stand-in for `sudo` (the command that asks for the administrator's password).

- **What is wrong:** `sudo -v && nohup … &` puts the whole line in the background, including the password question. A background job can't read a password, so the computer stops it.
- **What I saw:** no password prompt, `tail: cannot open … load.log: No such file or directory`, and the job shown as `Stopped`.
- **When it happens:** whenever `sudo` has forgotten the password, for example after a pause or when the load is tried again. It works while the password is still remembered, which may be why it looked fine when tried.
- **Effect:** the owner is stuck in the middle of a restore, on a phone. The live database is safe.
- **Tests would miss it:** the planned stand-in ignores `sudo -v`, and automated shells don't stop background jobs this way.
- **Smallest fix:** put `sudo -v` on its own line first, then the `nohup … &` line. I tried this and it loads. In the hand trial (Task A3), require a `sudo` that asks for a password and has forgotten it.

**2. Another guide still deletes the live database, so the planned test can't pass.** Read, and searched.

- `docs/runbooks/archive/mariadb-to-postgres.md`, line 205, says `sudo -u postgres dropdb beara_bones` (`dropdb` deletes a whole database). `docs/deployment.md` still links to that file. The plan only replaces the steps under "Operations".
- The planned test reads every file in `docs/`, so it would fail on that line. It also reads this plan and the design, which mention these commands.
- The check "`grep -rn "dropdb" docs …` may only find the spare names" (a text search) can't succeed either. It also finds existing test code.
- **Effect:** the promise "nobody can lose the live database by following the guide" stays untrue. The builder is pushed to narrow the test until it passes.
- **Smallest fix:** remove the two deletion lines from the archived guide, and keep its section on removing MariaDB (the old database software). Say in the plan exactly which folders the test reads: the guides, not the plans and designs.

**3. After losing the Pi, the last restore step fails.** Tried the underlying build step with no football data file.

- The short list ends with step 8, which runs `make publish-marts` (rebuilds the football tables from the data file on the Pi). A replacement Pi has no data file. The build fails with `Table with name stg_fixtures does not exist`.
- **Effect:** an error, and probably an alert, at the worst moment. The football tables are not rebuilt.
- **Smallest fix:** in that list only, run `make rebuild-football` (rebuilds from the stored downloads) in place of `make publish-marts`. Add a test or a hand-trial step with no data file.

**4. Old copies of the backup are left lying around, and one can fool the check.** Read.

- If the copy in step 0 fails (mistyped file name), an earlier `~/restore/backup.sql.gz` is still there. Step 2 then says `WHOLE` for the wrong file. This breaks criterion 2 for a "missing" backup.
- "Give up before the swap" doesn't remove `~/restore`.
- After a swap **back**, the spare database is `restored_…`, but step 10 only deletes `before_restore_…`. The trio review asked for a line for each case.
- **Effect:** the wrong backup can be restored, and copies holding personal data stay on the Pi.
- **Smallest fix:** delete the old working copy before copying. Have step 2 name the file it checked. Give step 10 a line for each case, and have "Give up" remove `~/restore`.

**5. The new restore tests would trip over each other.** Read in the project's test settings.

- Every test uses the same database name, `zz_restore_guide`, and the plan runs them side by side (`-n auto`). The project's settings hand out tests one by one to parallel workers.
- **Effect:** random failures, then distrust of the tests that protect the live database.
- **Smallest fix:** give each worker its own name, or mark the file to run on one worker (`xdist_group`).

**6. The message rules leave two things undecided (criterion 11).** Read.

- "Is updating again": no rule says when to send it. Take this run of events: refused, then the supplier is down, then success. A rule that looks only at the run before would stay silent. State it as "a successful new download, and a refusal since the last successful one". Add that sequence as a test.
- The table of last paragraphs has overlapping rows and no order of priority. For an empty answer on a **past** season, the row says "it tries again tomorrow". That is false: past seasons aren't retried. Set the order (past season, then empty, then not nightly, then night count) and test the overlaps.

**7. The Refresh button could show an old result as if it were new (criterion 12).** Read.

- `last_batch` (the newest run's result) stays filled for ever. The script also redraws the label when a refresh never starts or the request fails.
- **Effect:** "Updated just now" or "1 league not updated" about a run from days ago.
- **Smallest fix:** show the result label only for a run that the page saw appear after it loaded. Test the "hasn't started" case.

**8. "Look first" doesn't say which download is "the refused one".** Read.

- The newest download may have failed a different check, or be a check-only run with no result recorded.
- **Effect:** the owner could be shown, and told to accept, numbers from the wrong download.
- **Smallest fix:** pick the newest download refused by the comparison that is newer than our copy. Test with a later check-only download present.

**9. The planned rule tests can't tell "which games lost results" from "how many".** Read.

- In every test example the games with results are the first N. Code that only subtracts totals would pass, even when some games lose results while others gain them.
- **Smallest fix:** add a case with the same total, but over 5% of the old results gone. It must be refused.

**10. Smaller gaps.** Read.

- No task writes the plain summary for stakeholders, which `CLAUDE.md` requires under "Done means".
- Nothing covers step 3 typed again, or "Give up", while a load is still running. "Where am I?" should also say whether a load is running.
- The download guide should say that Uptime Kuma (the outside watcher) stays "down" after an accept, until the next nightly run.

#### CRITERIA

Nothing is built, so none is proved yet.

| Criterion                                  | Planned test                 | Good enough?                                            | How the owner can check later       |
| ------------------------------------------ | ---------------------------- | ------------------------------------------------------- | ----------------------------------- |
| 1 Check says WHOLE or BAD                  | Automated, 6 kinds           | Yes. The stale-copy gap (finding 4) sits just before it | Read the test results               |
| 2 Bad backup stops early                   | By hand                      | Fix finding 4                                           | Saved trial record                  |
| 3 Good backup, give up, swap back          | By hand and partly automated | Fix findings 1, 3, 4                                    | Trial record and screenshot         |
| 4 Failed swap keeps the live name          | Automated and by hand        | Fix finding 5                                           | Trial record                        |
| 5 Restore test fails on a cut backup       | Automated                    | Yes                                                     | Test result                         |
| 6 12 games don't replace 380               | Automated, real checks       | Yes                                                     | Test result                         |
| 7, 8 Missing game, 361 and 360             | Automated                    | Yes                                                     | Test result                         |
| 9 Results vanish                           | Automated                    | Add the case in finding 9                               | Test result                         |
| 10 Empty answer                            | Automated                    | Yes                                                     | Test result                         |
| 11 Messages                                | Automated                    | Fix finding 6                                           | Read the message texts in the tests |
| 12 Button and panel                        | Browser test                 | Fix finding 7                                           | Screenshots                         |
| 13 Accept command                          | Automated                    | Yes. Finding 8 is about the step before it              | Test result                         |
| 14 Newest and fullest kept                 | Automated                    | Yes                                                     | Test result                         |
| 15 First download, rebuild, lost data file | Automated                    | Yes                                                     | Test result                         |
| 16 Rule and tables agree                   | Automated                    | Yes                                                     | Test result                         |

#### NOT CHECKED, and what I couldn't judge

- The real `sudo` asking for a password, Postgres 17, the Pi, stopping and starting the real services, and a full restore from start to finish.
- A load that carries on after the phone connection drops. The hand trial covers it and should be kept.
- None of Part B's code exists, so I judged its rules by reading only. I did not run the existing test suite.
- Whether 5% is the right limit, and whether the supplier renumbers or drops games in leagues other than the Premier League.

I changed nothing in the repository. My throwaway databases are deleted. I started the local Postgres, which was down, and left it running because other reviewers share the machine.

### Security review of the plan "No lost data"

**Verdict: APPROVE WITH CONDITIONS.** Settle findings 1 to 3 in the plan before Task A2 starts. Findings 4 to 8 are small and can be mended while building. Part B (the download rule) is sound from a security point of view.

"Tried" means I ran it on throwaway databases with Postgres 16. "Read" means it comes from the plan, the design or the code.

#### Findings

##### 1. The restore runs the backup's contents with the highest database rights (serious)

**What is wrong.** A backup is a list of commands, not only data. Step 3 runs them as the database's administrator. Today's steps and the twice-monthly restore test run them as the site's own, limited user. Step 4's line that moves the publish number also runs as the administrator, inside the restored database. The plan doesn't say who runs step 5's counts.

**How I know.**

- Tried: using only the site's own database rights, I planted a harmless marker in a made-up database and backed it up. Step 2 said `WHOLE` and step 3 said `LOADED`. The marker had run as the administrator, and had started a program on the machine as the `postgres` system user.
- Tried: step 4's publish-number line also ran a planted function as the administrator.

**What it would cause.** Someone who once got into the site's database could leave something in it that waits for a restore. It would then reach every database on that server and could start programs there. A break-in is also a likely reason to restore. The guide keeps the `sudo` password so that a fault in the site can't take over the whole Pi, and this step would go round that.

**Smallest fix.** Use the administrator only to create, rename and delete databases. Do everything that touches the contents (the load, the publish number, the counts) as the site's user. The reason for the administrator was that the saved password names only the live database. Django's own `dbshell` command avoids that, because it takes the password from the settings:

```bash
gunzip -c ~/restore/backup.sql.gz | DB_NAME="restored_…" … manage.py dbshell -- -X -q -o /dev/null -v ON_ERROR_STOP=1 --single-transaction
```

Tried: it said `LOADED`, every table belonged to the site's user, the update to the running version worked, and the marker stayed harmless. The publish-number line worked this way too. I didn't try it with a dropped connection. Add a test that no command with `sudo -u postgres` opens the restored database.

**This needs the owner's yes,** because the approved design says "as the database's administrator".

##### 2. A restore brings back old passwords and old sign-ins, and the guide doesn't say so (serious)

**What is wrong.** Passwords and signed-in browsers are both stored in the database. The design says that a restore costs "accounts, settings and the history of runs". It doesn't say that an old password works again.

**How I know.** Tried: I signed in, made a backup, changed the password and signed every browser out. After the restore, the old browser was let into the staff-only status page again. The old password worked, and the new one didn't.

**What it would cause.** If the owner changed the password because somebody knew it, a restore would quietly let that person back in.

**Smallest fix.** Before the swap, while the restored database isn't live:

- Empty its table of signed-in browsers (`django_session`), always, as the site's user.
- Say in the guide: "Your password is the one from the day of the backup. If you have changed it since, change it again now", with the command pointed at `restored_…`.
- In step 5, compare who the accounts are, not only how many.

Add the sign-out to Task A2's tests.

##### 3. One guide that deletes the live database is missing from the plan (medium)

**What is wrong.** `docs/runbooks/archive/mariadb-to-postgres.md` also tells the reader to delete the live database by name. Task A2 scans every guide under `docs/`, but its file list leaves this one out.

**How I know.** Read, and found with the plan's own search.

**What it would cause.** The new test would fail. The builder might then exempt the folder, which leaves the dangerous step in place and weakens the test.

**Smallest fix.** Add the file to Task A2. Replace the deletion there with a link to the new restore section. Don't exempt the archive.

##### 4. Giving up leaves a copy of personal data behind (medium)

**What is wrong.** Step 0 copies the backup to `~/restore`. Only step 10 deletes it. The "give up before the swap" block doesn't, and Task A3 offers the owner a rehearsal that ends with that block. After swapping back in step 9, the rejected database is called `restored_…` again, and step 10 deletes only `before_restore_…`.

**How I know.** Read. The database holds the owner's e-mail address and password in scrambled form. It also records failed sign-ins, with visitors' internet addresses.

**What it would cause.** Forgotten copies of personal data, with no reminder.

**Smallest fix.** Delete `~/restore` at the end of the give-up block. Give step 9 its own ending that removes the `restored_…` database and the folder. Let "Where am I?" also say whether `~/restore` exists.

##### 5. A failed load can show the owner's scrambled password on the screen (low)

**What is wrong.** When a load breaks inside a row, Postgres prints that row in the log, and the guide shows the log. The guide's "stop" advice is to send Claude a screenshot.

**How I know.** Tried with a backup cut inside the owner's row: the message included the scrambled password. Step 2 would normally catch such a file first.

**Smallest fix.** Add `-v VERBOSITY=terse` to the load. Tried: the error still shows, without the row. Also repeat the guide's "cut out anything personal" beside this step.

##### 6. A long error from the file store can push the advice out of the message (low)

**What is wrong.** Task B2 passes the full error text into "Our copy couldn't be read (…)". Other checks cut their text at 500 characters. The plan sets no limit here.

**How I know.** Tried: when something other than the file store answers, its whole page becomes the error text. With a page of about 6,000 characters, today's shortening cut away everything after the first line, the link to the guide included. No key appeared in the error text.

**Smallest fix.** Use one line, cut to about 200 characters. Add a test with a very long error that the link still arrives.

##### 7. The stand-in for `sudo` in the tests lets too much through (low)

**What is wrong.** Task A2's stand-in drops the user name and runs whatever follows. The give-up block, which a test runs, also starts the real services.

**How I know.** Read.

**What it would cause.** On a machine that has those services, a test could touch them.

**Smallest fix.** Let the stand-in run only the database tools, note any `systemctl` call without running it, and fail on anything else.

##### 8. Small losses can add up (low, a product decision)

**What is wrong.** Each download is compared with the copy in use, not with the fullest one. Losses just under the limit pass every time: 380 games, then 361, then 343.

**How I know.** Read, and worked out from the rule. A missing game that had a result is always refused, so this only concerns unplayed games and withdrawn results. The fullest copy is kept, so nothing is lost for good.

**Smallest fix.** Name this limit in ADR-0033. Comparing with the fullest copy as well would close it, but that changes the approved design.

#### What I checked and found in order

- **Permissions.** Starting a refresh, its status and the activity panel are all refused by the server to anyone who isn't staff. Accepting a smaller download is possible only by command on the server.
- **The public page.** It shows a check's fixed name and never the detail. The plan tests that this stays so.
- **Text on the page.** The pop-up notice and the panel show text as text. The plan tests this with a hostile league name.
- **When things go wrong.** An unreadable copy leads to a refusal, and a copy that can't be counted is kept. Both are the safe way round.
- **The settings.** A database name given on the command line wins over the one in the settings file, so step 4 updates the restored database, not the live one.
- **Costs and packages.** No new package or paid service, and no extra automatic requests to the supplier.

#### Needs a human

- The owner: the change to the approved design in finding 1.
- Somebody qualified in data protection: how long spare databases and copied backups may be kept, as they hold visitors' internet addresses.

#### Not checked

- Postgres 17, which the Pi has, the Pi itself and the live site.
- Whether the Pi's database tools have the latest security fixes. That matters for finding 1.
- The full ten steps from start to end, the swap, and a load whose connection drops.
- Known faults in installed packages. The plan adds none, so I didn't run the audit.
- Part B's behaviour, because nothing is built yet.

### Architecture review

**VERDICT: APPROVE WITH CONDITIONS**

The plan fits how the project already works, and every one of the 16 criteria has a task. Findings 1 to 4 need a change to the plan's text before building starts. The rest can be settled in the task named. None of them needs a new design.

"Tried" means that I ran it here on private copies, with Postgres 16. "Read" means that it comes from the code or the documents. File paths start at the project's top folder.

#### Findings, most important first

**1. The block that loads the backup breaks when it is pasted (Task A2, step 3 of the guide).** Tried in a real terminal, as a user whose `sudo` (the command that runs things as administrator) asks for a password.

- **What is wrong:** the block ends in `&`, which means "run in the background". That covers the whole line, so `sudo -v`, which asks for the password, runs in the background too.
- **If `sudo` needs the password:** the load stops and waits. The password that you type goes to the command line instead. It shows on the screen, and the computer answers "command not found". It would probably also be saved in the list of typed commands. This happens when the block is pasted after a new sign-in, which is the dropped phone connection that the guide is written for.
- **If `sudo` remembers the password:** the load works, but the last line fails at once with "cannot open load.log: No such file or directory". That happened in 6 of 6 tries, because the block deletes the file and then looks for it too early. The owner sees an error while the load is in fact running.
- **What does work:** the load went on and finished after I cut the connection in the middle.
- **Smallest fix:** `sudo -v && { nohup bash -c "…" > ~/restore/load.log 2>&1 & sleep 1; tail -f ~/restore/load.log; }`. I tried this with a password. It asked properly, the log opened and the load finished. I didn't try cutting the connection with this form.
- **Also:** Task A3 should say that the trial user's `sudo` must ask for a password. With a passwordless one, the worst half of this fault never shows.

**2. The short list for "After losing the Pi" stops twice (Task A2, step 3).** Tried.

- **The rename fails.** The plan says that there is no live database then, so one rename is enough. But the same guide's "Install Postgres" part creates an empty database with the live name. The answer is "database already exists".
- **`make publish-marts` fails.** It needs the football data file, which was lost with the Pi. It stops with "Table with name stg_fixtures does not exist". The football tables from the backup stay in place, so nothing is lost.
- **What it would cause:** the owner gets stuck twice, on the worst day, with errors that the guide doesn't explain.
- **Smallest fix:** in that list, use the normal swap of step 7, which moves the empty database aside. Use `make rebuild-football` in place of `make publish-marts`, after the file store has been copied back. Try this list in A3 too, which doesn't mention it today.

**3. After the football data file is lost, a refused league can vanish from the site (Tasks B2 and B5).** The effect of a lost data file was tried on today's code. How the new rule would behave was read.

- **How:** the site shows whatever is in the data file at the end of a run. I removed the file, loaded one other league and published. A site with 762 games then had only that league's 10.
- **What it would cause:** B2 has a test for this case, "12 games still refused". If another league loads in the same run, the refused league leaves the site, while the message says "The site still shows ours". Past seasons vanish as well. That already happens today, until somebody runs `make rebuild-football`.
- **Smallest fix:** make B2's test also check that the refused league is still on the site. To pass it, load our stored copy, by the route that rebuilding already uses, when the data file has none for that season. If the owner prefers less work, change the message for this case and tell them to run `make rebuild-football`. Write the past seasons down as a known limit.

**4. "Is updating again" will be sent when it isn't true (Task B5).** Read.

- **How:** the plan says that a rebuild "changes nothing", because it uses an old download. That holds between two refused nights, which is the only case tested. Take a good night, a refused night, then a good night. A rebuild weeks later uses that last good download again. By the plan's rule there is a refused night just before it, so the message goes out again, after every rebuild.
- **Two related cases:** a past season that was accepted by hand would get the same words, although past seasons aren't updated. And the message has no rule for a night when publishing failed.
- **Smallest fix:** send it only after a real download of a current season, and only if the publish worked. Add a test for a rebuild after the trouble is over. Give a past season other words, such as "was updated".

**5. The new guide tests will disturb each other (Task A2, step 1).** Read.

- **How:** the project runs tests side by side (`--dist=loadgroup` in `pyproject.toml`). Every new test uses the same database name, `zz_restore_guide`, and several rename or delete it.
- **What it would cause:** tests that fail at random. They would block merges, and self-deploys wait for green checks.
- **Smallest fix:** give each test its own name with a random ending, as `pg_conninfo` in `tests/conftest.py` does.

**6. The reason for "Results have gone" can make no sense (Task B1).** Read.

- **How:** the rule counts which results were lost, but the sentence gives totals. If 10 of our 100 results vanish and 12 new ones arrive, the message says "The new download has 102 games with a result, and ours has 100", as a reason to refuse.
- **What it would cause:** the owner can't tell what is wrong or what to do.
- **Smallest fix:** say what was lost: "10 games that had a result no longer have one." Add this case to the test of the sentences.

**7. The nightly tidy-up will read about 100 old downloads every night for nothing (Task B3).** Read, not timed.

- **How:** step 3 counts the games of every accepted copy older than 90 days. Most finished seasons have only one, which is always kept. Those copies have no stored count of results and are never rewritten, so each would be opened again every night. This starts around March 2027.
- **What it would cause:** a slower nightly update, which is already close to the 90 seconds that the guide calls good. It grows with each league and season added.
- **Smallest fix:** count only when a season has at least two accepted copies. Add that case to `test_only_copies_that_might_go_are_counted`.

**8. The test for "no guide deletes the live database" will fail on a file that the plan doesn't list (Task A2).** Read.

- **How:** `docs/runbooks/archive/mariadb-to-postgres.md` still has the command that deletes the database. The plan document itself also contains the words that the test looks for.
- **Smallest fix:** add the runbook to the task's files. Mend that step or mark it clearly as history. Let the test look only inside the grey command boxes.

#### Answers to the standard questions

- **Does it cover every criterion?** Yes, on paper. Criterion 11 is weakened by finding 4, and 15 by finding 3.
- **Does it fit the project?** Yes. A refusal takes the same path as any other failed check, in the one function that every download uses. The second definition of "a game with a result" matches today's football tables, and the planned test holds the two together.
- **Is there a simpler way?** Not one that I would swap in. `make compare-download` is extra, but without it the owner would have to judge a refusal blind.
- **When outside services fail:** if the supplier is down, nothing changes from today. If the file store can't be read, the download is refused and the site keeps its data, which is the safe side. A failed Telegram message doesn't stop a run.
- **With ten times the data:** finding the copy in use gets faster than today. Finding 7 is the exception.
- **Can each task be built and undone on its own?** Yes, and two pull requests is right. Setting the retention to 3650 days before a revert is needed, and it is in the plan.

#### Assumptions that held

- The commands can use another database name without changing `.env` (read).
- The accept numbers reach the work when it runs through Dagster, the tool that runs the nightly update, because it all happens in one process (read).
- The line that moves the publish number up works (tried).
- The self-deploy script doesn't touch the database while the pause is on (read).
- The public page will count a refusal as "blocked" without other changes (read).

#### What I checked

I read the design, the plan, the project map, the project rules and the deployment guide's parts on installing, backups, self-deploying and operations. I also read the pipeline guide's main parts, and the code for downloads, storage, tidy-up, loading, publishing, backups, the restore test, Dagster, the status panel and the public page. My trial databases are deleted, and nothing in the repository changed.

#### What I couldn't judge

- **The Pi:** its Postgres 17, its speed and its real `sudo` rules. Something there, such as a monitoring tool, may keep a connection open and make the swap refuse. The guide does show how to see what it is.
- **The supplier:** whether it ever drops or renumbers finished games in leagues other than the Premier League. If it does, good downloads will be refused. The design accepts this risk.
- **The 5% limit:** it is a guess, as the design says.
- **Not run:** the full test suite, the browser tests and the test against a real file store. No new code exists yet to test.

### Platform review

**VERDICT: PASS WITH CONDITIONS** (approve with conditions)

Both parts can go live on their own and can be undone. Neither changes the structure of the database, and neither needs a new setting, key, service or cost. The restore's main idea held up in my trials. But one grey box in the guide fails as written, and the planned tests can't notice it. Settle findings 1 to 5 in the plan before the build. The rest can be settled during it.

"Tried" means I ran it on throwaway databases (Postgres 16, now deleted). "Read" means it comes from the code or the documents. I changed nothing in the repository.

#### FINDINGS, worst first

##### 1. Step 3, the load, shows an error while it is working, and can ask for your password in the wrong place

**Where:** Task A2, the commands table, step 3.

**Tried, by pasting the box into a terminal:**

- **6 times out of 6 the screen said "No such file or directory" and "no files remaining".** The load was running all the time, and finished with `LOADED` in its log.
- **Pasting it again, as anybody would, made it worse.** The log ended in `LOAD FAILED`, although the first load had put every row in place.
- **If `sudo` wants a password, the load never starts.** (`sudo` runs a command as the administrator.) The real `sudo` asked its question and was then stopped. With a stand-in for the question, what I typed next was shown on the screen and treated as a command. The terminal probably keeps it in its history too.

**Why:** the `&` at the end sends the whole line into the background, including `sudo -v`, which asks for the password. The log file doesn't exist yet when the next line looks for it.

**What it would cause:** you believe that a good restore has failed, or your password ends up on the screen. The live database is not harmed.

**Smallest fix:** put `sudo -v` in a grey box of its own, before this one. Then use this box, which worked 6 times out of 6:

```bash
: > ~/restore/load.log
nohup bash -c "…the same command…" >> ~/restore/load.log 2>&1 &
tail -f ~/restore/load.log
```

##### 2. In steps 6 and 8, a password question swallows the next line

**Where:** Task A2, steps 6 and 8, if each step's commands share one box, and Task A3, step 1.

**Tried with the real `sudo`:** I pasted three lines, with a `sudo` line in the middle. The third line never ran. It was taken as a wrong password: "Sorry, try again". <!-- pragma: allowlist secret -->

`sudo` normally forgets the password after 15 minutes, and after every new sign-in. A long load or a dropped connection brings that about.

**What it would cause:** in step 8, `make publish-marts` would be the lost line. The site would then show football results as old as the backup.

**Smallest fix:**

- Every box with `sudo` in it has that line last, or comes after a box with only `sudo -v`.
- Task A3 says "a non-root user with `sudo`". Add: "whose `sudo` asks for a password". Tell the tester to paste whole boxes, and to repeat steps 3, 6 and 8 after `sudo -k`, which makes it forget the password. The automated tests use a stand-in for `sudo` and no real terminal, so only this trial can catch such faults.

##### 3. The guide's automated tests would clash with each other, and one can't run here

**Where:** Task A2, step 1.

- **One fixed database name.** The project runs its tests side by side, and the plan gives them all `zz_restore_guide`. Tried: with two runs at once on one name, 6 of 12 set-ups failed. Such tests fail now and then for no reason. A failed check on GitHub blocks the merge, and stops the Pi from releasing.
- **The "create database" line fails on this machine.** Tried: `invalid locale name: "en_US.UTF-8"`. The plan doesn't mark this line as tried. A builder might skip the test to get past it.
- **Step 3 ends in `tail -f`, which never stops by itself.** A test that runs the whole box would hang.

**Smallest fix:**

- Give each test a random name, as `pg_conninfo` in `tests/conftest.py` already does.
- Let the guide's line copy the owner and language settings from the live database. I tried a one-line version, and it worked. It also suits a server whose settings differ from the guide's.
- Leave the `tail` line out of the test run.
- Make this test file fail, not skip, on GitHub if the Postgres tools are missing.

##### 4. The one step that can't be undone isn't marked

**Where:** Task A2, step 10. Read.

Deleting `before_restore_…` destroys the only copy of everything added between the backup and the restore. The plan puts it in the same row as taking off the pause, with only "when happy" to guide you.

**Smallest fix:** give it a heading and a box of its own, and say in bold: **"Point of no return. After this you can't swap back."** Allow it only when all of these are true:

- the football page shows its table
- you can sign in
- one football update has finished well since the restore
- `make backup-db` has just saved a new copy

##### 5. The second release has no clear signal for going back, and its way back would vanish

**Where:** Task B8, step 2. Read.

- The plan says what a good first run looks like, but not which result means "go back". The project's release template asks for that.
- The way back is written in a file that the revert itself removes. Earlier releases also put the steps in the pull request's description, for this reason.

**Smallest fix:** write this into the deployment plan, and put the way back in the pull request's description:

| After pressing Refresh in the daytime                                                          | Do this                                      |
| ---------------------------------------------------------------------------------------------- | -------------------------------------------- |
| Every league updated                                                                           | Nothing. It is healthy                       |
| One league refused                                                                             | Don't go back. Follow the "look first" steps |
| Every league refused, or "Our copy couldn't be read" for two or more, or the page doesn't open | Go back                                      |

Also give the exact line to type for the setting, and say to write down the old value first. Add that the clean-up only runs at the end of a football update. So if you forget the setting, you can still set it before the next update.

##### 6. The rehearsal of the way back can pass without proving anything

**Where:** Task B8, step 3.

It expects the old clean-up to "list nothing" with the new setting. **Tried:** an empty store also gives 0, with or without the setting. With a full copy 100 days old and a smaller one 3 days old, the old code would delete 1 without the setting, and 0 with it.

**Smallest fix:** run it twice on a store with those two copies. It must say 1 first, then 0. This needs a file store, and Docker, the tool that runs the project's trial store, isn't running on this machine. If it can't be done, leave the rehearsal line blank and say so.

##### 7. An archived guide still deletes the live database

**Where:** `docs/runbooks/archive/mariadb-to-postgres.md`, line 205. Read.

It holds the old "delete, then create" commands, with the guide's own database name. The main guide still links to this page. The plan's new test covers every guide, so it would fail on this one. But the file isn't in Task A2's list, so a builder might exempt the archive instead.

**Smallest fix:** add the file to Task A2, and remove its rollback commands. Keep its last section, which still applies.

##### 8. "After losing the Pi" gets stuck at the rename

**Where:** Task A2, step 3. Read, and the refusal itself was tried.

The short list ends by renaming `restored_…` to the live name. But somebody who has just set up a new Pi with the guide already has an empty database with that name, so Postgres refuses. The list also doesn't say that the site's database user must exist before the load.

**Smallest fix:** say "set up the new Pi with the guide first, then follow steps 2 to 8 as they stand". The empty database then simply becomes the spare one.

##### 9. Smaller points

- **Start only what was running (read).** Steps 6 and 8 and "give up" name the site, the worker and Dagster. On a server without Dagster, that prints an error. Have step 6 note which ones say `active`, and start only those.
- **"Not between 23:30 and 05:00" says when not to begin, not when to be done.** Add "begin before 21:00". That hour is my guess, as nobody has timed a load on the Pi.
- **The clean-up would do needless reading at every update (read).** It would count every finished season's only copy again each time. That is about 93 seasons, or roughly 33 MB, going by the sizes in the earlier review. Fix: if a season has only one accepted copy, keep it without counting.
- **Part B work could be lost (read).** The plan forbids pushing it until the first pull request is merged, so until then it exists only on this machine. Start Part B after the merge, or push it to a second branch.

#### What held up when I tried it

- The backup check said `WHOLE` for a good file, 15 times out of 15. It said `BAD` for one that was cut, damaged, half there, empty or missing.
- The swap and the swap back worked. Each, typed twice, changed nothing the second time.
- With somebody connected to either database, the swap refused, and both names stayed as they were.
- Without the database's name set, the swap command stopped with the plan's own message.
- The load went on after the connection dropped.
- The line that moves the publish number up worked.

**How you'd know it is broken before a user tells you:** a fault in the new download rule leaves the last good data on the site, sends a Telegram message, and turns Uptime Kuma red if you use it for the nightly update. That is the safe way to fail.

#### THE WAY BACK

**The restore guide:** press Revert on its pull request, but mend the guide instead if you can, because a revert brings back the steps that delete the live database first.

**The download rule:** first set the Pi to keep downloads for 3,650 days, then press Revert. No data is lost, and the old version is live within about 15 to 35 minutes in the daytime, plus the Pi's own time.

Neither way back has been rehearsed.

#### NOT CHECKED

- **Anything on the Pi,** including how long a load takes there, its free space, and whether its `sudo` asks for a password.
- **Postgres 17,** and the older `sudo` that probably comes with the Pi's system. I had Postgres 16 and `sudo` 1.9.15.
- **Restore steps 4 (the database update), 5, 6 and 8** with the real site and real services. I only read those.
- **Pasting from a real phone app.** I used a simulated terminal.
- **The clean-up against a real file store.** I used the project's in-memory stand-in.
- **The rule's limits, the messages and the screens** in Part B. I read them only for how they affect a release.
- **The project's full test suite.** Nothing has been built yet, so I didn't run it.

#### Files this report refers to

- `/home/user/beara_bones/docs/superpowers/plans/2026-12-29-no-lost-data.md`
- `/home/user/beara_bones/docs/deployment.md`
- `/home/user/beara_bones/docs/runbooks/archive/mariadb-to-postgres.md`
- `/home/user/beara_bones/tests/conftest.py`
- `/home/user/beara_bones/football/retention.py`
