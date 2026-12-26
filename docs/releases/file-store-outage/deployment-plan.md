# Deployment plan: when the file store doesn't answer

**Version being released (commit):** `c17593c`, live since 20:01 on 24 December 2026
**Version to go back to (commit):** `afde050` (step 1 checks it)
**Watch until:** 20:00 on 25 December 2026, Spain time
**Person releasing:** the owner, alone. This is a one-person project, and the steps need nobody else.
**If you get stuck:** "show Claude" below means: change nothing more, open a Claude Code session on this project, and paste in what you see. Never paste passwords, keys or the `.env` file. If the site is down and you haven't begun "Undo on the Pi", don't wait for an answer: do that first.

Two words, as this page uses them: a **code** is the seven characters that name a version. The football page **opens** when you see its league table; an error page counts as not opening.

## In plain English

**What changes.** Today, if the file store (the program that holds the team badges and the vault's files) gets stuck, the whole site can stop. After this release, football pages keep opening. Badges that nobody has seen yet show the team's initials until the store is back. You get a Telegram message when visitors have met the trouble twice, at least a minute apart, and another when it is over. If the vault can't reach a file, it no longer says "Document deleted" about it. The evidence is in [rehearsal.md](rehearsal.md).

**What it doesn't do yet.** When the vault can't reach a file, a note still shows the general error page, and a PDF an empty box. That can last up to a minute after a short hiccup. If saving a note shows the error page, press Back: your text should still be there. Wait a minute and save again. Clear messages are the next part.

**The worst that could realistically happen.** The site decides that a healthy store is in trouble. Then, for a minute at a time, new badges show initials and the vault can't open or save files. The football tables stay, and nothing that members saved is lost.

There is no new setting, no change to the database, no new cost and nothing to do on the Pi.

## Before

- [ ] All automated checks are green
- [ ] Evidence approved by the person releasing
- [ ] Tried on staging by the person releasing. _Not possible: there is no staging copy. The rehearsal ran the whole site on another computer, not on the Pi._
- [ ] Rollback rehearsed on staging. Date: \_\_\_\_ Time taken: \_\_\_\_ _Not rehearsed, neither on a staging copy nor on the Pi. Both ways back were only tried on another computer, with stand-ins for GitHub and for the part of the Pi that starts and stops programs. They worked there._
- [ ] Backup taken and restore tested (if data changes). _Not needed: no data changes. The Pi copies the database before every release anyway._
- [ ] New settings and keys added to live. _None._
- [ ] You can sign in to the Pi. In the project folder, `git status` says "On branch main" and lists nothing as "modified". _If the site is down, this is the only way back._
- [ ] Telegram works. In the same place, type the line below. "Test from beara_bones" arrives. _Without this, silence would look like success._

  ```bash
  .venv/bin/python beara_bones/manage.py shell -c "from football.notify import notify; notify('Test from beara_bones')"
  ```

- [ ] You have a copy of this page that opens without GitHub. _Undoing the release removes the page from the project too._
- [ ] Anyone affected has been told, using stakeholder-summary.md

## Release steps

| #   | Do exactly this                                                                                                                                                                                            | You should see                                                                              | If you don't                                                                                                                                                                                                                                |
| --- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | Open the football page of your site. Count the seconds until it has opened, and write them in the table under "Watch for". Then scroll to the very bottom.                                                 | It opens in under 5 seconds. The bottom says "Version `afde050`".                           | Another code: write it at the top as the version to go back to, and use it wherever this page says `afde050`. Slower, or no page: stop. Don't release today, and show Claude.                                                               |
| 2   | On GitHub, open the pull request for this release and scroll to the box with the checks.                                                                                                                   | "All checks have passed".                                                                   | Still running: wait. Failed: run it again (see below).                                                                                                                                                                                      |
| 3   | Click **Squash and merge**, leave the text as it is, and click **Confirm squash and merge**. If the button says "Merge pull request", click the small arrow beside it first and choose "Squash and merge". | A purple "Merged" label, and a line "merged commit" with a code. Write the code at the top. | Grey button: the lines above it say why. For anything but a check that is still running, stop and show Claude. Don't use any "bypass" option.                                                                                               |
| 4   | Wait 10 minutes. Then open the repository's front page on GitHub and look at the small mark beside the newest commit.                                                                                      | A green tick.                                                                               | Yellow dot: the checks are still running. Wait, and show Claude after an hour. Red cross: nothing goes live, and nothing is broken. Click the cross and run the failed check again (see below). Merge nothing else until the tick is green. |
| 5   | Reload the football page now and then, and look at the bottom. The Pi looks for a new version every 15 minutes, between 07:00 and 22:45.                                                                   | "Version" with the code from step 3, usually within 30 minutes.                             | After an hour, or as soon as Telegram sends a message or the page stops opening, go to "If something else happens" below.                                                                                                                   |
| 6   | Do the live checks below, straight away.                                                                                                                                                                   | Every "Healthy" is true. Go on with "Watch for".                                            | Do that check again, at least two minutes later. If it fails again, go by "Watch for", which says when to undo. For anything it doesn't name, show Claude.                                                                                  |

**To run a failed check again:** click its name, then **Re-run jobs** and **Re-run failed jobs**. Do this once. If it fails again, show Claude.

**Point of no return:** none. The one thing that can't be undone is deleting a document in the vault, so in check 5 delete the test document and no other.

### If something else happens

A message counts whenever it comes, also during the live checks or a day later. First open the football page. Then:

| What you see                                                                                                                                                         | If the football page opens                                                                                                                                                          | If it doesn't                                                                                                                                         |
| -------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- |
| Telegram: "The **site** is back on …" or "… It needs you."                                                                                                           | The release failed. It is still on GitHub, so the next merge of anything could send it out again. Do "Undo on GitHub" now. Then show Claude the message, to find out why it failed. | Do "Undo on the Pi".                                                                                                                                  |
| Telegram: "The **site** isn't answering as …", "… is not deployed: …", "self-deploys have stopped", or "I've looked for a new version 8 times in a row and couldn't" | The Pi changed nothing, and nothing is broken. If GitHub shows a red cross, see step 4. Otherwise show Claude, and merge nothing else.                                              | Do "Undo on the Pi".                                                                                                                                  |
| No message, and still the old code an hour after the green tick                                                                                                      | The Pi is waiting, for example for a football update to finish. Nothing is broken. Show Claude, and merge nothing else.                                                             | Do "Undo on the Pi".                                                                                                                                  |
| No message, and the page stops opening during step 5                                                                                                                 | Go on with step 5.                                                                                                                                                                  | The Pi may be putting the old version back. Wait 15 minutes. If a message comes, go by its line. If the page still doesn't open, do "Undo on the Pi". |
| Any other message                                                                                                                                                    | Go by "Watch for".                                                                                                                                                                  | Go by "Watch for".                                                                                                                                    |

## Live checks, straight after

Make a small PDF for checks 3 to 5 first, with a few words in it and nothing private.

| #   | Check                                                                                                                                                                     | Healthy                                                                                                                    | Actual |
| --- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------- | ------ |
| 1   | Open your site's address with `/healthz` after it.                                                                                                                        | It says `"status": "ok"` and `"database": "ok"`, and `"version"` begins with the code from step 3.                         |        |
| 2   | On the football page, choose a league that nobody opened in the last 24 hours, and count the seconds. (The badges of the others can be saved copies, which prove little.) | It opens in under 5 seconds. The teams have their badges. If some show initials, reload after two minutes: most have gone. |        |
| 3   | In the vault, open a folder and upload the test document.                                                                                                                 | It appears in the list. Go by the list, not by the pop-up.                                                                 |        |
| 4   | Open it.                                                                                                                                                                  | You see the text of your PDF. An empty box counts as a failure.                                                            |        |
| 5   | Delete it.                                                                                                                                                                | "Document deleted.", and it is gone from the list.                                                                         |        |
| 6   | Look at Telegram.                                                                                                                                                         | No new message. If there is one, go to "If something else happens" above.                                                  |        |

## Watch for

How long: 24 hours, so that it covers a night with its football update and its backup. Merge nothing else in that time, so that this release can still be undone by itself.

Where to look: Telegram, and the football page two or three times. If no line below is reached by then, the release is done: fill in "Afterwards".

| Number                                                           | Normal                             | Roll back if                                                     |
| ---------------------------------------------------------------- | ---------------------------------- | ---------------------------------------------------------------- |
| Seconds until the football page has opened                       | As in step 1: \_\_\_\_             | Over 5, or it doesn't open, twice, at least two minutes apart    |
| Teams with initials instead of a badge, in the league of check 2 | None, or the few without any badge | More than half, twice, at least two minutes apart                |
| Tries that the test document needs, to save, open and delete     | 1 each                             | Any of the three fails twice, at least two minutes apart         |
| Messages that say "The **file store** isn't answering"           | 0                                  | One arrives while the store is running: the steps below tell you |

**Look at Telegram before you roll back:**

- **"The file store isn't answering" has come:** do the steps below first. While the store really is down, no line of the table counts, as the old version wouldn't mend it.
- **A message about a release has come:** go to "If something else happens" above.
- **Any other message,** such as "a page of the site failed": show Claude. Roll back only if a line of the table is reached too.

From 04:00 until about 05:00, no line counts either: the nightly backup stops the database.

**If "The file store isn't answering" arrives,** find out who is right, the site or the store:

1. Sign in to the Pi, go to the project folder and type `python3 docs/releases/file-store-outage/store_timing.py`. It takes about a minute and changes nothing.
2. The message is right if it says that the file store didn't give it a list of badges, or if "over 3 s" or "failed" is anything but 0 on either line. **Don't roll back:** the old version would cope worse. Follow "When the object store is in trouble" in [deployment.md](../../deployment.md#alerts), or show Claude. Once the store runs again, go on where you were.
3. If both are 0 on both lines, the store is running. Open any document in the vault three times, a minute apart, whatever it shows: the site only finds out when it is asked. If "The file store is answering again." arrives, the trouble was real but is over: don't roll back. If it doesn't, **roll back.**

## Rollback

Do this as soon as a line above says so. Don't try to fix it first. If the football page opens, however slowly, do "Undo on GitHub". If it doesn't, do "Undo on the Pi".

**Code: Undo on GitHub** (15 to 35 minutes, plus the time that the Pi needs)

1. On GitHub, open the pull request of this release and click **Revert**, near the bottom. If there is no such button, sign in to GitHub. You should see a new pull request, ready to create.
2. Click **Create pull request**. Wait until it says "All checks have passed", about 10 minutes. If a check fails, run it again once, as described under the release steps. If it fails again, do "Undo on the Pi".
3. Click **Merge pull request** and **Confirm merge** ("Squash and merge" is just as good). Write down the code beside "merged commit".
4. Wait. The Pi puts the old version back by itself, usually within 30 minutes. If you merge after about 22:35, it waits until 07:00. Then the bottom of the football page shows the code that you wrote down.
5. Do "Undo on the Pi" if that code isn't there after an hour (at 08:00, if it waited for the morning), if the page stops opening, or if the Pi sends another message about a release.

**Code: Undo on the Pi** (some minutes; how many on the Pi isn't known)

**Not between about 03:30 and 05:00.** The nightly backup stops the database at 04:00. That alone takes the site down, and step 3 needs the database. Open the football page again at 05:00. If it opens, go on where you were before. If it doesn't, begin.

1. Sign in to the Pi, go to the project folder and type `touch .deploy-hold`. It prints nothing. This keeps the Pi from releasing by itself while you work. If you can't sign in, the Pi may be off or have lost its connection. Nothing here works until it is back, so check its power and network when you can, and show Claude what the sign-in says.
2. Type `systemctl is-active beara-self-deploy`. If it says `inactive` or `failed`, go on. If it says `activating`, a release is under way: wait a minute and type it again. After 45 minutes at most, the Pi stops it.
3. Type these three lines, one after the other:

   ```bash
   git reset --keep afde050
   nohup sh -c 'make deploy && echo FINISHED || echo FAILED' > ~/deploy.log 2>&1 &
   tail -f ~/deploy.log
   ```

   It takes some minutes, and goes on by itself if your connection drops: sign in again and type the third line. If the first line says "error" or "fatal", stop there, leave `.deploy-hold` where it is, and show Claude. When the last line on the screen is `FINISHED`, press Ctrl and C together and go on. If it is `FAILED`, leave `.deploy-hold` where it is, copy the last lines and show Claude. This can cut off the nightly football update, which starts at 23:45. The tables then stay as they are until the next one.

4. Open the football page after a minute. The bottom says "Version `afde050`", and the site is back. If not, leave `.deploy-hold` where it is and show Claude.
5. If you haven't merged the revert on GitHub yet, do steps 1 to 3 of "Undo on GitHub" now. **Don't go on before it is merged: the Pi would bring the release back.** If you get stuck here, leave `.deploy-hold` where it is and show Claude. The site is safe meanwhile.
6. Type `rm .deploy-hold`. Don't forget it: no later release goes live without this step, and nothing reminds you. Within the hour, the bottom of the page changes to the code of the revert, which is the same old version.

**Settings**

1. Nothing to do: this release has no new settings.

**Data**

1. Nothing to do: this release doesn't change the database. The badges it saved stay, and the old version can read them.

**How you know the rollback worked:** the bottom of the football page shows `afde050` or the code of the revert, the page opens in under 5 seconds, and `/healthz` says "ok". Then fill in "Afterwards". If any of the three isn't so, show Claude: the trouble has another cause.

**What is lost by rolling back:** nothing that members saved. The old weak spot comes back: a stuck file store can stop the whole site, nobody is told, and the vault can say "Document deleted" about a file that is still there. If the outage message had come, no all-clear follows.

## Afterwards

**Result:** released, and not undone. The owner saw no message from the Pi in the first day, and files in the vault could be uploaded and deleted as usual.

**Times:** live at 20:01 on 24 December 2026, Spain time, as `c17593c`. The site answered with an error for about 30 seconds while it restarted. The watch ended at 20:01 on 25 December. The next release, a set of small fixes (`46ee181`), was merged at 16:15 that day and live by 16:45, so the last hours were watched with that version.

**Surprises:** a season that is rarely opened showed some initials instead of badges at first, and had its badges soon after.

**One thing to improve:** say in the pull request of the next change until when it must wait. This plan asked for nothing else to be merged during the watch, but that was only written here.

**Not seen:** the message that the file store doesn't answer. It hasn't stopped since.
