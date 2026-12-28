# Deployment plan: remove the learning vault

**Version being released (commit):** \_\_\_\_ (NEW: write it down at step 5). It brings in the branch `claude/magical-einstein-clvkie`. The last version of it that was checked: `78f2546`. If anything but papers changes after that, this plan has to be checked again
**Version to go back to (commit):** `d15bb25` (OLD)
**Planned date and time:** as soon as the checks on the pull request are green. The Pi looks for new versions between 07:00 and 22:45 Spain time. Merge when you can sign in to the Pi, as it can't go back by itself this time
**Merged at:** \_\_\_\_ **Live at:** \_\_\_\_
**Person releasing:** the owner, alone. No step rests on asking somebody else.
**Your link to this page:** \_\_\_\_ (Claude gives you a lasting link once this page is saved on GitHub)

Going back takes this page out of the project. The lasting link goes on working, so save it on your phone.

"Tell Claude" means: change nothing more, open a Claude Code session on this project, and paste in what you see. Never paste passwords, keys or the `.env` file. A **code** is the seven characters that name a version. The football page **opens** when you see its league table at `itsbillw.eu/data`.

**Which version is live?** The code after "Version" at the very bottom of any page. By GitHub, it should be `d15bb25`: that is the newest version, and all its checks had passed by 20:33 Spain time on 28 December 2026, while the Pi was still looking for new versions. Nobody has looked at the live site for this plan, so step 1 does.

## In plain English

**What changes.** The learning vault goes: its pages, its links and its seven tables in the database. The football card fills its row on the homepage. "Sign in" goes from the top of the page. In its place there is a small link at the very bottom, **Owner sign-in**, which leads to the admin's sign-in page. You should stay signed in where you are signed in now.

**What it doesn't do.** The vault's old files stay on the Pi and off-site until you delete them, in a separate job a day or more later: see "Clean up".

**The worst that could realistically happen.** The new version doesn't start, and the whole site stays down until you sign in to the Pi. **The Pi can't go back by itself this time,** because this release changes the database. Going back by hand is safe. The next worst: the site works, but you can't sign in. Then you go back too.

There is no new setting, key, service or cost. Four packages go, and none is added.

## Before

- [ ] All automated checks are green. _The tests passed on another computer on 28 December 2026, on version `78f2546`. The check for known faults in packages (`audit`) couldn't run there. It runs on the pull request: step 4._
- [x] Evidence approved by the person releasing. _29 December 2026. The owner decided not to wait for the league table's release (#102) to be watched to its end, as this plan first said._
- [ ] Tried on staging by the person releasing. _Not possible: there is no staging copy._
- [ ] Rollback rehearsed on staging. Date: \_\_\_\_ Time taken: \_\_\_\_ _Not rehearsed, neither on a staging copy nor on the Pi. On 28 December 2026 an AI tried it on a private copy on another computer: see "What was tried"._
- [ ] Backup taken and restore tested (if data changes). Date: \_\_\_\_ _The Pi copies the database by itself during the release, just before it changes it. No step here needs that copy. Whether a restore test has ever passed on the Pi isn't known here._
- [ ] New settings and keys added to live. _None._
- [ ] Anyone affected has been told, using stakeholder-summary.md. _You are the vault's only user._
- [ ] Nothing in the vault is still needed. _You said so on 28 December 2026. Its titles, tags and invitations go with the merge, step 5._
- [ ] You have saved two links on your phone: the lasting one to this page, and [the guide "When the site is down"](https://github.com/itsbillw/beara_bones/blob/78f2546fd0222c57b0d8ca05e7d45fbbbfb46be0/docs/deployment.md#when-the-site-is-down). This link to the guide goes on working after going back.

## Release steps

| #   | Do exactly this                                                                                                                                                                 | You should see                                                                                                                                                                                                                                    | If you don't                                                                                                                                                                                                                        |
| --- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | Open `itsbillw.eu/data` and scroll to the very bottom. Then open `itsbillw.eu/data/how-it-works` and find the table "Recent publishes".                                         | "Version `d15bb25`". In the table's top row: published last night, **Tables 17**.                                                                                                                                                                 | Don't merge. Tell Claude. With another code, the way back below names the wrong version.                                                                                                                                            |
| 2   | **Check that you can sign in the new way.** It works already. Open a private window in your browser, go to `itsbillw.eu/admin/`, and sign in with your usual name and password. | "Django administration" at the top, and "Site administration". Close the private window.                                                                                                                                                          | Don't merge. Tell Claude: after this release there is no other way to sign in. "Too many failed sign-ins": wait 15 minutes and try once more.                                                                                       |
| 3   | **Check that you can sign in to the Pi.** Sign in and paste the box "For step 3" below.                                                                                         | `deploys.log`, the same name twice, the time in Spain, `d15bb25`, and then "No such file" for `.deploy-hold`.                                                                                                                                     | Two different names: sign in as the second one and try again. `.deploy-hold` alone on the last line: releases are paused. For that or anything else, don't merge, and tell Claude.                                                  |
| 4   | On GitHub, open the pull request of this release. Scroll to the box with the checks. Look for `audit` in the list.                                                              | "All checks have passed", usually after about 10 minutes, and a green tick beside `audit`.                                                                                                                                                        | **Don't merge, even if the button is green:** GitHub lets you merge when `audit` has failed, but the Pi then refuses the version. Still running after 20 minutes, or failed: see "To run a check again". Failed again: tell Claude. |
| 5   | Press **Merge pull request**, then **Confirm merge**. If the button has other words, press the small arrow beside it and choose "Create a merge commit" first.                  | A purple "Merged" label, and "merged commit" with a code. That code is NEW. Write it and the time at the top.                                                                                                                                     | Grey button: the lines above it say why. Tell Claude. Don't use any "bypass" option.                                                                                                                                                |
| 6   | Wait 10 minutes, then reload `itsbillw.eu/data` every few minutes. Look at the very bottom.                                                                                     | "Version" with the code NEW, and "Owner sign-in" beside it if you aren't signed in. Usually within 40 minutes of the merge, or after 07:00 if you merged at night. The page can be away for a minute or two meanwhile. Write the time at the top. | Go to "If something else happens".                                                                                                                                                                                                  |
| 7   | Do the "Live checks" below, one by one.                                                                                                                                         | What the table says.                                                                                                                                                                                                                              | Wait 10 minutes and look once more. Still wrong: **go to "Rollback".**                                                                                                                                                              |

**For step 3:**

```bash
cd "$(systemctl show -p WorkingDirectory --value beara-self-deploy)" && ls deploys.log
id -un && systemctl show -p User --value beara-self-deploy
TZ=Europe/Madrid date +%H:%M
git rev-parse --short=7 HEAD
ls .deploy-hold
```

**To run a check again:** press its name. If it is still running after 20 minutes, press **Cancel workflow** (or **Cancel run**) first, and wait until it has stopped. Then press **Re-run jobs** and **Re-run failed jobs** (or **Re-run all jobs**, if that is the only choice). Do this once.

**Point of no return for the site: none.** You can go back at any time.

**Point of no return for what was in the vault: step 5, the merge.** The Pi then deletes the vault's tables. Going back brings the vault back empty.

### If something else happens

| What you see                                                                                                      | Do this                                                                                                                                                                                                                                                           |
| ----------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Telegram: "Deploying … failed: … It needs you."                                                                   | The new version is in place but doesn't work properly. Do "Go back on the Pi", under "Rollback", also if the page opens.                                                                                                                                          |
| Telegram: "Deploying … failed: … The site is back on d15bb25."                                                    | The Pi has put today's version back, and the vault's tables are still there. Do steps 1 to 3 of "Go back on GitHub", or the next merge brings this release again. Then tell Claude.                                                                               |
| Telegram: "… is not deployed: on GitHub, … did not pass."                                                         | Nothing went live, and nothing is broken. Open the [list of versions](https://github.com/itsbillw/beara_bones/commits/main), press the red cross at the top, and run the failed check again once. When it turns green, go on with step 6. Red again: tell Claude. |
| Any other message with "is not deployed", or the code OLD an hour after the merge, with any other message or none | Nothing went live, and nothing is broken. Tell Claude.                                                                                                                                                                                                            |
| The football page doesn't open, twice, 5 minutes apart                                                            | Do "Go back on the Pi", under "Rollback".                                                                                                                                                                                                                         |
| Telegram: "a page of the site failed", and its line "Page:" has "learning" in it                                  | Expected, once, if somebody opened an old vault page in the minute of the release. Carry on.                                                                                                                                                                      |
| Uptime Kuma says that an address with `/learning/` in it is down                                                  | That address is gone on purpose. Point the monitor at `itsbillw.eu/data`.                                                                                                                                                                                         |

## Live checks, straight after

The Pi's own check after a release (`/healthz`) only asks whether the site and its database answer. **It doesn't notice that you can't sign in, or that a page looks wrong. This table is how you find out.** Do checks 1 to 6 in a new private window, so that you see what a visitor sees.

| Check                                                                                                                                         | Healthy                                                                                                                                          | Actual |
| --------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------ | ------ |
| 1. [Homepage](https://itsbillw.eu)                                                                                                            | The menu says Home, Data, Services, About. No "Learning", and no "Sign in" at the top. The football card fills its row and shows a league table. |        |
| 2. [Football page](https://itsbillw.eu/data) and [About](https://itsbillw.eu/about)                                                           | A league table with club badges. The About page opens.                                                                                           |        |
| 3. [An old vault address](https://itsbillw.eu/learning/login/)                                                                                | "This page wandered off."                                                                                                                        |        |
| 4. Open [Championship 2024/25](https://itsbillw.eu/data?league=40&season=2024), press **Owner sign-in** at the very bottom, and sign in       | The same page again, Championship 2024/25, now with **Refresh pipeline** near the top.                                                           |        |
| 5. Press **Refresh pipeline.** When "Running" has gone away, look at the top row of [Recent publishes](https://itsbillw.eu/data/how-it-works) | A new row, published after you pressed, with **Tables 17**.                                                                                      |        |
| 6. Open the account menu at the top right, and press **Sign out**                                                                             | "Site admin" and "Sign out" were in the menu, and no "Learning vault". You land on the homepage, with "Owner sign-in" at the bottom again.       |        |
| 7. The homepage on your phone                                                                                                                 | Nothing runs off the side, and there is no empty gap between the cards.                                                                          |        |

If check 5 has no new row and Telegram says "Football pipeline failed", the download didn't work. That is usually the supplier, not this release. Wait 30 minutes and press again. If it fails again, tell Claude. The site works meanwhile.

If your usual browser has signed you out, just sign in again. It is no reason to go back.

## Watch for

How long: a look now and then until the second morning after the release. It holds nothing else up. Where to look: Telegram, `itsbillw.eu/data`, and "Recent publishes" at `itsbillw.eu/data/how-it-works`. Look once in the evening, and once each morning after 08:00. From 04:00 until about 05:00 it doesn't count: the nightly backup stops the database.

| Number                                                                                 | Normal | Roll back if                        |
| -------------------------------------------------------------------------------------- | ------ | ----------------------------------- |
| Telegram messages "Deploying … failed" with "It needs you"                             | 0      | 1. Use "Go back on the Pi"          |
| Times that the football page doesn't open, 5 minutes apart                             | 0      | 2 in a row. Use "Go back on the Pi" |
| Failed sign-ins with the right password, 20 minutes apart                              | 0      | 2                                   |
| Live checks that aren't healthy, looked at twice, 10 minutes apart (not check 5)       | 0      | 1                                   |
| "Football publish failed" messages in Telegram                                         | 0      | 1                                   |
| **Tables** in the top row of "Recent publishes"                                        | 17     | Any other number                    |
| "a page of the site failed" messages, without "learning" in the line "Page:"           | 0      | 2                                   |
| Nights in a row with "Off-site backup failed" or "Off-site backup crashed" in Telegram | 0      | 2. After the first, tell Claude     |

**On each of the two mornings,** the top row must be from the night before, at about 23:45. If it is older, and Telegram doesn't say "Football publish failed", tell Claude.

**What nobody tells you.** A release that works sends no message. Nor does a sign-in page that turns you away, or a page that looks wrong.

## Rollback

Do this as soon as a "roll back if" number is reached. Don't try to fix it first.

**Which one?** The football page doesn't open, or Telegram says "It needs you": "Go back on the Pi", which is faster but needs you to sign in. Otherwise: "Go back on GitHub".

**Code: Go back on GitHub** (15 to 35 minutes plus the Pi's own time, and only between 07:00 and 22:45 Spain time)

1. Open the pull request of this release and press **Revert**, near the bottom. No such button: open the page in your browser instead of the GitHub app, and sign in. You should see a new pull request, ready to create.
2. Press **Create pull request** and wait for "All checks have passed", about 10 minutes. A check that fails or hangs: see "To run a check again". If it fails again, or GitHub says that it can't revert, don't merge, and tell Claude. **This goes for `audit` too:** going back brings four packages back, and the Pi refuses the version if `audit` fails. If the site is in trouble meanwhile, use "Go back on the Pi".
3. Press **Merge pull request** and **Confirm merge**. Write down the code beside "merged commit": \_\_\_\_
4. Reload the football page now and then. Its bottom should show that code within 40 minutes. If it still shows NEW after an hour, tell Claude. If the page stops opening, do "Go back on the Pi".
5. Do "Data" below.

**Code: Go back on the Pi** (some minutes; how many on the Pi isn't known. Not between 23:30 and 05:00 Spain time)

1. Sign in to the Pi. Open the guide "When the site is down" at [its part 4, "Go back to the version before"](https://github.com/itsbillw/beara_bones/blob/78f2546fd0222c57b0d8ca05e7d45fbbbfb46be0/docs/deployment.md#4-go-back-to-the-version-before), and follow it from its first line.
2. It uses two codes. **LIVE is NEW,** the one from step 5 of the release. **GOOD must come out as `d15bb25`.** If it doesn't, stop and tell Claude.
3. Part 4 asks whether the database changed. For this release it lists `beara_bones/home/migrations/0002_drop_learning_vault.py` and six files in `beara_bones/learning/`, and nothing else. That means: **it is safe to go on,** as the guide says at that line. Anything else in the list: [stop, as the guide says](https://github.com/itsbillw/beara_bones/blob/78f2546fd0222c57b0d8ca05e7d45fbbbfb46be0/docs/deployment.md#what-stop-means).
4. Follow part 4 to its end. It has you press **Revert** on GitHub too, and then takes the pause off. Don't leave that out: no later release goes live without it.
5. Do "Data" below.

**Settings**

1. Nothing to do. If you had already taken the vault's three settings out (steps 21 and 22 of the clean-up), leave them out: the version before uses the same names by itself.

**Data**

1. **You haven't begun the clean-up:** nothing to do. The version before makes the vault's tables again by itself, empty.
2. **You have done step 15 of the clean-up, which deletes the vault's bucket** (its folder in the file store)**:** make an empty one the same day, or the nightly off-site backup fails. [The guide has the commands](https://github.com/itsbillw/beara_bones/blob/78f2546fd0222c57b0d8ca05e7d45fbbbfb46be0/docs/deployment.md#the-learning-vaults-removal-once-after-the-release-that-removes-it), and so does the pull request.
3. **Don't restore a copy of the database.** Nothing here needs it, and it would lose what has been added since.

**How you know the rollback worked:** the football page opens, its bottom shows the version that you went back to, and "Learning" is in the menu again. [The vault's sign-in page](https://itsbillw.eu/learning/login/) opens. The next morning there is no "Off-site backup failed" in Telegram.

**What is lost by rolling back:** nothing that the site uses. The vault is empty: its titles, tags, stars and invitations went with the release. They are only in copies of the database from before it: the Pi keeps its newest ten, and off-site copies stay for 90 days. This page and the other papers of this release leave the project too. Your lasting link and the pull request keep them.

**To remove the vault again after that, ask Claude. Don't press Revert on the revert.** The site would lose the vault's pages, but its tables would stay. [The guide says why](https://github.com/itsbillw/beara_bones/blob/78f2546fd0222c57b0d8ca05e7d45fbbbfb46be0/docs/deployment.md#the-learning-vaults-removal-once-after-the-release-that-removes-it).

## Clean up

Once a nightly backup from after the release is off the Pi, and the site works, delete the vault's old files with [the clean-up list](clean-up.md). It takes about half an hour, on the Pi, between 08:00 and 20:00.

**It can't be undone from its step 6 on.** So don't begin it while you have any doubt about the release.

## Text for the pull request

Going back takes the guide's section about the vault out of the project. So the pull request has to hold it. Claude puts the code of the version that holds this page in place of `PLAN-CODE`, checks that both links open, and pastes this in:

````markdown
The learning vault goes: its pages, its links and its seven tables. The owner signs in through **Owner sign-in**, at the bottom of every page.

**Save this link on your phone. It works even after going back:** [the deployment plan](https://github.com/itsbillw/beara_bones/blob/PLAN-CODE/docs/releases/remove-learning-vault/deployment-plan.md). Follow it from its first line, and don't merge without it.

- **Merging puts this live within about 40 minutes.** Check first that `audit` is green: GitHub lets you merge without it, but the Pi then refuses the version.
- **The Pi can't go back by itself this time,** because the release changes the database. Going back by hand is safe.
- **What was in the vault is gone after the merge.** Going back brings the vault back empty.
- No new setting, key, service or cost.

## Going back

The version to go back to is `d15bb25`.

- **The football page doesn't open, or Telegram says "It needs you":** sign in to the Pi and follow [part 4 of "When the site is down"](https://github.com/itsbillw/beara_bones/blob/78f2546fd0222c57b0d8ca05e7d45fbbbfb46be0/docs/deployment.md#4-go-back-to-the-version-before) from its first line. Not between 23:30 and 05:00 Spain time. It lists `0002_drop_learning_vault.py` and six files in `beara_bones/learning/`: that is safe. If it lists anything else, stop.
- **Anything else:** press **Revert** on this page, press **Create pull request**, wait until all checks have passed, and merge it. The Pi releases it between 07:00 and 22:45 Spain time.

**If the clean-up had already deleted the vault's bucket,** make an empty one the same day, or the nightly off-site backup fails. On the Pi, `garage key list` shows the name of the site's key. Put it in place of `beara-bones`:

```bash
garage bucket create learning
garage bucket allow --read --write --owner learning --key beara-bones
```

Good: the last answer shows your key with "RWO". "Permission denied": put `sudo` and a space in front of each command. Anything else: see [the guide](https://github.com/itsbillw/beara_bones/blob/78f2546fd0222c57b0d8ca05e7d45fbbbfb46be0/docs/deployment.md#the-learning-vaults-removal-once-after-the-release-that-removes-it).

**Until the next nightly backup has run,** the restore test (`make restore-test`) fails if you start it by hand. That is expected.

**To remove the vault again later, don't press Revert on the revert.** The database remembers the change by its file name and would skip it, so the seven tables would stay. Ask a Claude Code session to do it, and show it this paragraph: `beara_bones/home/migrations/0002_drop_learning_vault.py` needs a new name.
````

## What was tried

On 28 December 2026 an AI rehearsed this on a private copy on another computer, with version `78f2546`. It used the Pi's own release script, the site's live kind of settings, a real database with a note, a tag and an invitation in the vault, and a made-up league. GitHub, Telegram and the program that starts the site were stand-ins. **None of it was done on the Pi, by a person or with GitHub's Revert button.** The Pi is slower, so its times will be longer.

| Tried                                                  | Result                                                                                                                                                                                |
| ------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| The release                                            | Worked, in 14 seconds. The site was away for under 3 of them. The seven tables and Django's notes about them went. The football tables were as before                                 |
| Signing in and out                                     | A sign-in from before the release still worked after it. "Owner sign-in" led back to the same league and season, and "Sign out" to the homepage. Five wrong passwords locked the page |
| A football update after it                             | Worked, with 17 tables                                                                                                                                                                |
| Going back as "Go back on GitHub" does                 | Worked, in 15 seconds. The files were those of `d15bb25`, the vault opened, empty, and the football tables were as before                                                             |
| A release that can't start                             | The script said "It needs you" and left the new version in place, with the site down                                                                                                  |
| Going back from there with the guide's part 4          | GOOD came out as `d15bb25`, and the list of files was as this plan says. The site was back, and stayed so after the pause was off                                                     |
| Pressing Revert on the revert                          | The vault's pages went, but its seven empty tables stayed, as the guide warns                                                                                                         |
| Putting back the database copy made during the release | Worked, with the vault's rows in it                                                                                                                                                   |

The background worker and Dagster weren't part of it, and nor was the nightly off-site backup.

## Afterwards

Result, times, surprises, and one thing to improve:
