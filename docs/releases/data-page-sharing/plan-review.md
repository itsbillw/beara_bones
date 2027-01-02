# Plan review: links and previews on the football page

1 January 2027. The solution architect, QA engineer, security reviewer and platform engineer each reviewed the [plan](../../superpowers/plans/2027-01-01-data-page-links-and-previews.md) as it stood at commit `3ec1213`, without seeing each other's reports.

**The result:** three approved with conditions, and the QA engineer blocked. The plan was changed, and the QA engineer looked at it again: approved with conditions, no longer blocked. Those last conditions are written in as well, and nobody has reviewed that final change.

**The owner's answers,** on 1 January 2027: the supplier's terms are not an issue, and in a rush an app gets the mascot. So the plan's list of what to leave out if the supplier says no (A5, P9, R G) is gone again. A third question, about the public list of plans, had nothing to do with this work and was dropped.

**Waiting for the owner:** approval of the plan, with its list "What this plan adds to the design".

## What changed in the plan

Q is the QA engineer, A the architect, S the security reviewer and P the platform engineer, with the number of the finding. R is the QA engineer's second round.

| Finding                 | What was wrong                                                                                             | What the plan says now                                                                                                   |
| ----------------------- | ---------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------ |
| Q1, A1, S2, P1          | A mistake in the new headlines could take down the whole football page. All four found it                  | A fault hides the extra and never the page, and the owner is told. Tests for the page and for the picture                |
| A2, P2                  | The lettering could work in every test and fail on the Pi, which may lack a library                        | Only the lettering engine that needs nothing from the computer, with a test. Tried with the real font                    |
| Q2                      | No test of a season with points taken off                                                                  | A test with exact figures, tried on a made-up season                                                                     |
| Q6, A3                  | After an empty download, the date on a picture could be newer than its figures                             | Downloads without games don't count                                                                                      |
| S3                      | Other websites could show the pictures, against the owner's rule                                           | The picture tells browsers to refuse                                                                                     |
| S1                      | One person could keep the Pi drawing, so that everybody else's new links show the mascot                   | At most 20 new pictures a minute for one visitor, in each process                                                        |
| Q3, A6, P10             | In a rush, apps can get the mascot for the same picture that is being drawn, and the plan played it down   | Said plainly, tested with ten at once, and the owner chose the mascot                                                    |
| A7, S4, P8              | Pictures and club badges together could use every place that answers visitors                              | Written down in the guides, and tried in the rehearsal with a file store that doesn't answer                             |
| Q4                      | "The alert was called" doesn't prove that a message is sent                                                | The test looks for the message itself                                                                                    |
| P5                      | Previews could quietly turn into mascots                                                                   | A line in the log for each drawing and each stand-in, with the reason                                                    |
| Q5, A9                  | The test of "stops moving once you scroll" could pass when it was broken, and the kept space could fall in | The test moves the page itself. The space stays when the ratings fail. Landing ends once everything has loaded           |
| R A                     | That end came too early on the Team tab, where one box loads late                                          | It waits for that box too, with a test                                                                                   |
| P3, Q4, S5, A8, P6, R C | The rehearsal of a rush had a pass mark that a healthy site fails, and could pass without drawing anything | Compared with a page that draws nothing, with a margin. Pictures go to a folder of their own, and the log must show them |
| A4, R F                 | The limit on scripts was checked last, and let this release use up the share of the next two               | 2.5 KB for this release, weighed after each of the three tasks that add scripts                                          |
| P4                      | The deployment plan was too thin                                                                           | What to check first, when to go back and when not to, and in which order                                                 |
| A5, P9, R G             | "The other tasks stand as they are" wasn't true if the supplier says no to pictures                        | A list of what to leave out                                                                                              |
| A10, P11                | An old picture could be stored as the new one                                                              | The update's number is read before the figures                                                                           |
| Q8, R 8                 | Missing cases: level ratings, no ratings, tables or a season that don't load, a browser that can't copy    | Each has a test                                                                                                          |
| Q9, R B                 | The test of a whole trip couldn't fail, and then couldn't pass                                             | It changes a figure, and clears the stored ones as an update does                                                        |
| Q10                     | "Show the latest" dropped keyboard users at the top of the page                                            | The focus goes to the card's title                                                                                       |
| R D                     | Nothing checked that a link that was only opened keeps its address and title                               | A test for it                                                                                                            |
| R E                     | The Share menu could show the mascot as "How your link will look"                                          | Then it shows no picture                                                                                                 |
| P7                      | After a release, "please try again" never works in a tab that was already open                             | After a second failure it says to reload. The ux-expert settles the words during the build                               |
| P12                     | "The test fails first" only proved that a file was missing                                                 | Three guards are taken out once, to see their tests fail                                                                 |
| S7                      | The font's origin wasn't pinned                                                                            | The file's fingerprint and the tool's exact version are in the plan                                                      |

## Where the reviewers pulled apart

- **How many requests may wait for a picture.** The QA engineer wanted more to wait, so that fewer get the mascot. The architect suggested that none wait, so that pages always have room. The plan keeps what the design says, two in each process, and the rehearsal decides whether that is safe. If it isn't, the owner is asked.
- **Whether other sites may show the pictures.** The security reviewer left that to the owner. The owner's rule in the design already says no, so the plan blocks it, and lists it for approval.

## What was not taken over, and why

| Finding    | Suggestion                                                | Why not                                                                                                                         |
| ---------- | --------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| A6         | Send the last good picture in a rush, not the mascot      | It changes what the owner approved, so the owner was asked, and chose the mascot                                                |
| Q7, R 7    | Other words for cups                                      | The site has no cup today. It must not fail, and the plan names the odd wording as a known limit                                |
| Q11        | Keep links to a club as they are today                    | It was in the plan already, for the owner to approve. Otherwise a shared club link would open at the top of the page            |
| S1         | A limit in the web server too                             | The design rules out changes to the web server's settings. The limit inside the site comes first                                |
| S6         | Stop made-up league numbers from filling the shared store | Older than this work, and a picture drawn twice is the worst that it does here. It goes on the list of work that was put off    |
| Q 9 and 13 | Reword two of the design's acceptance criteria            | The design stays as approved. The plan says how each is judged: the owner reads the six pictures, and the rehearsal has figures |

## The reports

Word for word, but for the size of the headings, the layout of the tables, and a few lines that aren't about the plan.

### Architecture review

VERDICT: PASS WITH CONDITIONS

The plan fits how the project already works, and a task covers every criterion from 1 to 15 and 22 to 24. Nothing in it loses data or is hard to undo. Findings 1 to 4 should go into the plan before the build starts. Each needs only a sentence or two. The rest are small.

"plan:N" means a line in /home/user/beara_bones/docs/superpowers/plans/2027-01-01-data-page-links-and-previews.md.

#### FINDINGS, worst first

**1. The football page itself can crash because of a headline.** (Tasks 1 and 2; plan:146, plan:269)

- **What is wrong:** `read_link`, `words_for` and `updated_on` run while the football page is being made. Only `draw` has a rule for when it fails (plan:382, plan:389).
- **How the project does it today:** "A fault hides the card, never the page, and the owner is told" (`/home/user/beara_bones/beara_bones/data/serving_payload.py:491-505`, tested at `data/tests/test_fixtures_card.py:255`). The plan drops that protection.
- **Tried:** two rules as written read `payload["fixtures"]["playoffs"]` and `payload["fixtures"]["open"]`. `fixtures` is empty for a cup, and also whenever building the fixtures card fails. On the repo's own made-up cup, both gave a `TypeError`.
- **For users:** an error page instead of the football page. Today the same fault only hides one card.
- **Smallest fix:**
  - In `data_page`, catch any fault in the link, words or date. Call `page_failed()` and use today's title, tags and mascot.
  - Say that a missing `fixtures` or `table_facts` is normal, and that `show=fixtures` doesn't fit a season without the card.
  - Add two tests: the cup, and `words_for` made to fail. Both must answer 200.

**2. Every preview could fail on the Pi while all tests pass elsewhere.** (Tasks 3 and 5; plan:313)

- **What is wrong:** the font is cut to keep `tnum` (figures of equal width). Pillow can only use that through a text engine that needs a system library, FriBiDi, which doesn't come with Pillow.
- **Tried here, with that library hidden:** Pillow fell back to its basic engine, and asking for `tnum` raised `KeyError`. Text widths also changed: "Wolverhampton Wanderers" was 702 pixels wide, not 697.5.
- **Why it matters:** the deployment guide never installs that library, and the design promises "Nothing to install on the Pi". I can't see whether the Pi has it.
- **For users:** if the builder uses `tnum` and the library is missing, every link shows the mascot and the owner gets Telegram messages.
- **Smallest fix:** in Task 3, always load the font with `layout_engine=ImageFont.Layout.BASIC`, never pass `features=`, and right-align numbers. Add a test that the basic engine is in use. Drop `tnum` from the cutting command.

**3. A picture can carry a newer date than its figures.** (Task 2; plan:266, plan:269)

- **What is wrong:** `updated_on` takes the newest SUCCESS run with a `pull_id`. When the supplier answers with no games at all, the run is also saved as SUCCESS with a `pull_id`, but with 0 rows (`/home/user/beara_bones/football/stages.py:124-129`, `beara_bones/data/pipeline_runner.py:104`). The site keeps the old figures.
- **For users:** "As of 1 January 2027" over older figures. That is what Review Focus 3 sets out to prevent.
- **Smallest fix:** ignore runs whose `rows` is 0. Older runs have no number there and still count. Add that case to step 4.
- **Related:** Part B of the unbuilt "no lost data" plan would refuse such answers. It also edits `how_it_works.py` and its template, so whichever is built second has to merge with the first.

**4. The script limit is checked last, and lets this release spend the whole allowance.** (Task 9; plan:27, plan:525)

- **What is wrong:** scripts are 98.0 KB now. "Never over 102 KB" is all 4 KB meant for three releases, though the same line says that two more releases need part of it.
- **When it would show:** Tasks 6 to 8 add two start-up files and change most of the others, but the weighing is in Task 9. GitHub weighs pages only on a pull request (`.github/workflows/ci.yml`).
- **My estimate, not measured:** `tabs.js`, at 78 lines, is 1.1 KB compressed. This release could plausibly use 3 to 5 KB.
- **For users:** nothing directly. The owner would find out after the work is done that the next two releases have no room.
- **Smallest fix:** give this release a share, for example 100.5 KB. Run `make lighthouse` at the end of Tasks 6, 7 and 8, and stop if it is over.

**5. "The other tasks stand as they are" isn't true if the supplier says no to pictures.** (plan:17)

- **What is wrong:** these also depend on pictures:
  - `og:image:alt` in Task 2 would describe a chart while the picture is the mascot. That is wrong for anyone using a screen reader.
  - Task 9, steps 2, 3 and 4.
  - ADR-0032, which Task 5 creates but `headlines.py` cites.
- **Why it matters:** the design itself suspects that the terms may not allow it, so this could well happen.
- **Smallest fix:** list those exceptions at plan:17. The list also shows what could be built while waiting for the answer, if the owner wants that.

**6. In a rush, some Mastodon servers would show the mascot for up to two weeks.** (Task 5; plan:388, plan:393, plan:558)

- **What is wrong:** a third request gets the mascot even when it wants the same picture that is being drawn. The plan reassures the owner that a copied link "already has one". That holds only until the next update or release, because both are in the store's key.
- **When it happens:** a link copied yesterday and posted today, or one taken from the address bar.
- **Smallest fix:** correct the wording of number 9, so that the owner approves the real trade-off.
- **Better, if wanted:** keep the last good picture for each link and send that as the stand-in. It carries its own date, so it stays true.

**7. "Two of the four threads stay free for pages" isn't always so.** (Task 5; plan:371, plan:388)

- **What is wrong:** club badges may already hold two threads in each process while the file store is slow (`beara_bones/home/file_store.py:50`, ADR-0026). Two for pictures makes four of four.
- **For users:** a pause of a few seconds, and only when both happen together.
- **Smallest fix:** let only the request that is drawing hold a place, with no waiting. That changes the "both get it" test, and a design rule that the owner approved. Otherwise, accept it and say in `docs/deployment.md:218` and the ADR that the two limits add up.

**8. The rush test can pass without drawing anything.** (Tasks 5 and 9; plan:363, plan:392, plan:524)

- **What is wrong:** Task 5 moves the new cache in `settings/test.py` but not in `settings/lighthouse.py`, which moves the other three (lines 21-23). Pictures would stay in the checkout. Each run has a new database whose publish numbers start again, so a second run on the same commit would find the first run's pictures.
- **Smallest fix:** add the same line to `settings/lighthouse.py`.

**9. The space kept for ratings can collapse.** (Task 6, step 4; plan:446)

- **What is wrong:** if the ratings fail to load, or the season has none, about 20 empty rows turn into one line (`season/elo.js:38` and `:112`). The plan tests only the case where the rows arrive.
- **For users:** on a phone, the page jumps up while somebody reads a lower card.
- **Smallest fix:** keep the card's height when loading fails, keep no rows for a season with no games played, and test both.

**10. Very unlikely: yesterday's picture stored under today's key.** (Task 5; plan:369, plan:392)

- **What is wrong:** `preview()` receives figures that were read earlier, then works out the key. If an update lands in between, the old picture stays until the next update.
- **Smallest fix:** read both version numbers before the figures, and pass them in.

#### THE SEVEN CHECKS

- **Criteria:** all are covered. Criterion 7 asks for a season with points taken off; only the "−3 points" row stands for it.
- **Fit:** good. It uses the same cache type, error messages, script rules and file layout as today. Finding 1 is the one departure.
- **Simpler approach:** I found none that meets the same criteria. The simpler one, previews for the race and clubs only, is in the design and the owner turned it down.
- **Outside services:** nothing new is called while somebody waits. Findings 3, 7 and 9 are the gaps.
- **Ten times the users or data:** the store is capped, and each process draws one picture at a time. Finding 6 is what people would notice.
- **Order and undoing:** the tasks work in the order given. There is no database change, so Revert is enough. The comparison of the preview with the fixtures card (Task 9, step 2) would be cheaper straight after Task 6.

#### CHECKED

- **Read:** the design, the plan, the project map, the stakeholder list, the trio review (opening part only), and ADR-0022 and part of ADR-0026. Also the page's view, figures, settings and templates, the scripts that Tasks 6 and 7 change most, the matchweek calculations, how runs and publishes are saved, the web server guide, and the overlapping parts of the "no lost data" plan.
- **Ran:** the made-up seasons on a throwaway database, since removed; Pillow with and without FriBiDi; compressed script sizes; and a stand-in drawing, 0.09 to 0.19 seconds here.
- **Plan claims that hold:**
  - Matchweek 12 is eighth in the list.
  - The half-played matchweek 7 is the one the card opens on.
  - `league=999999999999999999999` and `team=abc` answer 200 today.
  - `import("./share.js")` gets its hashed name.
  - Pillow is in the website's own install.
  - The web server guide has no rule that would catch `/data/preview.jpg`.
  - ADR-0031 is reserved by the other plan, so 0032 is right.
- No file in the repo was changed.

#### NOT CHECKED

- The supplier's terms.
- The Pi: whether it has FriBiDi, and how long a drawing takes there. The plan's 3-second wait is a guess until then.
- The live site, so neither the "119 lines" nor the "103 champions".
- How WhatsApp or Mastodon really behave. The two weeks come from the design.
- Landing on a card and the Share menu in a browser, in Safari, in Firefox or on a phone.
- The existing test suite, which I was asked not to run in full.

### QA review, first round

VERDICT: BLOCK (plan review; nothing is built, so no criterion is proven)

The plan is detailed, but one acceptance criterion has a case with no planned test (7), and one planned change can take down the whole football page (finding 1). Both are cheap to fix in the plan.

Plan = /home/user/beara_bones/docs/superpowers/plans/2027-01-01-data-page-links-and-previews.md ("plan:N"). Design = /home/user/beara_bones/docs/superpowers/specs/2027-01-01-data-page-sharing-design.md ("design:N").

CRITERIA ("Planned" means a test is described, not that anything passes)

| #   | Result                 | Planned proof / gap                                                                                                                                                                                                                                                 | How a non-engineer can check                                            |
| --- | ---------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------- |
| 1   | Planned                | Task 6 step 1; Task 8 "every card's own link"                                                                                                                                                                                                                       | Copy each card's link and open it on a phone and a computer             |
| 2   | Weak                   | Finding 5                                                                                                                                                                                                                                                           | Open a link on slow mobile data, scroll at once; the page must stay put |
| 3   | Planned                | Task 1 list; Task 6 LINKS                                                                                                                                                                                                                                           | Set matchweek, Position and table view, share, reopen                   |
| 4   | Gaps                   | Finding 8                                                                                                                                                                                                                                                           | Change things, then read the address bar and tab title                  |
| 5   | Planned                | Task 1; Task 6 "Nonsense", "Old links"                                                                                                                                                                                                                              | Type rubbish after "?"; the page still opens                            |
| 6   | Gaps                   | plan:254-264 gives titles for race, projection and club only, not table, fixtures, attack, ratings, game state, records, grid                                                                                                                                       | Paste each card's link into a chat                                      |
| 7   | NO TEST for one case   | Finding 2                                                                                                                                                                                                                                                           | Compare a headline with a club that had points taken off                |
| 8   | Gap                    | Finding 7                                                                                                                                                                                                                                                           | Share while a matchweek is half played                                  |
| 9   | Planned + a person     | Task 3/4. "Can be read at 400 wide" is not testable as written. Rewrite: "Headline at least 42 px, names and numbers 28, all else 24, nothing overlaps; the owner reads each of the six pictures at 400 px and signs off."                                          | Shrink the picture to phone width and read it                           |
| 10  | Planned                | Task 9 step 2                                                                                                                                                                                                                                                       | Compare picture and fixtures card                                       |
| 11  | Planned                | Task 1; Task 9 step 3 (see finding 9)                                                                                                                                                                                                                               | Copy a link before and after a nightly update; they differ              |
| 12  | Planned, HEAD untested | plan:368 promises HEAD; table at 377-387 has no row for it                                                                                                                                                                                                          | Edit the league number in a picture address; "not found"                |
| 13  | Weak                   | Findings 1, 4, 6. "As fast" is not testable. Rewrite: "With 40 distinct uncached pictures requested at once, and again with drawing slowed 5 s or failing, the middle page time is at most twice the quiet one, none over 1 s; a failure sends a Telegram message." | Owner sees a message when a picture fails                               |
| 14  | Planned                | Task 8. I checked that Playwright does see Chrome's advance loads                                                                                                                                                                                                   | Rest the mouse on Share                                                 |
| 15  | Planned                | Task 8                                                                                                                                                                                                                                                              | Use each menu item                                                      |
| 22  | Gap                    | Finding 10. "Everything new works by keyboard" should list Share, Copy link, Share with an app, the copy box, Esc, "Show the latest", and where focus goes after each                                                                                               | Use Tab, Enter and Esc only                                             |
| 23  | Planned / existing     | Task 8; framing: home/tests/test_settings.py:84                                                                                                                                                                                                                     | No download links on the page                                           |
| 24  | Planned                | Task 9 step 5 (`make lighthouse`)                                                                                                                                                                                                                                   | GitHub check is green                                                   |

FINDINGS, worst first

1. HIGH. A fault in the new wording code breaks the whole football page. Task 2 has `data_page` call `read_link`, `words_for` and `updated_on` on every load, including plain `/data` (plan:159-167, 267-269). The plan asks for no fallback. The existing code deliberately guards newer extras: "a fault hides the card, never the page" (beara_bones/data/serving_payload.py:491, 587).
   - Reproduce once built: make `words_for` raise, open `/data`, get the error page.
   - For users: one odd season, or an empty ratings history, gives an error page, live within minutes of merging.
   - Same for the picture: only a `draw` failure gets the mascot (plan:382). A fault in `facts_for` or `words_for` there gives an error, against design:169.
   - Wanted: catch, keep today's title and mascot, alert; with a test for each.

2. HIGH. Criterion 7 requires "one season has points taken off" (design:298). No planned test has it. `made_up_season` has no deductions option (plan:98), and no row in HEADLINES or BOTTOM (plan:172-243) uses one. "Derby are bottom, with −3" is a negative total, not a deduction.
   - For users: a picture could name the wrong leader or bottom club, or show the wrong total on an earlier matchweek, and every test would pass.

3. MEDIUM-HIGH. Chat apps can be handed the mascot and keep it. Each process has two places, and requests waiting for the same picture take them (plan:371, 388, 393). A third request for the same uncached picture gets the stand-in.
   - The plan tests two requests for one picture and three for different ones, never ten for one.
   - Pictures are cold after every nightly update (the key holds the publish number) and for any link taken from the address bar. One Mastodon post brings many requests at once (design:233).
   - `max-age=60` does not control how long Mastodon keeps a preview card; the design says up to two weeks (design:119). I have not checked how each app treats it.
   - plan:558 tells the owner about "a third request" but not this consequence.

4. MEDIUM. Criterion 13's alert is proved only by "`page_failed` was called" (plan:382). `page_failed` does nothing unless it is called while handling an exception (beara_bones/home/error_alerts.py:155, `sys.exc_info()`). If `preview()` catches the error and returns None, and the view calls it afterwards, a stand-in test passes and no message is sent.
   - Wanted: a test with `ERROR_ALERTS=True` that checks the message is actually sent.
   - Also, no test checks that the other four-in-eight threads stay free on a served copy. Task 9's rush test (plan:524) uses the made-up league, whose pictures get stored after first drawing, and never injects a slow or failing draw. It could pass with the limit broken.

5. MEDIUM. The "letting go" test can pass with letting go broken. The re-placing only runs when the body's height changes (plan:451-452). Step 4 (plan:446) reserves the space so that it barely changes. The one test (plan:438) relies on whatever leftover change there is.
   - Wanted: after the visitor scrolls, the test forces a large height change above the card and checks nothing moved.
   - Step 4's "at most 24 pixels" has no test at all, and no case for a season with no ratings, ratings that fail to load, or projections not started. There, about 20 empty rows collapse to one line (elo.js:93, 112).
   - The watcher never stops on time. Turning a phone minutes later, without touching, jumps back to the title.

6. MEDIUM. The date can be wrong after an empty download. A pull with no fixtures is recorded as SUCCESS with a `pull_id` (football/stages.py:129, beara_bones/data/pipeline_runner.py:104). `updated_on` takes "the newest run with status SUCCESS, a pull_id" (plan:269).
   - Reproduce once built: a good run on day 1, an empty run on day 2, then publish. The picture says day 2 over day 1's figures.
   - Wanted: ignore runs with `rows=0`, and add that case to plan:266.

7. MEDIUM-LOW. Seasons without matchweek facts are not in the plan. I built the cup fixture (tests/fixtures/marts/cup_only.json): it has matches and a table, labelled "Week 1", with no `table_facts` and no fixtures card.
   - The plan's rules would say "Alpha are top, with 3 points" for a cup final, and "After matchweek 1" where the page says Week 1.
   - With fixtures null, the half-played rule (plan:269) has no `open` to compare with.
   - I could not tell whether the live site has any cups.
   - Related, from the design's order (design:162-163): when the facts are unavailable and clubs are level, the headline names one as "top" and not as level.

8. MEDIUM-LOW. Cases missing from the planned tests:
   - Elo: two clubs on the same rounded rating; a season or league with no ratings (words and picture both undefined).
   - Attack vs defence with nobody having played.
   - `?view=team` with no `team`: not in Task 1's list; the server title and what is on screen differ.
   - Tables fail to load on a `table=away` link: the page falls back to Overall (player.js `tablesFallback`) but the address still says away.
   - A season change that fails to load.
   - A browser with no `navigator.clipboard` at all, not only a refusing one.

9. LOW. Task 9 step 3 (plan:523) cannot fail where it says "the first link's picture is now the current one": the figures never change, so old and new pictures are identical. Change a figure between updates. The added `publish_log` row must also copy `rows`, or the fixtures card and table facts vanish (`_is_published`, serving_payload.py).

10. LOW. Pressing "Show the latest" hides the button that has focus (plan:442), so a keyboard user is dropped to the top of the document order. No focus target is named and no test covers it.

11. LOW. Plan addition 7 (`?view=team&team=N` now scrolls to the card) changes behaviour of existing addresses, against "Old links ... behave as today" (plan:440) and criterion 5. It is disclosed; the owner should approve it knowingly. Existing browser tests using that address: e2e/test_smoke.py:388, test_accessibility.py:109, test_ratings.py:73.

NOT CHECKED

- The full test suite and browser tests: not run, as instructed and because nothing is built.
- The project's Playwright could not launch its default browser here (it wants headless shell build 1260; 1243 is installed). Builders may hit this. I used the installed full Chromium for the one advance-load check.
- The live site, `list_headlines` figures (119 seasons, 103 champions), the Pi's drawing time, and real previews in WhatsApp or Mastodon.
- The supplier's terms; the font download and its 156 KB size; whether the script budget holds.
- Safari and Firefox support for `showPopover({source})` (plan:509).
- The wording rules for matchweek order were read from the dbt models, not run on La Liga-like data.

Scratch files are in /tmp/claude-0/s/855297626048/scratchpad/review-qa/. `git status` was clean after my runs. I changed nothing in the repo and started or stopped no services.

### QA review, second round

VERDICT: PASS WITH CONDITIONS (plan review, round 2; nothing is built, so nothing is proven to work)

The BLOCK is lifted: criterion 7 now has a points-deduction test, and the page has a fault guard. I built the made-up story with and without the extra deduction line, and every headline figure in the new table at plan:267-271 is correct.

CONDITIONS

1. Fix the new "let go" rule (A below).
2. Fix the two tests that cannot pass or be judged as written (B, C).
3. The owner answers question 2 (plan:653) and knowingly approves addition 7 (plan:636).

THE 11 FINDINGS

| #                                          | Status                                                    | Plan line and note                                                                                                                                                                                                                |
| ------------------------------------------ | --------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1 page breaks on a wording fault           | Settled                                                   | plan:35, 155, 157, 294, 415-416, 431. The alert test checks a real message and the page name                                                                                                                                      |
| 2 no deduction test                        | Settled                                                   | plan:265-271; figures verified                                                                                                                                                                                                    |
| 3 mascot under a rush                      | Settled as a disclosed choice, pending the owner          | plan:425 (ten for one picture), 638, 653. If the owner picks the last good picture, the ten-request row at plan:425 must change, and that old picture needs a short cache time like the mascot's. The plan says neither           |
| 4 alert and rush unproved                  | Alert settled (plan:416). Rush test only partly: see C    | plan:586-594                                                                                                                                                                                                                      |
| 5 "letting go" test could pass when broken | Settled, but the fix brought A                            | plan:489-491, 501                                                                                                                                                                                                                 |
| 6 empty download moves the date            | Settled                                                   | plan:293, 296                                                                                                                                                                                                                     |
| 7 cups                                     | Errors settled (plan:36, 148, 228-233). Same wording kept | "After ..." takes the page's own label, so a cup says "week 1". A knockout cup would still say "Alpha are top, with 3 points". The owner is not told; add one line to the plan's additions. No test publishes a real cup season   |
| 8 missing cases                            | Settled, one gap                                          | plan:132, 277, 540-542, 559. A season with no ratings gets the table's headline and label (277), but `facts_for` and `alt` are not told to follow (379-382, 291). They could give empty bars under "The five highest Elo ratings" |
| 9 trip test could not fail                 | Replaced, now cannot pass: see B                          | plan:585                                                                                                                                                                                                                          |
| 10 focus lost                              | Settled                                                   | plan:495                                                                                                                                                                                                                          |
| 11 club links now land on the card         | Kept and disclosed                                        | plan:636, 493. Needs the owner's yes                                                                                                                                                                                              |

NEW, worst first

A. MEDIUM. The landing lets go too early on the Team tab (plan:449, 509). It lets go "two frames after `loaded`", which is what `init` loads. The head-to-head box is not part of that: it is fetched on a timer (team.js `h2hPanel`, `setTimeout(loadH2h, 0)`), and it sits above the Elo rating chart.

- Tried on the current page with the demo league, holding the head-to-head request back: when it arrived, the "Elo rating" heading moved down 120 px at 1280 wide and 267 px at 390.
- For users: a link to a club's rating chart can land, then slide away, in a browser that doesn't steady the page (criteria 1 and 2). The planned tests hold back only the ratings, so they would pass.
- Wanted: `loaded` includes the head-to-head, and a test holds it back with `overflow-anchor: none`.

B. MEDIUM-LOW. The trip test cannot pass as written (plan:585). It edits the standings and adds a publish row, but does not clear the page's stored figures. `season_payload` is cached by cache version and release, not by publish number (data/serving_payload.py `_cache_key`, 10 minutes by default). The redraw would use the old figures, so "the first link's picture has changed" fails. A real update clears the cache; the step must call `invalidate_football_dashboard_cache()` too. I read this in the code and did not run it.

C. MEDIUM-LOW. The rush table (plan:586-594) cannot all be carried out or judged:

- "The middle time is no longer than with /about" has no tolerance, so ordinary noise fails it. Give a margin, such as 1.2 times.
- "Each drawing slowed by 5 seconds" and "each one failing" name no way to do that on a served copy without editing the code.
- "Else set AT_ONCE to 1" breaks the planned test "two requests for the same picture both get it" (plan:424). That invites weakening a test.

D. MEDIUM-LOW. `describe()` on page load is ambiguous (plan:542, 544). The `?view=team` test needs the title and canonical rewritten after load. `describe()` writes a canonical with no `show`, `week` or `v`. If it runs on every load, it wipes the server's canonical on every shared link, which is what a phone's share button reads. No test checks that a freshly opened link keeps its canonical and `og:url`. Add one.

E. LOW-MEDIUM. The Share menu can show the mascot as "How your link will look". A stand-in is a normal 200 picture (plan:415, and the busy and 20-a-minute limits). The test only covers a refused address (plan:561). The design says that if the picture can't be drawn, the menu works without it (design, "Share"). This was there in round 1 and I missed it.

F. LOW. `make lighthouse` fails above 99 KB of script (lighthouserc.cjs), but Tasks 6-8 run it with an allowance of 100.5 KB (plan:34, 514) and the limit is only raised in Task 9 (plan:597). From the first task over 99 KB, the command and the GitHub check go red. Say to raise the limit in the task that first needs it.

G. LOW. If the supplier's terms forbid pictures, Task 9 step 4 (plan:596) still asks to break guards that belong to the dropped Task 5.

NOT CHECKED

- The full test suite and the project's browser tests: not run. The changes are to the plan only.
- The rush test, the trip test and the 2.5 KB script estimate: nothing exists to run.
- The Inter download, its fingerprint and the cut font size; Pillow's layout engine on the Pi.
- The live site and the Pi, real chat apps, the supplier's terms, Safari, Firefox and real phones. A is shown as a height change in Chromium, not as a jump seen in Safari.

CLEAN-UP: no repo file changed by me (`git status` shows only the plan, as you left it). I created a database named review_qa_r2 and ran one local server for the measurement in A, then stopped that server and dropped that database. Scratch files are in /tmp/claude-0/s/855297626048/scratchpad/review-qa/.

### Security review

VERDICT: PASS WITH CONDITIONS

Nothing in the plan exposes private data, adds a way in, or touches sign-in. The conditions are findings 1 to 4. Each is a sentence or a test added to the plan before building. Finding 3 needs the owner's answer.

"Tried" means I ran it on a private copy with a throwaway database, since deleted. "Read" means it comes from the code or the plan.

#### FINDINGS, worst first

**1. One person can switch off everybody's new previews. Medium.**

- **Where:** plan lines 369-372, 388 and 393 (two places per process, one drawing at a time). Plan line 26 rules out any web server change.
- **Path:**
  - `/data/preview.jpg` would fall under the general `location /` (`docs/deployment.md:669`), which has no request limit. Badges have one (`docs/deployment.md:657-658`).
  - There are about 44,000 real pictures (trio review's count) and the store keeps 1,000. So somebody can always ask for one that isn't stored.
- **Tried:** the plan's rules with a stand-in drawing, on two processes of four threads.

| Time per drawing (rough) | Attacker's connections | Ordinary new links that got the mascot |
| ------------------------ | ---------------------- | -------------------------------------- |
| 0.1 s                    | 4                      | 0 of 22                                |
| 0.1 s                    | 40                     | 26 of 26                               |
| 0.6 s                    | 4                      | 50 of 50                               |
| 0.6 s                    | 40                     | 33 of 33                               |

- **The good news:** football pages stayed quick in every run (slowest 0.38 seconds). The plan's protection of pages works in principle.
- **Harm:** the owner's new links show the mascot, and the design says Mastodon keeps a preview for up to two weeks. The Pi also draws non-stop. Nobody is told, because only a failed drawing sends a message (plan line 382).
- **How sure:** high on the mechanism. The Pi's real speed is unknown, but slower drawing makes this easier.
- **Fix, in Task 5:**
  - Limit new drawings per visitor address per minute in the site's own code. `client_ip` in `beara_bones/home/throttle.py` already gives the address. Never limit stored pictures.
  - Test that one address over its limit doesn't stop another from getting a picture.
  - Write a log line when a stand-in is sent because of a rush.
  - This won't stop an attack from many addresses. Say so in ADR-0032.

**2. A fault in the new wording would take down the football page, not only the preview. Medium.**

- **Where:** Tasks 1 and 2 run `read_link`, `words_for` and `updated_on` inside `data_page` (`beara_bones/data/views.py:114`), even for plain `/data`. Plan line 389 only tests a failing `draw`, which the page never calls.
- **Path:** an odd season from the supplier raises an error in the headline rules, `data_page` doesn't catch it, and that league shows an error page. If it is the default league, `/data` itself fails.
- The code already guards against this elsewhere: "A fault hides the card, never the page, and the owner is told" (`beara_bones/data/serving_payload.py:494` and `:590`). The plan doesn't ask for the same.
- **How sure:** high that the plan has no guard or test. I have no example of a season that would break it.
- **Fix:**
  - In `data_page`, catch any error from the three, log it, call `page_failed`, and keep today's title, description and mascot.
  - Test: with `words_for` made to fail, `/data` answers 200 and `page_failed` was called.
  - In the picture's view, give the same protection to gathering the figures and the words, not only to `draw`.

**3. Other websites could embed a live, self-updating chart. Medium; the owner decides.**

- **Where:** plan line 380. An address with an old or missing `v` always answers with the current picture. Design line 25 is the owner's rule: "no charts embedded on other sites".
- **Path:** any site can put `/data/preview.jpg?league=39&season=2025&show=race` in an image tag. It then shows the Pi's latest chart. The block on framing doesn't cover images. The football page's response has no header that stops this today (tried), and the plan adds none.
- **Harm:** the owner's rule is bypassed, the home connection serves another site's visitors, and the supplier's terms matter more.
- **How sure:** high.
- **Fix:** send `Cross-Origin-Resource-Policy: same-origin` with the picture, from the Django view. Browsers then refuse to show it on other sites. It needs no web server change. Apps that fetch the picture on their own servers aren't affected. A chat website that loads it straight into the reader's browser would show no picture, so include this in the WhatsApp and Mastodon trial.
- **The other choice:** the owner accepts embedding, and the design says so.

**4. Slow badges and pictures together can use all four threads of a process. Low to medium.**

- **Where:** plan line 388 says "two of the four threads stay free for pages". Badges already have two places of their own (`AT_ONCE = 2`, `beara_bones/home/file_store.py:50`). `docs/deployment.md:218` and ADR-0026 (line 50) say to keep that at about half the threads.
- **Path:** two badges waiting on a slow file store plus two picture requests make four. Pages on that process then wait.
- **Harm:** pages pause for a few seconds. If the store stops answering, its own one-minute pause ends it. A store that is slow but still answers could repeat it.
- **How sure:** the arithmetic is certain. The effect is read, not tried.
- **Fix:** add a slow file store to the rehearsal in Task 9, step 4. Name both limits in `docs/deployment.md:218` and ADR-0032. If pages suffer, let only one request per process draw or wait.

**5. The rush rehearsal can pass without testing anything. Low.**

- **Where:** plan line 392 moves the new picture store only in `settings/test.py`. The rehearsal (plan line 524) uses `settings/lighthouse.py`, which moves each of the other three caches by name (lines 21-23).
- **Path:** the pictures land in the checkout's `beara_bones/cache/previews` and outlive the run. A second run on the same commit has the same publish number and release, so the pictures are already stored and nothing is drawn.
- **Harm:** false proof for criterion 13.
- **How sure:** high, read.
- **Fix:** add the `previews` line to `settings/lighthouse.py`, and have the rehearsal check that pictures really were drawn.

**6. Made-up league numbers still fill the shared cache through the page itself. Low; older than this plan.**

- **Where:** plan line 391 adds `known_season` for pictures only. `data_page` still calls `season_payload` for any number (`beara_bones/data/views.py:118`).
- **Tried:** 50 made-up leagues on `/data` left 50 new cache files. The limit is 1,000, after which a random third goes.
- **Harm:** that cache also holds the cache's version number (`beara_bones/data/cache_utils.py`). The plan makes that number part of every picture's key. If it is thrown out, every stored picture has to be drawn again.
- **How sure:** high on the filling, which I tried. The effect on pictures is read.
- **Fix:** use the same `known_season` check before storing an empty season. If not now, add it to the list of work put off.

**7. The font's origin isn't pinned. Low.**

- **Where:** plan lines 310-315. A zip is downloaded with no checksum, and `uvx --from fonttools` runs whatever version is newest. `make audit` covers neither.
- **Harm:** unlikely, but a tampered file would be read by the live site.
- **Fix:** name an exact fonttools version, and record the zip's SHA-256 (a fingerprint of the file) beside the font.

**Two small wordings for the builder**

- Write `#fd-link` with Django's `json_script`, as `data.html:263` does for the season. The plan only says "as JSON". I found no way to inject anything, as only checked words get in.
- The picture "also answers HEAD" (plan line 368), so use `require_safe`. The other views use `require_GET`, which refuses HEAD.

#### CHECKED AND FINE

- **Permissions:** everything shown is already public, and no staff data enters the page's tags or pictures.
- **Input:** words are checked against the season on the server, and unknown ones are dropped. Nine odd addresses on today's page, including huge numbers, all answered 200 (tried).
- **Made-up `v`:** it can't create extra stored pictures.
- **Personal data:** none added. A link doesn't identify who shared it. Telegram messages carry the page's pattern, not the full address.
- **Secrets:** none in the plan. A quick search of the current files found none.
- **Outside content:** the site's content policy already blocks scripts and images from other sites, and the plan doesn't loosen it. No new package.

#### NEEDS A HUMAN

1. **The supplier's terms** (plan line 17). This is a legal question for the owner, and finding 3 is part of it: pictures in chats, and pictures other sites could embed. The design (line 336) suspects that the terms may affect the site as it is today.
2. **Finding 3:** block embedding, or accept it? I recommend blocking.
3. **Finding 1:** is a limit inside the site enough? A web server limit like the badges' would be stronger, but the owner would set it by hand on the Pi, and the design rules that out.
4. **`list_headlines` on the live site** (plan lines 271 and 528). It only reads, with roughly 125 requests each time. Ask the owner first, and avoid 23:30 to 05:00, when the nightly update can run.

#### NOT CHECKED

- **Known security faults in Pillow 13.0.0** and the other locked packages: `uv audit` was blocked here (`api.osv.dev` refused). This matters more than before, because Pillow would now draw supplier text on request. Read the `audit` result on GitHub before merging.
- **The live web server's settings.** I only read the copy in `docs/deployment.md`.
- **The Pi's real drawing speed.** My trial ran on this machine with a stand-in drawing.
- **How real chat apps treat the header in finding 3.**
- **The font files and their licence.** They aren't in the repo yet.
- **Secrets in the full git history.** Not searched in depth.
- **The test suite.** Not run, as you asked.

No project file was changed, committed or pushed. My trial scripts are in `/tmp/claude-0/s/855297626048/scratchpad/review-security/` (`probe.py`, `load.py`, `proto/`).

### Platform review

**VERDICT: PASS WITH CONDITIONS**

Findings 1 to 5 should be written into the plan before building starts. 6 to 12 are small and can go in at the same time. There is a workable way back, so nothing here is a BLOCK.

"Plan" is docs/superpowers/plans/2027-01-01-data-page-links-and-previews.md. "Design" is docs/superpowers/specs/2027-01-01-data-page-sharing-design.md. "Tried" means I ran it on a private copy with its own database, now deleted. "Read" means from code or documents only.

#### The five questions

1. **Can it go live on its own?** Yes. It has no database change and no setting, and old links keep working. I asked the live site once for `/data/preview.jpg`. Its "not found" page came from Django, so the web server already passes that address through.
2. **Can it be undone?** Yes, with Revert. Today's version opened six of the new-style links and two nonsense addresses without an error (tried).
   - **How fast:** the last three complete CI runs on GitHub took 10 to 13 minutes, and a revert needs two in a row. With up to 15 minutes until the Pi looks, allow about 20 to 40 minutes plus the Pi's own time, daytime only.
   - **What is lost:** no stored data.
3. **Data changes, "add first, remove later"?** Not applicable, as nothing stored changes.
4. **New settings, keys, services or costs?** None. It adds up to 150 MB of pictures on the Pi's disk. Finding 2 questions "Nothing to install on the Pi".
5. **Will anyone know it is broken before a user does?** Only partly. See findings 1, 4 and 5.

#### FINDINGS, worst first

**1. High: a mistake in the new headline code can take the football page down.** (Plan lines 146, 267, 269)

- **Cause:** `data_page` (beara_bones/data/views.py:114) will call `read_link`, `words_for` and `updated_on` on every load. The plan protects the page from a failed picture (line 389), but not from failed words.
- **Effect:** one odd season gives visitors an error page instead of the league table. The Pi would still count the release as a success, because its check never opens a page (docs/PROJECT_MAP.md:100).
- **Fix:** do what the page already does for its optional parts (beara_bones/data/serving_payload.py:498-504 and 594-600). Catch the error, log it, call `page_failed()`, and show today's title, description and mascot. Add a test to Task 2, step 5: with `words_for` made to fail, and then `updated_on`, `/data?…&show=race` answers 200 with today's tags.

**2. High: the lettering can work in every test and fail on the Pi.** (Plan lines 312-317; design line 239)

- **Cause:** Pillow's better text engine uses a system library, `libfribidi`, which a small server may not have. The plan cuts the font with `kern,tnum`, which invites the builder to ask for equal-width numbers.
- **Tried:** with the library hidden, that request raises `KeyError … not supported without libraqm`. This machine has the library, so its tests would pass.
- **Effect:** if the Pi lacks it, every preview is the mascot, with a Telegram message. Nobody has checked the Pi.
- **Fix:** in Task 3, load every font with `layout_engine=ImageFont.Layout.BASIC` and never pass `features=`. Add a test that the basic engine is in use. Draw one picture in `test_site_environment.py`, so that `make test-site` covers the web service's own set of packages.

**3. Medium: the rush test's pass mark fails a healthy site.** (Plan line 524, "at most twice the quiet one")

- **Tried:** I built a rough version of Task 5's rules and ran that test.

| 40 requests at a time for                   | Page, quiet | Page, in the rush | Times slower |
| ------------------------------------------- | ----------- | ----------------- | ------------ |
| New pictures                                | 16 ms       | 68 ms             | 4.4          |
| New pictures, drawing about 10 times slower | 14 ms       | 69 ms             | 4.8          |
| `/healthz`, which draws nothing             | 19 ms       | 73 ms             | 4.0          |
| `/about`, as it is today                    | 20 ms       | 213 ms            | 10.6         |

- **Effect:** the plan's limits on drawing work well: no page took over 0.2 seconds. But the builder would hit a red result and be tempted to loosen it.
- **Fix:** keep "no page over a second". Replace the "twice" rule with "no slower than the same page while 40 at a time ask for `/about`". Write both in `decisions.md`.

**4. Medium: the deployment plan step is too thin to follow under pressure.** (Plan line 527) It has no numbers, no trigger, no time of day, and one line for going back. Ask for these in Task 9, step 7:

- **Before:** the code to go back to, and a merge between 08:00 and 12:00 Spain time. Leave "Rollback rehearsed" and "Tried on staging" blank, and say so.
- **First live check, before any chat app:** open `itsbillw.eu/data/preview.jpg?league=39&season=2026&show=race` in a browser. A football picture is healthy. The mascot, twice, a minute apart, isn't. This tells "the site can't draw" apart from "WhatsApp didn't show it".
- **Go back if any of these happens:**
  - The football page doesn't open, twice, 5 minutes apart.
  - A picture or title names a wrong leader or champion.
  - A copied link opens the wrong card, twice.
  - A second Telegram message in a day says "a page of the site failed" and names `data`. One during the nightly update can be a false alarm.
- **Don't go back for the mascot alone.** It is what links show today. Tell Claude.
- **Next morning:** open yesterday's link and its picture. The date on the picture should have moved on. This is the first real nightly update, and no other release has to wait for it.
- **Going back, in three parts:**
  - **Code:** press Revert. **If release 2 or 3 is live by then, revert the newest first,** because they change the same files.
  - **Settings:** none.
  - **Data:** none. The folder `beara_bones/cache/previews` can stay.
- **If the site is down:** use part 4 of "When the site is down" in docs/deployment.md. Without its pause, the Pi puts the bad version back.
- **Point of no return:** none for the site. **A picture already in somebody's chat can't be taken back.**
- **Copy the steps into the pull request's text,** because a revert removes the plan from the project.

**5. Medium: previews can quietly turn into mascots, and nobody is told.** (Plan lines 382, 393, 562)

- **Cause:** only a crash sends a Telegram message. A stand-in sent because drawing is slow or busy answers 200 and leaves no trace. How long the Pi takes isn't known.
- **Effect:** links look as they do today, and the owner can't tell why.
- **Fix:** write one log line for each drawing ("Drew race in 1.8 s") and one for each stand-in, with its reason. Put the command that shows them in the deployment plan. Healthy is under 3 seconds, which is `WAIT_SECONDS`.

**6. Low: one settings file is missing.** (Plan lines 363, 392)

- **Cause:** `settings/lighthouse.py` lines 21-23 move each cache to a throwaway folder, and the plan changes only `base.py` and `test.py`.
- **Effect:** pictures land in the checkout (tried). A second rush test on the same version would find them already drawn and prove nothing.
- **Fix:** add the file to Task 5.

**7. Low: after a later release, "Please try again" never works in a tab that was already open.** (Plan lines 500, 564; design line 81)

- **Cause:** each release deletes the old script files (Makefile:188). I changed `share.js`, collected the files again, and the old name was gone (tried). Releases 2 and 3 follow closely.
- **Fix:** after a second failed press, say "Reload the page, then try again." This changes approved wording, so ask the ux-expert.

**8. Low: "two of the four threads stay free for pages" isn't always true.** (Plan line 388)

- **Cause:** badges may also hold two (beara_bones/home/file_store.py:50). With the file store stuck and a rush of pictures, all four can be busy for a few seconds (read, not tried).
- **Fix:** correct the sentence. Name the new `AT_ONCE` beside the old one in docs/deployment.md:218 and docs/adr/0026-the-site-gives-up-on-the-file-store.md:50.

**9. Low: "the other tasks stand as they are" is wrong if the supplier says no to pictures.** (Plan line 17)

- **Effect:** Task 2's description of the picture would say "A chart of every club's points" over the mascot. Task 9's steps 2, 3, 4 and 7 also need pictures.
- **Fix:** list those exceptions.

**10. Low: a copied link doesn't always have its picture ready.** (Plan line 558)

- **Cause:** every nightly update and every release starts the store afresh.
- **Tried:** with 40 requests at the same moment for one new picture that takes 1.5 seconds, 36 got the mascot.
- **Effect:** the design says that Mastodon keeps what it got for up to two weeks.
- **Fix:** add this to "Known limits", with the advice to press Share again just before posting.

**11. Low: a wrong leader could be kept after an update.** (Plan line 369)

- **Cause:** `preview()` receives the figures first and works out the storage name afterwards. If an update lands between the two, old figures could be stored under the new name for 7 days. Very unlikely (read).
- **Fix:** read the publish number and cache version before the figures.

**12. Low: the guards aren't shown to work.** "ModuleNotFoundError" (plan lines 145 and 268) only proves that a file is missing.

- **Fix:** for three tests, take the guard out once, see the test fail, and note it in `decisions.md`. They are: nothing is drawn for an unknown league, the third request gets the stand-in, and the page survives failed words.

**A small question:** the plan creates ADR-0032, but the last record is 0030. Is 0031 reserved for something?

**What is sound:** the script limit stays within the approved 102 KB and is recorded in ADR-0022. Recent browser checks took 4 to 6 minutes of their 20, so there is room for more.

#### THE WAY BACK

Open the pull request on GitHub, press **Revert**, and merge the new pull request when its checks are green; if a later release of this work is live, revert that one first. The site returns to today's version in about 20 to 40 minutes plus the Pi's own time, daytime only, nothing stored is lost, and links already sent still open the football page on the right league and season.

This way back has not been rehearsed on the real Pi.

#### NOT CHECKED

- **The Pi itself:** whether it has `libfribidi`, how long it takes to draw, and its free disk space.
- **Real drawing:** my trial used a simplified picture and another font, so only the pattern in finding 3 counts, not the exact times.
- **The supplier's terms.** The owner still has to read them, and nothing should be built before that.
- **Previews in WhatsApp, Mastodon or any other app.** They can't be tried before the release.
- **The "119 lines, 103 champions" count,** the 98.0 KB figure, and the accuracy of the headlines. I didn't run them.
- **Getting the font from GitHub** and cutting it.
- **The full test suite.** I left it alone because other reviewers share this machine.

I changed nothing in the repo. I stopped my own server and deleted my trial database and copy. Small scripts remain in /tmp/claude-0/s/855297626048/scratchpad/review-platform/.
