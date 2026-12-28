# Correct table and shared ratings: decisions made during the build

**The build finished on 28 December 2026.** It followed [the approved plan](../../superpowers/plans/2026-12-27-table-and-ratings.md) from 27 December 2026, on the branch `claude/kind-bohr-iinfi2`. This file holds every decision Claude made on the owner's behalf, and every small point left for later. Both lists are word for word from the build's log.

## For the owner, before the release

1. **The nine lines: answered.** On 28 December 2026 the owner said yes to having read them, with their sources, and to the site saying them in public. They are the lines in [`deductions.md`](deductions.md) that say "match-fixing case", "false accounting" and the like about a named club. Napoli's penalty in 2012/13 was overturned on appeal, and since 28 December 2026 the page says so, in the owner's words.
2. **France 2019/20: answered.** The page colours 18th place "Relegation play-off", the rule of that season, but the play-off was called off and Nîmes stayed up. On 28 December 2026 the owner had a sentence added to that season's note that says so.
3. **The supplier's tables: answered.** On 27 December 2026 the owner looked at the supplier's test page. Its standings give Wigan 47 points in league 40, season 2019, so they include deductions, and Task 11 is built.
4. **Sources.** Nobody could open the articles from here. Every deduction rests on what web searches said about a named page, and most published final tables are Wikipedia's.
5. **The chances move more than the design said: accepted by the owner** on 28 December 2026. The design said they "may shift a little". West Ham's chance of going straight up goes from 9.5% to 17.2%, and Burnley's of going down from 46.9% to 38.8%. [`ratings.md`](ratings.md) has the biggest change of each kind. Most clubs hardly move.
6. **The nightly update is about 4.8% slower,** measured on this computer, against a limit of 5%. The Pi took 82.5 seconds on 27 December, so it may take about 86. The limit there is 90. Read the real time after the first update.
7. **The project map now calls browser testing "Good",** up from "Fair". That was a builder's judgement: change it back if you disagree.
8. **The pull request takes its release steps from** [the deployment plan](deployment-plan.md), and links to it by commit, as going back takes the plan out of the project. The build plan's own copy is older.

## Rulings I made

Each says what was decided, why, and what it costs if it was wrong. In the order they were made. "The lead" is the Claude session that runs the build.

1. Task 2 may set a test's or guide's table count to 16 where a test needs it; Task 3 makes it 17 everywhere — the plan changes the wording only in Task 3 — nothing if wrong, Task 3 greps for it.
2. Task 1's PLACES test may read the real list — it is a check of the list's own rows (criterion 7), and a new row for a later season doesn't change it — if wrong, one more test to edit when places change.
3. Ligue 1 2019/20 keeps "18 Relegation play-off" as in the approved table, although that play-off was called off when the season stopped — the colours show the rule the season was played under, and changing the table would change criterion 7, which is the owner's — if wrong, one season's 18th place (Nîmes, who stayed up) has a label for a game that never took place. Tell the owner: adding a sentence to that season's note would fix it.
4. two Minors (line 5's claim; quotes that don't give the reason) are fixed in the same round — they are the same gap, the evidence file must be true to its evidence — nothing if wrong.
5. Wigan stay on 39 points in 2022/23, as in the approved design and the league's own table — the place, 24th, is the same either way — if wrong, one ruling line comes out and FINISHED is edited. Correction, made later: "the league's page" is Wikipedia's page for that league season, not the football league's own site; the club's own copy of the league's statement also gives 39. The ruling stands.
6. test_no_champion_when_spain_would_settle_it_another_way gets a made-up notes list, although the plan's code has none — the design's rule "a new line in a list never needs a test changed" binds over the plan's example — nothing if wrong.
7. Task 3's Minor 1 (the wrong-club warning lost the case of a wrong number with a blank name) goes in the same round — it came from the lead's own instruction to drop a join that did do something — nothing if wrong.
8. the ties notes' source (a CBS Sports page about how each league separates level clubs) is accepted, though the design doesn't list it — it says what the note says — if wrong, one address changes.
9. each builder's commits carry the attribution its own session gives (it names the model that did the work); the working rules now say so — nothing if wrong.
10. the golden test may go on reading the real table_places and league_above lists — a new line there is for a later season or another league, so it doesn't change the pinned 2025/26 page; changing 2025/26's own places is a change to the page, which the pin should show — if wrong, two more made-up lists in one test.
11. on phones two style changes show before the first update (three results under Form up to 380 pixels, a slightly wider table) — both are plain CSS, and at 320 pixels today's page shows no club codes at all, so it is better at once — if wrong, a few lines of CSS. The deployment plan and the stakeholder summary must mention it.
12. "Final table" shows in the Overall view only; the other views of a finished season show just their own words ("Home games only", "If every game had ended at half time") — standings from half-time scores aren't the final table, and people may read them as official; it follows the design's intent — if wrong, one condition in table.js. (The ux-expert was asked.)
13. a row's spoken name has commas: "Cardiff, points taken off, see the note under the table, relegated"; "Leeds, champion, promoted" — the marks ran together in one breath — if wrong, two strings and their tests. Not heard in a real screen reader yet. (The ux-expert was asked.)
14. the scripts' limit goes from 95 to 100 KB once, the first time a task needs it, with the reason in ADR-0022; Task 12 brings it down to what the finished build needs — the owner allowed up to 100 — nothing if wrong, it is a test's number.
15. a range with an end below zero reads "−8 to −2"; others keep the dash, "30–40" — "−8–−2" is hard to read, and a screen reader may garble it — if wrong, one small function. (The ux-expert was asked.)
16. on seasons where a club goes below zero, the race also draws and labels its bottom line ("−10") — so that people can read how far below zero a club went — if wrong, one line in race.js. (The ux-expert was asked.)
17. the space that the browser puts before each comma in a row's spoken name ("Cardiff , relegated") stays — screen readers pause at a comma and don't voice the space, and removing it would mean repeating every word in a second label — if wrong, one label in table.js. Worth a listen on a real screen reader.
18. the check of the ratings on every real season (Task 7, Step 5) is done after Tasks 8 to 11, not inside Task 7 — the live site can't be reached from this session until the owner allows it, and nothing in those tasks depends on the result — if it finds a fault in the ratings, Task 7 gets a fix and the tests of Tasks 8 and 9 are run again.
19. a small tinted square, with a thin visible outline, stands before "Championship seasons shown: …", and screen readers skip it — the chart has two shaded bands, blue for those seasons and grey for the season on show, and nothing said which is which — if wrong, one mark and a CSS rule. (The ux-expert was asked.)
20. the line "1500: where Premier League clubs started in …" shows for every club in the two English leagues, not only for those that moved, and their charts always draw the 1500 line — the design says it without an exception, and the words must not explain a line that isn't there — if wrong, one condition in elo.js.
21. the browser's Back and Forward change the club only while the Team tab is hidden, in both directions — the plan said to pick the club first every time, but that would only have moved the wasted request to the other direction — nothing if wrong, both directions are tested.
22. the fixtures card ignores the second click of a double click — after "See the play-offs" the page changes under the pointer, and the second click could open a club nobody chose — if wrong, one line in fixtures.js.
23. a finished season with a result that never came still says "Scores aren't live. This page updates once a night." — those are the design's words for any game waiting for its result — if wrong, one condition in fixtures_model.js.
24. in the comparison command, a season that the supplier has no table for is named as "not compared", but isn't a failure: it doesn't count towards the three in a row, and the command still ends normally — several old seasons in a row could lack one, and stopping there would hide the rest — if wrong, one condition in compare_points.py.
25. the comparison command checks how many requests the key has left after every answer that says so, not only after the first — the nightly update needs them, and another program may be using the same key — nothing if wrong.
26. after the release, one Telegram message "a page of the site failed" during an update isn't a reason to go back; a second one is, or a failed check on the page — the last release's plan found that a single one can be a false alarm — if wrong, one failing page stays up a few minutes longer.
27. the football page must fail to open twice, 5 minutes apart, before going back — a release takes the page away for a minute or two — if wrong, going back starts 5 minutes later.
28. the scripts' limit comes down from 100 to 99 KB — the finished page needs 97.96 — nothing if wrong, it is a test's number.
29. a season counts as over, with "Final table", a C and "Champions", only when no league game is still to be played or in play, or when the next season is loaded — a postponed last game could otherwise show a wrong champion, and the second half keeps old seasons with a result that never came — if wrong, one condition in `int_seasons.sql`.
30. a season with no game played is never over; P and R are promised only if the fixtures card calls the season finished; if the card fails, "Final table" and the C still show — otherwise the first club by name could be champion, or an old season could promise P and R for ever — if wrong, a line in the payload.
31. most tests of the page use fixed copies of the hand-kept lists, and one test file checks the real lists: each line's form, and that every agreed line is still there — so a new line never breaks a test, and a changed one does, with a message — if wrong, a slip in a list could pass.
32. the test that could wait for ever on its own lock is fixed here, though it is older than this branch — it could have stopped the checks on the release or on a way back — nothing if wrong, it is one test's setup.
33. the update's speed passes at 4.8% over three runs, as the plan's limit is 5%; six more runs gave 4.7% — the rule was set before measuring, and the extra time is the new tables, lists and checks, not the ratings — if wrong, the Pi's update comes closer to 90 seconds than we think, which the release steps have the owner read.

## Deferred minors

Small points from the reviews. Those that have been fixed since say so; nobody has fixed the others. The final review of the whole branch read them all, and found that the rest can wait. It asks for 28 to be fixed soon after the release, on its own, because it could write a key to a log.

1. Task 2: two tests were written after the code (reported by the implementer).
2. Task 3: "the last overall table" is written in two SQL files; give it a model if a third reader appears.
3. Task 4: when the card leaves out an odd line of moves (ADR-0027) that line gets no P or R and nothing explains it; the brief and the design say so.
4. Task 4: test_fixtures_card.py still reads the real lists, with the playoffs note for 40/2025 (so since the card); test_table_facts.py's letters use the real places and league_above lists. **Fixed after the final review.**
5. Task 6: in the race's Position view, a deduction from the start of the season isn't announced in the hover box, because that view starts at matchweek 1 (Southampton 2026/27, Sheffield United 2024/25). The Points view says it.
6. Task 6: `PointsTests.send` in e2e/test_table.py doesn't say why it loads another season first.
7. Task 7: in tests/test_lists.py a column missing from the whole table_places list still gives a bare KeyError, and then the other lists' checks crash too; the notes, deductions and ladder lists give a clear message. Fixed in Task 12.
8. Task 7: the public description of fct_elo_ratings says "a club new to both starts at 1275" without "after the first season", when Premier League clubs start at 1500. Fixed in Task 12.
9. Task 7: the ladder check also says "above itself" about a sound line that only leads into a loop. Fixed in Task 12.
10. Task 8: if the nightly update keeps publishing during a read, the club address can answer "This team has no ratings in two leagues that share a scale" for a club that has a line. Very rare, logged, never saved.
11. Task 8: after a passing fault, a browser that already holds `shared: null` can keep it until the next publish, a league save or a deploy. `table_facts` and the fixtures card behave the same way.
12. Task 8: a third league on one rating scale counts as a fault, because the page has words for two. Task 12 says so where the guide describes the list.
13. Task 9: going Back to another club could ask for the line of the club left behind first. Fixed in Task 10.
14. From before this work: head to head can ask about a club against itself after the season or league changes, because `start.js` doesn't reset `state.h2hOpponent`.
15. From before this work: the Team tab says "Loading ratings…" for ever if the league's own ratings can't be loaded.
16. From before this work: in the other five leagues, a club's rating chart can lack its 1500 line when the range is wide.
17. From before this work: the ratings list on a phone cuts club names to a few letters at 390 and 360 pixels, and shows none at 320.
18. Task 10: the "Went up" and "Went down" links have no keyboard test of their own. They use the same code as the links that have one.
19. From before this work: at 1280 pixels the top tile lets a long name ("Brighton & Hove Albion") run out of its box.
20. From before this work: a link reached by keyboard can sit behind the header that stays at the top of the screen.
21. From before this work: at 360 pixels the comma after a club's name in "Also coming up" can start the next line.
22. From before this work: the browser's Forward button to the Team tab leaves the keyboard on something hidden. The design covers opening a club and Back.
23. When the fixtures card is missing, the top tile says "Live now" above "Scores update once a night". "Live now" is from before this work.
24. From before this work: Back after a change of season restores the old address, but not the old season. Read in the code, not tried.
25. Task 11: the comparison command has never read a real answer from the supplier. Its shape comes from the supplier's documentation. The guide says to start with `--league 40 --season 2019`: one request, and Wigan shouldn't be listed.
26. Task 11: if the supplier words a used-up daily allowance without "rate", the command stops after three failures instead of at once. The check is shared with the nightly download, so it stays as it is.
27. Task 11: with a missing or badly typed key, the command still says how many requests it will make, then reports three failures, although nothing was sent. The reason is on each line.
28. From before this work: the nightly download writes the supplier's key to its log if the key has a stray space or line end and `LOG_LEVEL=DEBUG` is set. Both are unusual. The new command refuses such a key instead.
29. An old season whose result never came says "Final table" and names its champion, but still shows "Next up", how many games were played and "simulations of the 1 games left" (final review).
30. If the new season is loaded while a game that decides the title is still to be played, the C can be early. The guide now says to check first (final review).
31. The last two season labels under the rating chart overlap by 1 to 3 pixels, and at 360 pixels wide the row of table views touches the card's edge. Both are already in the live version (the real-season check).
32. From before this work: with a wide font on a phone 320 pixels wide, the last table view, "Half time", is almost wholly off the screen, so it can't be tapped. The row of views should wrap or scroll. The UX expert asks for this soon after the release.
