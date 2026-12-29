# No lost data: cut-short downloads and database restores

**Status:** reviewed by the [product trio](../../releases/no-lost-data/trio-review.md), approved by the owner on 29 December 2026. **Lane:** high care, because both parts decide what gets deleted.

The owner made the main decisions on 29 December 2026. Everything marked _my call_ was Claude's proposal. The owner approved those too. The [plan review](../../releases/no-lost-data/plan-review.md) brought four more decisions the same day, and they are worked in below.

## Why

Two faults can lose data. Neither is known to have happened.

1. **A cut-short football download replaces a full season.** The only size check is "more than nothing". Tried with made-up data: 12 games replaced a season of 380. The full copy was over 90 days old, so it was deleted in the same run. No message was sent. We could probably download the season again, but the supplier may not have it for ever.
2. **The restore steps delete the live database first.** They never check the backup. Tried: half a backup loaded half the rows and reported success.

On 29 December the live site had no short season: the games of every season were counted.

## What must be true afterwards

- The site never swaps a full season for a cut-short one, or for one without its results, unless somebody says so.
- The fullest copy of every season is kept for ever.
- Nobody can lose the live database by following the guide, even with a bad backup.

## Approaches

| Part     | Options                                                                 | Picked by the owner                                                                                     |
| -------- | ----------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------- |
| Download | **A.** Refuse it. **B.** Accept it, but never delete the full copy      | **A**, with B's rule as a backstop. With B alone, the site shows a broken season until somebody notices |
| Restore  | **A.** Rewrite the steps. **B.** Build one command that does everything | **A**, with the site up while the backup loads. B is more code to look after for something rarely used  |

After the review the owner also turned down two smaller versions of the restore: one with the site down during the load, and one with a small command for the loading.

## Two pull requests

The owner decided to make two, so that undoing one doesn't undo the other.

1. The restore guide. It goes first, because it is useful the same day.
2. The download rule.

## Part 1: the restore

The new steps load the backup beside the live database, and then swap their names.

**Before the steps,** the guide says:

- When not to restore. Football results can be rebuilt without it (`make rebuild-football`). After a release that removed something from the database, stop and ask Claude.
- What it costs: accounts, settings and the history of runs since the backup. Everybody has to sign in again, with the password from the day of the backup. Football results aren't lost.
- Which backup to take: the newest from before the trouble. File names are in UTC, not Spain time.
- To copy that backup somewhere else first. Only the newest ten are kept, and every release makes one.
- What is different after losing the Pi, when there is no live database.

**The steps:**

1. Pause automatic releases, with the block that the guide already has. Not between 23:30 and 05:00, when the nightly jobs run. Check that no football update is running.
2. Check the backup with one command. It prints `WHOLE` or `BAD`. It looks for damage, and for the words "PostgreSQL database dump complete" near the end. **Both are needed.** Tried: a sound file with half a backup in it passed the first check, and loaded without an error. After `BAD`, take the next older backup.
3. Load it into a new, empty database, as the site's own database user. Loaded as the administrator, anything harmful hidden in a backup would run with full rights. The site stays up.
4. Bring the new database up to the running version, and sign everybody out of it. Otherwise an old signed-in browser would work again. If this fails, nothing has changed yet.
5. Compare the two: the tables, the users and the leagues.
6. Stop the site, its worker and Dagster (which runs the nightly update). Leave the timers alone: at these hours none of them touches the live database.
7. Swap the names in one command that does all or nothing. If something is still connected, the swap refuses, and the guide shows how to see what it is.
8. Start everything, rebuild the football tables (`make publish-marts`), and only then look at the pages.
9. If something is wrong, stop everything again and swap the names back.
10. End the pause. Delete the spare database when you are happy.

**Safeguards in the guide:**

- Every step says what you should see, and what to do if you don't.
- One command shows where you are. One block gives up before the swap, and one after it.
- The spare databases have names that can't be mistaken for the live one, even if a paste is cut off: `restored_…` and `before_restore_…`.
- The load goes on if a phone's connection drops, and ends in one clear word. The guide checks the free disk space first.

**The restore test** that runs twice a month looks for "dump complete" too (_my call_). Tried: a backup cut at 97% passes it today.

Parts of these steps were tried on throwaway databases, with Postgres 16. The Pi has 17. The full steps haven't been tried, and nothing was tried on the Pi.

## Part 2: the download

**When it is refused.** Each new download is compared with the copy in use for that league and season. It is refused if any of these is true:

- a game that already had a result isn't in it
- it has over 5% fewer games. For 380 games, 361 pass and 360 don't
- over 5% of the games that had a result no longer have one, and that is at least three games. The three are _my call_: early in a season, one corrected game can be over 5%

An empty answer for a season that we already have is refused. "Already have" means a stored copy with at least one game in it. An empty answer for any other season stays what it is today: not a fault.

If the copy in use can't be read, the download is refused too, and the message says why.

This covers every way to download: the nightly update, the Refresh button, the admin and the commands. It doesn't cover rebuilding from the stored copies.

**What happens then.**

- The site keeps the copy in use. The other leagues update as normal.
- The refused download is kept for 90 days, as other failed ones are.
- One Telegram message comes. It says which league, what is missing, and what to do:

  > Premier League 2026/27 wasn't updated. The other 6 leagues are fine.
  >
  > The new download has 12 games, and ours has 380. 158 games with a result are missing. The site still shows ours.
  >
  > Nothing to do tonight: it tries again tomorrow. If a club has really left the league, or this goes on for three nights: [full web address of the guide's page]

- The nightly update tries the current season again. Each night's message says which night it is. When it is over, one last message says so: "Premier League 2026/27 is updating again."
- A past season isn't tried again by itself, and the message says that instead.
- An empty answer gets words of its own, because it can't be accepted: after three nights, ask Claude.
- When a refresh ends, the Refresh button says that a league was refused, and why. Today it can't: the page forgets the result when the run ends. The panel of recent runs shows refused leagues first.
- The public "How it works" page names the check in plain words, such as "Fewer games than before".
- If Uptime Kuma watches the nightly update, it shows it as down until a night without a refusal.

**If the drop is real,** for example when a league throws a club out, one command accepts it. It names the number of games that you accept:

```bash
make pipeline LEAGUE=357 SEASON=2026 ACCEPT_GAMES=171
```

- It downloads again, and refuses if fewer than 171 games come.
- It refuses to run unless the league and the season are both typed.
- If results have gone, it must name the number of games with a result as well: `ACCEPT_RESULTS=80` (_my call_). The message gives both numbers.
- Every other check still applies, and an empty answer is never accepted.
- The guide has a "look first" step that lists the missing games by club. One club missing everywhere suggests that it left. Games missing from every club suggest a cut-short answer.

**The backstop.** Today only the newest accepted copy of a season is kept for ever. The fullest one is kept too: the one with the most games with a result, then the most games, then the newest (_my call_).

## How we'll know it works

| #   | What must be true                                                                                                                               | How it is checked                        |
| --- | ----------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------- |
|     | **The restore**                                                                                                                                 |                                          |
| 1   | The check says `WHOLE` for a good backup, and `BAD` for one that is cut, damaged, missing, or only half there in a sound file                   | Automated                                |
| 2   | With each kind of bad backup, the steps stop before the live database is touched                                                                | By hand on a private copy, results saved |
| 3   | With a good backup, the steps work, and so do giving up and swapping back. The football page is right afterwards                                | By hand on a private copy, results saved |
| 4   | If the swap fails, the live database still has its name                                                                                         | By hand on a private copy, results saved |
| 5   | The restore test fails for a cut-short backup                                                                                                   | Automated                                |
|     | **The download**                                                                                                                                |                                          |
| 6   | 12 games don't replace 380. The site, the copy in use and the other leagues are as they should be                                               | Automated, through the real checks       |
| 7   | A download that lacks one game with a result is refused. One that lacks one unplayed game passes                                                | Automated                                |
| 8   | 361 of 380 games pass, and 360 don't                                                                                                            | Automated                                |
| 9   | 380 games without their results are refused. One withdrawn result passes, also early in a season                                                | Automated                                |
| 10  | An empty answer is refused for a season that we have. It isn't a fault for one that we never had, or whose stored copy is empty                 | Automated                                |
| 11  | A refusal sends the message above, the next night's says which night it is, and one message says when it is over                                | Automated                                |
| 12  | After a refusal, the Refresh button and the panel say which league and why                                                                      | Automated, in a browser                  |
| 13  | The accept command refuses fewer games or results than it names, and refuses to run without a league and a season                               | Automated                                |
| 14  | The newest and the fullest accepted copies are never deleted, however old                                                                       | Automated                                |
| 15  | The first download of a season still works, and so do a rebuild from the stored copies and a download after the Pi's football data file is lost | Automated                                |
| 16  | The rule and the football tables agree on what a game with a result is                                                                          | Automated                                |

## The riskiest assumptions

1. **The supplier never drops or renumbers a finished game.** If it does, a good download is refused, and that league stands still until somebody accepts it. The owner tested this on the Pi on 29 December: the supplier's answers for all 17 Premier League seasons were identical to the site's. So no game there has gone or changed since our copies were downloaded. The other leagues weren't tested.
2. **5% is a sensible limit.** It is a guess.
3. **The restore steps work on the Pi.** Steps 1 to 5 can be rehearsed there, because they leave the live database alone.

## What it doesn't do

The owner decided to leave out the first six.

- **The first download of a season** has nothing to be compared with. A cut-short one is accepted, as today. The next whole download replaces it, because it has more games. A past season isn't updated every night, so it stays short until somebody fetches it again.
- **Changed results.** If a score changes, or a few results are withdrawn, that is accepted, because it may be the supplier correcting a mistake.
- **Going back after a release that removed something from the database.** That also needs the old version of the code. The guide goes on saying: stop, and work it out with Claude.
- **Putting an earlier download back.** The guide says to download the season again. If the answer is still short, stop and ask Claude: the full copy is kept.
- **Small losses that add up.** Each download is compared with the copy in use, so a season could shrink by up to 5% several times. Only unplayed games and a few withdrawn results can go that way, and the fullest copy is kept.
- **Past seasons after the football data file is lost.** As today, the next update then takes them off the site, until somebody runs `make rebuild-football`. The guide says so. It is a separate job.
- **An emptied file store.** Then there is nothing to compare with, as with a first download (_my call_).
- **A dead disk.** Only a copy on another disk covers that. The project's own off-site backup wasn't set up on 29 December. The owner uses DietPi's backup to an external drive instead. On 29 December that drive had the site's newest database copies and the folder with the football files. Nobody has tried to restore from it. It is a separate job.

## Undoing it

- **The restore guide:** revert its pull request. That brings back the steps that delete the live database first, so mend them instead if you can.
- **The download rule:** first set `FOOTBALL_RAW_RETENTION_DAYS=3650` on the Pi, so that the old clean-up doesn't delete the copies that the new rule kept. Then revert its pull request. Neither part changes the database.

## Left to the builder

- Where the comparison happens. It must be in the one path that every download takes ([ADR-0002](../../adr/0002-one-stage-function.md)), and must still work when the football data file is lost. So compare with the copy in the file store, and find it without reading every old download.
- The exact commands in the guide. The words of the messages may change a little, but not what they tell you.
- A new decision record for the refusal rule. ADR-0003 says that only the 90-day clean-up deletes downloads, and that stays true.
- Correct the other places that describe the old steps: the notes in `beara_bones/home/backup.py`, the off-site part of the guide, and the project map.
