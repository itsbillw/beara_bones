# Deployment plan: fixtures and results card

**Version being released (commit):** \_\_\_\_ (write it down at step 4)
**Version to go back to (commit):** `f97c623`
**Planned date and time:** \_\_\_\_, between 08:00 and 12:00 Spain time, on a day when you can sign in to the Pi
**Merged at:** \_\_\_\_ **Live at:** \_\_\_\_ **Data updated at:** \_\_\_\_
**Person releasing:** the owner, alone. No step rests on asking somebody else.
**Your link to this page:** [this page, as saved on GitHub](https://github.com/itsbillw/beara_bones/blob/abbe1591adef208d309bfbf70e8aeb31f8eb01da/docs/releases/fixtures-widget/deployment-plan.md)

Going back takes this page out of the project. The link above goes on working, so save it on your phone. The steps are also in the pull request's text.

"Show Claude" means: change nothing more, open a Claude Code session on this project, and paste in what you see. Never paste passwords, keys, the `.env` file or members' details. A **code** is the seven characters that name a version. The football page **opens** when you see its league table at `itsbillw.eu/data`. Type that address without a slash at the end: with one, it says "Page not found".

## In plain English

**What changes.** The football page gets a "Fixtures and results" card, between the league table and the projected finish. It shows one matchweek at a time, the play-offs, and the clubs that went up and down. Eight clubs get a new three-letter code. The tiles at the top of the page have a few new words.

**It arrives in two parts.** The new version goes live first, and the page looks as it does today. The card appears after the next football update, which you start yourself at step 6.

**What it doesn't do yet.** No live scores, no penalty shoot-out scores and no points deductions. So the league table can disagree with the card about who went down.

**The worst that could realistically happen.** The new version doesn't start, and the whole site stays down until you sign in to the Pi. **The Pi can't go back by itself this time,** because this release adds two notes to the database's list of changes. The next worst: the football update fails, and every league keeps its old scores until you go back.

There is no new setting, key, service or cost. No table that exists today changes, and nothing that members saved is touched.

## Before

- [ ] All automated checks are green. _They ran on this computer, not yet on GitHub. GitHub runs them when the pull request opens. The check for known faults in packages couldn't run here. No package changes in this release._
- [x] Evidence approved by the person releasing. _27 December 2026, as it is._
- [ ] Tried on staging by the person releasing. _Not possible: there is no staging copy._
- [ ] Rollback rehearsed on staging. Date: \_\_\_\_ Time taken: \_\_\_\_ _Not rehearsed, neither on a staging copy nor on the Pi. On 27 December 2026 an AI tried it on a private copy on another computer: see "What was tried"._
- [ ] Backup taken and restore tested (if data changes). Date: \_\_\_\_ _The Pi copies the database by itself before each release. No step here needs that copy. Whether a restore test has ever passed on the Pi isn't known here._
- [ ] New settings and keys added to live. _None._
- [ ] Anyone affected has been told, using stakeholder-summary.md. _It is [written](stakeholder-summary.md). There is no list of stakeholders._
- [ ] You have read [the source for the note about Southampton](https://global.espn.com/football/story/_/id/48818048/southampton-expelled-championship-playoffs-spygate-middlesbrough), and you are happy with the sentence. The site will say in public: "Southampton won their semi-final but were then expelled, so Middlesbrough played in the final."
- [ ] You have saved two links on your phone: the one to this page, and [the guide "When the site is down"](https://github.com/itsbillw/beara_bones/blob/main/docs/deployment.md#when-the-site-is-down).

## Release steps

Merge nothing else until "Watch for" is over.

| #   | Do exactly this                                                                                                                                                                                           | You should see                                                                                                                                                                                        | If you don't                                                                                                                                                                              |
| --- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | Open `itsbillw.eu/data` and scroll to the very bottom. Then open `itsbillw.eu/data/how-it-works` and find the table "Recent publishes".                                                                   | "Version `f97c623`". In the table's top row: published less than a day ago, **Tables 12**. Write down the other numbers of that row: Rows \_\_\_\_ Total \_\_\_\_                                     | Don't merge. Show Claude.                                                                                                                                                                 |
| 2   | **Check that you can sign in to the Pi.** Sign in and paste the box "For step 2" below.                                                                                                                   | `deploys.log`, the same name twice, the time in Spain, `f97c623`, and then "No such file" for `.deploy-hold`.                                                                                         | Two different names: sign in as the second one and try again. `.deploy-hold` alone on the last line: releases are paused. For that or anything else, don't merge, and show Claude.        |
| 3   | On GitHub, open the pull request of this release. Scroll to the box with the checks.                                                                                                                      | "All checks have passed". They take about 10 minutes.                                                                                                                                                 | Still running: wait. Failed: run it again once (see below). Failed again: show Claude.                                                                                                    |
| 4   | **Between 08:00 and 12:00,** press **Merge pull request**, then **Confirm merge**. If the button has other words, press the small arrow beside it and choose "Create a merge commit" first.               | A purple "Merged" label, and "merged commit" with a code. Write the code and the time at the top.                                                                                                     | Grey button: the lines above it say why. Show Claude. Don't use any "bypass" option.                                                                                                      |
| 5   | Wait 10 minutes, then reload `itsbillw.eu/data` every few minutes. Look at the very bottom.                                                                                                               | "Version" with the code from step 4, usually within 40 minutes of the merge. The page looks as before, **without the card**. It can be away for a minute or two meanwhile. Write the time at the top. | Go to "If something else happens". **Don't go on to step 6** while the old code shows.                                                                                                    |
| 6   | **Wait 5 more minutes.** Sign in on the site, open `itsbillw.eu/data`, and press **Refresh pipeline** at the top. If the page doesn't show the button, use the one at `itsbillw.eu/admin/data/pipeline/`. | "Starting…", then "Running" with a count, such as "Running 3/7". It takes some minutes; how many isn't known. When "Running" goes away, the update is over. No message says so.                       | "Pipeline is already running": wait until "Running" goes away, and press again. "The refresh hasn't started", or still "Running" after 45 minutes: show Claude. The site works meanwhile. |
| 7   | Open `itsbillw.eu/data/how-it-works` again and look at the top row of "Recent publishes".                                                                                                                 | Published after you pressed the button. **Tables 15**. Rows: more than you wrote down. Total: a little more than you wrote down. Write the time at the top.                                           | Go by the table "If step 7 doesn't say 15".                                                                                                                                               |
| 8   | Do the "Live checks" below, one by one.                                                                                                                                                                   | What the table says.                                                                                                                                                                                  | Wait 10 minutes, open the same link again, and look once more. Still wrong: **go to "Rollback".**                                                                                         |

**For step 2:**

```bash
cd "$(systemctl show -p WorkingDirectory --value beara-self-deploy)" && ls deploys.log
id -un && systemctl show -p User --value beara-self-deploy
TZ=Europe/Madrid date +%H:%M
git rev-parse --short=7 HEAD
ls .deploy-hold
```

**To run a failed check again:** press its name, then **Re-run jobs** and **Re-run failed jobs**. Do this once.

**Point of no return:** none.

### If step 7 doesn't say 15

Take the first row that fits.

| What you see                                                             | Do this                                                                                                                                                                                                                                                                              |
| ------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Telegram says "Football publish failed"                                  | **Go to "Rollback".** The site still works, with its old data.                                                                                                                                                                                                                       |
| The top row is newer than your press of the button, and says 12          | The update ran with the old version. Wait 5 minutes and do steps 6 and 7 once more. 12 again: **go to "Rollback".**                                                                                                                                                                  |
| Telegram says "Football pipeline failed", and the top row is the old one | The download didn't work. Going back wouldn't help. Wait 30 minutes and do steps 6 and 7 once more. If it fails again, show Claude. The page works without the card. The update tries again by itself at 23:45: look at step 7 the next morning, and go on from there if it says 15. |
| Nothing in Telegram, and the top row is the old one                      | Wait 10 minutes and look again. Still the old one: show Claude.                                                                                                                                                                                                                      |

### If something else happens

| What you see                                                                                                    | Do this                                                                                                                                                                                                                                                                    |
| --------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Telegram: "Deploying … failed: … It needs you."                                                                 | The new version is in place but doesn't work. Do "Go back on the Pi", under "Rollback".                                                                                                                                                                                    |
| Telegram: "Deploying … failed: … The site is back on f97c623."                                                  | The Pi has put today's version back. Do steps 1 to 3 of "Go back on GitHub", or the next merge brings this release again. Then show Claude the message.                                                                                                                    |
| Telegram: "… is not deployed: on GitHub, … did not pass."                                                       | Nothing went live, and nothing is broken. Open the [list of versions](https://github.com/itsbillw/beara_bones/commits/main), press the red cross at the top, and run the failed check again once. When it turns green, go on with step 5. Red again: show Claude.          |
| Any other message with "is not deployed", or the old code an hour after the merge                               | Nothing went live, and nothing is broken. Show Claude.                                                                                                                                                                                                                     |
| The football page doesn't open, twice, 5 minutes apart                                                          | Do "Go back on the Pi", under "Rollback".                                                                                                                                                                                                                                  |
| Telegram: "a page of the site failed", and its line "Page:" has "data", "football" or "address not known" in it | One such message during the update can be a false alarm: somebody loaded the page just as the tables changed. Finish the live checks. If all are healthy, carry on, and show Claude the message later. If one isn't, or a second such message comes, **go to "Rollback".** |
| Telegram: "a page of the site failed", with another page                                                        | It isn't about this card. Show Claude, and carry on.                                                                                                                                                                                                                       |
| An update fails after you have gone back and merged again, with "columns specification is missing"              | Sign in to the Pi, type `rm /srv/beara_bones/data/football/dbt/target/partial_parse.msgpack`, and press **Refresh pipeline** again. It is a saved working file, which the update makes anew. If your project is in another folder, use that one.                           |

## Live checks, straight after

Open each by its link, so that you see the newest page. The Pi's own check after a release only asks whether the site and its database answer. **It doesn't notice a broken football page, so this table is how you find out.**

| Check                                                                  | Healthy                                                                                                                                                                                                                               | Actual |
| ---------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------ |
| [Homepage](https://itsbillw.eu)                                        | Its football card shows a league table.                                                                                                                                                                                               |        |
| [Football page](https://itsbillw.eu/data)                              | The card has a tag, "Under way" or "Up next", and lists games. The dates include today, or are the next ones to come.                                                                                                                 |        |
| The same page, below the card                                          | Six boxes, none of them empty: Projected finish, Game state, Elo ratings, Attack vs defence, Season records, Results grid.                                                                                                            |        |
| The same page, the card's left arrow, then the right one               | One matchweek back, and back again.                                                                                                                                                                                                   |        |
| [Championship 2024/25](https://itsbillw.eu/data?league=40&season=2024) | It opens on "Play-offs · 8 to 24 May". Went up: Leeds, Burnley, Sunderland (won the play-offs). Went down: Luton, Plymouth, Cardiff.                                                                                                  |        |
| [Championship 2025/26](https://itsbillw.eu/data?league=40&season=2025) | It opens on the play-offs, with the sentence about Southampton.                                                                                                                                                                       |        |
| [Bundesliga 2022/23](https://itsbillw.eu/data?league=78&season=2022)   | It opens on matchweek 34. Went down: FC Schalke 04, Hertha Berlin.                                                                                                                                                                    |        |
| The same page, the card's right arrow                                  | The play-offs: Stuttgart and Hamburg, and "These games decide who plays in this league next season". **Doesn't count for going back:** nobody could look at the real play-off games before this release. If it is wrong, show Claude. |        |
| The names of the rounds in both play-offs                              | Words that make sense, such as "Semi-finals, first leg". **Doesn't count for going back,** for the same reason. If one reads oddly, show Claude.                                                                                      |        |
| The football page again, on your phone                                 | The card fits the screen, and the arrows stay where they are when the page turns.                                                                                                                                                     |        |
| `itsbillw.eu/admin/data/fixture/`                                      | The list of games opens.                                                                                                                                                                                                              |        |

Championship and Bundesliga: a different club under "Went up" or "Went down" counts as wrong, also if the rest is right.

## Watch for

How long: until the second morning after the release. Where to look: Telegram, `itsbillw.eu/data`, and "Recent publishes" at `itsbillw.eu/data/how-it-works`. Look once in the evening, and once each morning after 08:00. From 04:00 until about 05:00 it doesn't count: the nightly backup stops the database.

| Number                                                                             | Normal                                                         | Roll back if                                  |
| ---------------------------------------------------------------------------------- | -------------------------------------------------------------- | --------------------------------------------- |
| Times that the football page doesn't open, 5 minutes apart                         | 0                                                              | 2 in a row. Use "Go back on the Pi"           |
| "Football publish failed" messages in Telegram                                     | 0                                                              | 1                                             |
| **Tables** in the top row of "Recent publishes", once step 7 is done               | 15                                                             | Any other number                              |
| Live checks that aren't healthy, looked at twice, 10 minutes apart                 | 0                                                              | 1, unless its line says that it doesn't count |
| "a page of the site failed" messages about the football page (see the table above) | 0. One during an update can be a false alarm                   | 2                                             |
| **Total** in the top row of "Recent publishes"                                     | Under 90 seconds. Earlier this month it was about 61 on the Pi | Never for this alone. Over 90: show Claude    |

**On each of the two mornings,** the top row must be from the night before, at about 23:45. If it is older, and Telegram doesn't say "Football publish failed", show Claude.

**On the morning after the matchweek's last game,** look at the card once more. It should have moved on to the next matchweek, with a link to the last one's results. If not, show Claude. There is no need to go back.

**What nobody tells you.** A fault in the card on a visitor's own screen sends no message, and neither does a wrong club or a wrong matchweek. Only a look at the page finds those.

## Rollback

Do this as soon as a "roll back if" number is reached. Don't try to fix it first.

**Which one?** The football page opens: "Go back on GitHub". It doesn't open: "Go back on the Pi", which is faster but needs you to sign in.

**Code: Go back on GitHub** (about 35 minutes plus the Pi's own time, and only between 07:00 and 22:45)

1. Open the pull request of this release and press **Revert**, near the bottom. No such button: open the page in your browser instead of the GitHub app, and sign in. You should see a new pull request, ready to create.
2. Press **Create pull request** and wait for "All checks have passed", about 10 minutes. If a check fails, run it again once. If it fails again, or GitHub says that it can't revert, show Claude.
3. Press **Merge pull request** and **Confirm merge**. Write down the code beside "merged commit": \_\_\_\_
4. Reload the football page now and then. Its bottom should show that code within 40 minutes. If it still shows the old one after an hour, show Claude. If the page stops opening, do "Go back on the Pi".
5. Do "Data" below.

**Code: Go back on the Pi** (some minutes; how many on the Pi isn't known. Not between 23:30 and 05:00 Spain time)

1. Open [the guide "When the site is down"](https://github.com/itsbillw/beara_bones/blob/main/docs/deployment.md#when-the-site-is-down). Begin at "Start here" and do what each answer says. The code called LIVE is the one from step 4 of the release.
2. The guide sends you to its part 4, "Go back to the version before". There, GOOD should be `f97c623`. If it isn't, stop and show Claude. If the guide leads you elsewhere, or says "stop", follow the guide.
3. Part 4 asks whether the database changed. For this release it lists two files, whose names begin with `0012` and `0013`. The next question prints `migrations.CreateModel` and `migrations.Migration`, and nothing else. That means: **it is safe to go on.** Anything else: stop, as the guide says.
4. Follow part 4 to its end. It has you press **Revert** on GitHub too, and then takes the pause off. Don't leave that out: no later release goes live without it.
5. Do "Data" below.

**Settings**

1. Nothing to do: this release has no new settings.

**Data**

1. When the bottom of the football page shows the version that you went back to, wait 5 minutes. Then press **Refresh pipeline**, as in step 6. This brings back the old club codes, and starts the updates again if they had failed.
2. Look at the top row of "Recent publishes": it should be new, and say **Tables 12**.
3. Leave the rest alone. Three extra tables stay in the database, and nothing reads them. **Don't restore a copy of the database:** that would lose what members saved since it was made.

**How you know the rollback worked:** the football page opens without the card, its bottom shows the version that you went back to, and "Recent publishes" says 12. The next morning there is a new row from the night, also with 12.

**What is lost by rolling back:** the card and the new club codes. Nothing that members saved, and no football data. This page and the other papers of this release leave the project too; your saved link and the pull request keep them. If this is merged again later, the card stays hidden until the next **Refresh pipeline**.

## What was tried

On 27 December 2026 an AI rehearsed this on a private copy on another computer. It used the Pi's own release script, a real database and seven leagues' real seasons. GitHub's answers, Telegram and the services were stand-ins. **None of it was done on the Pi, by a person or on a phone.** The times are from a much faster computer, so they aren't here.

| Tried                                                    | Result                                                                                                                                                                         |
| -------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| The release, before the update                           | Every page tried opened. All 85 answers of the football page's data feeds were as before, apart from the empty place for the card. No card                                     |
| The update after it                                      | "Tables 15". The card on all 40 seasons tried that have games. Nothing else in the data changed but the club codes. It took roughly a tenth longer than before                 |
| "Go back on GitHub"                                      | The site worked at once. After the update, all 85 answers were exactly as before the release                                                                                   |
| Merging it again                                         | The card stayed hidden until the update, then came back                                                                                                                        |
| A release that can't start, broken on purpose            | The Pi's script left it in place and said "It needs you", as this page says. The guide's part 4 then brought `f97c623` back, and the Pi released the undo from GitHub normally |
| An update that fails on the new lists, broken on purpose | "Publish failed". The site went on with its old data                                                                                                                           |

**Not tried:** pressing **Refresh pipeline** itself, as that needs the paid data key. The updates above were started by command. Also Dagster, which runs the updates on the Pi, and real play-off games, which weren't in the data we had.

## Afterwards

Result, times, surprises, and one thing to improve:

**Is it useful?** Ask three people to use the page without help: "What's on this weekend?", "How did your team get on last weekend?" and "Which clubs went up from the Championship in 2025?" It worked if all three can answer.
