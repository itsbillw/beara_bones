# Trio review: no lost data

29 December 2026. The product advisor, UX expert and solution architect each reviewed the [design](../../superpowers/specs/2026-12-29-no-lost-data-design.md) as it stood at commit `44b5b3a`, without seeing each other's reports. The owner then answered the questions below, and the design was updated.

**The result:** all three support both fixes, and all three wanted changes first.

## The owner's decisions

The owner replied "Your picks and don't know for q8". The reasons are the ones given with each recommendation.

| #   | Question                                                                                            | Decision     | Reason                                                                                       |
| --- | --------------------------------------------------------------------------------------------------- | ------------ | -------------------------------------------------------------------------------------------- |
| 1   | Also refuse a download if over 5% of results vanish at once?                                        | Yes          | It would pass today. It narrows the "changed results" exclusion that the owner had agreed to |
| 2   | Must the accept command name the number of games?                                                   | Yes          | It downloads again, so without a number it accepts something that nobody has seen            |
| 3   | Leave out putting an earlier download back?                                                         | Yes          | The full copy is still kept, and downloading again does the same job in most cases           |
| 4   | Keep written restore steps, with the site up while the backup loads?                                | Yes          | A fault shows before anything stops, and there is no new command to look after               |
| 5   | Make two pull requests, with the restore guide first?                                               | Yes          | Undoing one doesn't undo the other                                                           |
| 6   | Make the message say what to do, which night it is and when it's over, and mend the Refresh button? | Yes          | The owner has to know what happened, and what to do, from a phone                            |
| 7   | Run one command on the Pi, without holding up the build?                                            | Yes          | It shows whether the supplier drops finished games                                           |
| 8   | Is the off-site backup switched on, and has its restore test ever passed?                           | Doesn't know | To be looked up on the Pi. It is a separate job                                              |

**Overruled:** the UX expert wanted a command that puts the fullest copy back, as the only undo for accepting by mistake, and a small command for loading a backup. The product advisor wanted a shorter restore, with the site down during the load.

## Checked after the reviews

- **No season is short today.** The games of every season were counted on the live site. The League of Ireland has none before 2019, and our records already said that it starts there.
- **The backup check was worded wrongly.** Confirmed: more lines follow "dump complete" in a good backup.
- **The supplier hasn't dropped a Premier League game.** The owner ran the one command on the Pi: 17 seasons, all identical to the site.
- **The off-site backup isn't set up.** The owner looked on the Pi: it has no timer for it or for the restore test, and no record that either ever ran.
- **The Refresh button forgets a refusal.** Confirmed in `beara_bones/data/pipeline_status.py`: the result is only worked out while a run is going on.

## What happened to each finding

"Added" means the design now covers it. "My call" marks details that weren't in the summary the owner answered, so they need the owner's eye.

| Finding                                                                       | Result                                                                                           |
| ----------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------ |
| Product 1, Architect 2: two pull requests, and a safer way to undo            | Decided by the owner. The undo steps now begin with the clean-up setting                         |
| Product 2, Architect 1: vanished results pass                                 | Decided by the owner. At least three results must go, so that one correction passes. My call     |
| Product 3, UX 8, Architect 10: a lost Pi has no live database                 | Added                                                                                            |
| Product 4, UX 1: what to do after a bad backup                                | Added: take the next older one                                                                   |
| Product 5, UX 11: rebuild the football tables after a restore                 | Added, before looking at the pages                                                               |
| Product 6: three claims were too strong                                       | Corrected                                                                                        |
| Product, Architect 8: the look at old downloads says little                   | Replaced by the one command. The build doesn't wait                                              |
| UX 1, Architect 10: the check rejects good backups                            | Corrected                                                                                        |
| UX 2, Architect 3: steps can't put an earlier copy back                       | Left out by the owner                                                                            |
| UX 3 and 6: the message, later nights and the end                             | Decided by the owner                                                                             |
| UX 4: the site hides a refusal                                                | Decided by the owner for the Refresh button. The panel and "How it works" are in the design too  |
| UX 5, Architect 7: accepting something unseen, or the wrong league            | Decided by the owner. If results have gone, their number must be named too. My call              |
| UX 7: an empty answer has no way out                                          | Added: words of its own, and "ask Claude" after three nights                                     |
| UX 8, Architect 10: when to restore, which backup, and keeping it safe        | Added                                                                                            |
| UX 9, Architect 5: passwords, rights and dropped connections                  | Added: the database's administrator loads and swaps, and the load survives a dropped connection  |
| UX 10, Architect 4: the swap can stop halfway                                 | Added: all or nothing, safer names, "where am I", and giving up                                  |
| UX 10, Architect 6: starting the wrong timer                                  | Added: the timers are left alone                                                                 |
| Architect 4: update the new database before the swap                          | Added                                                                                            |
| UX 12: the restore test passes a cut-short backup                             | Added. My call                                                                                   |
| UX 13, Architect 10: old instructions elsewhere                               | Added to the builder's list                                                                      |
| Architect 9: the copy to compare with is empty, damaged or gone               | Empty and damaged: added. Gone: listed under "What it doesn't do". My call                       |
| Architect 11: slow after 90 nights, and Uptime Kuma                           | Added                                                                                            |
| Architect, decision 6: keep all downloads for ten years until the fix is live | Not taken up, and not put to the owner. The nightly update can't delete a good copy before March |

## The reports

Word for word, except that one phrase about where the project is installed is left out of the UX report, because this repo is public. It is marked. Their headings are one level lower here.

### Product review: "No lost data"

File paths are relative to the project folder. I read the code and documents and ran nothing: no tests, no commands, nothing on the Pi or the live site.

#### POSITION: SUPPORT WITH CHANGES

Both faults are real in the code. Part 1 (the download) is worth building, at nearly the size proposed. Part 2 (the restore) is worth fixing, but it is bigger than what it protects, and it misses the likeliest reason to need it.

**Why Part 1 is sound.** `docs/STAKEHOLDERS.md` lists a public promise: if a check on the football data fails, visitors keep seeing the last good data. No check today notices a short answer, so the promise has a hole. Refusing the download closes it, and uses the path that failed checks already take.

#### STRONGEST ARGUMENT AGAINST

Nobody has seen either fault happen: the evidence is made-up data. A lost season can probably be downloaded again with one request, and most of the database can be rebuilt from the file store. The larger risk in the project's own map is one disk holding everything, with an off-site backup that may never have run, and this design leaves that alone.

#### WHAT I WOULD CHANGE, most important first

**1. Make it two pull requests.** The parts share no code. The undo plan is "revert the pull request". If Part 1 refuses good downloads and is reverted, the old restore steps, which delete the live database first, come back with it.

**2. Close a gap in the refusal rule.** The rule asks whether a finished game is still _in_ the download, not whether it still has its _result_.

- An answer with all 380 games and no scores would pass. From reading them, the existing checks would let it through too.
- The backstop wouldn't help. It keeps the newest copy with the most games, which would be the broken one. The good copy could go after 90 days.
- The person agreed to leave out "changed results" because the supplier may be correcting a mistake. That fits a few games, not hundreds.
- Suggested rule: also refuse if over 5% fewer games have a result.

**3. Cover the lost Pi.** "Restoring from off-site" in `docs/deployment.md` sends the reader to these same restore steps. After a disk failure there is no live database to compare or swap. The steps need a line for that case.

**4. Say what to do when the backup is bad.** The new steps stop, and then say nothing. The answer is: try the next older backup. If none works, start with an empty database, make the sign-in again, enter the leagues and seasons, and rebuild the football from the file store.

**5. Add a publish after a restore.** Step 7 brings the database "up to the running version", but database updates don't touch the football tables (`docs/deployment.md`, "Marts and publishing"). They would stay as old as the backup until the next update, and might not fit the running code. `make publish-marts` rebuilds them from the data file on the Pi. So the design's warning about what a restore costs is too gloomy for football data.

**6. Correct three claims.**

- **"Lose data for good"** is too strong for football. It needs a full copy over 90 days old, a short answer that is accepted, and a supplier who no longer has the season. The store of downloads seems to date from about 19 December 2026. If so, nightly copies can't reach 90 days before about 19 March 2027. Older imported copies might; I couldn't see their dates.
- **"One Telegram message comes"** is not the whole story. A refused league makes the whole nightly run count as failed, so Uptime Kuma, if set up, also shows it as down every night until somebody acts. During that time it can't show a second problem.
- **"Half a backup" in a sound file** isn't something the project's own backup command should produce. It only keeps a file if the database tool finished without an error (`beara_bones/home/backup.py`). Keep the check, as it is cheap, but call it a precaution.

#### ASSUMPTIONS

The first three are the riskiest.

| Assumption                                            | Evidence                                                                                                                                                                                                                                                                                  | Risk if wrong                                                                                          | Cheapest test                                                                                                                                   |
| ----------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------- |
| The supplier never drops or renumbers a finished game | None in the project. I found nothing official from this supplier. Another one, [SportsDataIO](https://sportsdata.io/help/faq), gives some rescheduled games a new number (from a search summary; I didn't open the page). That affects unplayed games, which this rule tolerates up to 5% | Good downloads are refused and a league stands still until somebody accepts                            | The design's look covers only about ten nights. Better: an existing command, below, downloads old seasons again and counts games that have gone |
| It hasn't happened already                            | None                                                                                                                                                                                                                                                                                      | The rule would protect a season that is already short                                                  | Free: the public "How this works" page lists the latest run of every league and season with its number of games. Look for odd totals            |
| The off-site backup runs and can be restored          | The project map found no sign of it                                                                                                                                                                                                                                                       | A dead disk loses everything, whatever this design does                                                | Ask the person. If it is on, run `make restore-test` once                                                                                       |
| 5% is a sensible limit                                | A guess, as the design says                                                                                                                                                                                                                                                               | Small. For finished seasons the "missing result" rule decides. 5% matters only for games still to come | The same look                                                                                                                                   |
| The person can follow the restore steps under stress  | Never tried on the Pi                                                                                                                                                                                                                                                                     | A long outage                                                                                          | One rehearsal by the person, not only by Claude                                                                                                 |

**The better look,** on the Pi, from the project folder, not between 23:30 and 05:00:

```bash
cd beara_bones && uv run --no-dev python manage.py run_football_pipeline --league 39 --all-seasons --check-only
```

It makes about one request per season and changes nothing on the site. It does save the downloads, which are cleared after 90 days. In its answer, `removed=` is the number of games that we have and the new answer lacks. It can only show changes since our copy was downloaded.

#### ALTERNATIVES

| Option                                                                                                                                       | Gains                                                                | Gives up                                                                                     |
| -------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------- | -------------------------------------------------------------------------------------------- |
| **Build neither. Switch on and prove the off-site backup**                                                                                   | Covers a dead disk as well, the biggest risk. No new code            | A short season still reaches the site, and the unsafe steps stay                             |
| **Smallest for Part 1: raise the existing 90-day setting** (`FOOTBALL_RAW_RETENTION_DAYS`)                                                   | No code. Good copies stop being deleted                              | A short season still shows. Uses more disk; the size of a copy wasn't measured               |
| **Part 1 as designed, plus change 2** (my pick)                                                                                              | Keeps the public promise and tells the owner                         | Now and then a real drop has to be accepted by hand, on the Pi                               |
| **Short restore** (my pick): check the file, stop everything, rename the live database instead of deleting it, load, compare, publish, start | Nothing is deleted. Shorter to read on a phone                       | The site is down while the backup loads, and a loading fault shows only after it has stopped |
| **Restore as designed**                                                                                                                      | The site stays up during the load. Faults show before anything stops | Nine steps, for a database that now holds little that can't be rebuilt                       |

**Why the short restore is enough.** With the notes library gone, what can't be rebuilt is the sign-in, the league and season settings, and the history of runs. The football tables come from the file store.

**What could go without losing the outcome.** "Putting an earlier copy back" (marked _my call_) and check 11. Downloading the season again does the same job in most cases. The copy is still kept, so the steps can be written if they are ever needed. Doing it by hand means changing files in a store that is built never to be changed.

**What is missing.** The checks prove the build, not the result in use. Suggested signs:

- **It works:** no good download is refused in normal nights.
- **It fails:** a league is stuck because of a wrong refusal. Then loosen the rule.

Neither needs a waiting period before the next release.

#### STAKEHOLDERS

These are likely reactions. I haven't met anyone, and nobody was asked.

- **The owner** will likely welcome the refusal, because it keeps a public promise and is easy to explain. They will likely object to upkeep: a nightly message until they act, a command that needs the Pi, and a long restore guide. They may ask first: "Has this ever happened?" The honest answer is "not that we know".
- **Someone looking at the owner's work** will likely value the reasoning: a fault found, sized, and fixed no further than needed. Claiming "lost for good" when it isn't would weaken that.
- **Someone who wants to learn from it** may reuse the refusal rule. A short decision record serves them.
- **A football follower** will likely notice nothing, which is the aim. If a refusal is wrong, their league quietly stops updating.

`docs/STAKEHOLDERS.md` is thin here. It doesn't say how long an outage is acceptable, how much hands-on work is too much, or whether the owner can sign in to the Pi when away. All three affect Part 2.

#### WHAT WOULD CHANGE MY MIND

- **Towards RETHINK on Part 1:** the look shows that finished games do vanish or change number in normal use. The rule would then need another way to match games.
- **Towards more urgency:** the look finds a season that is already short.
- **Towards the full nine steps:** the database holds something that can't be rebuilt, or loading a backup on the Pi takes many minutes.
- **Towards doing the backup first:** the off-site backup turns out to be off. It then protects more than either part.

#### WHAT I CHECKED

- **Read:** the design, the stakeholder list, the project map, the pipeline guide, and the alerts, backup and operations parts of the deployment guide. Decision records 0002, 0003, 0004, 0015, 0023 and 0024. The code for downloading, storing, checking, clearing out, publishing, backing up and restore-testing.
- **Confirmed by reading:** the only size check is "more than nothing". Only the newest accepted copy is kept for ever. Other leagues go on when one fails. The restore steps delete the database first and don't stop Dagster. 361 of 380 is exactly 95%.
- **Not checked:** the trials that the design reports, anything on the Pi, whether the off-site backup or Uptime Kuma is set up, the supplier's allowance, the dates of imported copies, and older designs that exist only in git history.

#### DECISIONS FOR THE PERSON

1. Split this into two pull requests, so that undoing one doesn't undo the other? _I recommend yes._
2. Also refuse a download when over 5% fewer games have a result, even if the games are all listed? _I recommend yes. It narrows something you agreed to leave out._
3. Leave out the hand-made steps for putting an earlier copy back, and download the season again instead? _I recommend yes._
4. Restore guide: the short version with the site down during the load, or the nine steps? _I recommend the short one._
5. Is the off-site backup switched on, and has its restore test ever passed: yes, no, or don't know? _If it isn't a clear yes, I recommend doing that first._
6. Do the two looks before the build: the "How this works" page, then the one command above? _I recommend yes._

### UX review: no lost data (cut-short downloads and database restores)

**VERDICT: PASS WITH CONDITIONS**

Both choices are sound: refuse the short download, and restore beside the live database. But five things would leave the owner stuck or misled as the design stands. Findings 1 to 5 should be settled in the design before it is approved. If they reached the finished work unchanged, I would block it.

"Tried" means I ran it on a private copy with throwaway databases (Postgres 16; the Pi has 17). "Read" means I only read the code or the guide. The refusal rule doesn't exist yet, so I played a refusal by writing made-up run records.

#### The two journeys

| A refusal            | What the owner meets                                       | Finding |
| -------------------- | ---------------------------------------------------------- | ------- |
| First night          | A message at about midnight that doesn't say what to do    | 3       |
| Looking at the site  | It says "Last refreshed just now" and shows only successes | 4       |
| Later nights         | The same message every night, and nothing when it ends     | 6       |
| Accepting it         | A command that downloads again and accepts whatever comes  | 5       |
| Accepting by mistake | No working way back                                        | 2       |
| An empty answer      | A message each night that can never be accepted            | 7       |

| A restore                    | What the owner meets                                   | Finding |
| ---------------------------- | ------------------------------------------------------ | ------- |
| Deciding to restore          | Nothing says when to, or which backup to take          | 8       |
| Good backup                  | The check, followed word for word, calls it bad        | 1       |
| Loading it                   | A password question, or a dropped phone connection     | 9       |
| Giving up half-way           | Covered for step 3 only                                | 10      |
| After the swap               | Old results, perhaps missing parts, so it looks failed | 11      |
| Swapping back, then deleting | "The old one" now means a different database           | 10      |

#### FINDINGS, worst first

**1. The backup check rejects good backups (restore, step 2).** Tried.

- **What happens:** the design says a good file "ends with the line 'PostgreSQL database dump complete'". It doesn't. With current Postgres tools, more lines follow: `--`, an empty line, `\unrestrict` and a code, and another empty line. Somebody who looks at the last line would reject every good backup.
- **Who:** the owner, at every restore.
- **Smallest fix:** one command that does both checks and prints one word. It was right on a whole file, a cut file, half a backup in a sound file, a damaged file and a missing file:

```bash
bash -c "set -o pipefail; gunzip -c FILE | tail -n 8 | grep -q 'PostgreSQL database dump complete' && echo WHOLE || echo 'BAD: do not use this file'"
```

Then say what to do after `BAD`: take the next older one.

**2. "Putting an earlier copy back" can't be done with guide steps alone.** Read.

- **What happens:** the site always uses the newest accepted copy. No command sets one aside. By hand, the owner would have to delete the bad copy from the file store. That breaks the rule in ADR-0003 that only the clean-up deletes downloads, which the design says stays true.
- **Why it matters:** this is the only undo for accepting by mistake. A current season may mend itself with the next whole download. A past season never does, because nothing fetches it again. Also, new downloads are then compared with the short copy, so the protection for that season is gone.
- **Smallest fix:** one command that puts the fullest kept copy back, with no date to type. For example `make use-fullest LEAGUE=39 SEASON=2019`. The accept command should print it when it finishes. A command like this might also help with a known risk in the project map: "no command rejects the bad download".

**3. The message doesn't say what to do, and the example isn't what would arrive.** Tried with the real message code.

- **What happens:** as things stand, the owner would get something like this:

> Football pipeline failed (dagster): 1 of 5 league-seasons
> league=39 season=2019: football: fewer_games: League 39, season 2019: the new download has 12 games, …

- It says "failed" when the protection worked. It uses numbers for the league, and says them twice.
- The example is a 2019 season, which the nightly update never fetches. So "it comes again each night" is untrue for the design's own example.
- The code keeps only three lines for each league, so extra advice could be cut off without anybody noticing.
- **Smallest fix:** agree the words in the design, not "left to the builder". My proposal:

> Premier League 2026/27 was not updated. The other 6 leagues are fine.
> The new download has 12 games and ours has 380. 180 finished games are missing. The site still shows ours.
> Nothing to do tonight: it tries again tomorrow. Third night, or a club has really left the league? [full link to "When a download is refused"]

- For a past season, the last line should be: "It won't try again by itself. Fetch it again tomorrow."
- Don't put the accept command in the message. A ready command under a nagging message invites the owner to accept just to make it stop.
- Use a full web address. The release script already notes that Telegram can turn `deployment.md` into a link to a stranger's site.

**4. The site hides the refusal.** Tried.

- **The Refresh button:** I played a refresh with one refused league and five good ones. At the end the status went blank, no message appeared, and the page said "Last refreshed just now". This is an existing fault: the page forgets the result as soon as the run ends.
- **The activity panel:** it lists the last five runs, without reasons. The Premier League came first of six, so its refusal had already dropped off.
- **The admin:** it has no list of runs.
- **The public "How this works" page:** it showed "Blocked", the check's internal name and "12" fixtures, under the words "On schedule". The design doesn't mention this page. ADR-0016 says that a check's name must be fit for the public.
- **Who:** the owner each time. Visitors see an old table with nothing to say so.
- **Smallest fix:** show the result when a refresh ends, list refused leagues first with their reason, and call the check something like "fewer games than before".

**5. The accept command agrees to something that nobody has seen.** Read.

- **What happens:** it downloads again. The message may say 171 games, and tonight's answer may have 12. It would accept 12.
- `ACCEPT_FEWER=1` also reads as "accept one game fewer".
- `make pipeline` without a league means the Premier League, so a half-typed command could accept the wrong one.
- **Smallest fix:** `make pipeline LEAGUE=357 SEASON=2026 ACCEPT_GAMES=171`. It should refuse if fewer than 171 come, and refuse if the league or season isn't named.
- The guide needs a "look first" step that lists the missing games by club. One club missing everywhere suggests that it left. Games missing from every club suggests a cut-short answer.
- The end of the command should say what was replaced and how to undo it. The guide should add that Uptime Kuma stays red until the next nightly run, because only that run reports to it.

**6. Later nights: the alarm wears out, and silence misleads.** Read.

- **What happens:** the same words come every night, under the same headline as a real failure. Uptime Kuma stays red throughout, so it can't show a second problem. If the nightly run then stops altogether, Telegram goes quiet, and that looks like "solved".
- **Smallest fix:** add the count ("4th night") and one closing message: "Premier League 2026/27 is updating again." The file store alerts already come in such a pair.

**7. An empty answer has no way out.** Read.

- **What happens:** it is refused, and never accepted. If the supplier drops a league, the message comes every night for ever.
- **Smallest fix:** give it its own words, such as "The supplier sent nothing for this season. This can't be accepted. After three nights, show Claude", and say how to stop it.

**8. Nothing says when to restore, or which backup to choose.** Read.

- Without the notes library, the database holds little that exists only there: accounts, leagues, seasons and the run history. Football tables can be rebuilt from the downloads without a restore.
- **Smallest fix:** begin with "Do you need this?", and send football trouble to `make rebuild-football`.
- Explain how to choose: the newest backup from **before** the trouble. File names are in UTC, not Spain time.
- Copy the chosen file somewhere safe first. The Pi keeps ten, and each release and each night's off-site backup adds one and deletes the oldest. Somebody who stops and goes on days later could find it gone.
- After losing the Pi there is no live database to compare or swap. The off-site section sends people to these same steps, so they need a branch for that.

**9. Loading the backup asks for a password that the owner can't easily type.** Tried.

- **What happens:** the guide's password file names only the live database. Loading into a new name failed with "no password supplied"; typed normally, it would ask. On a phone, a dropped connection also stops the load.
- **Smallest fix:** let the password file cover any database name (a `*` worked). Run the load the way the guide runs releases, so that it survives a dropped connection and ends in one clear word. Check the free disk space first: a full disk could stop the live database too, so "nothing has changed" wouldn't be true.

**10. The swap needs exact names, one step and a way out at every point.** Tried.

- As two separate commands, with the second one failing, no database had the live name. As one all-or-nothing block, every failure left things as they were. The design should require the single block.
- When something was still connected, the swap stopped with "is being accessed by other users". The guide must say what to do then.
- **Names:** `beara_bones_old` is one cut-off paste away from deleting `beara_bones`. Put the difference first: `restored_beara_bones` and `before_restore_beara_bones`.
- After a swap back, the spare is the restored one. Step 9 needs a line for each case.
- Add a "Where am I?" command that lists the names, and one "Give up" block for before the swap and one for after it.
- "Start everything" must not start the simple nightly timer if Dagster does that job, or the update runs twice. If the work is done between 07:00 and 23:00, the timers needn't be stopped at all.
- Say that Uptime Kuma will complain while the site is stopped, and that this is expected.

**11. After the swap, the football page can look broken when all is well (step 7).** Tried.

- **What happens:** I restored a copy without two tables that a later release had added. The database update step (`migrate`) didn't bring them back, and the football page logged errors. `make publish-marts` mended it. Without that step the page also shows results as old as the backup. The owner could take this for a failure and swap back.
- **Smallest fix:** run `make publish-marts` before "look at the pages". Say what a restore really costs: accounts, settings and run history since the backup, not football results.

**12. The twice-monthly restore test can pass a cut-short backup.** Tried.

- I cut a backup at 97%. It passed the whole-file check, loaded, and passed the test's own check of tables, users and publishes. It had 5 of 42 database rules, and then gave a second account the same number as the first.
- This is unlikely, as the backup command refuses a failed copy. The fix is one line: look for "dump complete" there too.
- Comparing tables, users and leagues (step 4) wouldn't notice it either. Only the check in finding 1 does.

**13. Old instructions stay behind.** Read. The notes at the top of `beara_bones/home/backup.py` still give the old way to restore. The guide's examples use a folder that [phrase left out]. Begin with the block from "When the site is down", which finds the folder by itself.

#### What could be simpler

Reconsider "one command that does everything" in a smaller form: **one command for steps 2 to 4 only** (check, load beside, compare), and written steps for the swap. The reason given against a command was "more code to look after". But most of that code exists in the restore test: it unpacks, loads all-or-nothing, handles the password and checks the result. This removes the riskiest typing and most of finding 9.

#### WORKS WELL

Keep the live database until the owner is happy. Keep the last good data on the site. Refuse per league, so that the others go on. The design is honest about what wasn't tried.

#### TEST WITH REAL PEOPLE

1. Show the owner the message on a phone. Can they say what happened and what to do tonight, without help?
2. Give them a made-up refusal. Can they tell a real drop from a cut-short answer? This matters most.
3. Let them do one full restore from a phone on a spare machine, with one bad backup and one dropped connection.

#### NOT CHECKED

- Anything on the Pi: its folder, free space, how long a load takes, and whether the off-site backup is on.
- Real Telegram, Uptime Kuma, Dagster's own page and Postgres 17.
- A real refusal or a real download from the supplier.
- Whether the 5% limit is right, or how often the supplier drops a finished game. The design wants a look at that before the build, but gives no command for it, and only the owner can run it.
- The throwaway databases and the private copy have been deleted. Nothing in the repo was changed.

#### Decisions for the owner

1. **Restore:** written steps only, or a small command for check, load and compare, plus written steps for the swap? _I recommend the small command._
2. **Undo:** add a command that puts the fullest copy back? _Yes. Without it there is no real undo._
3. **Accepting:** must the command name the number of games you agree to? _Yes._
4. **Repeats:** every night with a count, and a closing message when it is over? _Yes._
5. **Refresh button:** mend "it doesn't say that a league was refused" in this piece of work? _Yes, or the design shouldn't claim to cover the button._
6. **The look at past downloads:** will you run it on the Pi before the build, if you get one exact command that changes nothing? _Yes. The refusal rule rests on it._

### Architecture review: no lost data

Reviewed on 29 December 2026, at commit `44b5b3a`. File paths are inside `/home/user/beara_bones`.

**VERDICT: PASS WITH CONDITIONS**

Both parts can be built sensibly, and the main idea works. I built a rough version of the download rule on a private copy, in about 35 lines. It refused 12 games for 380, also with the football data file gone, and the 29 existing tests of that step still passed.

Before approval, findings 1 to 6 need a line or two each in the design. None of them means starting again.

#### FINDINGS, worst first

##### 1. A season whose results vanish still gets through, and the good copy is then deleted

**Where:** Part 1, "When it is refused" and "The backstop".

**Tried:** a download with all 380 games but no results replaced 380 finished games. Every check passed. The good copy was then deleted once it was over 90 days old. The new rules don't stop this:

- No game is missing, so nothing is refused.
- Both copies have 380 games, and the backstop keeps the newest of equals: the bad one.

You agreed to accept a changed result, which makes sense for one game. The design doesn't say that this also lets a whole season's results go.

**For users:** an empty league table, and perhaps no copy left to mend it from.

**Smallest fix:** also refuse a download if over 5% of the games that had a result no longer have one. One withdrawn result still passes. Tried: both behave as intended.

##### 2. "Undoing it" would bring back the dangerous restore steps

**Where:** "Undoing it".

Both parts are in one pull request. Reverting it brings back the guide that deletes the live database first. The old clean-up can then delete, the same night, the copies that the new rule had kept.

**Smallest fix:**

- Make two pull requests. The guide goes first: it changes no code, and is useful the same day.
- Begin the undo steps for Part 1 with "raise `FOOTBALL_RAW_RETENTION_DAYS`". This setting says how many days downloads are kept.

##### 3. "Putting an earlier copy back" can't be done safely with steps alone

**Where:** Part 1, "Putting an earlier copy back", and check 11.

The newest accepted copy always wins, and its "accepted" mark can't be changed. So by hand, the only way is to delete the newer copy in two places: the file store and the football data file.

**Tried:** with the newer copy deleted only from the file store, the run said "loaded, 380 rows", while the current data still had 12. With both deleted, it worked. This also breaks the design's own line that only the clean-up deletes downloads.

**Smallest fix:** leave it out of this release. The guide says: "Download the season again. If the answer is still short, stop and ask Claude. The full copy is safe." The other choice is a small command that saves the old copy again as a new download.

##### 4. The swap can stop halfway, and the update of the database comes too late

**Where:** Part 2, steps 6 and 7.

- **Halfway.** Tried: with one connection open to the new database, the first rename worked and the second failed. No live database was left under its name. Done as one all-or-nothing step (`psql --single-transaction`), the same failure changed nothing.
- **Too late.** Step 7 brings the database up to the running version after the swap, while the site is down. Tried: it works before the swap too, by giving the command the new database's name (`DB_NAME=…`). A failure there then costs nothing.

**Smallest fix:** update the new database between steps 3 and 4, and swap in one all-or-nothing command. Step 8 must also say to stop everything again before swapping back.

##### 5. The restore commands will stumble over passwords and rights

**Where:** Part 2, steps 3 and 6.

- The guide's saved password works for the live database's name only. Tried: loading into the new name failed with "no password supplied". In a normal session it would ask for a password that you may not have at hand.
- The site's own database user can't rename databases (tried).

**Smallest fix:** load and swap as the database's administrator (`sudo -u postgres`). Tried with an administrator account: every table still belonged to the site's user, who could then update the database. Create the new database with the guide's existing command, so that the owner and the language settings match. A trial that hands the password over some other way would miss this.

##### 6. Leave the timers alone

**Where:** Part 2, steps 5 and 7.

If Dagster runs the nightly update, the simple timer is off on purpose. "Start everything" could switch it on. Dagster then skips its own run (read in `beara_bones/orchestration/definitions.py`), and nothing tells you.

Nothing needs stopping here. Between 05:00 and 23:30, with releases paused, no timer in the guide touches the live database.

**Smallest fix:** drop the timers from the steps. Use the guide's existing block for the pause: it also waits for a release that is already at work. Check that no football update is running, and show who is still connected if the swap refuses.

##### 7. The accept command accepts whatever arrives, and can pick a league for you

**Where:** Part 1, "If the drop is real", and check 6.

- It downloads again. You approve 370 games, but if 12 arrive this time, 12 are accepted.
- Tried: without `LEAGUE`, `make pipeline` fills in the Premier League. The command then sees one league and can't tell that you didn't choose it.

**Smallest fix:** `ACCEPT_GAMES=370`, meaning "accept it if it has at least 370 games". Refuse to run unless both `LEAGUE` and `SEASON` are typed.

##### 8. The look at old downloads can't answer the first two questions

**Where:** "The riskiest assumptions".

The store of downloads began on 19 December. So there are about ten nights to look at, partly over the winter break. That says little about renumbered games or the 5% limit. The design also doesn't say who writes the look or runs it. Only you can run it on the Pi.

**Smallest fix:** don't make the build wait. If a guess is wrong, one league stands still and you get a message. Use the look only for question 3: is any copy in use smaller than an older one?

The dates also help. Nightly copies can't be deleted before about 19 March 2027. The copies imported in December carry their old file dates, so some may be past 90 days already.

##### 9. The copy to compare with can be empty, damaged or gone

**Where:** Part 1, and "Left to the builder".

- **Empty.** Some imported seasons were marked as accepted with no games in them, such as the League of Ireland before 2019. Read literally, the rule would refuse another empty answer for these. "A season that we already have" must mean a stored copy with at least one game.
- **Damaged.** Tried: reading it ends in an error. The rule should refuse, say why, and let the accept command work without that copy.
- **Gone.** If the file store is emptied, the next download has nothing to be compared with and is accepted. Add this to "What it doesn't do".

##### 10. Smaller gaps in the restore steps

- **The backup can disappear while you work.** Only the newest ten are kept on the Pi, and every release makes one. On 22 December there were 20 merges. First copy the chosen file out of `backups/`.
- **A good backup doesn't end with the "complete" line.** Tried: a line that starts with `\unrestrict` comes after it. Look for the words in the last 12 lines.
- **Restoring because a release removed something:** the update step removes it again (tried). Say so at the top.
- **After losing the Pi,** the guide sends you to these same steps, but there is no live database to swap. Say which steps to skip.
- The notes at the top of `beara_bones/home/backup.py` and section 4 of the project map describe the old steps.

##### 11. Two things to know about running it

- After 90 nights, finding the copy in use reads 180 small files for each league (tried). Read the newest first and stop at the first accepted one.
- A refusal also reports the nightly run as "down" to Uptime Kuma, every night until it is settled (read). The design mentions only Telegram.

#### What holds

- **The faults are real.** I repeated both: 12 games replacing 380, and half a backup in a sound file.
- **"A game with a result" can be told from the stored copy.** It needs the status and both scores. The site also counts a game with scores and no status as played, so use the same definition as `int_matches.sql`, with a test that the two agree.
- **Rebuild from storage:** works, if the rule covers new downloads only. A rebuild reads the copy in use again. Compared with the fullest copy, it would refuse a smaller one that you had accepted.
- **Check-only:** refuses and writes nothing (tried).
- **Dagster:** it runs the same step, so it needs nothing of its own (read).

#### Cost, risk and later commitments

- **Cheap:** the rule, the backstop (the number of games is already saved with each copy) and the guide.
- **Expensive for what it gives:** putting an earlier copy back.
- **Risky:** the swap, because it is done by hand, under stress and hardly ever.
- **Later:** you will sometimes have to judge whether a drop is real. The restore steps must be tried again when the services change.

**The simplest sound version:**

1. The guide, in its own pull request, with findings 4, 5, 6 and 10 in it.
2. One rule in the one path, for new downloads only. It refuses if a game with a result is missing, if there are over 5% fewer games, or if over 5% of the results are gone.
3. The backstop.
4. An accept command that names a number.

**One extra that costs little:** steps 2 to 4 of the new restore don't touch the live database. Done once on the Pi, they would show that a backup really loads, which the project map calls the most urgent job.

#### CHECKED

- **Read:** the design, the project map, the stakeholders, the deployment and pipeline guides, decision records 2, 3, 8 and 23, all the code named in the request, the loading commands, the Dagster switch, and the removed import of old files in the git history.
- **Tried on a private copy, with the real checks and a stand-in for the file store:** cut-short, empty and blanked downloads, the clean-up, putting a copy back, and the rough rule with ten cases.
- **Tried on throwaway databases, now deleted:** loading, ownership, passwords, updating before the swap, the swap with and without open connections, swapping back, and half a backup.
- No file in the repo was changed.

#### NOT CHECKED

- **Anything on the Pi:** which timers are on, the real database's settings, free disk space, and what else connects to the database.
- **Postgres 17,** which the guide installs. I had version 16.
- **Stopping and starting the real services.** There were none here.
- **How the supplier behaves:** whether it drops or renumbers finished games.
- **The full restore from start to finish.** I tried its parts.
- **A real refused run through Dagster.** I only read that code.

#### Decisions for you

1. **Refuse a download when over 5% of the results vanish at once?** I recommend yes.
2. **Release the restore guide first, as its own pull request?** I recommend yes.
3. **Leave out "putting an earlier copy back", with "download again, or ask Claude" in its place?** I recommend yes. It drops check 11.
4. **Should the accept command name the number of games you accept?** I recommend yes.
5. **Start the build without waiting for the look at old downloads?** I recommend yes.
6. **Keep all downloads for ten years until the fix is live?** I recommend yes. You would set `FOOTBALL_RAW_RETENTION_DAYS=3650` in the Pi's settings file, then restart the worker, and Dagster if it runs the update. I estimate about 2.5 MB more each night. I didn't try the setting.
