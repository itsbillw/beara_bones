# Fixtures and results card: decisions made during the build

The build followed [the approved plan](../../superpowers/plans/2026-12-26-fixtures-widget.md) from 27 December 2026, on the branch `claude/kind-bohr-iinfi2`. This file holds every decision Claude made on the owner's behalf along the way, and every small point left for later. Both lists are word for word from the build's own log, so they name files and tests.

## Read these first

The four that visitors could notice:

1. **No word "End" on the last page's arrow.** The approved sketch shows it. The arrow is greyed out instead, as at the first page.
2. **No years over New Year.** That matchweek reads "31 Dec to 1 Jan".
3. **"Back to matchweek 8" is not quite where "See matchweek 7's results" was** on a phone, when one page's dates take two lines and the other's take one, as over New Year. The design says "in the same place". It sits 22 pixels higher.
4. **"Season complete" can show too early.** If the supplier hasn't listed the next play-off game yet, nothing tells the site that one is coming.

### Added at the release check

The reviewers found that three notes below say too little. The notes stay as they were written.

- **The 22 pixels aren't only over New Year.** On a 320-pixel phone it happens in ordinary weeks too.
- **The card does grow while loading on a phone:** by about 50 pixels on real seasons, more on play-offs. "Measured shift is 0" is what the browser reports, because it happens below the screen.
- **Opening a club by keyboard puts the reader at the top of the page** (ruling 14). So criterion 18, "without losing the reader's place", isn't fully met.

One fault is new. "Also coming up" leaves out a rearranged game that kicks off at the same time as the matchweek's last game.

## Rulings I made

Each says what was decided, why, and what it costs if it was wrong. In the order they were made.

1. In Task 4, the class that publishes in `setUp` may build the DuckDB marts once per class and only repeat the copy into Postgres — five full dbt builds would add about two minutes to every test run — if wrong, the tests are slower or share a build they never change.
2. In Task 4, `_fixtures_card` may report a fault caused by an update landing halfway through a read; `_read` still reads again and shows the right card — telling the two apart needs more code than the case deserves — if wrong, one needless Telegram message.
3. Implementers commit; I push after a clean review — CLAUDE.md says to push after every completed task — if wrong, nothing is lost.
4. Task 1, rewrite `golden/season_991_2025.json` with UPDATE_MARTS_GOLDEN=1 — the plan said no golden file would change, but a made-up club there uses id 82, which is on the new list, so one code goes from MAL to MTP — if wrong, one made-up club has an odd code in a test file.
5. Task 1, a drawn badge follows the published code, so for a club that changed its name the letters come from its newest name (one existing test's expected value changes from AOL to ANE) — the design wants one code everywhere, and only a renamed club with no stored badge is affected — if wrong, such a club's drawn badge shows different letters from before.
6. a commit's attribution line names the model that wrote it, as each agent's own reminder says — it is more accurate than one fixed line — if wrong, only the credit line differs.
7. Task 2, a game with no date at all keeps counting as "to come", even in an old matchweek — the design says so, and the download's own check refuses any game without a date, so live data can't reach the case — if that check is ever loosened, one undated game could hold the card on an old matchweek.
8. Task 4, after a fault that clears by itself, a browser that fetched the season's data during the fault may go without the card until the next publish, league change or release (the server mends itself in ten minutes; the browser's saved label for the data doesn't change) — it needs a rare, self-clearing fault, and every nightly update mends it, so more code isn't worth it — if wrong, some visitors miss the card for up to a day, and the owner has had a message.
9. Task 5, the builder's five readings stand: a postponed game isn't "still to be decided", so a finished season with one has no tag; labels join ("Rearranged, postponed"); an unfixed time that has passed reads "TBC" with "Result not in yet"; after penalties neither club is shown as the winner; a mostly played matchweek opened for a rearranged game says "Under way" — each follows the design's words or the plan's definition — if wrong, one label reads oddly in a rare case and one line changes it.
10. Task 5's reviewer asked whether "Under way" suits a matchweek opened only for its rearranged game — keep it: that rule applies only when no ordinary game is left to come, and the matchweek has begun, which is the design's test — if wrong, one word is off for a short spell at the end of a season.
11. Task 6, two rows of the plan's expected table had home and away swapped (matchweek 4 is Fulham v Arsenal, matchweek 9 is Arsenal v Burnley); the tests follow the made-up story — the builder printed the games to check — no cost, the page shows what the data holds.
12. Task 6, the arrow at either end is greyed out with no word on it, though the approved sketch shows "End" on the last page — asked the ux-expert: it says "no further" the same way at both ends and matches phones, and a visible word missing from the button's spoken name fails an accessibility rule — if wrong, one word goes back in. Tell the owner: it drops a word from the approved sketch.
13. Task 6, the matchweek over New Year shows no years ("31 Dec to 1 Jan"), in the list and in the line below — asked the ux-expert: each date occurs once in a season, the rows already leave the year out, and on a phone the years pushed out the date people need — if wrong, the years come back with one line. To be built in Task 6's fix round.
14. Task 6, opening a club by keyboard leaves focus at the top of the page, as every other club link on the Overview already does — the card's focus rule covers its own controls, and this is older behaviour shared by the whole page — if wrong, it is one fix for all club links, outside this work.
15. Task 7, "League games complete" also shows while a play-off is being played or waiting for its result, not only while one is to come — "Season complete" would contradict the card, which the design forbids — no cost.
16. Task 7, the new "Next up" rule applies only when the page has the card — without a card there is nothing to agree with, and those pages stay exactly as they are — if wrong, one condition goes.
17. Task 8, the lead writes `decisions.md` after the final review, not the builder — CLAUDE.md has it saved when the build finishes, and the final review can still add rulings and minors — no cost.
18. Final review, one fix wave of eleven: its eight small wording and test fixes, plus its Minor 1 (no "Under way" on a finished season), 2 (the plan's out-of-date status line) and 3 (ADR-0027 says who hears of a fault) — each is a line or two, and Minor 1 would leave a visible contradiction for good on a rare season — if wrong, a small commit to undo. Its Minor 4 (Lithuanian single-day dates) is left, as the site is in English.
19. Final review, the eleven behaviours it set aside stay as they are — (1) the league table's "Next" and the Team tab's "Coming up" can name a postponed or never-settled game: older behaviour, and criterion 19 keeps the tables unchanged; (2) "Next up" can name a past game when none is left to come: as today; (3) a game the supplier leaves "in play" for weeks keeps saying "In play at the last update": true to the data; (4) the race slider can say "Matchweek 12" while the first tile says 7, when a game was played early: the design ties the tile to the card; (5) a whole-season stop, as in March 2020, would read as finished: too rare; (6) a next season published with one club missing altogether could name that club as gone down: no sign of it in 102 real seasons, and the by-hand check after each summer would show it; (7) a fault in a visitor's browser isn't sent to the owner: the plan asks for the console only; (8) an iPhone may open its picker or zoom when "See…" moves focus: needs a real phone; (9) the once-only release steps stay in deployment.md: the plan asks for it; (10) the names of real play-off rounds are first met on the first refresh: the design accepts it, and step 5 of the release looks; (11) update time on the Pi, Firefox, Safari and screen readers: not checkable here — if wrong on any, each is a small change of its own later.
20. Final review, the approved design keeps its words, though the build now differs in three places: no "End" on the last arrow, no years over New Year, and no "Under way" on a finished season — the owner approved that text, so the differences are listed here rather than edited in — if wrong, three clauses are added to the design.

## Known limits and notes for the release

- Task 3: for the deployment plan (platform-engineer at /release-check): two project folders sharing one dbt cache failed to publish until `dbt/target/partial_parse.msgpack` was deleted. One folder updated in place, as on the Pi, published every time (release, revert, merge again, twice). If a publish fails after going back and forward, delete that file first.
- Task 7: known limit, for the owner: "Season complete" can show while a play-off is still to be settled if the supplier hasn't listed that game yet (the days after the last league game, or between the semi-finals and an unlisted final). The data gives nothing better; the design's words ("while play-off games are still to come") are met.

## Deferred minors

Small points the reviews found. The final review of the whole change went through them: each line ends with what was done, or why it was left. File and line numbers are as they were when the point was made.

- Task 1: minor (deferred): test_crests.py `test_the_first_home_name_wins_over_an_earlier_away_name` no longer tells the old rule from the new; nothing tests that the badge's colour follows the first home name — **Fixed since.**
- Task 1: minor (deferred): views.py `_team_code` fallback for a club without a dim_team row has no test — Left: A badge is drawn only for clubs that have a row
- Task 2: minor (deferred): int_fixture_timing.sql:71 could say in a comment that the rule relies on the "No missing date" gate — Left: The ruling records it
- Task 2: minor (deferred): int_seasons unit test, season (40, 2031) is unfinished only because nothing was played; make game 18 played so that "no game to come" is proved — Left: The story's two seasons in play prove "a game to come means not finished"
- Task 2: minor (deferred): no test for four choices in the page rule: lower round on a tie; soonest of several rearranged games; fallback to rearranged results; two clubs meeting three times (the last is covered by Task 3's awkward season) — Left: Rare ties, sensible either way
- Task 2: minor (deferred): season_notes seed has no uniqueness test on league and season; a second note would double that season's row — Left: It warns, the page takes one row, and the guide says one note
- Task 2: minor (deferred): marts/unit_tests.yml leagues 6 and 7 are described as finished but mocked is_finished false — Left: The model only passes the value through
- Task 3: minor (deferred, reviewer says fix before the docs are published): marts/schema.yml:814 "an odd number of clubs" reads as 1, 3 or 5; say "if the number of clubs going up or down looks wrong, that line is left out" — **Fixed since.**
- Task 3: minor (deferred): marts/schema.yml:839 `direction` described only as "up or down"; use the fuller wording of int_team_moves — **Fixed since.**
- Task 3: minor (deferred): no test for a line of nobody, nor for a wrong "up" count end to end (both work: reviewer ran them) — Left: Checked by hand, and only a warning
- Task 3: minor (deferred): the 1-to-4 limit is written in fct_team_moves.sql:15 and warn_odd_team_moves.sql:16; point each to the other — Left: Each file already names the other in its first lines
- Task 4: minor (deferred): test_serving_payload.py:400 pin and ADR-0013 still say 10,065 bytes; the payload is now 10,163. Re-measure and set the pin (the 11,176 limit stays) — **Fixed since.**
- Task 4: minor (deferred): no test reads `note` with a real value; assert it on card(40, 2025) — **Fixed since.**
- Task 4: minor (deferred): season_payload's one-line docstring doesn't mention the card — Left: The module's docstring covers it in full
- Task 5: minor (deferred): dateRange puts the English word "to" inside the visitor's own date format ("26 to 27 déc." in French); the plan asks for this. Check how the page's other dates choose their language before changing it — Left: The site is in English
- Task 5: minor (deferred): no test for "Rearranged, postponed", for an unfixed time past its kick-off, or for a suspended game keeping the page's tag — Left: "Rearranged, postponed" can't come from the data; the other two are ruled
- Task 6: minor (deferred): season.css:1337 the clubs under the games ("Went up", "Also coming up") are 28 px high on a phone; 44 is asked only of controls that turn the page and of clubs in the list — Left: Above the 24 px accessibility minimum; 44 was asked only of other controls
- Task 6: minor (deferred): season.css:1349 on a phone "Back to…" sits 22 px (390) or 44 px (320) away from "See…", as the date line above wraps differently; measure again after the New Year change — Left: Measured again after the New Year change: 22 px at both widths, see below.
- Task 6: minor (deferred): the space kept while loading is one line per game, so on a phone the play-offs page grows from 387 to 662 px when drawn; a second kept line for rows with labels would remove most of it. The league table above it, empty while loading, is the larger and older cause of the page moving — Left: Measured shift is 0; the older table above is the larger cause
- Task 6: minor (deferred): test_fixtures_card.py:346 checks only the arrows' height, not the drop-down's or the link's — **Fixed since.**
- Task 6: minor (deferred): test_fixtures_card.py:382 doesn't end with assertNoBrowserErrors() — Left: Its neighbours check the same season
- Task 6: minor (deferred, older than this work): picking a league and then a season quickly sends two requests, and the first answer can arrive last and win (controls.js, loadSeason) — Left: Older; separate fix
- Task 6: minor (deferred): after the New Year change "Back to matchweek 8" sits 22 px above where "See matchweek 7's results" was, at 390 and 320 (the date line wraps on one page and not the other). The design says "in the same place". A fix that keeps the sketch: keep room for two lines of dates on a phone — Left: Tell the owner: the design says "in the same place", and that isn't so over New Year on a phone
- Task 6: minor (deferred): at 390 px the drop-down still loses its last letters over New Year ("31 Dec to 1 J…"); the full dates are in the line below — Left: Full dates are just below
- Task 6: minor (deferred): in Japanese and Korean the New Year range uses the English "to"; same item as Task 5's — Left: The site is in English.
- Task 7: minor (deferred, older than this work): at 1280 px a long club name ("Brighton & Hove Albion") runs past the edge of the "Top of the table" tile — Left: Older
- Task 7: minor (deferred): no browser test of a suspended game in a season without a card (the one intended change for those leagues); only the server's count is tested — Left: Server side tested; same function as with a card
- Task 7: minor (deferred): on a finished season the first tile's link is named only "Full time", which doesn't say where it goes; needs wording the design doesn't have — Left: Its list item gives the context; new wording needs the owner
- Task 8: minor (deferred): on a phone set to US English, kick-off times wrap onto two lines at 390 px ("03:00 / PM"); British English is fine — Left: Readable, and rare here
- Task 8: minor (deferred): docs/pipeline.md "A line with an odd number of clubs on it" reads as 1, 3 or 5, as in marts/schema.yml (Task 3); say "if the number of clubs looks wrong" — **Fixed since.**
- Task 8: minor (deferred): docs/pipeline.md:410 "press Refresh pipeline" after merging a list change should say to wait until the page's Version code shows the merge — **Fixed since.**
- Task 8: minor (deferred): docs/pipeline.md:430 "Both leagues must be on the site": say that otherwise the lower league loses its "Went down" line too — Left: The instruction is right; only its reason is missing
- Task 8: minor (deferred): seed_demo_football.py:44 docstring has one line much longer than the rest — Left: Looks only
- Task 8: minor (deferred): "an odd line" is also in ADR-0027:13, intermediate/schema.yml:135 and fct_team_moves.sql:1, unexplained in the second — **Partly: fixed in `intermediate/schema.yml`; the other two explain themselves.**
- Final review: minor (deferred): fixtures_model.js:325 in Lithuanian a page played on one day reads "12 to 26" instead of "12-26" — Left: the site is in English.
