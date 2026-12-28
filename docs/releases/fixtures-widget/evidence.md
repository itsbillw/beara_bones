# Evidence: fixtures and results card

Release check of 27 December 2026, on the branch `claude/kind-bohr-iinfi2`, compared with `main` at `f97c623`. **Exact version tested: `18af3af`.** Only papers in `docs/` have changed since.

No reviewer blocked the release. Security and UX passed it. QA and platform passed it with conditions, listed below. The product-advisor supports it, with changes.

**The owner approved the release as it is on 27 December 2026,** without the changes that the product-advisor asked for first: "Go for it as-is and we can fine tune later if there are issues". The points left for later are QA's findings 1 to 4 and the UX expert's findings 1 to 7.

## Tests

Run on `18af3af`, with nothing uncommitted.

| Command                                                                         | Result                                                                                                                                         |
| ------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| `make coverage` (every test but the browser's)                                  | `1277 passed, 83 skipped, 48 warnings`; 94% of the code covered                                                                                |
| `make test-site` (the site without the pipeline's packages)                     | `423 passed, 2 skipped`                                                                                                                        |
| `make test-js`                                                                  | `pass 65`, `fail 0`                                                                                                                            |
| Browser tests, in two halves                                                    | `34 passed` and `31 passed, 1 skipped`                                                                                                         |
| `make dbt-checks`                                                               | `PASS=78 WARN=0 ERROR=0`, with local copies of two packages that can't be downloaded here                                                      |
| `make typecheck`, `uv run pre-commit run --all-files`, `makemigrations --check` | Clean                                                                                                                                          |
| `make lighthouse`                                                               | Within every limit. Football page 236.6 KB of 260, scripts 90.8 KB of 95                                                                       |
| `make audit` (known faults in packages)                                         | **Not run:** this computer can't reach the service it asks. No package changed. It passed on GitHub for `f97c623`, which has the same packages |

The 83 skipped tests are the browser tests, which run separately, and those that need a storage server.

## Every criterion

The QA engineer's own results, word for word. The findings it numbers are in its report below.

"Live" means on itsbillw.eu after the release and the Refresh pipeline press. "Made-up data" means cases the real data doesn't hold today.

| #   | Criterion                                                                            | Result                                           | Proof                                                                                                                                                                                                                                                           | How you can check                                 |
| --- | ------------------------------------------------------------------------------------ | ------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------- |
| 1   | Card between table and projection, Overview only                                     | Pass                                             | Browser: order is League table, Fixtures and results, Projected finish; hidden on Team tab                                                                                                                                                                      | Live: scroll the Overview, then tap Team          |
| 2   | Opens on the right matchweek, to-come highlighted                                    | Pass                                             | dbt and browser tests; real seasons open on MW17 (PL), 24 (Championship), with tinted rows                                                                                                                                                                      | Live: is it this week's games?                    |
| 3   | Finished matchweek: next one opens, link to results                                  | Pass                                             | "Up next" and "See matchweek 7's results" seen; keyboard round trip to results and back                                                                                                                                                                         | Live: on a day between matchweeks                 |
| 4   | Postponed, rearranged, suspended or unsettled games don't hold it back               | Pass                                             | Story season 39/2025 opens on 7 despite all four; breaking the two-day limit fails the build                                                                                                                                                                    | Made-up data only                                 |
| 5   | Arrows step one page, stop at ends, reach play-offs, don't move                      | Pass                                             | Every page of 9 seasons at 9 widths (320 to 1280), three date languages: arrows and drop-down never moved, nothing overflowed or overlapped. 30 presses of Next stop at the end                                                                                 | Live: tap through on your phone                   |
| 6   | Drop-down lists every matchweek and opens any; Back returns                          | Pass (see finding 4)                             | Browser tests and my page-by-page run                                                                                                                                                                                                                           | Live: open the drop-down                          |
| 7   | 12 games show                                                                        | Pass                                             | Every Championship page in all real seasons has 12                                                                                                                                                                                                              | Live: Championship                                |
| 8   | Every game state right; counts add up                                                | Pass                                             | I fed all 14 states into the page at 1280 and 320: all correct. 4,152 real pages: counts always match the games                                                                                                                                                 | Live shows only some states                       |
| 9   | Finished seasons name who went up and down                                           | Pass, with a limit                               | Real data copies: all 15 Championship seasons give 3 up, 3 down; 2017 (Huddersfield), 2023 (Luton) and Wigan 2020 are there. "(won the play-offs)" seen on made-up data only                                                                                    | Live: compare a few seasons with a published list |
| 10  | No next season, or part of one, names nobody and says why                            | Pass                                             | 78/2024 (made-up, half loaded) shows the sentence; breaking the rule fails the build                                                                                                                                                                            | Live: newest finished League of Ireland season    |
| 11  | Finished Championship opens on play-offs; others on last matchweek                   | Pass on made-up data                             | 40/2024 opens on play-offs; 78/2023 on MW6. The real data copies have no play-off games                                                                                                                                                                         | Live: required check                              |
| 12  | No play-offs, no play-offs page                                                      | Pass                                             | Real seasons (none have play-offs) end at the last matchweek                                                                                                                                                                                                    | Live: open a Premier League season                |
| 13  | Opponent from another division: name, no link                                        | Pass                                             | Browser test on Hamburg; also with no club id (server test)                                                                                                                                                                                                     | Live: Bundesliga 2022/23                          |
| 14  | Club name opens Team tab; card keeps its matchweek                                   | Pass                                             | Turned to MW5, opened a club, pressed Back: still MW5, at 1280 and 390                                                                                                                                                                                          | Live: same steps                                  |
| 15  | No shared codes; codes in full at 320                                                | Pass                                             | No duplicate code in any of 109 real seasons; no clipping at 320                                                                                                                                                                                                | Live: narrow phone                                |
| 16  | A rearranged game due before the opening matchweek ends shows under "Also coming up" | Pass with a defect                               | Works (seen with Arsenal v Everton). Fails when it kicks off at the same time as the last game (finding 2)                                                                                                                                                      | Made-up data only                                 |
| 17  | First tile jumps to the card; no tile contradicts it                                 | Pass                                             | Enter or tap lands on the card; "In play at the last update" agrees with the row; tiles checked on 9 made-up seasons                                                                                                                                            | Live: tap the first tile                          |
| 18  | Keyboard without losing your place; automatic accessibility check clean              | Card controls pass; club names don't (finding 3) | Card controls keep focus; automatic check found nothing on every page of 5 seasons, light and dark, 1280 and 320                                                                                                                                                | Live: use Tab and Enter                           |
| 19  | Rest of page unchanged apart from codes; within limits                               | Pass                                             | Saved expected outputs differ only by the new card data and one code (MAL to MTP); lighthouse passes                                                                                                                                                            | Live: look over tables and charts                 |
| 20  | New code on old data: everything works, no card; card after update                   | Pass                                             | Ran it end to end: published with the old code, read with the new (no card, 56 games, 200s), published with new (card opens on 7), back to old code and old publish, forward again. Admin fixtures page redirected in my script; the repo's test covers its 200 | Release steps 2 and 3                             |
| 21  | An oddity in the new facts doesn't stop the nightly update                           | Pass                                             | New checks only warn. I built seasons with odd round names, a club playing itself, everything postponed, unknown status codes: all built                                                                                                                        | Made-up data only                                 |

Seen on screen as well: the card with seven leagues' real seasons, from saved copies of the live site's data.

## The conditions

| Who      | Condition                                                               | State                                                                                                    |
| -------- | ----------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------- |
| QA       | The owner accepts findings 1 to 3, or has them fixed                    | Accepted by the owner, 27 December 2026                                                                  |
| QA       | Straight after the release, the owner checks play-offs on the live site | A live check in the [deployment plan](deployment-plan.md)                                                |
| Platform | The guide would have the owner undo a healthy release                   | Done: `docs/deployment.md` now points to the deployment plan. Not looked at again by the reviewer        |
| Platform | The plan must be reachable after an undo                                | The plan is saved, with a link to it at its top. Its steps go in the pull request's text when that opens |
| Platform | There is no stakeholder summary                                         | Written in the second round of this check: [stakeholder-summary.md](stakeholder-summary.md)              |
| Platform | The owner reads the source for the Southampton sentence                 | **Open: the owner**                                                                                      |

**On QA's finding 1,** the lead measured it again, on a phone's size with real seasons. The card grows by 46 to 50 pixels as it draws. The league table above it grows by about 1,000 at the same moment, and did before this work. The browser's own measure of visible jumping was 0, because all of it happens below the screen.

## Not checked

Gathered from all four reports and the lead's own checks.

- **Real play-off games.** The saved copies of the live data have none. The names of the rounds, two-leg labels, "(won the play-offs)" and the page that a finished Championship season opens on were seen on made-up seasons only.
- **Who went up and down, against published lists.** All 15 finished Championship seasons give three up and three down. QA spot-checked some from its own knowledge.
- **The Pi and the live site.** Nobody contacted them. So nobody knows how long a release, an update or a way back takes there, whether releases are paused, or how much disk is free. The way back was rehearsed on a private copy, never on the Pi. There is no staging copy.
- **The Refresh pipeline button, and an update run by Dagster.** The rehearsal started its updates by command.
- **GitHub's own checks,** which start with the pull request, and the package check, as above.
- **A real phone, Safari, Firefox and a screen reader.** All of it was Chromium, set to phone sizes.
- **A slow connection.** The attempt to imitate one didn't work.
- **Grounds with their real names.** The saved copies have none.
- **Whether a backup has ever been restored on the Pi.** No step of this release needs one.
- **Storage tests** (`make test-store`). They need Docker, and no storage code changed.
- **What stakeholders were promised.** `docs/STAKEHOLDERS.md` doesn't exist. The owner knows, and chose to carry on.
- **Whether visitors find the card useful.** That needs people, after the release.

## Needs a human

- **The Southampton sentence.** The site will say in public that a named club was expelled. The owner should read [its source](https://global.espn.com/football/story/_/id/48818048/southampton-expelled-championship-playoffs-spygate-middlesbrough) before the merge.
- **Real play-off pages,** straight after the first update: a finished Championship season and a finished Bundesliga season.
- **To try with real people,** most important first, from the UX expert:
  1. "How did your team get on today?", asked on a match evening. Do they think the site is broken?
  2. "What's on this weekend?", on a phone. Do they cope without weekdays, and know the clubs' codes?
  3. Do they realise that the first tile leads to the games?
  4. Do grey rows with a time read as "still to come", or as switched off, or as a button?
  5. "Who won the play-off final?" when it went to penalties.

## The product-advisor's position, word for word

From the second round. Only the heading levels are changed.

POSITION: SUPPORT WITH CHANGES

The card delivers what the owner asked for, and nothing here blocks the release. I would make three small wording fixes first, because one of them touches the design's own first failure: "people think the site is out of date". If the owner prefers to release `18af3af` exactly as tested, I wouldn't stand in the way.

I wrote the summary: /home/user/beara_bones/docs/releases/fixtures-widget/stakeholder-summary.md

I read the papers and the card's code, and looked at the pictures. I ran nothing and didn't contact the live site.

#### Does it deliver the outcome, or only the list?

| Goal in the design                          | State                                                                                                                   |
| ------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------- |
| See this week's games, one tap from the top | Delivered, seen on real seasons                                                                                         |
| Step back and forward through the season    | Delivered, seen on real seasons                                                                                         |
| See the play-off games                      | Built, but tried only on made-up games. The first real look is after the release                                        |
| See every club that went up or down         | Delivered on real data: three up and three down in all 15 Championship seasons. Not compared with a full published list |

- **My earlier objection is met.** The Championship 2024/25 picture names Leeds, Burnley and Sunderland as going up.
- **Whether it is useful is still unknown.** The three-person test has no date. Set one now, and do it before starting step 2.

#### The open findings

| Finding                                                                       | When                                                                | Why                                                                                                                                                                                                                                    |
| ----------------------------------------------------------------------------- | ------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **UX 1:** nothing says when results come                                      | **Before**                                                          | It affects most people who visit on a match evening. On 29 December the Championship page would show 12 rows of "Result not in yet". Don't use the suggested "Results come in overnight": see below                                    |
| **QA 2:** "Also coming up" misses a game that starts with the week's last one | **Before**, with UX 1                                               | Rare (8 days in 28,202), and I wouldn't hold the release for it alone. But it breaks criterion 16, and it is a tiny fix plus a test. From the code, a game starting later that same evening is missed too, so count the whole last day |
| **UX 3:** "Also coming up" has no time                                        | **Before**, same line                                               | "On tonight" without a time is half an answer. Leave the time out when it isn't fixed                                                                                                                                                  |
| **UX 2:** no weekday on phones                                                | **After**, in a first small follow-up, before the three-person test | It is worth doing, but it changes the phone layout, so the narrow-screen checks must be repeated. Don't spend three testers on a gap we already know                                                                                   |
| **QA 3:** opening a club by keyboard puts you at the top of the page          | **After**, one fix for every club link                              | It is older behaviour across the whole page, but it hits keyboard users every time. The owner must knowingly accept that criterion 18 isn't fully met                                                                                  |
| **UX 4:** the arrow to the play-offs has no word                              | **After**, same follow-up                                           | Few people are affected, and the drop-down lists the play-offs. Do it before May                                                                                                                                                       |
| **QA 1:** the card grows by about 50 pixels on a phone                        | **Not as a job of its own**                                         | The table above grows by about 1,000 pixels at the same moment, below the screen. Fix the whole page's loading or nothing. The owner accepts that the design's "nothing below it jumps" isn't strictly true                            |

**Wording for UX 1.** The first trio review dropped "Result due overnight" because it is false when an update fails. It would also be wrong for a game still being played at 23:45, whose result waits another day. Say what is always true:

- Under the games, when one is in play or awaiting its result: "Scores aren't live. This page updates once a night."
- On the tile: "Scores update once a night."

**One more, found by me.** The football page's description for search engines says "live league table" (/home/user/beara_bones/beara_bones/data/templates/data/data.html, line 5). It is older than this work, but it contradicts the message. Remove the word "live" at the same time.

**What fixing first costs.** The evidence belongs to `18af3af`. A code change needs the full tests again on the new version, a short look by QA and UX at the changed lines, and updated evidence. The way back needn't be rehearsed again if no database change is added.

#### Build decisions the owner should know about

- **The four at the top of `decisions.md`, and no "Under way" on finished seasons.** I would accept all of them.
- **A "Went up" or "Went down" line is left off silently if its number of clubs looks wrong.** No message is sent. The owner finds it only through the yearly check in `docs/deployment.md`.
- **A moved game's result never shows on the page that opens.** The "Also coming up" line goes at kick-off, and the result sits in the original week. This is an approved limit, but listen for it in the three-person test.
- **The Pi can't go back by itself after this release.** The approved design doesn't mention this; the deployment plan does.

STRONGEST ARGUMENT AGAINST: Half of what is new, the play-offs, meets real data for the first time in front of the public. The other half is a fixtures list that is up to a day old, when live ones are free elsewhere. It also sits directly under a table that can contradict it about who went down.

I still support it. A failed update leaves the old data in place, the card can be removed without losing anything members saved, and the release has exact clubs to check against.

ASSUMPTIONS:

| Assumption                                           | Evidence                                                              | Risk if wrong                                                                      | Cheapest test                                                            |
| ---------------------------------------------------- | --------------------------------------------------------------------- | ---------------------------------------------------------------------------------- | ------------------------------------------------------------------------ |
| **Visitors understand that scores come nightly**     | Against: the page never says so                                       | They think the site is broken                                                      | Fix UX 1, then ask on a match evening: "How did your team get on today?" |
| **Real play-off games behave like the made-up ones** | None. The saved copies have no play-off games                         | Odd round names, a wrong page, or a failed update that leaves the old data showing | The live checks already in the plan, straight after the first update     |
| **People want this and find it**                     | No visitor numbers. The first tile links to it                        | A longer page for little gain                                                      | The three-person test, with a date                                       |
| The clubs named are right                            | 15 of 15 Championship seasons give three and three; a few spot checks | A wrong club in public                                                             | Compare five seasons with a published list                               |

ALTERNATIVES:

- **Release `18af3af` today, fix later.** Gains: the card is up sooner, with the evidence as it stands. Gives up: the first match evenings go unexplained, in a busy week for football.
- **Three wording fixes, then release (my pick).** Gains: it closes the likeliest complaint and one unmet criterion. Gives up: one more round of tests.
- **Fix all seven first.** Gains: a tidier phone view. Gives up: more delay and more layout risk, for smaller gains.
- **Don't release; do points deductions first.** Gains: the table and the card agree from the first day. Gives up: a finished, useful card waits for work that hasn't been designed.

STAKEHOLDERS: `docs/STAKEHOLDERS.md` is missing. The owner knows and chose to carry on. These are guesses:

- **Owner:** likely to accept, since the design is theirs and Leeds is right. Likely to push back on "Result not in yet" the first time a friend asks about it.
- **Football follower on a phone:** likely to like the week view. Likely to ask first, "Where are today's scores?"
- **Someone judging the owner's data skills:** likely to value the tested rules. Likely to ask why the table and the card disagree.
- **Keyboard or screen reader user:** likely to be glad of the card's own controls, and annoyed by the club links.

To fill the gap I need four things: who should hear about changes, what anyone has been promised, who the owner most wants to impress, and whether tables must match the official ones.

WHAT WOULD CHANGE MY MIND:

- **To full support:** UX 1 is fixed or knowingly accepted, the owner has read the Southampton source, and the three-person test has a date.
- **To rethink:** the real play-off pages name wrong clubs or look wrong after the first update, or the three people scroll past the card.

#### For the owner

- **Southampton.** I couldn't open the ESPN source from here. Search results from [RTÉ](https://www.rte.ie/sport/soccer/2026/0519/1574208-southampton-expelled-from-play-offs-boro-reinstated/) and Sky Sports ([expulsion](https://www.skysports.com/football/news/11700/13545415/southampton-expelled-from-championship-play-offs-over-spygate-with-middlesbrough-reinstated), [appeal dismissed](https://www.skysports.com/football/news/11095/13544383/southamptons-appeal-against-championship-play-off-final-explusion-dismissed-after-spygate-scandal)) support the sentence. I saw summaries, not the articles, so the owner should still read the source. The stakeholder summary doesn't mention the expulsion.
- **Do points deductions next, before the letters in the table.** The same reports say Southampton lose four points this season, so today's Championship table is likely wrong. I left this out of the summary because `evidence.md` doesn't cover it.

#### For the lead

**The summary describes `18af3af`.** If the fixes go in, change these lines in it:

- The version sentence at the top.
- "Scores aren't live": add that the page now says so (UX 1).
- The limit about moved games: drop "but without its time" (UX 3) and the sentence after it (QA 2).

**Also update:**

- `deployment-plan.md`, "Before" list: it still says the summary hadn't been written.
- `evidence.md`: the tested version and results, if the code changes.

## The verdicts, word for word

Only the heading levels are changed, and parts that aren't about this change are left out.

### QA engineer

Commit 18af3af on claude/kind-bohr-iinfi2, compared with origin/main f97c623.

#### VERDICT: PASS WITH CONDITIONS

I found no blocker. Every criterion has proof. Three have small gaps (16, 18, and the loading jump outside the numbered list), and play-offs have only ever run on made-up data.

Conditions:

1. The owner accepts findings 1 to 3, or has them fixed.
2. Straight after the release, the owner checks play-offs on the live site (a finished Championship season and a finished Bundesliga season), as the release steps already say.

#### My test runs (on a clean copy of the commit)

| Run                                                          | Result                                                        |
| ------------------------------------------------------------ | ------------------------------------------------------------- |
| make coverage                                                | 1277 passed, 83 skipped, 94%                                  |
| Browser tests (all)                                          | 65 passed, 1 skipped                                          |
| make test-site                                               | 423 passed, 2 skipped                                         |
| make test-js, typecheck, pre-commit, missing-migration check | clean                                                         |
| dbt structure checks (lead's downloaded packages)            | 78 of 78                                                      |
| make lighthouse                                              | passed; football page 236 KB, scripts 90.8 KB, layout shift 0 |
| make audit                                                   | not run, blocked here                                         |

My first coverage run failed only because I had not created my test database. The rerun is the result above.

**Breaking it on purpose (temporary copy).**

| What I broke                                                    | Did tests notice?                             |
| --------------------------------------------------------------- | --------------------------------------------- |
| Two-day limit for a game with no result                         | Yes (data project's own test stops the build) |
| Half-loaded next season allowed to name clubs                   | Yes (same)                                    |
| Card shown on data from before the card                         | Yes, 2 tests                                  |
| Five-day rule for "rearranged" removed                          | Yes (build stops)                             |
| Card opens on the first page                                    | Yes, 16 browser tests                         |
| Winner bolded after penalties                                   | Yes, 1 test                                   |
| "Result not in yet" removed                                     | Yes, 5 tests                                  |
| "Also coming up" counts a game at the same time as the last one | No test noticed (finding 2)                   |

#### CRITERIA

This table is under "Every criterion" above.

#### FINDINGS (worst first)

**1. On a phone the page still jumps when the card draws.** The design says the card's space is kept so nothing below jumps. On real data at 390 px the card grows from 612 to 662 px (Premier League) and 702 to 748 px (Championship). Made-up play-offs grow from 387 to 662 px. Computers: 0 px on real data, 38 to 75 px on some made-up pages. Steps: block scripts, measure the card, load normally, measure again. Effect: whatever is below (projected finish onwards) shifts 50 px. Few will notice, because the empty table above is filling at the same moment. The build notes say "measured shift is 0"; that did not hold for these heights. Not one of the 21 numbered criteria.

**2. "Also coming up" misses a rearranged game that kicks off at the same time as the matchweek's last game.** fixtures_model.js line with `g.when < end`. Steps: real Championship 2025/26 as it stood on the evening of 16 February 2026. The card opens on MW32, two games left on 17 February at 19:45. Charlton v Portsmouth (MW19, rearranged) is also 17 February 19:45. The "Next up" tile names Charlton v Portsmouth; the card does not mention it. I reproduced this by rewinding the saved season in the page's own logic. In a day-by-day replay of past seasons, the tile and card disagreed this way or similarly on 10 of 28,202 days (8 involving a rearranged game, 2 not). Effect: rare and brief, a tile names a game the card lacks. No test covers the boundary.

**3. Opening a club from the card by keyboard drops you at the top of the page**, and Back does not return focus. Steps: Tab to a club in the card, press Enter; focus is on the page body. Criterion 18 says "without losing the reader's place". The build ruled it older behaviour shared by all club links (ruling 14). The owner should know the criterion is not met in full for these links.

**4. On narrow phones the drop-down's dates are cut off.** Real Premier League season: at 320 px all 38 labels are cut ("Matchweek 17 · ..."), at 360 px 20 of 38, at 390 px 1. The opened list and the line below show the dates, so nothing is lost, but it differs from the sketch.

Smaller, already recorded or older:

- With a US English phone at 320 px, kick-off times wrap over two lines. Readable.
- If loading another season fails, the season box shows the new season while the page still shows the old one. Older behaviour.
- A finished season with a game never played can still show "Next up" with a past date (ruling 19.2).
- "Season complete" can show before an unlisted play-off final (already told to the owner).

#### NOT CHECKED

- Play-off games with real supplier data: the saved copies have none. Round names, two-leg labels and "(won the play-offs)" are proven on made-up data only.
- Who went up and down against published lists, beyond the Championship spot checks from my own knowledge.
- The live site and the Raspberry Pi, including how long a refresh takes there.
- A real phone, Safari, Firefox, a screen reader.
- make audit (blocked) and make test-store (needs Docker; storage code not touched).
- Stakeholders: docs/STAKEHOLDERS.md does not exist, so nothing was checked against promises. This is a gap, not a stop.
- Whether visitors find the card useful (the design's three-person test comes after release).

An untracked file, docs/releases/fixtures-widget/deployment-plan.md, is in the checkout. I did not create or read it. I changed nothing in the project, and I removed my test databases.

### Security reviewer

VERDICT: PASS

I found no weakness in this change, and I set no conditions. The card adds no login, form, web address, stored personal data, setting or outside package.

"Tried" means I ran it on this computer. "Read" means it comes from the code or documents.

#### FINDINGS

None in this change. What I checked:

1. **Permissions (tried).** The card shows only public football facts. Signed out, the refresh and progress addresses answer 403 (refused), the admin pages lead to sign-in, and the page holds no staff controls. The new tables aren't in the admin.
2. **Logins.** No login, session, password or lockout code changed (read).
3. **Input.**
   - **Text from the supplier (tried).** I published a made-up set of seasons with script tags and image tags in every club name, ground and play-off round name, through the real pipeline steps into a site of my own. I opened every page of the card in six seasons, and a cup, which has no card. It all showed as plain text and nothing ran. To prove that the check can fail, I made the browser treat text as page code: the hostile images then appeared, and the site's browser rules (Content Security Policy) still stopped the script.
   - **Addresses (tried).** Eleven odd league, season and team values, on the page and on its data address: no error page, and nothing hostile came back.
   - **Drawn badges.** The letters now come from the published code and are still made safe before they go into the picture (read). Badges for three clubs with hostile names were clean, and an unknown club gets "not found" (tried).
   - **Database (read, and the changes' SQL printed).** The one new hand-written query is fixed text with no visitor input. The two recorded database changes do nothing to the database itself.
4. **Secrets (tried).** A pattern search of every commit on the branch found no key, password, token or private address. The new error log line holds only the league and season numbers. The Telegram message holds no visitor details (read).
5. **Personal data (tried).** None is added. No referee name is in the new data or the changed test files. Kick-off times are converted in the visitor's browser. The football pages sent nothing to any other site, and the card's code stores nothing in the browser.
6. **Dependencies.** No package or lock file changed. The audit can't run here, but GitHub's own passed on f97c623, which has the same package files, on 26 December 2026 at 21:21 UTC. It skips five known faults until a fix for them is released; that list is older than this branch.
7. **Abuse (tried).** The card adds at most five small database reads per season, and the result is kept for ten minutes. On the copy of the real seasons, building a season's data took about 17 ms with the card and 18 ms without, so no measurable difference. If the card fails, a visitor can't use it to flood the owner: the same fault is sent once an hour (read).

Tests I ran: 58 server tests (card, badges, page) and 3 browser tests (hostile text, and two for a broken card). All passed.

#### NEEDS A HUMAN

- **The note about Southampton.** The site will say in public that the club was "expelled" from the 2025/26 play-offs. The note has a source beside it, which I did not open. The owner should read the source once and confirm the wording before the merge.
- Nothing here touches payments, logins or legal duties around personal data.

#### NOT CHECKED

- **The live site and the Pi:** off limits. So I can't say whether the live web server matches the guide, or whether the browser rules are enforced there (a setting can turn them to report-only).
- **A fresh package audit on this commit:** blocked here. It should run on the pull request; look for its green tick.
- **Real play-off round names from the supplier:** the saved copies have none. Hostile made-up ones were safe.
- **Browsers other than Chromium.**

### Platform engineer

**VERDICT: PASS WITH CONDITIONS**

The release can go live on its own and can be undone, losing nothing that members saved. I rehearsed both on a private copy with the Pi's own release script, not on the Pi. The four conditions are paperwork, not code.

Checked: commit 18af3af against origin/main f97c623, which is still GitHub's newest.

The deployment plan is written: /home/user/beara_bones/docs/releases/fixtures-widget/deployment-plan.md (not committed; its formatting checks pass).

#### The five questions

| Question                             | Answer                                                                                                                                                                                                        |
| ------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Live on its own?                     | Yes. With the new version and the old data, every page I tried opened and the card stayed hidden. All 85 data answers I compared matched today's, apart from the card's empty place.                          |
| Undoable?                            | Yes, two ways, both tried on the copy. **Revert** on GitHub: about 35 minutes plus the Pi's own time, by day. By hand on the Pi: minutes, time on the Pi unknown. Lost: only the card and the new club codes. |
| Add first, remove later?             | Yes. Three new tables. No existing table changes.                                                                                                                                                             |
| New settings, keys, services, costs? | None. No package, settings or server file changes.                                                                                                                                                            |
| Known before a user says so?         | Partly. See finding 6.                                                                                                                                                                                        |

#### FINDINGS, worst first

#### 1. CONDITION: the guide would have the owner undo a healthy release

`docs/deployment.md`, "The fixtures card (once...)", has its own steps. Two of its "go back" rules are wrong:

- **Line 1242:** go back on one "a page of the site failed" message. The build's own ruling 2 says that one such message can be a false alarm when somebody loads the page during an update. Step 3 of the release starts an update.
- **Line 1239:** go back if the newest publish is an old one. That also happens when the download from the supplier fails. Going back doesn't mend that.

**Effect:** the card is taken away for no reason, or the owner has two documents that disagree while under pressure.

**Fix:** in that section, replace the table, "Go back at once if" and "To go back" with a link to the deployment plan. Keep the paragraph on why the Pi can't go back by itself, and the one on `partial_parse.msgpack`. The plan has rules that need no judgement for both cases.

#### 2. CONDITION: the plan must be reachable after an undo

An undo removes the plan from the project.

**Fix:** commit it, fill in "Your link to this page" with a link to that exact commit, and copy its release steps, "roll back if" table and rollback into the pull request's text. The plan says that they are there.

#### 3. CONDITION: there is no stakeholder summary

`docs/releases/fixtures-widget/` has no `stakeholder-summary.md`. The project's "Done means" asks for one, and the plan has a box for it.

**Fix:** write it before the owner approves. It should say that scores aren't live, and that the league table can disagree with the card because it ignores points deductions. `docs/STAKEHOLDERS.md` is missing too; the owner knows and chose to go on.

#### 4. CONDITION, for the owner: read the source for the Southampton sentence

The site will say in public that a named club was expelled. The plan review asked the owner to read the source before the release. I found no record that it was done. It is a box in the plan.

#### 5. Accepted risk: the Pi can't go back by itself this time

The two migrations (recorded database changes) switch its automatic way back off. I broke the new version on purpose so that it couldn't start. The Pi's script left it in place and said "It needs you", and the site stayed down.

**Effect:** if this happens, the whole site is down until the owner signs in to the Pi.

**The way out works on the copy.** The guide's part 4 recognised the change as safe and brought f97c623 back. No new fix is needed. The plan has the owner test the sign-in before merging, and merge in the morning.

#### 6. Minor: some faults would reach users first

Telegram reports a failed update and a fault on the server. Nothing reports a fault in the visitor's browser, a wrong club or a wrong matchweek. The Pi's check after a release (`/healthz`) doesn't look at the football page.

**Fix now:** the plan's live checks, with exact clubs to expect. **Later:** have the release script open `/data` too.

#### 7. Minor: real play-off games meet this code for the first time on the live site

The saved copies of the live data have none. If they break the update, nothing is published, the site keeps its old data and Telegram says so. I tried a broken update: the site was unchanged.

**Fix:** none needed. The plan says to go back on "Football publish failed".

#### 8. Minor: each update takes a little longer

On the copy, with other work running, one update went from 26.7 to 29.3 seconds. The new parts were 2.1 of 18.2 seconds in a later one. The documents give 61 seconds on the Pi, so I estimate about 70 there. The target is 90.

**Fix:** none. The plan has the owner note the number before and after.

#### THE WAY BACK

On GitHub, open the pull request, press **Revert**, merge the new pull request when its checks are green, and press **Refresh pipeline** once the football page shows the new version code. If the football page doesn't open, sign in to the Pi and follow "When the site is down" from its start instead.

**Point of no return:** none.

#### What I ran

On a private copy with seven leagues' real seasons. GitHub's answers, Telegram and the services were stand-ins.

| Step                                    | Result                                                                                                                  |
| --------------------------------------- | ----------------------------------------------------------------------------------------------------------------------- |
| Release by the Pi's script              | Deployed; both migrations ran; the site was away for about 3 seconds there                                              |
| Update                                  | "published 15 tables"; no warnings; the card on all 40 seasons tried that have games; otherwise only club codes changed |
| Revert, then update                     | Works at once; then all 85 answers identical to before the release                                                      |
| Merge again, then update                | Card hidden, then back                                                                                                  |
| A release that can't start              | As finding 5; the undo then released normally                                                                           |
| An update with a fault in the new lists | Not published; the site unchanged                                                                                       |

I also ran the release-script and card tests (143 passed), built the public data guide, loaded Dagster's list of tables, and opened the card in a browser on both trial sites (no browser errors).

**Existing checks:** I read the changes to the older tests and found none weakened. The pinned page size moved from 10,065 to 10,163 bytes; its limit didn't.

#### NOT CHECKED

- **The Pi and the live site.** I didn't contact them. Unknown: how long a release, an update or a rollback takes there, free disk space, and whether releases are paused. No rollback has been rehearsed there, and there is no staging copy. Those boxes are blank in the plan.
- **GitHub's checks on this version.** They start with the pull request. The structure check passed here only with local copies of two packages.
- **Known faults in packages** (`make audit`): blocked here. No package changed.
- **The Refresh pipeline button.** It needs the paid data key, so I started the updates by command.
- **An update run by Dagster,** which does it on the Pi.
- **Whether a backup has ever been restored successfully.** No step of this release relies on one.
- **A real phone, and whether the clubs and the Southampton sentence are right.**

I left blank in the plan: the release commit, date and times, the link to the plan, the staging and rehearsal boxes, and the backup date.

### UX expert

VERDICT: PASS

People can find the card, use it and get back, by mouse, touch and keyboard. Nothing I saw stops a task, loses work or misleads. All the findings are small. The first two are worth doing soon, because they touch the questions the owner plans to ask people. Findings 1, 2, 3 and 4 add or change words in the approved design, so they are the owner's choice.

I used both trial sites in Chromium at 1280, 1024, 900, 768, 720, 390, 360 and 320 pixels wide, with dark mode at 1280, 390 and 360. On a computer's size I opened every page of the card in all 109 real seasons the copy holds, and in the five made-up seasons that have a card. There were no browser errors. "How many" below is my estimate; there are no visitor numbers.

#### FINDINGS

1. **On a match evening, nothing says when results will come.** Card and last tile, all sizes.
   - What a user sees: I set the clock to 22:30 in Spain on 27 December. Three finished games read "Result not in yet", and one from the day before read "In play at the last update". On the 29th the Championship page had 12 rows of "Result not in yet". The page never says that scores come in overnight, or when it last updated. The tile's only help is "Scores update with the pipeline", which visitors won't understand. The design accepts that scores come once a night, but visitors aren't told, so some will think the site is broken or out of date.
   - Who: most people who visit between a match and the nightly update.
   - Smallest fix: when a game is awaiting its result or in play, add one line under the games: "Results come in overnight". Change the tile's note to "Scores update overnight".

2. **Phones show no day of the week.** Card, under 720 pixels.
   - What a user sees: "27 Dec", where a computer shows "Sun 27 Dec". Someone asking "what's on this weekend?" has to work out the days. That is the owner's first test question.
   - Who: every phone visitor, mildly.
   - Smallest fix: put the weekday above the date in the same narrow column. At 390 there is clear space beside it; check 320.

3. **"Also coming up" gives no kick-off time.** Page that opens, all sizes.
   - What a user sees: on the made-up season, "Arsenal v Everton, Sat 27 December (matchweek 5)" is on tonight at 19:00. Neither this line nor the "Next up: Today" tile gives the time. It is only on matchweek 5's page.
   - Who: visitors in weeks with a rearranged game due.
   - Smallest fix: add the time after the date.

4. **The arrow to the play-offs has no word on it.** Last matchweek of a finished season outside the Championship, computer and phone.
   - What a user sees: every other arrow on a computer has a number ("< 5"). This one is a bare ">", so nothing in view says that play-offs exist, unless a club is marked "(lost the play-offs)". The drop-down lists them, and screen readers do hear "Next: play-offs".
   - Who: few; people looking at old German, French, Irish or Italian seasons.
   - Smallest fix: a link in the empty "See…" space: "See the play-offs".

5. **The keyboard outline is faint on a greyed-out arrow.** First and last page.
   - What a user sees: the arrow keeps focus, as designed, but its outline is faded with it. I measured 2.75 to 1 in light and 2.89 in dark, against the usual 3 to 1. Greyed-out controls are exempt from that rule, so this isn't a failure.
   - Who: very few; keyboard users with low vision.
   - Smallest fix: fade the arrow's icon and border, not the whole button.

6. **Large text overlaps on a phone.** Card, 390 pixels.
   - What a user sees: fine at 130%. At 150% the date runs into the home club's code; at 200% the away codes are cut off. The league table above breaks in the same way, so this is an older weakness of the page. Browser zoom is fine: the card holds at 320 pixels, which is what 400% zoom gives on a computer.
   - Who: few; people who enlarge text only.
   - Smallest fix: at large text sizes, put the date on its own line. Best done for the whole page, later.

7. **Two cosmetic points, no action needed.**
   - At 360 pixels the drop-down cuts its dates in ordinary weeks ("Matchweek 7 · 27 to 2…"), not only over New Year. The full dates are just below.
   - At 320 pixels, "Back to…" sits 22 pixels higher than "See…" in ordinary weeks too, so decisions.md understates it. It does no harm: a second tap in the same place still went back, in all 16 cases I tried.

On the four points in "Read these first" in decisions.md: 1 (no "End"), 2 (no years) and 3 (the 22 pixels) caused no trouble in use. I couldn't see 4 ("Season complete" too early) happen.

#### WORKS WELL

- One press on the first tile lands on the card, clear of the header. The whole tile can be pressed.
- The arrows never moved at 390, 360 or 320 pixels, through every page of four seasons.
- After opening a club, the browser's Back button returns to the same matchweek and the same place on the page.
- "See…" and "Back to…" make the gap between matchweeks easy, and a double click doesn't undo itself.
- The automatic accessibility check found nothing in the card or tiles, in both themes. It couldn't judge some contrast by itself, so I measured the text: the lowest was 5.49 to 1, against the 4.5 needed.
- Unusual states all have words: suspended, postponed, rearranged, cancelled, awarded, no date, penalties.

#### TEST WITH REAL PEOPLE

Most important first:

1. "How did your team get on today?", asked on a match evening. Do they think the site is broken?
2. "What's on this weekend?", on a phone. Do they cope without weekdays, and know codes such as HCI, NFO or BMÜ?
3. Do they realise that the first tile leads to the games? It looks like a figure, and "Matchweek 17" doesn't say where it goes.
4. Do the grey rows with a time in a pill read as "still to come", or as switched off, or as a button?
5. "Who won the play-off final?" when it went to penalties. The row names no winner; they must read "Went up". Until next season's fixtures are in, the page can't tell them.

#### NOT CHECKED

- **Real play-off pages.** The real copy has no play-off games, so I saw only made-up ones. The owner should look at real round names, and the 2025/26 Southampton page, straight after the first refresh.
- **Three states I could only imitate,** by changing the data on its way to the browser: the Southampton note, a final still to come ("League games complete"), and a site without the new data (no card, the rest as before). All three looked right.
- **Grounds with real names.** The real copy has none, so that column was empty there.
- **Real phones, Safari, Firefox and a real screen reader.** I used Chromium set to phone sizes, and read the names that a screen reader would be given.
- **A slow connection.** My attempt to slow the script didn't work, so I can't describe the wait. When the script failed altogether, the card stayed an empty frame, as the rest of the page does.
- **Stakeholders' expectations.** docs/STAKEHOLDERS.md doesn't exist.
- **Whether the clubs named as going up and down are right.** I didn't check them against a published list.

Screenshots: /tmp/claude-0/s/423336222043/scratchpad/release/ux/

- f_evening.png (finding 1), a_ph_card.png (2), b_39_2025.png (3), k_ger.png (4), d_end_focus.png (5), k_150.png and h_text200_390.png (6), c_360_under.png (7)

I changed nothing in the checkout.
