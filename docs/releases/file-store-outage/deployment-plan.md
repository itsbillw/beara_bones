# Deployment plan: when the file store doesn't answer

**Version being released (commit):** \_\_\_\_ (GitHub makes it when you merge: write it down in step 3)
**Version to go back to (commit):** `afde050`, unless something else is merged first (step 1 checks)
**Planned date and time:** \_\_\_\_ (between 07:00 and about 18:00, Spain time, so that a revert can go live the same day)
**Person releasing:** \_\_\_\_
**Who to ask for help:** \_\_\_\_ (fill this in before you start: "ask for help" below means them, with a copy of what you see)

## In plain English

**What changes.** Today, if the file store (the program that holds the team badges and the vault's files) gets stuck, the whole site can stop. After this release, football pages keep opening. Badges that nobody has seen yet show the team's initials until the store is back. You get a Telegram message when the trouble has lasted a minute, and another when it is over. If the vault can't reach a file, it no longer says "Document deleted" about it. The evidence is in [rehearsal.md](rehearsal.md).

**What it doesn't do yet.** When the vault can't reach a file, a note still shows the general error page, and a PDF an empty box. Clear messages there are the next part.

**The worst that could realistically happen.** The site decides that a healthy store is in trouble. Then, for a minute at a time, new badges show initials and the vault can't open or save files. The football tables stay, and nothing that members saved is lost.

There is no new setting, no change to the database, no new cost and nothing to do on the Pi.

## Before

- [ ] All automated checks are green
- [ ] Evidence approved by the person releasing
- [ ] Tried on staging by the person releasing. _Not possible: there is no staging copy. The rehearsal ran the whole site on another computer, not on the Pi._
- [ ] Rollback rehearsed on staging. Date: \_\_\_\_ Time taken: \_\_\_\_ _Not rehearsed. The rehearsal's "Going back" shows only that the old code can read the badges that the new code saved._
- [ ] Backup taken and restore tested (if data changes). _Not needed: no data changes. The Pi copies the database before every release anyway._
- [ ] New settings and keys added to live. _None._
- [ ] The person releasing has tried to sign in to the Pi and open the project folder, and it worked. _If the site is down, that is the only way back._
- [ ] Anyone affected has been told, using stakeholder-summary.md

## Release steps

| #   | Do exactly this                                                                                                                                                                                            | You should see                                                                                            | If you don't                                                                                                                                                                                                                                                           |
| --- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | Open the football page of your site. Count the seconds until it has opened, and write them in the table under "Watch for". Then scroll to the very bottom.                                                 | "Version `afde050`".                                                                                      | If it shows another code, write that one at the top as the version to go back to. If the page doesn't open, stop: don't release today, and ask for help.                                                                                                               |
| 2   | On GitHub, open the pull request for this release and scroll to the box with the checks.                                                                                                                   | "All checks have passed".                                                                                 | If some are still running, wait. If one failed, stop: don't merge, and ask for help.                                                                                                                                                                                   |
| 3   | Click **Squash and merge**, leave the text as it is, and click **Confirm squash and merge**. If the button says "Merge pull request", click the small arrow beside it first and choose "Squash and merge". | A purple "Merged" label, and a line "merged commit" with a code of seven characters. Write it at the top. | If the button is grey, the lines above it say why. If a check is still running, wait. For anything else, stop and ask for help. Don't use any "bypass" option.                                                                                                         |
| 4   | Wait 10 minutes. Then open the repository's front page on GitHub and look at the small mark beside the newest commit.                                                                                      | A green tick.                                                                                             | A yellow dot means that the checks are still running: wait, and ask for help if it is still there after an hour. A red cross means that nothing goes live and the old version stays. Nothing is broken: ask for help, and merge nothing else until that is sorted out. |
| 5   | Wait up to 30 minutes more. The Pi looks for a new version every 15 minutes, between 07:00 and 22:45. Then reload the football page and look at the bottom.                                                | "Version" with the code from step 3.                                                                      | Go to "Messages from the Pi, or no new version" below. Do so at once if Telegram sends a message meanwhile.                                                                                                                                                            |
| 6   | Do the live checks below, straight away.                                                                                                                                                                   | Every "Healthy" is true. Go on with "Watch for".                                                          | Do that check once more, at least two minutes later. Then look at Telegram, and go by "Watch for": it says when to roll back. For anything it doesn't name, ask for help.                                                                                              |

### Messages from the Pi, or no new version

Go by the first line that fits. A message counts whenever it comes, also during the live checks or after them: if one of the site's background services doesn't stay up, the Pi goes back some minutes after the new version appeared. The two lines without a message are for step 5.

| What you see                                                                                            | What it means                                                                                                                                       | What to do                                                                                                                                                                        |
| ------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Telegram: "The site is back on …"                                                                       | The release failed, and the Pi put the old version back. But the release is still on GitHub, so the next merge of anything would send it out again. | Merge nothing else. Do the steps of "Code, if the site still answers" now. Then ask for help to find out why it failed.                                                           |
| Telegram: "… It needs you."                                                                             | The release failed, and the Pi couldn't put it right. The site may be down.                                                                         | Open the football page. If it opens, do "Code, if the site still answers". If it doesn't, do "Code, if the site doesn't answer at all".                                           |
| Telegram: "The site isn't answering as …"                                                               | The Pi released nothing, because the site is down or isn't running the version that the Pi expects.                                                 | Open the football page. If it opens, nothing is broken: ask for help, and merge nothing else. If it doesn't, do "Code, if the site doesn't answer at all".                        |
| Telegram: "… is not deployed: …"                                                                        | Something stood in the way, so the Pi changed nothing. It may not have looked whether the site is up.                                               | Open the football page. If it opens, nothing is broken: ask for help, and merge nothing else until it is sorted out. If it doesn't, do "Code, if the site doesn't answer at all". |
| Telegram: "self-deploys have stopped", or "I've looked for a new version 8 times in a row and couldn't" | The Pi can't look for new versions. What was running still runs.                                                                                    | Ask for help, and merge nothing else until it is sorted out.                                                                                                                      |
| No message, and the football page doesn't open                                                          | The Pi may be busy putting the old version back.                                                                                                    | Wait 15 minutes. If a message comes, go by its line. If the page opens again, go back to step 5. If it still doesn't, do "Code, if the site doesn't answer at all".               |
| No message, and the old code an hour after the green tick                                               | The Pi is waiting. A football update under way or a forgotten `.deploy-hold` file on the Pi can cause it. Nothing is broken.                        | Ask for help, and merge nothing else until it is sorted out.                                                                                                                      |

**Point of no return:** none. The one thing that can't be undone is deleting a document in the vault, so in check 5 be sure to delete the test document and no other.

## Live checks, straight after

Make a small PDF for checks 3 to 5 first, with a few words in it and nothing private.

| #   | Check                                                                                                                                                                  | Healthy                                                                                                                                                                                                         | Actual |
| --- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------ |
| 1   | Open your site's address with `/healthz` after it.                                                                                                                     | It says `"status": "ok"` and `"database": "ok"`, and `"version"` begins with the code from step 3.                                                                                                              |        |
| 2   | On the football page, choose a league that nobody opened in the last 24 hours. The others prove little: their badges can be copies up to a day old. Count the seconds. | It opens in under 5 seconds. The teams have their badges. If some show initials, reload after a minute: only teams that never had a badge still do.                                                             |        |
| 3   | In the vault, open a folder and upload the test document.                                                                                                              | It appears in the list.                                                                                                                                                                                         |        |
| 4   | Open it.                                                                                                                                                               | You see the text of your PDF. An empty box counts as a failure.                                                                                                                                                 |        |
| 5   | Delete it.                                                                                                                                                             | "Document deleted.", and it is gone from the list.                                                                                                                                                              |        |
| 6   | Look at Telegram.                                                                                                                                                      | No new message. If there is one about a release, such as "The site is back on …", it is from the Pi: stop the checks and go to "Messages from the Pi, or no new version" above. For any other, see "Watch for". |        |

## Watch for

How long: 24 hours, so that it covers a night with its football update and its backup. Where to look: Telegram, and the football page two or three times. If nothing below is reached by then, the release is done: fill in "Afterwards".

If a message comes:

- **"The file store isn't answering":** go by the steps under the table. While the store is down, the first two lines of the table don't count: that alone can make the football page slow and the test document fail, and the old version wouldn't mend it.
- **One from the Pi about a release,** such as "The site is back on …" or "… It needs you.": go to "Messages from the Pi, or no new version" above.
- **Any other,** such as "a page of the site failed": ask for help. Roll back only if a line of the table is reached too.

| Number                                                       | Normal                 | Roll back if                                                                                                                                                                                                                                            |
| ------------------------------------------------------------ | ---------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Seconds until a football page has opened                     | As in step 1: \_\_\_\_ | Over 5, or it doesn't open, twice running, at least two minutes apart. Look at Telegram before you roll back. From 04:00 until the nightly backup is over, probably by 05:00, it doesn't count, as the backup stops the database: look again after that |
| Tries that the test document needs, to save, open and delete | 1 each                 | Any of the three fails twice, at least two minutes apart. Look at Telegram before you roll back: two tries within the same minute can fail without a message about the file store                                                                       |
| Messages that say "The file store isn't answering"           | 0                      | One arrives while the store is running. The steps below tell you                                                                                                                                                                                        |
| Messages that say "The site isn't answering as …"            | 0                      | One arrives, and the football page doesn't open                                                                                                                                                                                                         |

**If "The file store isn't answering" arrives,** find out who is right, the site or the store:

1. Sign in to the Pi, go to the project folder and type `python3 docs/releases/file-store-outage/store_timing.py`. It takes a minute and changes nothing.
2. If it says that the file store didn't give it a list of badges, or if "over 3 s" or "failed" is anything but 0 on either line, the message is right. **Don't roll back:** the store needs help, and the old version would cope worse. Follow "When the object store is in trouble" in [deployment.md](../../deployment.md#alerts). If that doesn't get it running, ask for help. Once it runs again, go on where you were, and every line of the table counts again.
3. If both are 0 on both lines, the store is running. Open any document in the vault three times, a minute apart, whatever it shows: the site only finds out when it is asked. If "The file store is answering again." arrives, the trouble was real but short: don't roll back, and write it down below. If it doesn't, **roll back.**

## Rollback

Do this as soon as a line of "Watch for", or of the table of messages, says so. Don't try to fix it first.

Open the football page. If it opens, however slowly, do the first part below. If it doesn't, do the second.

**Code, if the site still answers**

1. On GitHub, open the pull request of this release and click **Revert**, near the bottom. You should see a new pull request, ready to create. If there is no such button, sign in to GitHub first.
2. Click **Create pull request**. Wait until it says "All checks have passed", about 10 minutes. If a check fails, click **Re-run** on it once; if it fails again, ask for help.
3. Click **Merge pull request**, then **Confirm merge**. If the button says "Squash and merge", that is just as good. Write down the code of seven characters beside "merged commit".
4. Wait. The old version goes live once the checks on that merge have passed too, at one of the Pi's looks, every 15 minutes between 07:00 and 22:45. Allow 15 to 35 minutes, plus the Pi's own time. After about 22:35, it waits until 07:00. Then the bottom of the football page shows the code that you wrote down.
5. If the code isn't there after an hour (at 08:00, if you merged after about 22:35), if the Pi sends another of the messages in "Messages from the Pi, or no new version", or if the page stops opening, put the old version back by hand: do steps 2 to 5 of the next part, but not during the hours that it rules out.

**Code, if the site doesn't answer at all**

The Pi then normally refuses to release anything, the revert too. So somebody has to sign in to it.

**Not between about 03:30 and 05:00.** The nightly backup stops the database at 04:00, and step 3 needs the database, as it copies it first. Wait until the backup is over, probably by 05:00, and open the football page again. If it opens now, the backup was the reason: go on with "Watch for". If it doesn't, begin with step 1. At any other hour, begin at once.

1. Do steps 1 to 3 of the part above.
2. On the Pi, in the project folder, type `touch .deploy-hold`. It prints nothing. This keeps the Pi from releasing by itself while you work. Then type `systemctl is-active beara-self-deploy`. If it says `activating`, a release is under way: wait a minute and type it again. That can take some minutes; after 45, the Pi stops it by itself. With anything else, go on: `inactive` and `failed` are both fine, and with the site down, `failed` is the usual answer.
3. Type `git pull && make deploy`. It takes some minutes. If the last lines say "error" or "fatal", leave `.deploy-hold` where it is, copy them and ask for help. If the nightly football update is under way (it starts at 23:45), this can cut it off; the tables then stay as they are until the next one.
4. Open the football page. The bottom should show the code that you wrote down. If it doesn't, leave `.deploy-hold` where it is and ask for help.
5. Type `rm .deploy-hold`. Don't forget it: without this step, no later release goes live, and nothing reminds you.

**Settings**

1. Nothing to do: this release has no new settings.

**Data**

1. Nothing to do: this release doesn't change the database. The badges it saved stay, and the old version reads them as its own. Its notes about an outage stay too, and the old version doesn't look at them.

**How you know the rollback worked:** the bottom of the football page shows the code of the revert, the page opens in under 5 seconds, and `/healthz` says "ok". Then fill in "Afterwards". If any of the three isn't so, ask for help: the trouble has another cause.

**What is lost by rolling back:** nothing that members saved. The old weak spot comes back: a stuck file store can stop the whole site, nobody is told, and the vault can say "Document deleted" about a file that is still there. If the outage message had been sent, no all-clear follows, unless this release goes live again later.

## Afterwards

Result, times, surprises, and one thing to improve:
