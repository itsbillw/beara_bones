# Project map

A plain-English guide to what this project is, how it runs and where it is weak. Written on 22 December 2026 from commit `f752262`, after a health check by five AI reviewers, one each for architecture, usability, testing, security and hosting.

**How sure we are.** "Tried" means someone ran it on a private copy for this check. "Read" means it comes from the code or the documents. Nobody looked at the live server or the live site, so anything about them is marked "not checked".

This file is public. Some security details are left out on purpose and were given to the owner directly.

**Who runs it.** One person owns it, releases it, runs the server and answers its alerts. So one person must be able to follow every guide and plan here, alone and on a phone. No step may rest on asking somebody else.

## In short

- The football pages are in good shape. The site also had a private library of notes, which has been removed ([ADR-0030](adr/0030-the-learning-vault-is-removed.md)).
- Merging to `main` puts code live by itself, probably within 40 minutes in the daytime. There is no rehearsal copy.
- Most releases can be undone with the **Revert** button on GitHub. **Don't press it for a release that removes stored data, unless that release's guide says that you can.** [The notes library's removal](deployment.md#the-learning-vaults-removal-once-after-the-release-that-removes-it) is one that can: the library comes back empty. For any other such release, the steps back have never been practised.
- The most urgent job is to prove that the backups work.

## 1. What it does and its main parts

It is the source of [itsbillw.eu](https://itsbillw.eu), a personal website run from a Raspberry Pi (a small, cheap computer) at home. It has:

- **Public pages:** a homepage, an About page, a football page with tables, charts and team pages, and a "How this works" page about the football data. The league table takes off the points that a league took off a club, with a footnote that says why, and marks who won, went up and went down. Each club has a strength rating, on one scale for the Premier League and the Championship, so its line goes on when it moves between them. A "Fixtures and results" card shows a season's games a matchweek at a time, the play-offs, and the clubs that went up and down. A link to a card on the football page opens on that card, with its title just under the header. The title stays there while slower parts load, until the visitor does something. When the race and table are set to an earlier matchweek, "Show the latest" takes them back to the latest. Once the visitor changes what is shown, the link's matchweek and other settings leave the address bar. The tab's title, and the address that other apps are given, follow the league, season, tab and club now shown. Apps show it with a picture and a headline, which the website draws itself ([ADR-0032](adr/0032-the-site-draws-its-own-link-previews.md)). Each card, and each of the three charts on the Team tab, has a Share button. A visitor sees how the link will look, and copies it or, on a device that can, hands it to another app. The link follows the latest figures, unless it names an earlier matchweek of the race or table. A link to the fixtures always keeps the matchweek shown. There is no data download.
- **A page about the owner,** at `/about/me`. The owner writes it in the admin, and none of their details are in this repository ([ADR-0031](adr/0031-the-owners-details-live-in-the-database.md)). It is hidden until they tick "Show this page to visitors". While it is shown, `/about` links to it. To hide it again, they untick that and press Save. If the form doesn't work, [there is another way](deployment.md#hide-the-about-me-page-in-a-hurry). Typed text can be lost if your sign-in has run out, or if the database is stopped when you press Save ([what comes back](adr/0031-the-owners-details-live-in-the-database.md#consequences)). So sign in afresh before a long session, and keep a copy of the text elsewhere.
- **An admin area** for the owner: leagues, seasons, accounts and the words of the About me page. The way in is the small "Owner sign-in" link at the bottom of every page.

| Part            | What it does                                                                                                            | Where it lives                                             |
| --------------- | ----------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------- |
| Website         | Shows the pages. It only displays football facts; it doesn't work them out                                              | `beara_bones/home`, `beara_bones/data`                     |
| Pipeline        | Fetches match data, checks it, works out tables and statistics                                                          | `football/`, `data_modelling/`                             |
| Scheduler       | Starts the nightly football update and records each run (a tool called Dagster; a simple timer is kept as the way back) | `beara_bones/orchestration`, `deploy/`                     |
| Database        | The owner's account, finished football tables, the About me text (Postgres)                                             | On the Pi                                                  |
| File store      | Club crests and the raw football downloads (Garage)                                                                     | On the Pi                                                  |
| Outside helpers | API-Football supplies the data; Telegram carries alerts; Uptime Kuma watches for silence                                | API-Football and Telegram are outside; see risk 4 for Kuma |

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
| `make test-store` | A real file store (needs Docker and a tool, `rclone`) | Works. 25 passed                                                                                                             |
| `make test-js`    | The JavaScript                                        | Works. 16 passed                                                                                                             |
| `make lighthouse` | Page size and speed limits (needs Chrome)             | Works. All four pages are within their limits (1 January 2027)                                                               |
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

**Hosting.** Everything is on one Raspberry Pi 4 at home: the site, the database, the file store and the most recent backups, all on one disk according to the documents. It depends on that disk, one power supply, one home internet connection and GitHub.

**Staging.** There is no staging copy (a private copy for rehearsing a release). Users see every change first. The [release template](templates/deployment-plan.md) asks for a staging rehearsal, so those boxes can't honestly be ticked today.

### How to undo a release today

First, find out whether the release changed the database: look at its pull request on GitHub under "Files changed". If it added a file in a folder called `migrations`, it did.

**A. The release failed and Telegram says "The site is back on …".** The site has already been put back. On GitHub, open the bad pull request, click **Revert**, and merge the new pull request when its checks pass. If the message says "It needs you", follow [When the site is down](deployment.md#when-the-site-is-down), and merge nothing until it says so.

**B. The release went live but something is wrong, and the database didn't change.** Click **Revert** on the pull request and merge when green. Allow 15 to 35 minutes plus the Pi's own time, daytime only. This was tried with a stand-in for the Pi, and it works.

It can be done sooner by someone who can sign in to the Pi: follow [part 4 of "When the site is down"](deployment.md#4-go-back-to-the-version-before), from its first line. It begins by pausing automatic releases. **Without that, the Pi puts the bad version back within 15 minutes.**

**C. The database changed.** It depends on the change:

- **It only added things:** use B. Part 4, which B links to, recognises such a change and goes on. If it stopped you over the database, yours is the other kind. The old code ran against the newest such change when we tried it.
- **It removed or reshaped things:** don't revert, unless the guide says that you can, as it does for [the notes library](deployment.md#the-learning-vaults-removal-once-after-the-release-that-removes-it). The old code would look for data that has gone, pages would fail, and the Pi would still call it a success (tried). The database copy made just before the release has to be restored, and **anything added since then is lost**. The [restore steps](deployment.md#restore-a-database-backup) alone don't do it. They keep the new version of the code, which takes the same things out of the restored copy again. So don't begin with them: work out the full steps with Claude first.

**Never rehearsed, as far as the project shows:** any undo on the real Pi, restoring the database there, or restoring it as part of an undo. Tests type the commands of the [restore steps](deployment.md#restore-a-database-backup), on throwaway databases, and an AI has followed them by hand on [a private copy](releases/no-lost-data/restore-trial.md).

## 5. How well it is tested

**Well overall, and very well for the football data.**

- There are about 1,700 automated tests, 158 of them in a real browser. None failed here on 1 January 2027. The 17 that need a real file store (`make test-store`) weren't run.
- We let bad football data through on purpose, to see if the tests would notice. Nine of them did.
- A plain `make test` can skip the tests of backups and of the restore steps without saying so loudly, if the machine's database tool is older than version 17. GitHub has the right version and runs them.

| Area                                        | How well tested                                                         |
| ------------------------------------------- | ----------------------------------------------------------------------- |
| Football data checks, tables and publishing | Strong                                                                  |
| Automatic releases                          | Strong, but on stand-ins, never a real server                           |
| Sign-in and lockout                         | Good                                                                    |
| Backups and restore                         | Good for the database and restoring it; nothing opens a restored file   |
| Football page in the browser                | Good for the league table, ratings and fixtures card; fair for the rest |

**Important areas with no tests:**

1. **The owner's progress panel for football updates,** in the browser.
2. **Updating a database that already has real data in it.** Nearly all tests start from an empty one.
3. **The front web server's settings (NGINX).** They exist only as text in the deployment guide, so nothing checks that the live ones match.
4. **The steps in [When the site is down](deployment.md#when-the-site-is-down).** Tests cover the Pi's link to them, which database changes are safe to go back from, and how the guide finds the version to go back to. Nothing warns you if an edit breaks another step, or if other new words in the messages of `scripts/self_deploy.py` no longer match the ones that the guide looks for. After either, try the steps on a private copy, never on the Pi. Its scripts are in git: `git checkout 775e8b8 -- docs/releases/release-while-down/private-copy` brings them back. How to use them is under "How to do it again" in `git show 775e8b8:docs/releases/release-while-down/rehearsal.md`.

## 6. The biggest risks, worst first

1. **The site could be lost, and be away for days.** Everything is on one disk. A nightly encrypted copy to somewhere else was added on 21 December, but it stays off until someone sets it up on the Pi, and we found no sign that it has run. The twice-monthly restore test covers the database and never opens a file from the file store. The server's own settings aren't copied at all. _For users:_ if the disk fails, the site could be down for days while it is rebuilt by hand.

2. **A bad release reaches everyone, and undoing it could make things worse.** There is no staging copy. The [steps for "it went live but it's wrong"](deployment.md#4-go-back-to-the-version-before) haven't been followed on the real Pi, and no way back from a release that removes data has been practised. _For users:_ broken pages for hours.

3. **Control of the owner's GitHub account is control of the server.** Anything merged runs on the Pi within minutes with no second approval, and the documented setup gives the website, the releases and the backups the same user account on the Pi. _For users:_ one stolen login could take the site over.

4. **If the Pi goes down, probably nobody is told.** The site's own About page lists Uptime Kuma, the tool meant to notice, as running on the same Pi. The documents also mention a 04:00 backup that stops the database, so the site may be down for a while every night. _For users:_ they find an outage before the owner does.

5. **Football data can go stale or wrong, sometimes without a warning.** _For users:_ old tables, or most of a season missing. Three ways it can happen:
   - Someone has to remember to switch each group of leagues to the new season. If they forget, the update keeps fetching last season, no alert is sent and the public page still says "On schedule" (partly tried, partly read). Leagues that run by calendar year, such as the League of Ireland, are due about now.
   - A cut-short answer is accepted. When we fed in 12 matches, they replaced a season of 380 (tried).
   - One league's bad data can stop the update for every league, and no command rejects the bad download (tried). This one is unlikely, and the owner does get an alert.

**Just outside these:** the league table can still differ from the official one, in two ways.

- **Clubs level on points in Spain and Italy.** Every league is ranked by points, goal difference, then goals scored. Spain and Italy use the games between the level clubs first, so a few places may be wrong. A line under their tables says so.
- **A new points deduction, until somebody adds it.** The points come from [a list kept by hand](pipeline.md#points-taken-off-a-club). Nothing notices a new ruling in the season being played, so the table is wrong until somebody notices and adds a line. [A command](pipeline.md#compare-our-points-with-the-suppliers) compares our points with the supplier's when somebody runs it. When this was written, it had never read a real answer from the supplier.

**When the file store is in trouble,** football pages still open, some badges show the team's initials, and the owner gets a message ([ADR-0026](adr/0026-the-site-gives-up-on-the-file-store.md)). In a rehearsal with a stuck store, a page took half a second. It hasn't been tried on the Pi. The site asks the store only for badges that it hasn't kept yet, so the message can come late or not at all. The nightly update notices, and sends its own.

## 7. Where people get stuck or give up today

Found by using a private copy of the site as each type of user. We have no visitor numbers, so the order is a judgement.

**A football follower on a phone**

- In "Projected finish", the title, top-four and relegation chances are off the right-hand edge. A small line above the table says to scroll for them.
- Some team names are cut to "Ca…" or "P..", and the 1 to 5 difficulty numbers are explained only when you hover with a mouse.

**The owner**

- The sign-in page belongs to the admin and doesn't look like the rest of the site. It has no link for a forgotten password: that takes a command on the Pi.
- The page with "Rebuild from storage" isn't linked from the admin home page.

**What works well:** automatic accessibility checks found nothing on the six public pages.

## 8. Questions for you

**Most urgent**

1. Has the off-site backup been set up, has it run, and has a restore test passed even once?
2. Are the passwords that unlock those backups kept somewhere other than the Pi? Without them the backups can't be read.
3. Does anything outside your home watch the site? Is Uptime Kuma on the same Pi?
4. Has the League of Ireland's 2026 season finished, and is 2027 set up in the admin?
5. Does your GitHub account use a passkey or two-step sign-in, and which apps can write to this repository?

**About the football page**

6. Who is it for: casual fans, or people who enjoy statistics?
7. Which leagues are live, and must their tables match the official ones? Is next-day data enough?

**About running it**

8. What is the 04:00 backup, where does it copy to, and how long is the site down?
9. Has a release ever failed on the Pi, and how long does one take there? The file `deploys.log` would show it.
10. Dagster runs the nightly update. Do you want to keep the simple timer as the way back?
11. Do you have a spare machine that could be a staging copy, and can anyone else sign in to the Pi if you're away?

When this was written there was no list of stakeholders, so none of it was checked against what people have been promised. There is one now: [STAKEHOLDERS.md](STAKEHOLDERS.md).

## 9. Work that was put off

None of this is done, and none of it has a date. The list was moved here from the papers of finished releases, on 26 and 29 December 2026. The points about the homepage and the About pages were added with the About me page, on 1 January 2027. The papers themselves are [in git](https://github.com/itsbillw/beara_bones/tree/f9398f3/docs/releases).

**To do once, after the first nightly backup that follows the release without the notes library**

- Follow [the clean-up list](releases/remove-learning-vault/clean-up.md), which deletes the library's old files. When it is done, take this line out.
- If Uptime Kuma watches an address with `/learning/` in it, point it at `https://itsbillw.eu/data` instead.

**For the homepage and the About pages**

- Link to the About me page from the homepage. Today its links to `/about` say "How it's built", so few people will look there for a person. The link should show only while the page does, and the homepage must still open when the database is stopped.
- The homepage's coloured words are too pale where they sit on the soft glows, and so is the grey text there and on `/about`. This was worked out from the colours.
- Without JavaScript, the homepage's coloured words can't be seen at all.
- Without JavaScript, in light mode, the words of the main button on the homepage and on `/about` are black on teal.
- On `/about`, a row of "The stack" shows no visible sign when the keyboard is on it.
- On `/about`, the button "See how it's built" jumps to a heading that the top bar hides.
- `/about` gives an error page to somebody who is signed in while the database is stopped.

**To do soon, for the football page**

- Add Rotherham's missing 3 points, Championship 2014/15, to [the list of points deductions](pipeline.md#points-taken-off-a-club).
- Run [the comparison with the supplier's tables](pipeline.md#compare-our-points-with-the-suppliers) for the first time. Start with `--league 40 --season 2019`: one request, and Wigan shouldn't be listed. Before comparing every season, check that the supplier allows about 110 extra requests and what they cost.
- On a phone 320 pixels wide, "Half time" is almost wholly off the screen with some fonts, so it can't be tapped there. The row of table views should wrap or scroll.
- With much larger text, the asterisks and letters in the league table cover the goal difference.

**To do to keep the Pi safe and up to date**

- Have the nightly download refuse a key with a stray space or line end, as the comparison command does. Until then, [don't set `LOG_LEVEL` to `DEBUG` on the server](deployment.md#operations).
- Speed up the nightly update. It took 89.6 seconds before the league table's release, which was expected to bring it to between 86 and 94. The guide calls anything under 90 good, so a healthy night can look bad.
- Have a release open the football page before it counts as a success. Today it only asks whether the site and its database answer.
- Have the comparison command refuse to start between 23:30 and 05:00. Started then, it can make the nightly update fail. Only the guide says so.
- Limit repeated requests to `/data/api/` in the web server, as is done for the sign-in page and the badges.
- Make GitHub require the `audit` check before a merge, or say clearly when it is holding a release back. Today GitHub lets you merge when it has failed, but the Pi then refuses the version.
- Have the "Pipeline activity" panel say when an update has finished. If the last step fails, every league can still say "Success" there.
- Decide whether the owner's sign-in should ask for a second step, such as a code from a phone.
- Put the steps that every release repeats into [the release template](templates/deployment-plan.md), and take out its staging boxes while there is no staging copy.
- Send a message once a day while automatic releases are paused. A forgotten pause also holds back security fixes.
- Write and try the steps to put back a single file of the file store.
- Ask somebody qualified in data protection whether screenshots of the site's log may be shown to an AI service.
- If you are in doubt about the words "match-fixing" or "false accounting" beside a named club, ask somebody qualified in media law.
- Look whether the file store still has `processed/` files, left from before 19 December 2026. Nothing reads them, so decide whether they may go.
- Ask somebody who knows Linux servers how far a fault in the site could reach into the Pi.
- Say in the guide what the Pi never asks for, so that a false message stands out.
- Link to the guide from the messages about a failed release, and say where to look in the message about the file store.
- Give the restart command and the link also when the Pi first notices another fault, such as a full disk.
- Stop a version that failed once from being tried again while going back. That can happen today, though rarely. It was found by reading only.
- Try the guide once on a real phone: do its links open at the right heading, and can you paste a grey box and change a word in it? If you have done this, take the line out.

**To test with three people**

Two releases promised this test, for the fixtures card and for the league table, and it has no date. For the words "Top two", ask: "What is Birmingham's chance of promotion?" Nobody has tried the site in Safari or Firefox, on a real phone or with a screen reader (software that reads the page aloud) either, so let them use their own phones. Two things to put right first:

- The rating chart shows a club's best rating, but not when it was. "When were Leeds at their strongest?" is one of the questions.
- While a season waits for its P and R, the line under the table doesn't say what the letters mean. This matters again next summer.

**To ask football followers**

- Do the grey rows with a time in the fixtures card read as "still to come", or as switched off, or as a button?
- Shown a table with 16 initials and 4 badges, do they think that something is broken?

**Small faults on the football page**

Found by reviewers in December 2026 and January 2027. Most are older than the releases that found them, and not all have been checked again.

- Head to head can set a club against itself after a change of league or season.
- The Team tab says "Loading ratings…" for ever if the ratings can't be loaded. The Overview's ratings card does say that it couldn't load them.
- If the projection's sums fail, its card says "Simulating the rest of the season…" for good.
- If you change the league and then the season quickly, the first answer can arrive last and win.
- After a change of season, the browser's Back button can bring back the old season's address, for example if the visitor had changed tab before. The page and its title still show the new season.
- "Season complete" can show too early, when the supplier hasn't listed the next play-off game yet.
- An old season whose last result never came says "Final table", but still shows "Next up".
- "Also coming up" leaves out a rearranged game that starts at the same time as the matchweek's last game.
- The league table's "Next" and the Team tab's "Coming up" can name a postponed game.
- In the five leagues that don't share a scale, a rating chart can lack its 1500 line.
- On a computer, a long name ("Brighton & Hove Albion") runs out of the "Top of the table" box.
- With a keyboard: opening a club puts you at the top of the page, a link can sit behind the header, and Forward to the Team tab can leave you on something hidden.
- On a phone the ratings list cuts club names to a few letters, and at 320 pixels wide it shows none.
- Footnotes about points don't link to their own source, and Juventus's for January to April 2023 doesn't say that 10 points came off again in May.
- The green rating changes in the Elo list (light theme) and the green results in the grid (dark theme) are just short of the usual contrast for readable text.
- At 320 pixels wide, the row of buttons above the league table runs 40 pixels past its card, and the Team tab's left column 47 pixels past its own.
- `itsbillw.eu/data/`, with a slash at the end, gives "Page not found".
- Opening `/data` with a made-up league number saves an empty set of figures in the store that the real pages use. It holds 1,000 entries, so many such visits could push real ones out, and pages would be slower until they are worked out again. Older than the links and previews. Found by reading only.
