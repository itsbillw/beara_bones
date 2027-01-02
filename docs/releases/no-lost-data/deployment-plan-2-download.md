# Deployment plan: refuse a cut-short football download

**Version being released (commit):** \_\_\_\_ (NEW: write it down at step 4). It brings in the branch `claude/funny-cerf-qu01zc`. The last version of it that was checked: \_\_\_\_. If anything but papers changes after that, this plan has to be checked again
**Version to go back to (commit):** `4d4cbc9` (OLD)
**Planned date and time:** as soon as the checks on the pull request are green, and you have approved the evidence. Merge between 07:00 and 20:00 Spain time, so that you can press Refresh the same day
**Merged at:** \_\_\_\_ **Live at:** \_\_\_\_
**Person releasing:** the owner, alone. No step rests on asking somebody else.
**Your link to this page:** \_\_\_\_ (Claude gives you a lasting link once this page is saved on GitHub)

Going back takes this page out of the project. The lasting link goes on working, so save it on your phone.

Some words. A **download** is one league's season, fetched from the supplier, API-Football. It is **refused** when it has lost games or results: it isn't used, and the site keeps the copy it had. A **code** is the seven characters that name a version. The football page **opens** when you see its league table at `itsbillw.eu/data`. "**Tell Claude**" means: change nothing more, open a Claude Code session on this project, and paste in what you see. Never paste passwords, keys or the `.env` file (the Pi's file of settings and passwords).

**If you came here to go back,** go to [The way back](#the-way-back).

## In plain English

**What changes for visitors:** very little. The "How this works" page names the new check and shows its steps three to a row on wide screens. The site restarts, as after every merge, and can be away for a minute or two.

**What changes for you:**

- A download that has clearly lost games or results is refused, and you get a Telegram message that says what to do.
- The Refresh button and its panel say what was refused.
- You can look at a refused download, and accept it if the drop is real.
- The 90-day tidy-up of old downloads always keeps the fullest copy of each season.
- The small faults in the restore guide are mended.

**What the rule can't do:**

- If the file store (where the downloads are kept) has lost its copy of a season, there is nothing to compare a download with, and a short one is let in.
- The same goes for the first download of a season.
- Small losses can add up, as each download is compared with the one before.
- After the Pi's football data file is lost, past seasons leave the site until somebody types `make rebuild-football`. A league that fails for another reason that night leaves it too. This was already so before this work.

**Don't download any past season until this release is live.** That means no "Fetch data for the selected seasons (backfill)" in the admin, and no `make pipeline` or `make pipeline-all` with a past `SEASON`. Today's version accepts a short answer, and can delete the full copy in the same run. Once the release is live, it is allowed again.

**The worst that could realistically happen.** Good downloads are refused, so the league tables stand still, or the site doesn't come back after the restart. Both are undone by going back.

There is no new setting, key, service, package or cost, and no change to the database. The check reads the copies that are already stored, and asks the supplier nothing more.

## Before

- [ ] All automated checks are green. _They run on the pull request: step 3._
- [ ] Evidence approved by the person releasing
- [ ] The pull request's description has a part on the way back. _A copy there can be found even if you lose the link to this page._
- [ ] Tried on staging by the person releasing. _Not possible: there is no staging copy._
- [ ] Rollback rehearsed on staging. Date: \_\_\_\_ Time taken: \_\_\_\_ _Not rehearsed, neither on a staging copy nor on the Pi. See [what was tried](#what-was-tried-of-the-way-back-and-what-wasnt)._
- [ ] Backup taken and restore tested (if data changes). Date: \_\_\_\_ _No data changes. The Pi copies the database by itself during every release. Restoring a backup hasn't been tried on the Pi._
- [ ] New settings and keys added to live. _None._
- [ ] Anyone affected has been told, using stakeholder-summary.md. _You are the only one who gets the messages or runs the commands._
- [ ] You have saved two links on your phone: the lasting one to this page, and [the guide "When the site is down"](https://github.com/itsbillw/beara_bones/blob/ac84a73c674daea1be40e73f567a62447c88044b/docs/deployment.md#when-the-site-is-down)

## Release steps

On a phone, slide the table sideways: the last column says what to do if it goes wrong.

| #   | Do exactly this                                                                                                                                                                                                    | You should see                                                                                                                  | If you don't                                                                                                                                                                                                                                                                                                                                                |
| --- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | Open `itsbillw.eu/data` and scroll to the very bottom.                                                                                                                                                             | "Version `4d4cbc9`".                                                                                                            | Don't merge. Tell Claude: with another code, the way back below names the wrong version.                                                                                                                                                                                                                                                                    |
| 2   | Sign in to the Pi and paste the box "For step 2" below. **Write down what its last line prints,** if anything: the way back needs it.                                                                              | `deploys.log`, the same name twice, the time in Spain, `4d4cbc9`, "No such file" for `.deploy-hold`, and then one line or none. | Two different names: sign in as the second one and try again. `.deploy-hold` on a line of its own: releases are paused. For that or anything else, don't merge. Tell Claude.                                                                                                                                                                                |
| 3   | On GitHub, open the pull request of this release. Scroll to the box with the checks.                                                                                                                               | "All checks have passed", usually after about 10 minutes.                                                                       | **Don't merge, even if the button is green.** Still running after 20 minutes, or failed: see "To run a check again". Failed again: tell Claude.                                                                                                                                                                                                             |
| 4   | Press **Merge pull request**, then **Confirm merge**. If the button has other words, press the small arrow beside it and choose "Create a merge commit" first.                                                     | A purple "Merged" label, and "merged commit" with a code. That code is NEW. Write it and the time at the top.                   | Grey button: the lines above it say why. Tell Claude. Don't use any "bypass" option.                                                                                                                                                                                                                                                                        |
| 5   | Wait 10 minutes, then reload `itsbillw.eu/data` every few minutes. Look at the very bottom.                                                                                                                        | "Version" with the code NEW, usually within 40 minutes of the merge. Write the time at the top.                                 | Go to "If something else happens".                                                                                                                                                                                                                                                                                                                          |
| 6   | Between 07:00 and 22:00 Spain time: sign in on the site (**Owner sign-in**, at the very bottom), then open `itsbillw.eu/data`, reload it once, and press **Refresh pipeline** at the top. Wait until it has ended. | A small label that counts, "Running 1/7" or the like. It ends within some minutes: how long on the Pi isn't known.              | "The refresh hasn't started. Check the task worker is running.": the page waits only half a minute, so wait two more and reload it. "Running": go on waiting. No such label, and nothing new under **Pipeline activity**: tell Claude. "You've been signed out": sign in again and open **Pipeline activity**. Still running after 30 minutes: tell Claude. |
| 7   | Read the message that appears, and go by "What the Refresh says" below.                                                                                                                                            | "Pipeline refresh complete. Dashboard updated."                                                                                 | Do what that table says. You missed the message: open **Pipeline activity** on the same page.                                                                                                                                                                                                                                                               |
| 8   | Do the "Live checks" below, one by one.                                                                                                                                                                            | What the table says.                                                                                                            | Wait 10 minutes and look once more. Still wrong: tell Claude. For the football page, see ["Watch for"](#watch-for).                                                                                                                                                                                                                                         |

**For step 2:**

```bash
cd "$(systemctl show -p WorkingDirectory --value beara-self-deploy)" && ls deploys.log
id -un && systemctl show -p User --value beara-self-deploy
TZ=Europe/Madrid date +%H:%M
git rev-parse --short=7 HEAD
ls .deploy-hold
grep '^FOOTBALL_RAW_RETENTION_DAYS=' .env
```

**To run a check again:** press its name. If it is still running after 20 minutes, press **Cancel workflow** (or **Cancel run**) first, and wait until it has stopped. Then press **Re-run jobs** and **Re-run failed jobs** (or **Re-run all jobs**, if that is the only choice). Do this once.

**Point of no return: none in these steps.** There is one in [the way back](#the-way-back), if its first step is left out.

### What the Refresh says

**Go by the message that appears, not by the small label.** The label, such as "3 leagues not updated", counts refusals and other failures together. The message counts refusals only ("wasn't updated", or "3 leagues weren't updated."), and then adds how many others "failed for another reason". If you closed it, the first line of the Telegram message counts the refusals too.

| What you see                                                                                                                                                                                                                                               | What to do                                                                                                                                                                                                                                                                                                                      |
| ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Every league updated: "Pipeline refresh complete. Dashboard updated."                                                                                                                                                                                      | Nothing. It is healthy.                                                                                                                                                                                                                                                                                                         |
| The message says that one league "wasn't updated", or several but not all                                                                                                                                                                                  | **Don't go back.** Follow ["Look first"](https://github.com/itsbillw/beara_bones/blob/ac84a73c674daea1be40e73f567a62447c88044b/docs/pipeline.md#look-first) in the guide. Looking changes nothing. Accept nothing unless you know that the drop is real. If the message also says "failed for another reason", tell Claude too. |
| The message says that every league wasn't updated, such as "7 leagues weren't updated." when the football page has 7, **or** two or more of the reasons under **Pipeline activity** say "Our copy couldn't be read", **or** the football page doesn't open | **Go back:** [The way back](#the-way-back).                                                                                                                                                                                                                                                                                     |
| The label says "Refresh failed", and no league "wasn't updated": every league failed for another reason                                                                                                                                                    | Tell Claude now. The site keeps what it had. If every league fails again in the next nightly update, and Claude has found no other cause, **go back.**                                                                                                                                                                          |
| "Pipeline finished with errors." with the label "Completed with errors", or "Nothing new"                                                                                                                                                                  | Leagues that failed, or had nothing new, stay as they were. Tell Claude the same day.                                                                                                                                                                                                                                           |
| "The new data couldn't be put on the site …", with the label "Site not updated"                                                                                                                                                                            | As it says: press **Refresh pipeline** again. If it fails again, tell Claude. If it also says that leagues were refused, the rows above count too.                                                                                                                                                                              |

"Every league" means the same number as the leagues on the football page. The reason for each refusal is under **Pipeline activity**, and in the Telegram message. Before you send a screenshot, cut out anything personal.

### If something else happens

| What you see                                                                                                                      | Do this                                                                                                                                                                                                                                                           |
| --------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Telegram: "Deploying … failed: … The site is back on 4d4cbc9."                                                                    | The Pi has put today's version back, and no football update has run on the new one, so the setting isn't needed. Do "Go back on GitHub", or the next merge brings this release again.                                                                             |
| Telegram: "Deploying … failed: … It needs you."                                                                                   | Go to [The way back](#the-way-back), and use "Go back on the Pi".                                                                                                                                                                                                 |
| Telegram: "… is not deployed: on GitHub, … did not pass."                                                                         | Nothing went live, and nothing is broken. Open the [list of versions](https://github.com/itsbillw/beara_bones/commits/main), press the red cross at the top, and run the failed check again once. When it turns green, go on with step 5. Red again: tell Claude. |
| Telegram: "The site isn't answering as …"                                                                                         | Reload the football page. It doesn't open: go to [The way back](#the-way-back), and use "Go back on the Pi". It opens: follow the link in the message.                                                                                                            |
| Any other message with "is not deployed", "a new version" or "self-deploys have stopped", or the code OLD an hour after the merge | Nothing new went live, and the site runs as before. Tell Claude.                                                                                                                                                                                                  |

## Live checks, straight after

| Check                                                      | Healthy                                                               | Actual |
| ---------------------------------------------------------- | --------------------------------------------------------------------- | ------ |
| 1. [Football page](https://itsbillw.eu/data)               | A league table with club badges, and the code NEW at the very bottom. |        |
| 2. [Homepage](https://itsbillw.eu)                         | It opens as before.                                                   |        |
| 3. [How this works](https://itsbillw.eu/data/how-it-works) | It opens, and shows the latest run of each league.                    |        |
| 4. **Owner sign-in**, at the very bottom of the page       | You can sign in.                                                      |        |
| 5. **Refresh pipeline** (steps 6 and 7)                    | "Updated just now".                                                   |        |

## Watch for

How long: until you have looked once the next morning, after 08:00, when the first nightly update on the new version has run. Where to look: Telegram and `itsbillw.eu/data`.

| Number                                                                                                               | Normal | Go back if                                                                               |
| -------------------------------------------------------------------------------------------------------------------- | ------ | ---------------------------------------------------------------------------------------- |
| Times that the football page doesn't open, 5 minutes apart. From 04:00 until about 05:00 it doesn't count (a backup) | 0      | 2 in a row. Use "Go back on the Pi"                                                      |
| Leagues refused in one update                                                                                        | 0      | All of them                                                                              |
| Leagues refused with "Our copy couldn't be read" in one update                                                       | 0      | 2 or more                                                                                |
| Telegram messages "Deploying … failed" with "It needs you"                                                           | 0      | 1. Use "Go back on the Pi"                                                               |
| Every league fails for another reason than a refusal (Telegram: "7 of 7 league-seasons", or the like)                | 0      | In the Refresh and again in the next nightly update, and Claude has found no other cause |

**What nobody tells you.** A release that works sends no message, and nor does a healthy nightly update. A download that is a little short, within the limits, gets in without a word. If Uptime Kuma, the service that watches from outside, shows the update as "down" after a refusal, it stays so until the next nightly update.

### What you may hear from Telegram

| The message                                                                                   | What to do                                                                                                                                                                                                                                      |
| --------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| "… wasn't updated." or "… leagues weren't updated."                                           | Read its last lines: they say what to do. Usually it is to wait. [What its words mean](https://github.com/itsbillw/beara_bones/blob/ac84a73c674daea1be40e73f567a62447c88044b/docs/pipeline.md#when-a-download-is-refused).                      |
| "… is updating again." or "… was updated."                                                    | Nothing.                                                                                                                                                                                                                                        |
| Rare: "The Pi's football data file has no copy … type this on the Pi: make rebuild-football." | **This one asks you to act.** Follow [the steps](https://github.com/itsbillw/beara_bones/blob/ac84a73c674daea1be40e73f567a62447c88044b/docs/pipeline.md#if-the-message-says-the-data-file-has-no-copy). Not between 23:30 and 05:00 Spain time. |
| "Football pipeline failed …"                                                                  | Something else than a refusal failed. Tell Claude.                                                                                                                                                                                              |
| "Football pipeline: raw-pull retention failed …" or "… couldn't tell whether …"               | The site isn't affected. Tell Claude.                                                                                                                                                                                                           |
| Anything else, such as "Football publish failed …" or "Football pipeline: freshness …"        | Tell Claude.                                                                                                                                                                                                                                    |

## The way back

Do this as soon as a "Go back if" number is reached. Don't try to fix it first.

### First, keep the full copies

**Why this comes first:** the old version's tidy-up keeps only the newest copy of each season past 90 days. At the end of its next football update it could delete full copies that the new rule kept. The fix is one setting, which tells it to keep downloads for ten years. The tidy-up runs only at the end of a football update, so if you went back and forgot this, you can still do it before the next one.

**Point of no return: a football update on the old version without this setting. What it deletes can't be brought back.**

**After every new sign-in, also after a dropped connection, type the box of step 2 first. Then go on where you were.**

1. Wait for any running Refresh to end. If the football page doesn't open, you can't see one: go on. A Refresh that is cut off loses nothing, and the next update marks it as failed. **Between 23:30 and 05:00 Spain time, wait until 05:00:** the nightly update runs then, and step 4 would stop it. Merge nothing meanwhile.
2. Sign in to the Pi and type this. **Write down what the last line prints,** or "nothing". If it already says 3650, keep what you wrote down the first time:

   ```bash
   cd "$(systemctl show -p WorkingDirectory --value beara-self-deploy)" && ls deploys.log
   id -un && systemctl show -p User --value beara-self-deploy
   grep '^FOOTBALL_RAW_RETENTION_DAYS=' .env
   ```

   You should see `deploys.log`, then the same name twice, then one line or none. Two different names: sign in as the second one and type the box again. "No such file" or "Permission denied": tell Claude.

3. Set it to 3650 days:

   ```bash
   sed -i '/^FOOTBALL_RAW_RETENTION_DAYS=/d' .env && printf '\nFOOTBALL_RAW_RETENTION_DAYS=3650\n' >> .env
   grep '^FOOTBALL_RAW_RETENTION_DAYS=' .env
   ```

   You should see one line, `FOOTBALL_RAW_RETENTION_DAYS=3650`. "No such file": you are in another folder, so type the box of step 2, then this one again. Anything else: don't go on, and tell Claude.

4. Make the running programs read it:

   ```bash
   make restart-services && systemctl is-active beara-worker beara-dagster.target
   ```

   You should see `active` twice at the end. `inactive` or `unknown` is right for one that your Pi doesn't use. "No rule to make target": you are in another folder, so type the box of step 2, then this one again. No such words at the end, or `failed`: tell Claude before 23:45 Spain time.

If you can't sign in to the Pi, don't press **Revert** yet. Tell Claude. If one of these steps fails while the football page doesn't open, go on with the code below anyway, and tell Claude before 23:45.

### Code: which way

The football page doesn't open, or Telegram says "It needs you": "Go back on the Pi", which is faster. Otherwise: "Go back on GitHub".

**Go back on GitHub** (15 to 35 minutes plus the Pi's own time. Merge between 07:00 and 22:00 Spain time: merged later, it may not go live until after 07:00)

1. Open the pull request of this release and press **Revert**, near the bottom. No such button: open the page in your browser instead of the GitHub app, and sign in. You should see a new pull request, ready to create.
2. Press **Create pull request** and wait for "All checks have passed", about 10 minutes. A check that fails or hangs: see "To run a check again", under [Release steps](#release-steps). If it fails again, or GitHub says that it can't revert, don't merge, and tell Claude. This can happen through no fault of yours: one check, `audit`, looks for newly found security faults in the packages, and can turn red on any day. As long as the football page opens, waiting loses nothing. If it stops opening, do "Go back on the Pi".
3. Press **Merge pull request** and **Confirm merge**. Write down the code beside "merged commit": \_\_\_\_
4. Reload the football page now and then. Its bottom should show that code within 40 minutes. Telegram says "… did not pass": run that check again once, as under [If something else happens](#if-something-else-happens). If the page still shows another code after an hour, tell Claude. If the page stops opening, do "Go back on the Pi".

**Go back on the Pi** (some minutes; how many on the Pi isn't known. Between 23:30 and 05:00 Spain time, only the restart in the guide's part 1)

1. Open [the guide "When the site is down"](https://github.com/itsbillw/beara_bones/blob/ac84a73c674daea1be40e73f567a62447c88044b/docs/deployment.md#when-the-site-is-down), and follow it **from its first line**. It restarts the site and looks at the database first. Don't skip that.
2. **If the guide ends before its part 4,** you don't have to go back this way. That is when it says "you are done", or when its part 5 ends in "Nothing to do" or "The site is fine". Tell Claude which code the football page shows, and what the Pi's message said. If a "Go back if" number is still reached, use "Go back on GitHub". If it says to stop, stop.
3. Otherwise the guide leads you to [its part 4, "Go back to the version before"](https://github.com/itsbillw/beara_bones/blob/ac84a73c674daea1be40e73f567a62447c88044b/docs/deployment.md#4-go-back-to-the-version-before). It begins with a question about the About me page. That is about an earlier release: go on.
4. Part 4 uses two codes. **LIVE is NEW,** the one from step 4 of the release. **GOOD must come out as `4d4cbc9`.** If it doesn't, stop and tell Claude. In its step 4 it asks whether GOOD has the download rule. The answer is `NO RULE`, and you have kept the downloads already, above: go straight to **Then go back**. If that didn't work above, do the guide's boxes now.
5. Part 4 asks whether the database changed. For this release it prints nothing. Anything else: [stop, as the guide says](https://github.com/itsbillw/beara_bones/blob/ac84a73c674daea1be40e73f567a62447c88044b/docs/deployment.md#what-stop-means).
6. Follow part 4 to its end. It has you press **Revert** on GitHub too, and then takes the pause off. Don't leave that out: no later release goes live without it.

### Settings: put it back later

Leave `FOOTBALL_RAW_RETENTION_DAYS=3650` where it is while the old version is live. **Put it back only when a version with the download rule is live again.** Claude will say when. If it is decided not to bring the rule back, ask Claude before you change it. Set a reminder on your phone. Until then, old downloads pile up on the Pi's disk; how fast hasn't been measured.

To put it back, sign in, and type the first box of "First, keep the full copies". Then, **if you wrote down "nothing":**

```bash
sed -i '/^FOOTBALL_RAW_RETENTION_DAYS=/d' .env && make restart-services && systemctl is-active beara-worker beara-dagster.target
```

**If you wrote down a line,** use its number in place of 90:

```bash
sed -i '/^FOOTBALL_RAW_RETENTION_DAYS=/d' .env && printf '\nFOOTBALL_RAW_RETENTION_DAYS=90\n' >> .env && make restart-services && systemctl is-active beara-worker beara-dagster.target
```

Either way, you should see `active`, `inactive` or `unknown` at the end, as in step 4. Anything else: tell Claude.

### Data

1. Nothing to put back. This release doesn't change the database or the stored downloads. To the old version, a refused download is just one that failed.
2. **Download no past season while the old version is live,** for the reason under "In plain English".

### How you know it worked

The football page opens, with this code at its very bottom:

- After "Go back on GitHub": the code that you wrote down there.
- After "Go back on the Pi": `4d4cbc9`, until you take the pause off. **Then it changes once more, and that is right.** The Pi looks again within 15 minutes, between 07:00 and 22:45 Spain time, and releases GitHub's newest. After that the page shows the code of the merge that took this release out.

Then tell Claude that you went back.

### What is lost by going back

No data. But:

- **A short download gets in again.** That includes one that the new version refused: the next update can put it on the site. With the setting above, the full copy is still kept, but no command puts it back on the site. Tell Claude if a league looks short.
- The messages about refusals, `make compare-download` and accepting by numbers.
- The mends to the restore guide. Until they are back, use [the guide by its lasting link](https://github.com/itsbillw/beara_bones/blob/ac84a73c674daea1be40e73f567a62447c88044b/docs/deployment.md#restore-a-database-backup).

## What was tried of the way back, and what wasn't

On 2 January 2027 an AI tried the tidy-up part on a private copy on another computer, with a real file store: a throwaway Garage, the program that the Pi uses too. The store held two accepted copies of one season: a full one 100 days old, and a smaller one 3 days old. The old version's `make prune-raw DRY_RUN=1` counts what it would delete, and deletes nothing:

| Version        | Without the setting | With `FOOTBALL_RAW_RETENTION_DAYS=3650` |
| -------------- | ------------------- | --------------------------------------- |
| Old, `4d4cbc9` | 1 (the full copy)   | 0                                       |
| New            | 0                   | 0                                       |

An empty store said 0 every time, which proves nothing either way. The lines that set the setting were run on that copy's own `.env`. The line in the guide that asks for the rule said `NO RULE` for `4d4cbc9` and `HAS THE RULE` for the new version.

Then it ran for real, without `DRY_RUN=1`. The new version deleted nothing, and nor did the old one with the setting. The old version without the setting deleted the full copy, and only the smaller one was left.

The same day, the release check tried three more things on private copies:

- Merging this release and then taking it out again gave exactly the files of `4d4cbc9`.
- The old version opened its pages with the new version's refusals in the update history: the football page, "How this works", the panel and the admin's refresh page.
- The grey boxes on this page that change or read the setting did what they say, with and without an old line in `.env`. The commands that restart programs were stand-ins.

**Not tried:** anything on the Pi, `make restart-services` with the new setting, both ways of going back for this release, the buttons on GitHub, and the new rule with a real download.

## Afterwards

Result, times, surprises, and one thing to improve:
