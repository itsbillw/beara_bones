# Deployment plan: the About me page

**Version being released (commit):** \_\_\_\_ (NEW: write it down at step 7). It brings in the branch `about-me-page`. The last version of it that was checked: `f5d3514`. If anything but papers changes after that, this plan has to be checked again
**Version to go back to (commit):** `cbd070b` (OLD)
**Planned date and time:** \_\_\_\_, between 08:00 and 12:00 Spain time, on a day when you can sign in to the Pi
**Merged at:** \_\_\_\_ **Live at:** \_\_\_\_ **Page shown at:** \_\_\_\_
**Person releasing:** the owner, alone. No step rests on asking somebody else.
**Your link to this page:** \_\_\_\_ (Claude gives you a lasting link once this page is saved on GitHub)

Going back takes this page out of the project. The lasting link goes on working, so save it on your phone. The same steps are in the pull request's text.

**Words used here**

- **Tell Claude:** change nothing more, open a Claude Code session on this project, and say what you see. Never paste passwords, keys, the `.env` file, or **anything that you typed into the About me form**.
- **A code:** the seven characters that name a version.
- **The football page opens:** you see its league table at `itsbillw.eu/data`. An error page doesn't count.
- **A private window:** a browser window that isn't signed in. Your browser may call it "Incognito". It shows what visitors see.
- **Hidden:** a private window says "This page wandered off." at `itsbillw.eu/about/me`.
- **Hide the page:** open `itsbillw.eu/admin/home/aboutme/`, untick "Show this page to visitors", and press Save. Only "Saved. Only you can see this." means that it is hidden. **"Nothing was saved. Visitors still see the page as it was." means that it is still public, also when the tick looks off.** Then open that address again, change nothing but the tick, and save. Refused again: use [the hide box](#the-hide-box).

## In plain English

**What changes for visitors on the day: almost nothing.** The coloured words and the intro on `itsbillw.eu/about` are easier to read. The site is away for a minute or two while it restarts.

**What changes for you:** the admin has a new entry, "About me". You write your page there. It stays hidden until you tick "Show this page to visitors".

**There are two releases in one.** The code goes live by itself after the merge (steps 7 to 9). Your page goes live when you tick the box (step 21). That can be days later.

**The worst that could realistically happen:**

1. The new version doesn't start, and the whole site stays down until you sign in to the Pi. **The Pi can't go back by itself this time,** because the release adds tables to the database, and that always turns its automatic way back off. Going back by hand is safe: the release only adds empty tables.
2. Something about you becomes public before you want it to. The steps below are in this order to prevent that.

There is no new setting, key, service, package or cost.

## Before

- [ ] All automated checks are green. _They run on the pull request: step 5. They passed on another computer on 1 January 2027, with a slightly older database and browser than the live site and GitHub use: see [the evidence](evidence.md)._
- [ ] Evidence approved by the person releasing
- [ ] Tried on staging by the person releasing. _Not possible: there is no staging copy. Steps 12 to 15 are your own try, with made-up words._
- [ ] Rollback rehearsed on staging. Date: \_\_\_\_ Time taken: \_\_\_\_ _Not rehearsed, neither on a staging copy nor on the Pi. On 1 January 2027 an AI did it on a private copy on another computer: see "What was tried"._
- [ ] Backup taken and restore tested (if data changes). Date: \_\_\_\_ _The Pi copies the database by itself during each release. No step here needs that copy. No backup has been tested on the Pi._
- [ ] New settings and keys added to live. _None._
- [ ] Anyone affected has been told, using stakeholder-summary.md. _Nobody but you is affected until step 21._
- [ ] You have saved two links on your phone: the lasting one to this page, and [the guide "When the site is down"](https://github.com/itsbillw/beara_bones/blob/main/docs/deployment.md#when-the-site-is-down).

## Release steps

Merge nothing else until the morning after the merge. Once something else has been merged, `cbd070b` is no longer the version before. To undo this release then, use only "Go back on GitHub".

### A. Before the merge

**1. Search the project for your name and employers.** Do this on your computer, in a terminal, in the project's folder. Not through Claude.

Type these two, one after the other. They may print many lines, or nothing:

```bash
git fetch --all
```

```bash
git fetch origin '+refs/pull/*/head:refs/remotes/pr/*'
```

Then paste this, press Enter, type **one** word, and press Enter again. The word isn't shown. Do it once for your surname, and once for each employer, with the most unusual word of its name. **Has the word an accent? Search twice:** with it, and without it.

```bash
read -rs W; git log --all -p -m --format=fuller | grep -aciF -- "$W"
```

- You should see: `0`, each time. It can take a minute.
- A very large number, over a million: you pressed Enter without a word. Do it again.
- Any other number: don't merge. That word is in the project, and **it is public already**, as branches are on GitHub before a merge. Tell Claude "the search found something", and not the word.

**2. Look at what the search can't read:** the pictures in [the pull request](https://github.com/itsbillw/beara_bones/pulls), and its text.

- You should see: only Robin Sample, who is made up.
- Anything about you: don't merge. Tell Claude where it is.

**3. Open `itsbillw.eu/data`** and scroll to the very bottom.

- You should see: "Version `cbd070b`".
- Another code: don't merge. Tell Claude, as the way back below then names the wrong version.

**4. Check that you can sign in to the Pi.** Sign in, and paste this:

```bash
cd "$(systemctl show -p WorkingDirectory --value beara-self-deploy)" && ls deploys.log
id -un && systemctl show -p User --value beara-self-deploy
TZ=Europe/Madrid date +%H:%M
git rev-parse --short=7 HEAD
ls .deploy-hold
```

- You should see: `deploys.log`, the same name twice, the time in Spain, `cbd070b`, and "No such file" for `.deploy-hold`.
- Two different names: sign in as the second one, and try again.
- `.deploy-hold` alone on the last line: releases are paused. For that or anything else, don't merge, and tell Claude.

**5. On GitHub, open the pull request** and scroll to the box with the checks.

- You should see: "All checks have passed". It takes 10 to 20 minutes.
- Still running after 30 minutes, or failed: see "To run a check again" below. **Don't merge, even if the button is green.**

### B. The merge

**6. Look at the clock.** It must be between 08:00 and 12:00 in Spain, and you must have about two hours in which you could sign in to the Pi.

- If not: wait for another day. Nothing is lost by waiting.

**7. Press "Merge pull request", then "Confirm merge".** If the button has other words, press the small arrow beside it, and choose "Create a merge commit" first.

- You should see: a purple "Merged" label, and "merged commit" with a code. That code is NEW. Write it and the time at the top of this page.
- A grey button: the lines above it say why. Tell Claude. Don't use any "bypass" option.

**To run a check again:** press its name. If it is still running after 30 minutes, press **Cancel workflow** (or **Cancel run**) first, and wait until it has stopped. Then press **Re-run jobs** and **Re-run failed jobs** (or **Re-run all jobs**, if that is the only choice). Do this once. If it fails again, tell Claude.

### C. Straight after the merge

**8. Wait 15 minutes. Then reload `itsbillw.eu/data`** every few minutes, and look at the very bottom.

- You should see: "Version" with the code NEW, usually within 45 minutes of the merge. The page can be away for a minute or two meanwhile, or look bare, without colours and layout. Write the time at the top.
- Anything else: go to "If something else happens".

**9. Do the "Live checks" below,** one by one.

- You should see: what the table says.
- Something else: wait 10 minutes and look once more. Still wrong: **go to "Rollback"**.

**You can stop here for the day.** The page is hidden and empty, and can stay so for as long as you like.

### D. Before you type the first real words

**10. Ask whether the database writes down what you type.** Sign in to the Pi, and paste this:

```bash
cd "$(systemctl show -p WorkingDirectory --value beara-self-deploy | grep . || echo /srv/beara_bones)/beara_bones" &&
DJANGO_SETTINGS_MODULE=beara_bones.settings.prod uv run --no-dev python manage.py dbshell -- -X -At -P pager=off -c "SELECT CASE WHEN current_setting('log_statement') IN ('none', 'ddl') AND current_setting('log_min_duration_statement') = '-1' AND current_setting('log_min_duration_sample') = '-1' AND current_setting('log_transaction_sample_rate') = '0' THEN 'QUIET' ELSE 'NOT QUIET' END"
```

- You should see: `QUIET`, on the last line. Lines that begin with `INFO` don't matter.
- `NOT QUIET`: each save could be copied into the database's log on the Pi. Type no real words yet, and tell Claude.
- Anything else: the same.

**11. Check who can sign in, and sign in afresh.**

1. Sign in, and open `itsbillw.eu/admin/auth/user/?is_staff__exact=1`. It lists who can open the admin. Anybody there may have the right to read a hidden draft.
   - You should see: one line, with your own name.
   - Somebody you know: open that line, untick "Staff status", and save. That person can't open the admin any more. If they must, tell Claude first.
   - Somebody you don't know: type no real words, and tell Claude.
2. **Your password alone opens the admin, and from now on whoever has it can publish words in your name.** It must be long, and used nowhere else. If it isn't, press "Change password" at the top of the admin.
   - You should see: "Your password was changed."
3. Sign out, and sign in again, on the phone or computer where you will write. A sign-in lasts two weeks.
   - It refuses the right password: wait 20 minutes and try once more. Still refused: **go to "Rollback"**.

**If a sign-in page appears when you press Save,** don't sign in there. Open a new tab, sign in, then come back and press Back. Before you save, do two things, as the form says too:

- **Make sure that "Show this page to visitors" is as you want it.** It shows what was last saved, not what you changed since. Ticked means public.
- Add any new job or line again. Those don't come back.

**12. Save made-up words first.** Open `itsbillw.eu/admin/home/aboutme/`. Type `Robin Sample` under Name, and `Testing` under Bold line. Leave the tick off. Press Save.

- You should see: "Saved. Only you can see this."
- "Nothing was saved.", an error page, or anything else: type no real words, and tell Claude.

**13. Press "View saved page",** at the top of the form. Then open `itsbillw.eu/about/me` in a private window.

- You should see: Robin's page for you, with "Only you can see this page." at its top. In the private window: "This page wandered off."
- The private window shows Robin: **go to "Rollback"**.

**14. Show it for a minute, and hide it again, on your phone.** Visitors could see Robin for that minute. That does no harm.

1. Tick "Show this page to visitors", and press Save. You should see "Saved. Visitors can see this now.", and Robin in the private window after a reload.
2. Untick it, and press Save. You should see "Saved. Only you can see this.", and "This page wandered off." in the private window after a reload.
3. Press your browser's Back button once. **The tick must still be off.**

- The tick is on again after Back: don't press Save. Type no real words, and tell Claude which phone and browser you have.
- Anything else went differently: type no real words, and tell Claude.

**15. Try the box for emergencies,** while nothing can go wrong. Sign in to the Pi, and paste [the hide box](#the-hide-box).

- You should see: `UPDATE 1`, on the last line.
- Anything else: type no real words, and tell Claude. Without this box you can't hide the page when the form doesn't work.

**Now type your real words** over Robin's.

- Leave the tick off.
- Save after each job or section, not only at the end.
- **Keep a copy of the text somewhere else,** such as in your notes. The form has no history: what you delete is gone.
- "Nothing was saved.": what you typed is still in the form. The message beside a box says what to mend. If it says "This was saved after you opened it here", copy what is new, open the form again, and paste it in.

**From here on, your words are in the database, and so in its backups.** Taking them out of the form later doesn't take them out of older backups.

**16. Save a backup that holds them.** The Pi makes one by itself only during a release, as the nightly one wasn't set up when you looked on 29 December. It keeps the newest 10, so this deletes the oldest. Sign in to the Pi, and paste this:

```bash
cd "$(systemctl show -p WorkingDirectory --value beara-self-deploy)" && make backup-db
```

- You should see: "Backed up the database to", and a file's name.
- Anything else: your own copy is the only one. Tell Claude.

### E. Before you show the page

**17. Read the whole page on your phone, and again on a computer,** with "View saved page". Open every job.

- You should see: nothing that you wouldn't tell a stranger. No phone number, no home address, nothing about other people.
- Something that shouldn't be there: take it out, save, and read it again.

**18. Press "Say hi".**

- You should see: a new e-mail, to an address that you are happy to have beside your name. You needn't send it.
- Another address, or no such button: the address is a setting on the Pi. Tell Claude before you go on.

**19. Show the preview to three people,** on your own screen, for ten seconds each. Ask: who is this, and what do they do?

- You should hear: a right answer from all three.
- One of them can't say: rewrite the opening, and ask somebody new. Don't write their answers down in the project.

**20. Look at the clock.** Do the next step when you can look again an hour later, and not between 22:00 and 08:00.

**Point of no return: step 21.** You can hide the page at once, at any time. But search engines, web archives and people can keep what they saw while it was public. **Nothing brings that back.**

**21. Tick "Show this page to visitors", and press Save.**

- You should see: "Saved. Visitors can see this now." Write the time at the top of this page.
- "Saved. Only you can see this.": the box isn't ticked. Tick it, and save again.
- "Nothing was saved.": the message beside a box says what to mend. Nothing is public yet.

**22. Look at it as a visitor,** in a private window: `itsbillw.eu/about/me`, then `itsbillw.eu/about`.

- You should see: your page, without the line "Only you can see this page." Then, on both, "About the site" and "About me" at the top.
- Something you don't want public: **hide the page,** as "Words used here" says.
- Something else is wrong: hide the page, and tell Claude what it is. It is no reason to undo the release.

If all is well, paste `https://itsbillw.eu/about/me` into a chat with yourself. You should see the cartoon portrait beside the link. Another picture, or none: leave the page as it is, and tell Claude.

## The hide box

For when the form doesn't open or won't save. It works with the new version and with the one before. Sign in to the Pi, copy the whole box, paste it, and press Enter:

```bash
cd "$(systemctl show -p WorkingDirectory --value beara-self-deploy | grep . || echo /srv/beara_bones)/beara_bones" &&
DJANGO_SETTINGS_MODULE=beara_bones.settings.prod uv run --no-dev python manage.py dbshell -- -X -P pager=off -c "UPDATE home_aboutme SET shown = false, saved_at = now(), saved_form = ''"
```

Look at the last line:

- `UPDATE 1`: the page is hidden. Check it in a private window.
- `UPDATE 0`, or "does not exist": there is no About me text in the database, so there is nothing to hide.
- A line with only `>`: part of the box is missing. Press Ctrl and C, and copy the whole box again.
- Anything else: the page may still be public. Look in a private window. If it is, tell Claude now.

It removes no words. A form that you had open before is refused when you save it: open it again.

## If something else happens

| What you see                                                                                              | Do this                                                                                                                                                                                                                                                    |
| --------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| The football page doesn't open, twice, 5 minutes apart                                                    | Do "Go back on the Pi", under "Rollback"                                                                                                                                                                                                                   |
| Telegram: "Deploying … failed: … It needs you."                                                           | The new version is in place but doesn't work properly. Do "Go back on the Pi", also if the page opens                                                                                                                                                      |
| Telegram: "Deploying … failed: … The site is back on cbd070b."                                            | The Pi has put today's version back. Do "Go back on GitHub", or the next merge brings this release again                                                                                                                                                   |
| Telegram: "… is not deployed: on GitHub, … did not pass."                                                 | Nothing went live, and nothing is broken. Open the [list of versions](https://github.com/itsbillw/beara_bones/commits/main), press the red cross at the top, and run the failed check again once. Green: go on with step 8. Red again: tell Claude         |
| Any other message with "is not deployed", or the code OLD an hour after the merge                         | Nothing went live, and the site runs as before. Tell Claude                                                                                                                                                                                                |
| Telegram: "a page of the site failed", and its line "Page:" has "about", "aboutme" or "address not known" | Hide the page if it is shown. Then tell Claude. **Don't copy the log that the message points to:** if the database refused a save, your words are in it                                                                                                    |
| The same message, with another page                                                                       | It isn't about this release. Tell Claude, and carry on                                                                                                                                                                                                     |
| `/about/me` says "This page is taking a short break"                                                      | The database is stopped, or its answer is wrong. Look at the football page. It opens: wait 10 minutes, and if the words are still there, tell Claude. It doesn't open: the first row                                                                       |
| You restored a backup of the database                                                                     | It holds the words and the tick of its own day. [The restore guide](https://github.com/itsbillw/beara_bones/blob/main/docs/deployment.md#restore-a-database-backup) hides the page. If this release was undone by then, use the hide box before it returns |
| A word, a colour or a picture is wrong                                                                    | It is no reason to go back. Change the words in the form. For the rest, tell Claude                                                                                                                                                                        |

## Live checks, straight after

Do 1 to 4 in a private window. The Pi's own check after a release only asks whether the site and its database answer. **It doesn't notice a broken About page, so this table is how you find out.**

| Check                                                                            | Healthy                                                                                                     | Actual |
| -------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- | ------ |
| 1. [Football page](https://itsbillw.eu/data)                                     | A league table, and the code NEW at the very bottom                                                         |        |
| 2. [Homepage](https://itsbillw.eu)                                               | It opens as before                                                                                          |        |
| 3. [About page](https://itsbillw.eu/about)                                       | It opens. The coloured words are easier to read. At the top there is **no** "About the site" and "About me" |        |
| 4. [About me page](https://itsbillw.eu/about/me)                                 | "This page wandered off."                                                                                   |        |
| 5. Sign in, with "Owner sign-in" at the very bottom, and open page 4 again       | You can sign in. The page still says "This page wandered off.", as nothing is saved yet                     |        |
| 6. [The form](https://itsbillw.eu/admin/home/aboutme/)                           | "Add About me", with empty boxes and the tick off. Save nothing yet                                         |        |
| 7. On a computer: [the list for search engines](https://itsbillw.eu/sitemap.xml) | It opens, and `about/me` isn't in it                                                                        |        |

"Actual" is for what you saw.

## Watch for

How long: until the morning after the merge, and again until the morning after step 21. Where to look: Telegram, `itsbillw.eu/data`, and `itsbillw.eu/about/me` in a private window. Look once in the evening, and once the next morning after 08:00. From 04:00 until about 05:00 it doesn't count: a nightly backup stops the database.

| Number                                                                                  | Normal | Roll back if                                                          |
| --------------------------------------------------------------------------------------- | ------ | --------------------------------------------------------------------- |
| Times that the football page doesn't open, 5 minutes apart                              | 0      | 2 in a row. Use "Go back on the Pi"                                   |
| Telegram messages "Deploying … failed" with "It needs you"                              | 0      | 1. Use "Go back on the Pi"                                            |
| Times that `/about` doesn't open in a private window, 10 minutes apart                  | 0      | 2 in a row, while the football page opens. Use "Go back on GitHub"    |
| Times that a private window shows your page while the form says "Only you can see this" | 0      | 1. Use the hide box **first**, then "Go back on GitHub"               |
| Failed sign-ins with the right password, 20 minutes apart                               | 0      | 2. Use "Go back on GitHub"                                            |
| "a page of the site failed" messages about `about` or `aboutme`, in one day             | 0      | 3, an hour or more apart. Use "Go back on GitHub". Fewer: tell Claude |

**What nobody tells you.** A release that works sends no message. Nor does anything tell you that a word on your page is wrong, that the page looks bad on some phone, or that it is hidden when you want it shown. While the database is stopped, no message comes about the page either. Only a look finds those.

## Rollback

Do this as soon as a "roll back if" number is reached. Don't try to fix it first.

**Only your words are wrong, or you want the page gone? Don't go back.** Hide it, as "Words used here" says. It is gone at once.

**First, hide the page.** Leave this out if you have never saved anything in the form.

1. Do it as "Words used here" says, until you see "Saved. Only you can see this." **Otherwise the page is public again the moment this release comes back.**
2. The form doesn't open or won't save: use [the hide box](#the-hide-box). If the site is down, do "Go back on the Pi" first, and use the box after it.
3. Only if your words should go for good: empty every box, open each of the five lists and each job, tick "Delete" on every entry, and press Save. Do this now, as there is no form after going back. Older backups still hold the words.

**Which one?** The football page doesn't open, or Telegram says "It needs you": "Go back on the Pi", which is faster but needs you to sign in. Otherwise: "Go back on GitHub".

**Code: Go back on GitHub** (about 30 to 60 minutes, and only between 07:00 and 22:45 Spain time)

1. Open the pull request of this release and press **Revert**, near the bottom. No such button: open the page in your browser instead of the GitHub app, and sign in. You should see a new pull request, ready to create.
2. Press **Create pull request**, and wait for "All checks have passed". A check that fails or hangs: see "To run a check again". If it fails again, or GitHub says that it can't revert, don't merge, and tell Claude.
3. Press **Merge pull request** and **Confirm merge**. Write down the code beside "merged commit": \_\_\_\_
4. Reload the football page now and then. Its bottom should show that code within 45 minutes. If it still shows another code after an hour, tell Claude. If the page stops opening, do "Go back on the Pi".

**Code: Go back on the Pi** (some minutes; how many on the Pi isn't known. Not between 23:30 and 05:00 Spain time)

1. **Has anything else been merged since this release?** Then the codes in 2 and 3 don't fit. Follow the guide [from its first line](https://github.com/itsbillw/beara_bones/blob/main/docs/deployment.md#when-the-site-is-down), and only the guide. Otherwise sign in to the Pi, and open it.
   - The football page doesn't open: follow it from its first line. It restarts the site and looks at the database first. If it says "you are done" before its part 4, the site is well: stop there, and tell Claude.
   - The football page opens, and Telegram said "It needs you": go straight to [its part 4, "Go back to the version before"](https://github.com/itsbillw/beara_bones/blob/main/docs/deployment.md#4-go-back-to-the-version-before). It first asks about the About me page: you have done that above.
2. Part 4 uses two codes. **LIVE is NEW,** the one from step 7. **GOOD must come out as `cbd070b`.** If it doesn't, stop and tell Claude.
3. Part 4 asks whether the database changed. For this release it lists one file, `beara_bones/home/migrations/0003_about_me.py`. The next question prints `migrations.CreateModel` and `migrations.Migration`, and nothing else. That means: **it is safe to go on.** Anything else: [stop, as the guide says](https://github.com/itsbillw/beara_bones/blob/main/docs/deployment.md#what-stop-means).
4. Follow part 4 to its end. It has you press **Revert** on GitHub too, and then takes the pause off. Don't leave that out: no later release goes live without it.

**Settings**

1. Nothing to do. This release changes none.

**Data**

1. Nothing to put back. Six tables stay in the database, with your words, and nothing reads them.
2. **Don't restore a copy of the database.** It wouldn't help, and would lose what was added since.

**How you know the rollback worked:** the football page opens. `itsbillw.eu/about/me` says "This page wandered off." also when you are signed in. The code at the bottom of the football page is the one that you wrote down after "Go back on GitHub", or `cbd070b` after "Go back on the Pi". After the second, the code changes once more when you take the pause off, and that is right.

**What is lost by rolling back:** the page, its form, and the easier colours on `/about`. Not your words, unless you emptied the form. This page and the guide's parts about the About me page leave the project too: your lasting link and the pull request keep them.

### If the release comes back later

1. **Before** you merge it again, use [the hide box](#the-hide-box). You should see `UPDATE 1`. Otherwise, a tick that was left on makes the page public at once.
2. Merge it. Once it is live, look at `itsbillw.eu/about/me` in a private window. You should see "This page wandered off."
3. Your words are in the form again. Read them before you tick the box.

## What was tried

On 1 January 2027 an AI did this on a private copy on another computer: with the live site's kind of settings, a real database (version 16; the live one has 17), made-up football data and Robin Sample. The Pi's own release script did the releasing. Its sudo, its services, GitHub and Telegram were stand-ins. **None of it was done on the Pi, by a person or with GitHub's buttons.** The lines marked \* were tried on `b82a03b`, the others only on `b96ee80`. The times are from `b96ee80`. After `b82a03b`, only a sentence in the form, the guide and tests changed. On `b82a03b` the computer was busy: each release took 48 to 75 seconds, and the site was away for about 12 in the one that was timed.

| Tried                                                                 | Result                                                                                                                                    |
| --------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------- |
| The version before, running on the new tables \*                      | Every page that was opened worked, signing in and the admin too                                                                           |
| The release \*                                                        | 19 seconds, with the site away for about 3. The page was hidden, and the form empty                                                       |
| Going back, with Robin's page still shown \*                          | 24 seconds. The page was gone, the admin worked, and the words stayed in the database                                                     |
| The release coming back, with the tick left on                        | **Robin was public at once.** Hence the hide box before a second merge                                                                    |
| A release that changes the database, and a site that then won't start | The Pi left the new version in place, and wrote "It needs you". The guide's part 4 gave `cbd070b` as GOOD, and the site came back with it |
| The hide box \*                                                       | `UPDATE 1` on both versions. A form that was open before was refused                                                                      |
| Hiding the page with a mistake in another box \*                      | **It stayed public,** and the form said so, though the tick looked off. With only the tick changed, it was hidden                         |
| A whole restore of a backup in which the page was shown               | Hidden afterwards, with the words of the backup. A backup from before the release worked too                                              |
| A damaged table                                                       | `/about` still opened, without the switch. A message came for the About pages, the form and the list for search engines                   |
| The database stopped                                                  | `/about` still opened for visitors. No message, as intended                                                                               |

**Not known:** how long the release takes on the Pi, how the form behaves on a real phone or in Safari or Firefox (steps 12 to 14 find out), and whether your real backups can be restored.

## Afterwards

Result, times, surprises, and one thing to improve:
