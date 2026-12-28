# Project map

A plain-English guide to what this project is, how it runs and where it is weak. Written on 22 December 2026 from commit `f752262`, after a health check by five AI reviewers, one each for architecture, usability, testing, security and hosting.

**How sure we are.** "Tried" means someone ran it on a private copy for this check. "Read" means it comes from the code or the documents. Nobody looked at the live server or the live site, so anything about them is marked "not checked".

This file is public. Some security details are left out on purpose and were given to the owner directly.

**Who runs it.** One person owns it, releases it, runs the server and answers its alerts. So one person must be able to follow every guide and plan here, alone and on a phone. No step may rest on asking somebody else.

## In short

- The football pages are in good shape. The vault (the private notes library) isn't ready for more members yet.
- Merging to `main` puts code live by itself, probably within 40 minutes in the daytime. There is no rehearsal copy.
- Most releases can be undone with the **Revert** button on GitHub. A release that removes stored data can't, and the steps for that have never been practised.
- The most urgent job is to prove that the backups work, uploaded files included.

## 1. What it does and its main parts

It is the source of [itsbillw.eu](https://itsbillw.eu), a personal website run from a Raspberry Pi (a small, cheap computer) at home. It has:

- **Public pages:** a homepage, an About page, a football page with tables, charts and team pages, and a "How this works" page about the football data. The league table takes off the points that a league took off a club, with a footnote that says why, and marks who won, went up and went down. Each club has a strength rating, on one scale for the Premier League and the Championship, so its line goes on when it moves between them. A "Fixtures and results" card shows a season's games a matchweek at a time, the play-offs, and the clubs that went up and down.
- **The Learning vault:** an invite-only library of notes and PDFs. Each member sees only their own files.
- **An admin area** for the owner: leagues, seasons, invites and accounts.

| Part            | What it does                                                                                                            | Where it lives                                             |
| --------------- | ----------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------- |
| Website         | Shows the pages. It only displays football facts; it doesn't work them out                                              | `beara_bones/home`, `beara_bones/data`                     |
| Vault           | Accounts, notes, PDFs, search, zip import and export                                                                    | `beara_bones/learning`                                     |
| Pipeline        | Fetches match data, checks it, works out tables and statistics                                                          | `football/`, `data_modelling/`                             |
| Scheduler       | Starts the nightly football update and records each run (a tool called Dagster; a simple timer is kept as the way back) | `beara_bones/orchestration`, `deploy/`                     |
| Database        | Accounts, note titles, finished football tables (Postgres)                                                              | On the Pi                                                  |
| File store      | Uploaded files, club crests and the raw football downloads (Garage)                                                     | On the Pi                                                  |
| Outside helpers | API-Football supplies the data; Telegram carries alerts; Uptime Kuma watches for silence                                | API-Football and Telegram are outside; see risk 7 for Kuma |

**How a result reaches the screen.** At 23:45 Spain time the pipeline asks API-Football for each league's current season. It saves the raw answer, checks it, recalculates every table, then swaps the new set in all at once. Visitors see results the next day, not live. If a check fails, the site keeps the previous night's data and the owner gets a Telegram message.

## 2. Commands to install, run, test and build it

Run these from the project's top folder. You need [uv](https://docs.astral.sh/uv/) (it installs Python and everything the project uses), Docker (it runs the database) and Node 22.19 or later (for the JavaScript checks).

Every command marked "Works" was run for this check on 22 December 2026. The times are from a small, busy test machine.

**Install and run**

| Step | Command                                                  | Result                                                                                                            |
| ---- | -------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------- |
| 1    | `uv sync --locked`                                       | Works, under a minute                                                                                             |
| 2    | `cp .env.example .env`, then fill in one value           | **Not run.** The project's rules keep AI assistants away from that settings file, so we set the value another way |
| 3    | `make db-up`                                             | Works. Starts the local database                                                                                  |
| 4    | `uv run python beara_bones/manage.py migrate`            | Works. Creates the tables                                                                                         |
| 5    | `uv run python beara_bones/manage.py seed_demo_football` | Works. Loads a made-up league                                                                                     |
| 6    | `make run-dev`                                           | Works. The site is at http://127.0.0.1:8000                                                                       |
|      | `make serve-granian`                                     | Works. The same site on the web server used in production                                                         |
|      | `make db-down`                                           | Works. Stops the database and keeps its data                                                                      |

**Test**

| Command           | What it checks                                        | Result                                                                                                                       |
| ----------------- | ----------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------- |
| `make test`       | The main tests                                        | Works. 1,040 passed, 53 skipped, 8 minutes                                                                                   |
| `make coverage`   | The same, and how much of the code they reach         | Works. 91% reached; it fails below 90%                                                                                       |
| `make test-e2e`   | The site in a real browser                            | Works. 28 passed, 1 skipped. First time only: `uv run playwright install chromium` (not run: we used a browser already here) |
| `make test-site`  | The website without the pipeline's tools              | Works. 250 passed, 13 skipped                                                                                                |
| `make test-store` | A real file store (needs Docker and a tool, `rclone`) | Works. 20 passed                                                                                                             |
| `make test-js`    | The JavaScript                                        | Works. 16 passed                                                                                                             |
| `make lighthouse` | Page size and speed limits (needs Chrome)             | Works. All three pages are within their limits                                                                               |
| `make lint`       | Code style and common mistakes                        | Works                                                                                                                        |
| `make typecheck`  | Mismatched kinds of data in the code                  | Works                                                                                                                        |
| `make dbt-checks` | The structure of the football calculations            | **Couldn't run here** (blocked network). It passed on GitHub for this version                                                |
| `make audit`      | Known security faults in outside packages             | **Partly run.** The JavaScript half found none; the Python half was blocked here. Both passed on GitHub on 22 December       |

Run one full test command at a time. They share one test database, so two at once break each other (it happened to us).

**Build**

The website has no build step: the files are served as written. The nearest things are:

| Command              | What it makes                                  | Result                     |
| -------------------- | ---------------------------------------------- | -------------------------- |
| `make web-env`       | The slimmer install that the live website uses | Works                      |
| `make dbt-build`     | The football tables, and checks them           | Works. All 97 steps passed |
| `make publish-marts` | The same, then hands them to the website       | Works                      |
| `make dbt-docs`      | The public guide to the football data          | Works                      |

**Not run, and why:** `make pipeline` and `make pipeline-all` need the paid football data key. `make rebuild-football` and `make prune-raw` stopped because they need a file store. `make deploy`, `make backup-db`, `make offsite-backup` and `make restore-test` are for the live server only. `make install-hooks` changes how git behaves on your machine.

## 3. What happens when something is merged into `main`

**Yes, it goes live by itself.** Nobody presses a button.

1. Before the merge, GitHub requires nine checks to pass. Nobody can skip them or push straight to `main`. It doesn't require anyone else's approval.
2. After the merge, GitHub runs the checks again on `main`. The last five merges took 6 to 9 minutes.
3. The Pi looks for a new version every 15 minutes, from 07:00 to 22:45 Spain time.
4. If every check on that merge passed, the Pi installs the new version, copies the database, makes any database changes and restarts the site.
5. It then asks the site which version is running. If the site doesn't answer and the database wasn't changed, the Pi goes back to the version before by itself and sends a Telegram message.

Allow 10 to 25 minutes, plus the Pi's own time, which isn't recorded anywhere we could see. Something merged after about 22:35 waits until 07:00.

Three things to know:

- **Step 5 only asks "is the site up, and is the database there?"** It doesn't look at any page. A release can break the football page and still count as a success.
- **A successful release sends no message.** The commit in the page footer shows which version is live.
- **To pause releases,** create a file called `.deploy-hold` in the project folder on the Pi. Nothing reminds you to remove it.

How it is set up: [deployment.md](deployment.md#self-deploying). Why: [ADR-0023](adr/0023-self-deploying.md).

## 4. Hosting, staging and undoing a release

**Hosting.** Everything is on one Raspberry Pi 4 at home: the site, the database, the uploaded files and the most recent backups, all on one disk according to the documents. It depends on that disk, one power supply, one home internet connection and GitHub.

**Staging.** There is no staging copy (a private copy for rehearsing a release). Users see every change first. The [release template](templates/deployment-plan.md) asks for a staging rehearsal, so those boxes can't honestly be ticked today.

### How to undo a release today

First, find out whether the release changed the database: look at its pull request on GitHub under "Files changed". If it added a file in a folder called `migrations`, it did.

**A. The release failed and Telegram says "The site is back on …".** The site has already been put back. On GitHub, open the bad pull request, click **Revert**, and merge the new pull request when its checks pass. If the message says "It needs you", follow [When the site is down](deployment.md#when-the-site-is-down), and merge nothing until it says so.

**B. The release went live but something is wrong, and the database didn't change.** Click **Revert** on the pull request and merge when green. Allow 15 to 35 minutes plus the Pi's own time, daytime only. This was tried with a stand-in for the Pi, and it works.

It can be done sooner by someone who can sign in to the Pi: follow [part 4 of "When the site is down"](deployment.md#4-go-back-to-the-version-before), from its first line. It begins by pausing automatic releases. **Without that, the Pi puts the bad version back within 15 minutes.**

**C. The database changed.** It depends on the change:

- **It only added things:** use B. Part 4, which B links to, recognises such a change and goes on. If it stopped you over the database, yours is the other kind. The old code ran against the newest such change when we tried it.
- **It removed or reshaped things:** don't revert. The old code would look for data that has gone, pages would fail, and the Pi would still call it a success (tried). The database copy made just before the release has to be restored, and **anything members added since then is lost**. The [restore steps](deployment.md#operations) leave out pausing releases, stopping Dagster and going back to the old code first. So don't begin with them: work out the full steps with Claude first.

**Never rehearsed, as far as the project shows:** any undo on the real Pi, or restoring the database as part of one.

## 5. How well it is tested

**Well overall, and very well for the football data. The vault was the weak spot. Since 25 December 2026, tests keep members' files apart and hold the limits on uploads.**

- There are about 1,700 automated tests, 130 of them in a real browser. None failed here on 28 December 2026.
- We broke two important things on purpose, to see if the tests would notice. Letting bad football data through was caught by nine tests. Letting one member delete another member's notes was not caught at all. It is now: we took out each check that keeps members apart, one at a time, and each time a test failed (tried on 25 December).
- A plain `make test` can skip 11 backup tests without saying so loudly, if the machine's database tool is older than version 17. GitHub has the right version and runs them.

| Area                                        | How well tested                                                         |
| ------------------------------------------- | ----------------------------------------------------------------------- |
| Football data checks, tables and publishing | Strong                                                                  |
| Automatic releases                          | Strong, but on stand-ins, never a real server                           |
| Sign-in, lockout and invites                | Good                                                                    |
| Backups and restore                         | Good for the database; nothing opens a restored file                    |
| Football page in the browser                | Good for the league table, ratings and fixtures card; fair for the rest |
| PDF reader                                  | Fair                                                                    |
| Keeping members' files apart                | Strong                                                                  |
| Upload, import and export in the vault      | Good for the limits, weak in the browser                                |

**Important areas with no tests:**

1. **Uploading a file in the browser,** and the owner's progress panel for football updates.
2. **Awkward files.** We found cases that show the server-error page: a very long file name, and importing a file that isn't a zip.
3. **Updating a database that already has real data in it.** Nearly all tests start from an empty one.
4. **The front web server's settings (NGINX).** They exist only as text in the deployment guide, so nothing checks that the live ones match.
5. **The steps in [When the site is down](deployment.md#when-the-site-is-down).** Tests cover the Pi's link to them, which database changes are safe to go back from, and how the guide finds the version to go back to. Nothing warns you if an edit breaks another step, or if other new words in the messages of `scripts/self_deploy.py` no longer match the ones that the guide looks for. After either, try the steps on a private copy, never on the Pi. Its scripts are in git: `git checkout 775e8b8 -- docs/releases/release-while-down/private-copy` brings them back. How to use them is under "How to do it again" in `git show 775e8b8:docs/releases/release-while-down/rehearsal.md`.

## 6. The ten biggest risks, worst first

1. **Members' notes and files could be lost for good.** Everything is on one disk. A nightly encrypted copy to somewhere else was added on 21 December, but it stays off until someone sets it up on the Pi, and we found no sign that it has run. The twice-monthly restore test covers the database and never opens an uploaded file. The server's own settings aren't copied at all. _For users:_ if the disk fails, notes, PDFs and accounts could be gone, or the site could be down for days while it is rebuilt by hand.

2. **A bad release reaches everyone, and undoing it could make things worse.** There is no staging copy. The [steps for "it went live but it's wrong"](deployment.md#4-go-back-to-the-version-before) haven't been followed on the real Pi, and no way back from a release that removes data has been practised. _For users:_ broken pages for hours, or losing whatever they added that day.

3. **"Deleted" doesn't always mean deleted, and members aren't told what is kept.** Deleting a document in the admin leaves its file behind (tried). If the file store is down, the vault now says "Not deleted" and keeps the document in the list, so "Document deleted" is true (tried). But the text of a deleted note can stay among the site's saved copies on the server, where members can't see it; that is to be fixed before anyone is invited to the vault. Backup copies are kept too. There is no privacy notice, and members can't close their own account. _For users:_ private notes can outlive their wish to remove them. This may also be a legal duty under data-protection law (GDPR), so ask someone qualified.

4. **Control of the owner's GitHub account is control of the server.** Anything merged runs on the Pi within minutes with no second approval, and the documented setup gives the website, the releases and the backups the same user account on the Pi. _For users:_ one stolen login could expose private notes or take the site over.

5. **A future change could open up private notes.** This is much less likely since 25 December 2026: tests now cover every rule that keeps members apart, and a new page without such a test fails the checks (see section 5). Changes still go live automatically. _For users:_ another member could read, change or delete their private files.

6. **One badly written note broke all of a member's notes. Fixed on 25 December 2026.** A header with an extra colon, such as `title: Notes: part one`, made every note that member opened show an error page. Such a header is now shown as text at the top of its note, and the other notes open as usual (tested). _For users:_ importing an existing collection no longer sets it off.

7. **If the Pi goes down, probably nobody is told.** The site's own About page lists Uptime Kuma, the tool meant to notice, as running on the same Pi. The documents also mention a 04:00 backup that stops the database, so the site may be down for a while every night. _For users:_ they find an outage before the owner does.

8. **Football data can go stale or wrong, sometimes without a warning.** _For users:_ old tables, or most of a season missing. Three ways it can happen:
   - Someone has to remember to switch each group of leagues to the new season. If they forget, the update keeps fetching last season, no alert is sent and the public page still says "On schedule" (partly tried, partly read). Leagues that run by calendar year, such as the League of Ireland, are due about now.
   - A cut-short answer is accepted. When we fed in 12 matches, they replaced a season of 380 (tried).
   - One league's bad data can stop the update for every league, and no command rejects the bad download (tried). This one is unlikely, and the owner does get an alert.

9. **A file store in trouble stops the vault, without a clear message.** It no longer stops the football pages, which was the bigger half of this risk. In a rehearsal with a stuck store, a football page used to take over two minutes; now it takes half a second, some badges show the team's initials, and the owner gets a Telegram message ([ADR-0026](adr/0026-the-site-gives-up-on-the-file-store.md)). It hasn't been tried on the Pi. Still to come are the vault's own messages: a page that needs a file gives up within seconds, but a note then shows the general error page, and a PDF an empty box. _For users:_ members can't tell whether their file is lost or only out of reach for now.

10. **The tool that makes notes safe to display is no longer maintained.** Its makers (the package is called `bleach`) stopped on 5 June 2026, so new flaws won't be fixed. It removed every hostile sample we tried. The daily package check looks for known faults, so it won't warn about this. _For users:_ nothing today; over time, a growing chance that a hostile note could act as the person reading it.

**Just outside the ten:** the league table can still differ from the official one, in two ways.

- **Clubs level on points in Spain and Italy.** Every league is ranked by points, goal difference, then goals scored. Spain and Italy use the games between the level clubs first, so a few places may be wrong. A line under their tables says so.
- **A new points deduction, until somebody adds it.** The points come from [a list kept by hand](pipeline.md#points-taken-off-a-club). Nothing notices a new ruling in the season being played, so the table is wrong until somebody notices and adds a line. [A command](pipeline.md#compare-our-points-with-the-suppliers) compares our points with the supplier's when somebody runs it. When this was written, it had never read a real answer from the supplier.

## 7. Where people get stuck or give up today

Found by using a private copy of the site as each type of user. We have no visitor numbers, so the order is a judgement.

**A first-time visitor**

- The homepage card says "Open the vault", but it leads to a sign-in page. Both now say that the vault is by invitation only. There is still nothing there for somebody without an invitation.

**A football follower on a phone**

- In "Projected finish", the title, top-four and relegation chances are off the right-hand edge. A small line above the table says to scroll for them.
- Some team names are cut to "Ca…" or "P..", and the 1 to 5 difficulty numbers are explained only when you hover with a mouse.

**A vault member**

- **Forgotten password:** there is no reset link and no contact. After five wrong tries they are locked out for 15 minutes. Signed-in members can't change their password either.
- **First visit:** the invite says only "You've been invited", not to what or by whom. They land in an empty vault and must create a folder before they can add anything.
- **Reading a PDF:** on a phone the text is tiny and the + button doesn't enlarge it. A screen reader (software that reads the page aloud for blind people) gets none of the document's text, so those members can't read PDFs here at all.
- **Writing a note:** leaving the page loses unsaved typing without a warning.
- **Search:** it looks only at titles and file names, as the homepage now says. People may still think a note is lost.
- **Importing a zip:** files it can't handle are skipped without a word, so someone could delete the originals.
- **Large uploads (possible, not checked):** the site promises 25 MB. The web server settings in our guide don't raise that server's usual limit of 1 MB. If the live server matches the guide, most PDFs would be refused.

**The owner**

- The invite screen shows a shortened address that doesn't work if copied, and nothing emails it to the person.
- The page with "Rebuild from storage" isn't linked from the admin home page.

**What works well:** automatic accessibility checks found nothing on the six public pages, upload errors name the file and the reason, and PDFs reopen where you stopped.

## 8. Questions for you

**Most urgent**

1. Has the off-site backup been set up, has it run, and has a restore test passed even once?
2. Are the passwords that unlock those backups kept somewhere other than the Pi? Without them the backups can't be read.
3. Does anything outside your home watch the site? Is Uptime Kuma on the same Pi?
4. Has the League of Ireland's 2026 season finished, and is 2027 set up in the admin?
5. Does your GitHub account use a passkey or two-step sign-in, and which apps can write to this repository?

**About the vault**

6. Is it meant to share your notes, or to give each person a private space? The homepage suggests the first; it does the second.
7. Who are the members, how many are there, and do you plan to invite more soon?
8. Are you happy to reset passwords by hand, or do you want people to do it by email?
9. How long should a deleted document stay in the backups?
10. What is the largest upload the live web server accepts?

**About the football page**

11. Who is it for: casual fans, or people who enjoy statistics?
12. Which leagues are live, and must their tables match the official ones? Is next-day data enough?

**About running it**

13. What is the 04:00 backup, where does it copy to, and how long is the site down?
14. Has a release ever failed on the Pi, and how long does one take there? The file `deploys.log` would show it.
15. Dagster runs the nightly update. Do you want to keep the simple timer as the way back?
16. Do you have a spare machine that could be a staging copy, and can anyone else sign in to the Pi if you're away?

When this was written there was no list of stakeholders, so none of it was checked against what people have been promised. There is one now: [STAKEHOLDERS.md](STAKEHOLDERS.md).

## 9. Work that was put off

None of this is done, and none of it has a date. The list was moved here on 26 December 2026 from the papers of finished releases.

**To do before anyone is invited to the vault**

- Say so when a page or PDF can't get its file, and offer to try again. The PDF reader's message must also work with a screen reader.
- Keep the typed text when a save fails. Say what didn't happen when a new note, an upload, an import or an export fails, and never hand over an incomplete export. Mark "Not deleted" as an alert.
- Watch a few people meet these messages. After a failed save, do they think that the text is gone? That matters most. Do they notice "Not deleted", and can they read the one about a refused zip before it goes?
- Let a note whose file is missing say so on its page, and be deleted there. Show an icon, not a broken picture, for a PDF whose preview can't load.
- Remove a deleted note's text from the site's saved copies (risk 3), and clear up the hidden pieces of failed uploads.
- Compare the stored files with the documents, without changing anything. Before 24 December 2026 the vault could say "Document deleted" when the file had stayed.
- Stop slow preview pictures from holding up other pages ([ADR-0026](adr/0026-the-site-gives-up-on-the-file-store.md)).
- Refuse a zip with a folder name that is too long, or a note with a very long title, with a clear sentence.
- Tell the owner of a damaged note as soon as it is skipped, not only when somebody opens it. Write and try the steps to put back a single file.
- Make a document's two file keys read-only in the admin. An administrator can type one by hand today, and so attach the wrong file. Members can't.
- Ask somebody qualified in data protection what may be kept after a delete, what members must be told, and whether screenshots of the site's log may be shown to an AI service.

**To do to keep the Pi safe and up to date**

- Send a message once a day while automatic releases are paused. A forgotten pause also holds back security fixes.
- Ask somebody who knows Linux servers how far a fault in the site could reach into the Pi.
- Say in the guide what the Pi never asks for, so that a false message stands out.
- Link to the guide from the messages about a failed release, and say where to look in the message about the file store.
- Give the restart command and the link also when the Pi first notices another fault, such as a full disk.
- Stop a version that failed once from being tried again while going back. That can happen today, though rarely. It was found by reading only.
- Try the guide once on a real phone: do its links open at the right heading, and can you paste a grey box and change a word in it? If you have done this, take the line out.

**To ask football followers**

- Shown a table with 16 initials and 4 badges, do they think that something is broken?
