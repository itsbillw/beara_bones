# Deployment plan: the correct table and shared ratings

**Version being released (commit):** \_\_\_\_ (NEW: write it down at step 4). It brings in the branch `claude/kind-bohr-iinfi2`. The last version of it that was checked: `29b20ed`. Only papers have changed since
**Version to go back to (commit):** `cf458b1` (OLD)
**Planned date and time:** \_\_\_\_, between 08:00 and 12:00 Spain time, on a day when you can sign in to the Pi
**Merged at:** \_\_\_\_ **Live at:** \_\_\_\_ **Data updated at:** \_\_\_\_
**Person releasing:** the owner, alone. No step rests on asking somebody else.
**Your link to this page:** \_\_\_\_ (Claude gives you a lasting link once this page is saved on GitHub)

Going back takes this page out of the project. The lasting link goes on working, so save it on your phone. The steps are also in the pull request's text.

"Tell Claude" means: change nothing more, open a Claude Code session on this project, and paste in what you see. Never paste passwords, keys, the `.env` file or members' details. A **code** is the seven characters that name a version. The football page **opens** when you see its league table at `itsbillw.eu/data`. Type that address without a slash at the end.

## In plain English

**What changes.** The league table takes off the points that a league took off a club, and says why in a footnote. Finished seasons say "Final table" and mark the champion (C), the clubs that went up (P) and those that went down (R). The coloured places fit each season's rules. The Premier League and the Championship share one rating scale, so a club's rating line goes on when it moves between them.

**It arrives in two parts.** The new version goes live by itself after the merge, and the page then looks almost as it does today. Most of what is new shows after the next football update, which you start yourself at step 6.

**What it doesn't do yet.** Nothing notices a new points deduction by itself: somebody has to add it to the list. In Spain and Italy a few clubs level on points may be in another order than in the official table, and a line under the table says so.

**The worst that could realistically happen.** The new version doesn't start, and the whole site stays down until you sign in to the Pi. **The Pi can't go back by itself this time,** because this release adds two notes to the database's list of changes, and that always turns the automatic way back off. They change no existing table, so going back by hand is safe. The next worst: the football update fails, and every league keeps its old scores until you go back.

There is no new setting, key, service or cost. No table that members use changes, and nothing they saved is touched.

## Before

- [ ] All automated checks are green. _They passed on another computer on 28 December 2026, on version `29b20ed`: see the evidence, in git: `git show f9398f3:docs/releases/table-and-ratings/evidence.md`. Only papers have changed since. The test against a real file store and the check for known faults in packages weren't run there. No package changes in this release. GitHub's own checks run on the final version when the pull request opens: step 3._
- [x] Evidence approved by the person releasing
- [ ] Tried on staging by the person releasing. _Not possible: there is no staging copy._
- [ ] Rollback rehearsed on staging. Date: \_\_\_\_ Time taken: \_\_\_\_ _Not rehearsed, neither on a staging copy nor on the Pi. On 28 December 2026 an AI tried it on a private copy on another computer: see "What was tried"._
- [ ] Backup taken and restore tested (if data changes). Date: \_\_\_\_ _The Pi copies the database by itself during each release. No step here needs that copy. Whether a restore test has ever passed on the Pi isn't known here._
- [ ] New settings and keys added to live. _None._
- [ ] Anyone affected has been told, using stakeholder-summary.md. _There is no list of people to tell._
- [x] You have read the words and sources of [the nine lines about named clubs](../../points-deductions.md#nine-lines-that-say-something-serious-about-a-club), such as "match-fixing case", and you are happy that the site says them in public.
- [ ] You have saved two links on your phone: the lasting one to this page, and [the guide "When the site is down"](https://github.com/itsbillw/beara_bones/blob/main/docs/deployment.md#when-the-site-is-down).

## Release steps

Merge nothing else until "Watch for" is over.

| #   | Do exactly this                                                                                                                                                                                           | You should see                                                                                                                                                                                                   | If you don't                                                                                                                                                                              |
| --- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | Open `itsbillw.eu/data` and scroll to the very bottom. Then open `itsbillw.eu/data/how-it-works` and find the table "Recent publishes".                                                                   | "Version `cf458b1`". In the table's top row: published less than a day ago, **Tables 15**. Write down two more numbers of that row: Rows \_\_\_\_ Total \_\_\_\_                                                 | Don't merge. Tell Claude.                                                                                                                                                                 |
| 2   | **Check that you can sign in to the Pi.** Sign in and paste the box "For step 2" below.                                                                                                                   | `deploys.log`, the same name twice, the time in Spain, `cf458b1`, and then "No such file" for `.deploy-hold`.                                                                                                    | Two different names: sign in as the second one and try again. `.deploy-hold` alone on the last line: releases are paused. For that or anything else, don't merge, and tell Claude.        |
| 3   | On GitHub, open the pull request of this release. Scroll to the box with the checks.                                                                                                                      | "All checks have passed", usually after about 10 minutes.                                                                                                                                                        | Still running after 20 minutes, or failed: see "To run a check again" below. Failed again: tell Claude.                                                                                   |
| 4   | **Between 08:00 and 12:00,** press **Merge pull request**, then **Confirm merge**. If the button has other words, press the small arrow beside it and choose "Create a merge commit" first.               | A purple "Merged" label, and "merged commit" with a code. That code is NEW. Write it and the time at the top.                                                                                                    | Grey button: the lines above it say why. Tell Claude. Don't use any "bypass" option.                                                                                                      |
| 5   | Wait 10 minutes, then reload `itsbillw.eu/data` every few minutes. Look at the very bottom.                                                                                                               | "Version" with the code NEW, usually within 40 minutes of the merge. The page can be away for a minute or two meanwhile. The table looks as before, **without footnotes or letters**. Write the time at the top. | Go to "If something else happens". **Don't go on to step 6** while the code OLD shows.                                                                                                    |
| 6   | **Wait 5 more minutes.** Sign in on the site, open `itsbillw.eu/data`, and press **Refresh pipeline** at the top. If the page doesn't show the button, use the one at `itsbillw.eu/admin/data/pipeline/`. | "Starting…", then "Running", with a count such as "Running 3/7". It takes some minutes. When "Running" goes away, the update is over. No message says so.                                                        | "Pipeline is already running": wait until "Running" goes away, and press again. "The refresh hasn't started", or still "Running" after 45 minutes: tell Claude. The site works meanwhile. |
| 7   | Open `itsbillw.eu/data/how-it-works` again and look at the top row of "Recent publishes".                                                                                                                 | Published after you pressed the button, and **Tables 17**. Rows: at least 100 more than you wrote down. Write the time at the top. **With 17, go on, whatever Telegram says about a league.**                    | Go by the table "If step 7 doesn't say 17".                                                                                                                                               |
| 8   | Do the "Live checks" below, one by one.                                                                                                                                                                   | What the table says.                                                                                                                                                                                             | Wait 10 minutes, open the same link again, and look once more. Still wrong: **go to "Rollback".**                                                                                         |

**For step 2:**

```bash
cd "$(systemctl show -p WorkingDirectory --value beara-self-deploy)" && ls deploys.log
id -un && systemctl show -p User --value beara-self-deploy
TZ=Europe/Madrid date +%H:%M
git rev-parse --short=7 HEAD
ls .deploy-hold
```

**To run a check again:** press its name. If it is still running after 20 minutes, press **Cancel workflow** (or **Cancel run**) first, and wait until it has stopped. Then press **Re-run jobs** and **Re-run failed jobs** (or **Re-run all jobs**, if that is the only choice). Do this once.

**Point of no return:** none.

### What you see after step 5, and what only after step 7

**New at once, everywhere:**

- A club's "On pace for" counts all the games it really has, and goes away once its season is over.
- Goal differences below zero have a real minus sign.
- When a score on the fixtures card may be out of date, the card says "Scores aren't live. This page updates once a night." The tile at the top says "Scores update once a night".
- "Also coming up" gives the kick-off time.
- Play-off rounds have short names, such as "Semi-final".
- There is a "See the play-offs" link under the last matchweek.
- With a keyboard, opening a club takes you to its name, and Back returns you to the link you pressed.

**New at once, on phones:** the weekday above each date on the card, a slightly wider table, the last three results under Form instead of five on the narrowest phones (up to 380 pixels wide), and "scroll for chances" above the projected finish.

**Only after the update of step 6:** the asterisks, letters, footnotes and notes, the lower points, the new coloured places, "won on the pitch", and the joined ratings with their new caption.

### If step 7 doesn't say 17

Take the first row that fits.

| What you see                                                             | Do this                                                                                                                                                                                                                                                                                   |
| ------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Telegram says "Football publish failed"                                  | **Go to "Rollback".** The site still works, with its old data.                                                                                                                                                                                                                            |
| The top row is newer than your press of the button, and says 15          | The update ran with the old version. Wait 5 minutes and do steps 6 and 7 once more. 15 again: **go to "Rollback".**                                                                                                                                                                       |
| Telegram says "Football pipeline failed", and the top row is the old one | The download didn't work. Going back wouldn't help. Wait 30 minutes and do steps 6 and 7 once more. If it fails again, tell Claude. The page works without the new parts. The update tries again by itself at 23:45: look at step 7 the next morning, and go on from there if it says 17. |
| Nothing in Telegram, and the top row is the old one                      | Wait 10 minutes and look again. Still the old one: tell Claude.                                                                                                                                                                                                                           |
| Anything else                                                            | Tell Claude.                                                                                                                                                                                                                                                                              |

### If something else happens

| What you see                                                                                                      | Do this                                                                                                                                                                                                                                                                    |
| ----------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Telegram: "Deploying … failed: … It needs you."                                                                   | The new version is in place but doesn't work properly. Do "Go back on the Pi", under "Rollback", also if the page opens.                                                                                                                                                   |
| Telegram: "Deploying … failed: … The site is back on cf458b1."                                                    | The Pi has put today's version back. Do steps 1 to 3 of "Go back on GitHub", or the next merge brings this release again. Then tell Claude.                                                                                                                                |
| Telegram: "… is not deployed: on GitHub, … did not pass."                                                         | Nothing went live, and nothing is broken. Open the [list of versions](https://github.com/itsbillw/beara_bones/commits/main), press the red cross at the top, and run the failed check again once. When it turns green, go on with step 5. Red again: tell Claude.          |
| Any other message with "is not deployed", or the code OLD an hour after the merge, with any other message or none | Nothing went live, and nothing is broken. Tell Claude. Don't press **Refresh pipeline**.                                                                                                                                                                                   |
| The football page doesn't open, twice, 5 minutes apart                                                            | Do "Go back on the Pi", under "Rollback".                                                                                                                                                                                                                                  |
| Telegram: "a page of the site failed", and its line "Page:" has "data", "football" or "address not known" in it   | One such message during the update can be a false alarm: somebody loaded the page just as the tables changed. Finish the live checks. If all are healthy, carry on, and show Claude the message later. If one isn't, or a second such message comes, **go to "Rollback".** |
| Telegram: "a page of the site failed", with another page                                                          | It isn't about this release. Tell Claude, and carry on.                                                                                                                                                                                                                    |
| One points deduction is wrong, or its words are                                                                   | It is no reason to go back. Tell Claude: it is one line in [the list](../../pipeline.md#points-taken-off-a-club).                                                                                                                                                          |
| An update fails after you have gone back and merged again, with "columns specification is missing"                | Tell Claude. A saved working file has to go: [the guide](https://github.com/itsbillw/beara_bones/blob/main/docs/deployment.md#operations) says which, under "An update that fails after going back".                                                                       |

## Live checks, straight after

Open each by its link, so that you see the newest page. On a phone, the table shows three-letter codes, given here in brackets. The Pi's own check after a release (`/healthz`) only asks whether the site and its database answer. **It doesn't notice a broken football page, so this table is how you find out.**

| Check                                                                                                            | Healthy                                                                                                                                                                                                      | Actual |
| ---------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------ |
| [Homepage](https://itsbillw.eu)                                                                                  | Its football card shows a league table.                                                                                                                                                                      |        |
| [Football page](https://itsbillw.eu/data)                                                                        | A league table, and no empty box anywhere below it.                                                                                                                                                          |        |
| [Championship 2026/27](https://itsbillw.eu/data?league=40&season=2026)                                           | "Southampton \*" (SOU). Under the table: "Southampton: 4 points taken off (spied on opponents' training)". The colours' key has "1–2 Automatic promotion", "3–8 Promotion play-offs" and "22–24 Relegation". |        |
| [Championship 2024/25](https://itsbillw.eu/data?league=40&season=2024)                                           | "Final table" above the table. Leeds (LEE) first, with C and P. Burnley (BUR) second, with P. Luton, Plymouth and Cardiff at the bottom, each with R.                                                        |        |
| The same page: press Leeds in the table, look at the rating chart at the end of the page that opens, then reload | One unbroken line from 2011/12 to now. Under it: "Championship seasons shown: 2011/12 to 2019/20, 2023/24 and 2024/25." The same after the reload.                                                           |        |
| [Championship 2021/22](https://itsbillw.eu/data?league=40&season=2021)                                           | Derby (DER) 23rd with 34 points, an asterisk and R. In "The season race", Derby's line dips below zero once, at matchweek 9.                                                                                 |        |
| [Championship 2025/26](https://itsbillw.eu/data?league=40&season=2025)                                           | Sheffield Wednesday (SWE) last, with 0 points, an asterisk and R. No empty box on the page.                                                                                                                  |        |
| The same page: drag the slider under "The season race" to about the middle                                       | Sheffield Wednesday's points in the table are below zero, with a minus sign. They are at every matchweek from 12 to 45.                                                                                      |        |
| [Premier League 2023/24](https://itsbillw.eu/data?league=39&season=2023)                                         | Everton (EVE) 15th with 40 points. Under the table: Everton 8 points taken off, Nottingham Forest 4.                                                                                                         |        |
| [Ligue 1 2019/20](https://itsbillw.eu/data?league=61&season=2019)                                                | "Final table". The note under the table ends with "The relegation play-off was called off, so Nîmes, in 18th, stayed up."                                                                                    |        |
| The Championship 2026/27 page again, on your phone                                                               | The table fits the screen, and the line about Southampton can be read.                                                                                                                                       |        |

"Actual" is for what you saw. If a club's exact name is cut short on a phone, that doesn't count as wrong.

**Two more things to read. Neither is a reason to go back.**

- **Total,** in the row from step 7: the seconds that building and publishing the tables took. It was between 82 and 90 on 27 December 2026, so between 86 and 94 is expected now. Over 90 is no reason to go back: it means that speeding up the update comes next. Tell Claude.
- **Dagster,** the tool that runs the nightly update, if you can open it: look at the tables `fct_points_deductions` and `fct_standings_by_round`. There should be no warning on either. If there is one, [this list](../../pipeline.md#the-nightly-warnings-about-the-lists) says what it means.

## Watch for

How long: until the second morning after the release. Where to look: Telegram, `itsbillw.eu/data`, and "Recent publishes" at `itsbillw.eu/data/how-it-works`. Look once in the evening, and once each morning after 08:00. From 04:00 until about 05:00 it doesn't count: the nightly backup stops the database.

| Number                                                                             | Normal                                       | Roll back if                               |
| ---------------------------------------------------------------------------------- | -------------------------------------------- | ------------------------------------------ |
| Telegram messages "Deploying … failed" with "It needs you"                         | 0                                            | 1. Use "Go back on the Pi"                 |
| Times that the football page doesn't open, 5 minutes apart                         | 0                                            | 2 in a row. Use "Go back on the Pi"        |
| "Football publish failed" messages in Telegram                                     | 0                                            | 1                                          |
| **Tables** in the top row of "Recent publishes", once step 7 is done               | 17                                           | Any other number                           |
| Live checks that aren't healthy, looked at twice, 10 minutes apart                 | 0                                            | 1                                          |
| Boxes below the league table that are empty, looked at twice, 10 minutes apart     | 0                                            | 1                                          |
| "a page of the site failed" messages about the football page (see the table above) | 0. One during an update can be a false alarm | 2                                          |
| **Total** in the top row of "Recent publishes"                                     | Between 86 and 94 seconds                    | Never for this alone. Over 90: tell Claude |

**On each of the two mornings,** the top row must be from the night before, at about 23:45. If it is older, and Telegram doesn't say "Football publish failed", tell Claude.

**What nobody tells you.** No message comes about a fault on a visitor's own screen, a wrong place, a wrong number of points or a missing deduction. Only a look at the page finds those.

**On the second morning, after the nightly update, compare our points with the supplier's.** This is optional and changes nothing on the site. Never do it between 23:30 and 05:00 Spain time. Sign in to the Pi and type:

```bash
cd "$(systemctl show -p WorkingDirectory --value beara-self-deploy)/beara_bones"
uv run --no-dev python manage.py compare_points --league 40 --season 2019
```

You should see a last line that begins with "Compared 1 of 1", and no Wigan. If it stops, it says why. Anything but that last line, or Wigan in the list: tell Claude. Nobody has run this against the real supplier yet. [The guide to this command](../../pipeline.md#compare-our-points-with-the-suppliers) says how to compare the other seasons.

## Rollback

Do this as soon as a "roll back if" number is reached. Don't try to fix it first.

**Which one?** The football page doesn't open, or Telegram says "It needs you": "Go back on the Pi", which is faster but needs you to sign in. Otherwise: "Go back on GitHub".

**Code: Go back on GitHub** (15 to 35 minutes plus the Pi's own time, and only between 07:00 and 22:45 Spain time)

1. Open the pull request of this release and press **Revert**, near the bottom. No such button: open the page in your browser instead of the GitHub app, and sign in. You should see a new pull request, ready to create.
2. Press **Create pull request** and wait for "All checks have passed", about 10 minutes. **If a check is still running after 20 minutes, it has probably got stuck:** the version that you go back to has a test that sometimes does. Stop it and run it again, as under "To run a check again". If it fails or sticks again, or GitHub says that it can't revert, tell Claude. If the site is in trouble meanwhile, use "Go back on the Pi".
3. Press **Merge pull request** and **Confirm merge**. Write down the code beside "merged commit": \_\_\_\_
4. Reload the football page now and then. Its bottom should show that code within 40 minutes. If it still shows NEW after an hour, open the [list of versions](https://github.com/itsbillw/beara_bones/commits/main): a red cross or a yellow dot at the top is that same test, so run it again once. Otherwise tell Claude. If the page stops opening, do "Go back on the Pi".
5. Do "Data" below.

**Code: Go back on the Pi** (some minutes; how many on the Pi isn't known. Not between 23:30 and 05:00 Spain time)

1. Sign in to the Pi. Open the guide "When the site is down" at [its part 4, "Go back to the version before"](https://github.com/itsbillw/beara_bones/blob/main/docs/deployment.md#4-go-back-to-the-version-before), and follow it from its first line.
2. It uses two codes. **LIVE is NEW,** the one from step 4 of the release, also if the football page still shows OLD. **GOOD must come out as `cf458b1`.** If it doesn't, stop and tell Claude.
3. Part 4 asks whether the database changed. For this release it lists two files, whose names begin with `0014` and `0015`. The next question prints `migrations.CreateModel` and `migrations.Migration`, and nothing else. That means: **it is safe to go on.** Anything else: [stop, as the guide says](https://github.com/itsbillw/beara_bones/blob/main/docs/deployment.md#what-stop-means).
4. Follow part 4 to its end. It has you press **Revert** on GitHub too, and then takes the pause off. Don't leave that out: no later release goes live without it. If a check gets stuck there, see step 2 of "Go back on GitHub".
5. Do "Data" below.

**Settings**

1. Nothing to do: this release has no new settings.

**Data**

1. When the bottom of the football page shows OLD, or the code of the merge that took the release out, wait 5 minutes. Then press **Refresh pipeline**, as in step 6. Until that update has run, the page works, but shows the lower points without a footnote, and the new ratings with the old words.
2. Look at the top row of "Recent publishes": it should be new, and say **Tables 15**. If not, wait 10 minutes and look again. Still not: tell Claude.
3. Leave the rest alone. Two extra tables stay in the database and the renamed lists in the data file, and nothing reads them. **Don't restore a copy of the database:** that would lose what members saved since it was made.

**How you know the rollback worked:** the football page opens, its bottom shows the version that you went back to, the Championship 2026/27 has no asterisk and no line about Southampton, and "Recent publishes" says 15. The next morning there is a new row from the night, also with 15.

**What is lost by rolling back:** the points deductions, the letters and notes, the new coloured places and the joined ratings. Nothing that members saved, and no football data. This page and the other papers of this release leave the project too; your lasting link and the pull request keep them. If this is merged again later, the new parts stay hidden until the next **Refresh pipeline**.

## What was tried

On 28 December 2026 an AI rehearsed this on a private copy on another computer, with 109 real seasons, a real database and one project folder updated in place, as on the Pi. At each step it asked for the homepage, the "How this works" page and every season's page and data: about 340 addresses. **None of it was done on the Pi, by a person or with GitHub's Revert button.** The Pi's release script, Telegram and a release that can't start weren't part of it. The script hasn't changed since the last release, when they were. Everything in the table below was tried on `2c2320e`. The first two lines were tried again on `83d60a0`, which changed a few words of the site.

| Tried                                     | Result                                                                                                                            |
| ----------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------- |
| The release, before the update            | Two changes added to the database's list. Every page opened. The seasons' data was as before, with empty places for the new facts |
| The update after it                       | "17 tables". Every page opened. All 109 seasons had the new facts, and both English leagues the shared ratings                    |
| Taking the release out, before the update | Every page opened, with no empty box and no error in the browser on the six pages looked at                                       |
| The update after that                     | "15 tables". All 228 data answers were exactly as before the release                                                              |
| Merging it again                          | Every page opened. The new parts stayed hidden until the update, then came back, exactly as the first time                        |
| Two folders sharing one data file         | Tried the same day by the AI that built this, with made-up seasons: it worked                                                     |

## Afterwards

Result, times, surprises, and one thing to improve:
