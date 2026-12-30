# Deployment plan: safer restore steps

**Version being released (commit):** \_\_\_\_ (NEW: write it down at step 4). It brings in the branch `claude/funny-cerf-qu01zc`. The last version of it that was checked: `7dd40db`. If anything but papers changes after that, this plan has to be checked again
**Version to go back to (commit):** `ffbdfb3` (OLD)
**Planned date and time:** as soon as the checks on the pull request are green, and you have approved the evidence. The Pi looks for new versions between 07:00 and 22:45 Spain time
**Merged at:** \_\_\_\_ **Live at:** \_\_\_\_
**Person releasing:** the owner, alone. No step rests on asking somebody else.
**Your link to this page:** \_\_\_\_ (Claude gives you a lasting link once this page is saved on GitHub)

Going back takes this page out of the project. The lasting link goes on working, so save it on your phone.

"Tell Claude" means: change nothing more, open a Claude Code session on this project, and paste in what you see. Never paste passwords, keys or the `.env` file. A **code** is the seven characters that name a version. The football page **opens** when you see its league table at `itsbillw.eu/data`.

## In plain English

**What changes for visitors: nothing.** The site restarts, as after every merge, and can be away for a minute or two.

**What changes for you:**

- The guide to restoring a backup is new. The old one told you to delete the live database first, so a bad backup could have cost you everything. The new one loads the backup beside the live database, lets you look at it, and only then swaps the two.
- The project's automatic test of a backup now also notices one that was cut short. It isn't at work yet: on 29 December you found that it isn't set up on the Pi.

**What it doesn't do.** It restores nothing, and it adds no new copy of anything. Nobody has followed the new steps on the Pi yet: the [rehearsal](#rehearsal-on-the-pi-if-you-want-it) below offers that.

**The worst that could realistically happen.** The site doesn't come back after the restart. The database doesn't change in this release, so the Pi puts the version before back by itself if its own check fails, and you can also do it by hand.

No live setting changes. There is no new setting, key, service, package or cost.

## Before

- [ ] All automated checks are green. _They run on the pull request: step 3._
- [ ] Evidence approved by the person releasing
- [ ] Tried on staging by the person releasing. _Not possible: there is no staging copy._
- [ ] Rollback rehearsed on staging. Date: \_\_\_\_ Time taken: \_\_\_\_ _Not rehearsed, neither on a staging copy nor on the Pi. On 30 December 2026 an AI released `8f8c6dc` on a private copy on another computer, and went back to `ffbdfb3`. Each took about 6 seconds there, the football page opened, and the database was unchanged. The same day, the release check did it again with `d82f041`, and went back in both ways below. The buttons on GitHub weren't tried._
- [ ] Backup taken and restore tested (if data changes). Date: \_\_\_\_ _No data changes. The Pi copies the database by itself during every release. No backup has been tested on the Pi, as the restore test isn't set up there. The rehearsal below would be the first test._
- [ ] New settings and keys added to live. _None._
- [ ] Anyone affected has been told, using stakeholder-summary.md. _You are the only one who restores backups._
- [ ] You have saved two links on your phone: the lasting one to this page, and [the guide "When the site is down"](https://github.com/itsbillw/beara_bones/blob/7dd40db90a90ccb7b7a5ec95ca0f2c4c2e2f81f9/docs/deployment.md#when-the-site-is-down)

## Release steps

On a phone, slide the table sideways: the last column says what to do if it goes wrong.

| #   | Do exactly this                                                                                                                                                | You should see                                                                                                                         | If you don't                                                                                                                                                                                  |
| --- | -------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | Open `itsbillw.eu/data` and scroll to the very bottom.                                                                                                         | "Version `ffbdfb3`".                                                                                                                   | Don't merge. Tell Claude: with another code, the way back below names the wrong version.                                                                                                      |
| 2   | **Check that you can sign in to the Pi.** Sign in and paste the box "For step 2" below.                                                                        | `deploys.log`, the same name twice, the time in Spain, `ffbdfb3`, and then "No such file" for `.deploy-hold`.                          | Two different names: sign in as the second one and try again. `.deploy-hold` alone on the last line: releases are paused. For that or anything else, don't merge, and tell Claude.            |
| 3   | On GitHub, open the pull request of this release. Scroll to the box with the checks.                                                                           | "All checks have passed", usually after about 10 minutes.                                                                              | **Don't merge, even if the button is green:** the Pi refuses a version with a failed check. Still running after 20 minutes, or failed: see "To run a check again". Failed again: tell Claude. |
| 4   | Press **Merge pull request**, then **Confirm merge**. If the button has other words, press the small arrow beside it and choose "Create a merge commit" first. | A purple "Merged" label, and "merged commit" with a code. That code is NEW. Write it and the time at the top.                          | Grey button: the lines above it say why. Tell Claude. Don't use any "bypass" option.                                                                                                          |
| 5   | Wait 10 minutes, then reload `itsbillw.eu/data` every few minutes. Look at the very bottom.                                                                    | "Version" with the code NEW, usually within 40 minutes of the merge, or after 07:00 if you merged at night. Write the time at the top. | Go to "If something else happens".                                                                                                                                                            |
| 6   | Do the "Live checks" below, one by one.                                                                                                                        | What the table says.                                                                                                                   | Wait 10 minutes and look once more. Still wrong: **go to "Rollback".**                                                                                                                        |

**For step 2:**

```bash
cd "$(systemctl show -p WorkingDirectory --value beara-self-deploy)" && ls deploys.log
id -un && systemctl show -p User --value beara-self-deploy
TZ=Europe/Madrid date +%H:%M
git rev-parse --short=7 HEAD
ls .deploy-hold
```

**To run a check again:** press its name. If it is still running after 20 minutes, press **Cancel workflow** (or **Cancel run**) first, and wait until it has stopped. Then press **Re-run jobs** and **Re-run failed jobs** (or **Re-run all jobs**, if that is the only choice). Do this once.

**Point of no return: none.** You can go back at any time, and nothing is lost.

### If something else happens

| What you see                                                                                                                      | Do this                                                                                                                                                                                                                                                           |
| --------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Telegram: "Deploying … failed: … The site is back on ffbdfb3."                                                                    | The Pi has put today's version back. Do "Go back on GitHub", under "Rollback", or the next merge brings this release again.                                                                                                                                       |
| Telegram: "Deploying … failed: … It needs you."                                                                                   | Do "Go back on the Pi", under "Rollback".                                                                                                                                                                                                                         |
| Telegram: "… is not deployed: on GitHub, … did not pass."                                                                         | Nothing went live, and nothing is broken. Open the [list of versions](https://github.com/itsbillw/beara_bones/commits/main), press the red cross at the top, and run the failed check again once. When it turns green, go on with step 5. Red again: tell Claude. |
| Telegram: "The site isn't answering as …"                                                                                         | Reload the football page. It doesn't open: do "Go back on the Pi", under "Rollback". It opens: follow the link in the message.                                                                                                                                    |
| Any other message with "is not deployed", "a new version" or "self-deploys have stopped", or the code OLD an hour after the merge | Nothing new went live, and the site runs as before. Tell Claude.                                                                                                                                                                                                  |
| The football page doesn't open, twice, 5 minutes apart                                                                            | Do "Go back on the Pi", under "Rollback".                                                                                                                                                                                                                         |

## Live checks, straight after

| Check                                                                                                                            | Healthy                                                                            | Actual |
| -------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------- | ------ |
| 1. [Football page](https://itsbillw.eu/data)                                                                                     | A league table with club badges, and the code NEW at the very bottom.              |        |
| 2. [Homepage](https://itsbillw.eu)                                                                                               | It opens as before.                                                                |        |
| 3. **Owner sign-in**, at the very bottom of the page                                                                             | You can sign in.                                                                   |        |
| 4. [The restore steps](https://github.com/itsbillw/beara_bones/blob/main/docs/deployment.md#restore-a-database-backup) on GitHub | The third paragraph begins "These steps load the backup beside the live database". |        |

## Watch for

How long: until you have looked once the next morning, after 08:00. Nothing has to wait for it. Where to look: Telegram and `itsbillw.eu/data`.

| Number                                                                                                                                           | Normal | Roll back if                        |
| ------------------------------------------------------------------------------------------------------------------------------------------------ | ------ | ----------------------------------- |
| Times that the football page doesn't open, 5 minutes apart. From 04:00 until about 05:00 it doesn't count: the nightly backup stops the database | 0      | 2 in a row. Use "Go back on the Pi" |
| Telegram messages "Deploying … failed" with "It needs you", or "The site isn't answering as …" while the football page doesn't open              | 0      | 1. Use "Go back on the Pi"          |
| Failed sign-ins with the right password, 20 minutes apart                                                                                        | 0      | 2. Use "Go back on GitHub"          |

**What nobody tells you.** A release that works sends no message. Nor does anything tell you whether your backups are good: the restore test, which would, isn't set up on the Pi. If you set it up later, "Restore test failed: … is cut short" means that the newest off-site backup is no good. That is no reason to go back. Show it to Claude the same day.

## Rollback

Do this as soon as a "roll back if" number is reached. Don't try to fix it first.

**Only the words of the guide are wrong? Don't go back.** Going back brings back the steps that delete the live database first. Tell Claude, and have them mended with a new pull request.

**Which one?** The football page doesn't open, or Telegram says "It needs you": "Go back on the Pi", which is faster but needs you to sign in. Otherwise: "Go back on GitHub".

**Code: Go back on GitHub** (15 to 35 minutes plus the Pi's own time, and only between 07:00 and 22:45 Spain time)

1. Open the pull request of this release and press **Revert**, near the bottom. No such button: open the page in your browser instead of the GitHub app, and sign in. You should see a new pull request, ready to create.
2. Press **Create pull request** and wait for "All checks have passed", about 10 minutes. A check that fails or hangs: see "To run a check again". If it fails again, or GitHub says that it can't revert, don't merge, and tell Claude.
3. Press **Merge pull request** and **Confirm merge**. Write down the code beside "merged commit": \_\_\_\_
4. Reload the football page now and then. Its bottom should show that code within 40 minutes. If it still shows another code after an hour, tell Claude. If the page stops opening, do "Go back on the Pi".
5. Do "Data" below.

**Code: Go back on the Pi** (some minutes; how many on the Pi isn't known. Between 23:30 and 05:00 Spain time, only the restart in the guide's part 1)

1. Sign in to the Pi. Open [the guide "When the site is down"](https://github.com/itsbillw/beara_bones/blob/7dd40db90a90ccb7b7a5ec95ca0f2c4c2e2f81f9/docs/deployment.md#when-the-site-is-down), and follow it **from its first line**. It restarts the site and looks at the database first. Don't skip that: this release changes nothing that the site runs, so one of those two is the likelier cause, and going back fails while the database is stopped (tried).
2. **If the guide says "you are done" before its part 4,** the site is well, and you don't have to go back. Tell Claude which code the football page shows, and leave out the rest. Otherwise the guide leads you to [its part 4, "Go back to the version before"](https://github.com/itsbillw/beara_bones/blob/7dd40db90a90ccb7b7a5ec95ca0f2c4c2e2f81f9/docs/deployment.md#4-go-back-to-the-version-before).
3. Part 4 uses two codes. **LIVE is NEW,** the one from step 4 of the release. **GOOD must come out as `ffbdfb3`.** If it doesn't, stop and tell Claude.
4. Part 4 asks whether the database changed. For this release it prints nothing. Anything else: [stop, as the guide says](https://github.com/itsbillw/beara_bones/blob/7dd40db90a90ccb7b7a5ec95ca0f2c4c2e2f81f9/docs/deployment.md#what-stop-means).
5. Follow part 4 to its end. It has you press **Revert** on GitHub too, and then takes the pause off. Don't leave that out: no later release goes live without it.
6. Do "Data" below.

**Settings**

1. Nothing to do. This release changes none.

**Data**

1. Nothing to put back. This release doesn't touch the database or the football files.
2. **Don't restore a backup with the guide on GitHub's newest version now:** it is the old one, which deletes the live database first. Use [the new steps by their lasting link](https://github.com/itsbillw/beara_bones/blob/7dd40db90a90ccb7b7a5ec95ca0f2c4c2e2f81f9/docs/deployment.md#restore-a-database-backup). They work with the version before too (tried on the private copy), but for one box: the one that brings the football files to a new Pi then says `NOT COPIED`. Ask Claude for help if you need that one.
3. Tell Claude that you went back, so that the new steps are brought in again by themselves.

**How you know the rollback worked:** the football page opens, with this code at its very bottom:

- After "Go back on GitHub": the code that you wrote down there.
- After "Go back on the Pi": `ffbdfb3`, until you take the pause off. **Then it changes once more, and that is right.** The Pi looks again within 15 minutes, between 07:00 and 22:45 Spain time, and releases GitHub's newest. After that the page shows the code of the merge that took this release out.

**What is lost by rolling back:** the safer restore steps, and the check for cut-short backups. No data.

## Rehearsal on the Pi, if you want it

**This is an offer, not a condition.** The release doesn't wait for it. It tries steps 0 to 5 of the new guide with a real backup on the real Pi, and then gives up on purpose. Nothing in the live database is changed, and the site stays up. An AI has done exactly these lines on a private copy, and lines 1 to 7 once more with the guide as it is now. It answers three things that nobody knows: whether your newest backup is good, whether it loads on the Pi, and how long that takes.

**When:** after the release is live, on a day when you have time. Begin between 05:00 and about 16:00 Spain time, as nobody knows how long it takes. No new version goes live meanwhile. The site can be slower while the backup loads.

Do the steps from [the restore guide](https://github.com/itsbillw/beara_bones/blob/main/docs/deployment.md#restore-a-database-backup). The boxes are there and not here, so that you try the real ones.

On a phone, slide the table sideways: the last column says what to do if it goes wrong.

| #   | Do exactly this                                                                                                                                                              | You should see                                                                                                                         | If you don't                                                                                                                                                                                                                                                |
| --- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | Write down the time. Type the first block of step 0, then `ls .deploy-hold`. Then do the rest of step 0, and choose the newest file.                                         | The name of your database, "No such file", `NOTHING LEFT`, and a list of files.                                                        | `.deploy-hold` alone: releases are paused, and line 7 would end that. For that, or anything but `NOTHING LEFT`, don't go on. Tell Claude.                                                                                                                   |
| 2   | Do step 1.                                                                                                                                                                   | `deploys.log`, then `inactive` or `failed`. Then `FREE`.                                                                               | Do what the guide's list says.                                                                                                                                                                                                                              |
| 3   | Do step 2.                                                                                                                                                                   | `WHOLE`, and the name of your file.                                                                                                    | `BAD`: write down the file's name, do line 7, and tell Claude the same day. Your newest backup is no good.                                                                                                                                                  |
| 4   | Do step 3. Write down the time before you type the load, and when it ends.                                                                                                   | `CREATED`, then `LOADED`. Then press Ctrl and C.                                                                                       | `LOAD FAILED`, with "No such file or directory" above it: do what the guide says. With anything else: take the screenshot that the guide asks for, do line 7, and tell Claude.                                                                              |
| 5   | Do step 4, items 1 and 2. Leave out item 3, the password.                                                                                                                    | "No migrations to apply." or `OK`. Then `READY`.                                                                                       | Do line 7, and tell Claude.                                                                                                                                                                                                                                 |
| 6   | Do the first box of step 5. **Then stop. Don't begin step 6:** it takes the site down.                                                                                       | As many `tables` in the restored one as in the live one, and your name under `accounts` in both. A word in brackets after it is right. | Do line 7, and tell Claude.                                                                                                                                                                                                                                 |
| 7   | Do item 2 of ["Give up before the swap"](https://github.com/itsbillw/beara_bones/blob/main/docs/deployment.md#give-up-before-the-swap). Leave out item 1, as the site is up. | `GIVEN UP`. This deletes the copy, and takes the pause off.                                                                            | "is being accessed by other users": the load is still running. Do what the guide says there. `GIVEN UP, COPY KEPT`: that is good too, and the guide says what was kept. Anything else: tell Claude. **Until it says `GIVEN UP`, no new version goes live.** |
| 8   | Reload the football page. Write down the time.                                                                                                                               | Its league table.                                                                                                                      | Go to [When the site is down](https://github.com/itsbillw/beara_bones/blob/main/docs/deployment.md#when-the-site-is-down).                                                                                                                                  |

**If you lose your place,** go to "Where am I?" in the guide. **If it is 21:00 and you aren't done,** do line 7 as soon as no load is running.

**Point of no return: none.** Line 7 undoes all of it.

Rehearsed on the Pi. Date: \_\_\_\_ Began: \_\_\_\_ The load took: \_\_\_\_ Ended: \_\_\_\_ _Not done._

## What was not tried on a real Pi

Everything. The new steps, this release and the way back were tried on a private copy on another computer: see [the record of the trial](restore-trial.md). So these aren't known:

- how long a restore takes on the Pi, and for how long the site would be down
- whether your real backups load
- whether the steps for a lost Pi work on a new real one.

## A question for you

**Should the file store make copies of its own list of files by itself?** The football files are in a store called Garage. If the Pi were lost, and all you had was a backup of its whole disk, the store's part of that could be unreadable, because Garage was writing while the backup was made. Garage can make a copy of its list by itself every so often: a **snapshot**.

**We recommend switching snapshots on.** In our trials they rescued every broken copy that we tried them on, 5 of 5, and only files newer than the snapshot were lost. Without one, a slow copy made during heavy writing couldn't be read at all, 14 times out of 14. The writing in those trials was far heavier than a nightly update, so this shows what can happen, not how often.

It is a live setting (`metadata_auto_snapshot_interval`), so this release leaves it as it is, and there are no steps for it here. You haven't decided. It would take some room on the disk, and we haven't measured how much on the Pi.

## Afterwards

Result, times, surprises, and one thing to improve:
