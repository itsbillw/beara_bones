# No lost data: cut-short downloads and database restores

**Status:** draft, not approved. **Lane:** high care, because both parts decide what gets deleted.

The owner picked the two approaches on 29 December 2026. Everything marked _my call_ is Claude's proposal, not something the owner decided.

## Why

Two faults can lose data for good.

1. **A cut-short football download replaces a full season.** The only size check is "more than nothing". Tried with made-up data: 12 games replaced a season of 380. The full copy was over 90 days old, so it was deleted in the same run. No message was sent.
2. **The restore steps delete the live database first.** They never check the backup. Tried: half a backup loaded half the rows and reported success.

If the off-site backup is switched on, it still has the deleted football copy, because it never deletes those. Whether it is switched on isn't known.

## What must be true afterwards

- The site never swaps a full season for a cut-short one without somebody saying so.
- The fullest copy of every season is kept for ever.
- Nobody can lose the live database by following the guide, even with a bad backup.

## Approaches

| Part     | Options                                                                 | Picked                                                                                                      |
| -------- | ----------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| Download | **A.** Refuse it. **B.** Accept it, but never delete the full copy      | **A**, with B's rule as a backstop. With B alone, the site shows a broken season until somebody notices     |
| Restore  | **A.** Rewrite the steps. **B.** Build one command that does everything | **A**. B is easier under stress, but it is more code to look after for something that is hardly ever needed |

## Part 1: the download

**When it is refused.** Each new download is compared with the copy in use for that league and season. It is refused if either is true:

- a game that already had a result isn't in it
- it has over 5% fewer games. For 380 games, 361 pass and 360 don't

An empty answer for a season that we already have counts as 100% fewer. An empty answer for a season that we have never had stays what it is today: not a fault.

This covers every way to download: the nightly update, the Refresh button, the admin and the commands.

**What happens then.**

- The site keeps the copy in use. The other leagues update as normal.
- The refused download is kept for 90 days, as other failed ones are.
- One Telegram message comes, like the one for any failed check. It comes again each night until the supplier's answer is whole or somebody accepts it. For example:

  > League 39, season 2019: the new download has 12 games, and the copy in use has 380. 368 games with a result are missing. The site keeps the copy in use.

**If the drop is real,** for example when a league throws a club out, one command accepts it:

```bash
make pipeline LEAGUE=357 SEASON=2026 ACCEPT_FEWER=1
```

It works for one league and one season at a time. Every other check still applies, and an empty answer is never accepted.

**The backstop.** Today only the newest accepted copy of a season is kept for ever. The accepted copy with the most games is kept too: the newest one, if several have as many. Usually they are the same copy, so this takes hardly any space.

**Putting an earlier copy back** (_my call_). There is no way to do that today, and a copy that nobody can use is no backstop. The guide gets steps for it, tried first on a private copy.

## Part 2: the restore

The new steps load the backup beside the live database, and then swap their names:

1. Pause automatic releases. Not between 23:30 and 05:00, when the nightly jobs run.
2. Check the backup twice: that the file is whole, and that it ends with the line "PostgreSQL database dump complete". **Both are needed.** Tried: a sound file with half a backup in it passed the first check, and loaded without an error.
3. Load it into a new, empty database. The site stays up. If anything goes wrong here, delete the new one: nothing has changed.
4. Compare the two: the tables, the users and the leagues.
5. Stop the site, its worker, Dagster (which runs the nightly update) and the timers. The swap refuses to run while anything is still connected.
6. Swap the names. The live database becomes the old one, and isn't deleted.
7. Bring the restored database up to the running version, start everything, and look at the pages.
8. If something is wrong, swap the names back.
9. End the pause. Delete the old database when you are happy with the new one.

The swap and the swap back were tried on throwaway databases. The full steps weren't, and nothing was tried on the Pi.

The guide will also say what a restore costs: whatever was added since the backup isn't in the restored database. It is still in the old one until that is deleted.

## How we'll know it works

| #   | What must be true                                                                                          | How it is checked                        |
| --- | ---------------------------------------------------------------------------------------------------------- | ---------------------------------------- |
| 1   | 12 games don't replace 380. The site, the copy in use and the other leagues are as they should be          | Automated, through the real checks       |
| 2   | A download that lacks one game with a result is refused. One that lacks one unplayed game passes           | Automated                                |
| 3   | 361 of 380 games pass, and 360 don't                                                                       | Automated                                |
| 4   | An empty answer is refused for a season that we have, and isn't a fault for one that we never had          | Automated                                |
| 5   | A refusal sends one message, with both numbers                                                             | Automated                                |
| 6   | The accept command works for one league and season, and refuses to run for more                            | Automated                                |
| 7   | The newest and the fullest accepted copies are never deleted, however old                                  | Automated                                |
| 8   | The first download of a season still works, and so does one after the football data file on the Pi is lost | Automated                                |
| 9   | With each kind of bad backup, the steps stop before the live database is touched                           | By hand on a private copy, results saved |
| 10  | With a good backup, the steps work, and so does swapping back                                              | By hand on a private copy, results saved |
| 11  | An earlier copy of a season can be put back                                                                | By hand on a private copy, results saved |

## The riskiest assumptions

1. **The supplier never drops or renumbers a finished game.** If it does, a good download is refused, and that league stands still until somebody accepts it. The Pi has the downloads of the last weeks, so a look that changes nothing can show how often it has happened. Do that before the build, and change the rule if it happens.
2. **5% is a sensible limit.** It is a guess. The same look tests it.
3. **It hasn't happened already.** The same look shows any season whose copy in use is smaller than an older one.

## What it doesn't do

The owner decided on 29 December 2026 to leave these three out.

- **The first download of a season** has nothing to be compared with. A cut-short one is accepted, as today. The next whole download replaces it, because it has more games. A past season isn't updated every night, so it stays short until somebody fetches it again.
- **Changed results.** If a score changes, or a result becomes "not played", that is accepted, because it may be the supplier correcting a mistake.
- **Going back after a release that removed something from the database.** That also needs the old version of the code. The guide goes on saying: stop, and work it out with Claude.

## Undoing it

Revert the pull request. The database doesn't change, and downloads kept by the new rule do no harm. After that the old rule applies again, so copies older than 90 days can be deleted the next night.

## Left to the builder

- Where the comparison happens. It must be in the one path that every download takes ([ADR-0002](../../adr/0002-one-stage-function.md)), and must still work when the football data file is lost. So compare with the copy in the file store.
- The exact commands in the guide, and the words of the message.
- A new decision record for the refusal rule. ADR-0003 says that only the 90-day clean-up deletes downloads, and that stays true.
