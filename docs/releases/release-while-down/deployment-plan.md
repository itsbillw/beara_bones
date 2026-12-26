# Deployment plan: when the site is down

**Version being released (commit):** \_\_\_\_ (write it down at step 3)
**Version to go back to (commit):** `46ee181`
**Planned date and time:** 26 December 2026 or later, between 08:00 and 20:00 Spain time
**Merged at:** \_\_\_\_ **Live at:** \_\_\_\_
**Person releasing:** the owner, alone. No step rests on asking somebody else.
**The guide:** "When the site is down". Your link to it at this exact version: [the guide](https://github.com/itsbillw/beara_bones/blob/209e98c057a0c733e9fed6713569f4543eb7da10/docs/deployment.md#when-the-site-is-down). It is in the pull request's text too.

"Show Claude" below means: change nothing more, open a Claude Code session on this project, and paste in what you see. Never paste passwords, keys, the `.env` file or members' details. A **code** is the seven characters that name a version. The football page **opens** when you see its league table.

## In plain English

**What changes.** When the site is down, the Pi's Telegram message now says what to do: look at the football page, restart the site, and follow a guide that it links to. When the Pi releases, refuses or goes back stays the same. Visitors see nothing new. The site is away for about half a minute while it restarts, as with every release.

**What it doesn't do yet.** The Pi still can't release a fix by itself while the site is down. The messages about a release that failed ("Deploying … failed") have no link to the guide.

**What nobody has tried.** The message and the guide have never been used on the real Pi, on a phone or by a person. AIs followed them on a private copy of the server.

**The worst that could realistically happen.** The new release script doesn't start. The site goes on working, but the Pi releases nothing more **and sends no message about it.** Step 6 is there to find that out.

There is no new setting, no change to the database, no new cost and nothing to set up on the Pi.

## Before

- [ ] All automated checks are green
- [ ] Evidence approved by the person releasing
- [ ] Tried on staging by the person releasing. _Not possible: there is no staging copy._
- [ ] Rollback rehearsed on staging. Date: \_\_\_\_ Time taken: \_\_\_\_ _Not rehearsed, neither on a staging copy nor on the Pi. On 26 December an AI tried it on the private copy, with stand-ins for GitHub and Telegram: this release, then "Undo on GitHub", and "Undo on the Pi" after a script that was broken on purpose. All three worked there._
- [ ] Backup taken and restore tested (if data changes). _Not needed: no data changes. The Pi copies the database before every release anyway._
- [ ] New settings and keys added to live. _None._
- [ ] Anyone affected has been told, using stakeholder-summary.md. It says that the messages about a failed release have no link yet.
- [ ] You have saved the links to the guide and to this page where you find them without GitHub, such as a note on your phone. Both are in the pull request's text. _Undoing this release takes both pages out of the project. The saved links go on working._
- [ ] The guide's commands work on the real Pi: the five steps below

### Try the guide's commands on the Pi

Do this by day, on your phone, signed in as you would be in trouble. Nothing here changes the site. **If an answer differs and its step doesn't say what to do: don't merge, and show Claude.** Nothing is broken then, but the guide would mislead you when it counts.

1. **Open the guide with your saved link.** The page should jump to "When the site is down". If it opens elsewhere, scroll there, go on, and tell Claude later. Copy the first grey box under "Start here" with its copy button, and paste it on the Pi. It looks like this:

   ```bash
   cd "$(systemctl show -p WorkingDirectory --value beara-self-deploy)" && ls deploys.log
   id -un && systemctl show -p User --value beara-self-deploy
   TZ=Europe/Madrid date +%H:%M
   git rev-parse --short=7 HEAD
   ```

   You should see `deploys.log`, the same name twice, the time in Spain, and `46ee181`. Two different names: sign in as the second one, begin again, and note that name with your links.

2. **Copy this:**

   ```bash
   pg_isready
   systemctl is-active beara-self-deploy
   grep Deployed deploys.log
   git status -sb | head -n 1
   ```

   - The first line ends in `accepting connections`.
   - Then `inactive`. If it says `activating`, the Pi is looking for a new version: wait a minute and paste the box again.
   - Then one line for each release. The last one ends in `Deployed 46ee181 (was c17593c)`.
   - The last line begins with `## main...origin/main`.

3. **Copy this.** It asks GitHub for the newest version, and only looks:

   ```bash
   git fetch -q origin main
   git --no-pager log -g --abbrev=7 --format=%h | grep "$(git rev-parse --short=7 FETCH_HEAD)"
   git --no-pager diff --name-only HEAD FETCH_HEAD -- '*/migrations/*'
   ```

   You should see `46ee181`, once or more, and nothing else. (The guide wants to see nothing here. That is for a day when a newer version waits. Today none does.)

4. **Copy this.** It may ask for your password, which doesn't show while you type:

   ```bash
   sudo journalctl -u beara-web -n 3 --no-pager
   ```

   You should see three lines of the site's log. They can hold addresses of visitors, so don't pass them on. "Sorry, try again" means: type the password once more. "not in the sudoers file", "not allowed" or "No entries": don't merge, and show Claude.

5. **Copy this.** "Test from beara_bones" should arrive in Telegram:

   ```bash
   .venv/bin/python beara_bones/manage.py shell -c "from football.notify import notify; notify('Test from beara_bones')"
   ```

## Release steps

| #   | Do exactly this                                                                                                                                                                                                                                        | You should see                                                                                                                             | If you don't                                                                                                                                                      |
| --- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | Open the football page and scroll to the very bottom.                                                                                                                                                                                                  | The league table, and "Version `46ee181`".                                                                                                 | Don't merge. Show Claude.                                                                                                                                         |
| 2   | On GitHub, open the pull request of this release. Scroll to the box with the checks.                                                                                                                                                                   | "All checks have passed".                                                                                                                  | Still running: wait. Failed: run it again (see below).                                                                                                            |
| 3   | **Between 08:00 and 20:00,** press **Merge pull request**, then **Confirm merge**. If the button has other words, press the small arrow beside it and choose "Create a merge commit" first. From now on, merge nothing else until "Watch for" is over. | A purple "Merged" label, and a line "merged commit" with a code. Write the code and the time at the top.                                   | Grey button: the lines above it say why. For anything but a check that is still running, show Claude. Don't use any "bypass" option.                              |
| 4   | Wait 10 minutes. Then open the [list of versions](https://github.com/itsbillw/beara_bones/commits/main) and look at the mark beside the code from step 3.                                                                                              | A green tick.                                                                                                                              | Yellow dot: wait, and show Claude after an hour. Red cross: nothing goes live, and nothing is broken. Press the cross and run the failed check again (see below). |
| 5   | Reload the football page now and then, and look at the bottom.                                                                                                                                                                                         | "Version" with the code from step 3, usually within 20 minutes of the green tick. The page can be away for a minute or two. Note the time. | After an hour, when a message arrives, or when the page stays away for five minutes: go to "If something else happens".                                           |
| 6   | **Let the new script look for the first time.** Wait 20 minutes after step 5. Sign in to the Pi and paste the box below. If step 5 came after 22:20, do this after 07:20 the next morning.                                                             | `inactive`, and near the end a line that ends in "is the newest", with the code from step 3. The new script works.                         | Go by the table below the box.                                                                                                                                    |

**To run a failed check again:** press its name, then **Re-run jobs** and **Re-run failed jobs**. Do this once. If it fails again, show Claude.

**The box for step 6.** It may ask for your password:

```bash
systemctl is-active beara-self-deploy
sudo journalctl -u beara-self-deploy -n 10 --no-pager
```

Take the first row that fits:

| The answer                                                                   | Then                                                                                                                                              |
| ---------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------- |
| `activating`                                                                 | The Pi is at work. Wait a minute and paste the box again. After 45 minutes, show Claude.                                                          |
| "Could not look for a new version" near the end                              | The script runs, but it can't reach GitHub or the database. Wait 15 minutes and paste the box again. After an hour, show Claude.                  |
| "Deployed …" with the code from step 3, and nothing with "Starting" after it | The Pi hasn't looked again yet. Wait 15 minutes and paste the box again. After an hour, show Claude: its timer may be off.                        |
| "isn't answering as" near the end                                            | Go to "If something else happens" below, whether a message came or not.                                                                           |
| `failed`, "Traceback", or anything else                                      | Wait 15 minutes and paste the box again. If the answer isn't the one in step 6 then either, **undo:** go to "Rollback". The site works meanwhile. |

A line "Uptime Kuma push not configured" is no fault of this release. It means that nothing would tell you if the Pi stopped looking. Tell Claude some time.

**Point of no return:** none.

### If something else happens

| What you see                                                                                                                                                                    | Do this                                                                                                                                                          |
| ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Telegram: "Deploying … failed: … The site is back on 46ee181."                                                                                                                  | The Pi has put the old version back. Do steps 1 to 3 of "Undo on GitHub", or the next merge brings this release again. Then show Claude the message.             |
| The football page stays away for five minutes, or Telegram says "… It needs you." or "The site isn't answering as …"                                                            | **Follow the guide with your saved link,** from its top. Don't use the page on `main`: the guide may have you undo this release, and then it is gone from there. |
| Telegram: "… is not deployed: …", "self-deploys have stopped" or "I've looked for a new version 8 times in a row". Or no message, and the old code an hour after the green tick | The Pi changed nothing, and nothing is broken. Show Claude, and merge nothing else.                                                                              |
| Any other message                                                                                                                                                               | Show Claude.                                                                                                                                                     |

The old script does this release. So a message about a site that is down can still have the old words, without a link, until step 6 is done.

## Live checks, straight after

| Check                                                                                                                                        | Healthy                                                                                        | Actual |
| -------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------- | ------ |
| Open your site's address with `/healthz` after it.                                                                                           | `"status": "ok"`, `"database": "ok"`, and a `"version"` that begins with the code from step 3. |        |
| Open [the link that the Pi's message will have](https://github.com/itsbillw/beara_bones/blob/main/docs/deployment.md#when-the-site-is-down). | It jumps to "When the site is down".                                                           |        |
| Look at Telegram.                                                                                                                            | No new message from the Pi.                                                                    |        |

If the first one fails, try it again after two minutes. If it fails then too, follow the guide with your saved link. If the second one fails, show Claude: there is no hurry, as your saved link works.

## Watch for

How long: until the next morning. Paste the box of step 6 once more, after 07:20. If the answer is healthy, the release is done: fill in "Afterwards".

Where to look: Telegram, and the football page once in the evening and once in the morning. From 04:00 until about 05:00 it doesn't count: the nightly backup stops the database.

| Number                                                                                     | Normal | Roll back if                                                                            |
| ------------------------------------------------------------------------------------------ | ------ | --------------------------------------------------------------------------------------- |
| Answers to the box of step 6 that fit the last row of its table, at least 15 minutes apart | 0      | 2 in a row                                                                              |
| Times that the football page doesn't open, at least two minutes apart                      | 0      | 2 in a row: follow the guide with your saved link. It also goes back, if that is needed |

You won't see the new message until the site is really down. Don't stop the site to try it.

## Rollback

Do this as soon as a line above says so. Don't try to fix it first. It is for a script that doesn't work while the site does. **If the football page doesn't open, follow the guide with your saved link instead.**

**Code: Undo on GitHub** (about 40 minutes, by day)

1. Open the pull request of this release and press **Revert**, near the bottom. No such button: open the page in your browser instead of the GitHub app, and sign in. You should see a new pull request, ready to create.
2. Press **Create pull request**, and wait for "All checks have passed", about 10 minutes. If a check fails, run it again once. If it fails again, or GitHub says that it can't revert, show Claude. The site works meanwhile.
3. Press **Merge pull request** and **Confirm merge**. Write down the code beside "merged commit": \_\_\_\_
4. Wait. The Pi puts the old script back by itself, between 07:00 and 22:45. The bottom of the football page then shows the code that you wrote down.
5. If it doesn't an hour after the merge (at 08:00, if you merged after 21:45), the new script can't do it. Go on with "Undo on the Pi".

**Code: Undo on the Pi** (some minutes; how many on the Pi isn't known)

Only after step 3 above, and not between 23:30 and 05:00.

1. Open the guide with your saved link. It is gone from `main` by now.
2. Do "Start here", and then part 3, "Release the new version by hand", from its first line to its last. "The new version" is the undo that you have just merged, so the code to expect is the one that you wrote down.
3. Part 3 ends by taking the pause off. Don't leave that out: no later release goes live without it.

**Settings**

1. Nothing to do: this release has no new settings.

**Data**

1. Nothing to do: this release doesn't change the database.

**How you know the rollback worked:** the football page opens, with the code of the undo at its bottom. Wait 20 minutes and paste the box of step 6: it says `inactive`, and "is the newest" with that same code. If not, show Claude.

**What is lost by rolling back:** nothing that members saved. The Pi's message about a site that is down is the old one again, and the guide is gone from the project, but not from your saved link. This page, the rehearsal and the notes on how the file store release went are gone from the project too. The pull request on GitHub keeps them.

## Afterwards

Result, times, surprises, and one thing to improve:
