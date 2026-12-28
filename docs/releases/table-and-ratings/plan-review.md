# Plan review: a correct league table, and shared ratings

27 December 2026. The solution architect, QA engineer, security reviewer and platform engineer each reviewed the [plan](../../superpowers/plans/2026-12-27-table-and-ratings.md) as it stood at commit `ea65eb7`, without seeing each other's reports. The plan was then revised.

| Reviewer           | Verdict              | After the revision |
| ------------------ | -------------------- | ------------------ |
| Solution architect | Pass with conditions | Not asked again    |
| QA engineer        | Pass with conditions | Not asked again    |
| Security reviewer  | Pass with conditions | Not asked again    |
| Platform engineer  | Pass with conditions | Not asked again    |

Only a reviewer who blocks the plan sees it again, and nobody did. QA said that it would call its findings 1 to 9 a block if they weren't added. All nine are in.

**Nothing in the approved design changed,** apart from two source links. The old addresses contained people's names. In one place the plan had departed from the design, and it now follows it: a club that is new to both English leagues starts at 1275, also when it joins the Premier League.

## What happened to each finding

"Added" means the plan now covers it.

| Finding                                                                                  | Result                                                                                                               |
| ---------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------- |
| Architect 1: promoted clubs start at the wrong rating                                    | Corrected in Task 7, with a test. The design's rule stands                                                           |
| Architect 2 and QA 2: the joined rating line doesn't load from a shared link or a reload | Added to Task 9, with a test of four ways to reach the tab                                                           |
| Architect 3: the saved seasons can't be compared with the live ratings                   | Corrected in Task 7: the same files are built with the live version and with the new one                             |
| Architect 4, QA 5 and platform 2: the date check refuses correct lines                   | Corrected in Task 2. See "Where they disagreed"                                                                      |
| Architect 5, QA 1a and platform 7: a test expects the wrong place for Wigan              | Corrected in Task 2                                                                                                  |
| Architect 6: a fault in the new facts could empty the page                               | Added to Task 5: the facts are checked once, before anything draws, with a test that sends nonsense                  |
| Architect 7 and QA 1b: past seasons would lose "Champions" until the update              | Added to Task 6, with a test                                                                                         |
| Architect 8: the structure checks need written exceptions                                | Added to Tasks 2 and 7                                                                                               |
| Architect, small points                                                                  | All added, to Tasks 2, 3, 8 and 11                                                                                   |
| QA 3: the "below zero" test accepts a wrong answer                                       | Corrected in Task 6                                                                                                  |
| QA 4: the missing-deduction warning isn't properly tested                                | Added to Task 3: a season that adds up must not warn, and a league with none above it must                           |
| QA 6: the Back button test can't pass as written                                         | Corrected in Task 10, which also covers the Team tab's own lists                                                     |
| QA 7: a mistyped league number does nothing                                              | Added to Task 2: it fails the checks                                                                                 |
| QA 8: a ruling on a matchweek's last day                                                 | Added to Task 2                                                                                                      |
| QA 9: nothing guards the numbers later                                                   | Added to Task 2, for finished seasons only. See "Where they disagreed"                                               |
| QA 10: small gaps                                                                        | All added, to Tasks 1, 2, 5 and 6                                                                                    |
| Platform 1: the plan's own tests would block a new deduction                             | Corrected: tests of a rule use a made-up list. Task 2 proves it by adding two lines and changing nothing else        |
| Platform 3 and 9: the release steps                                                      | Rewritten, with the below-zero seasons among the things to look at                                                   |
| Platform 4: the speed test is too noisy                                                  | Added to Tasks 3, 7 and 12: nothing else running, every time written down, and the seconds of the new parts recorded |
| Platform 5, security 2 and architect: the comparison could use up the paid key           | Added to Task 11: one try for each season, the pipeline's lock, and three reasons to stop                            |
| Platform 6: a database record that can't be made                                         | Corrected: the column is there from Task 3, so the release has two records, not three                                |
| Platform 8: checks that are never seen to fail                                           | Added to Tasks 1 and 3                                                                                               |
| Security 1: people's names beside "match-fixing case"                                    | Added to Task 2 and to the plan's rules. Two links in the design were replaced                                       |
| Security 3: the paid key could slip out                                                  | Added to Task 11: the owner sends only the points, and a failed request is part of the key test                      |
| Security 4: the "Sources" link can break unseen                                          | Added to Task 5                                                                                                      |
| Security 5: a looser check on a deduction's source                                       | Added to Task 2                                                                                                      |
| Security, "Needs a human": a ninth line for the owner to read                            | Added to Task 2: Southampton's                                                                                       |

## Where they disagreed

**1. Should the project's checks guard the numbers of old seasons?** QA wants every club's total pinned, so that a slip such as 10 becoming 1 is caught. The platform engineer wants a new or corrected line to need one change only, because the owner releases alone.

- **In the plan, approved by the owner:** the totals of finished seasons are pinned. A new line, a line for this season, and a change of words need one change. A change to a finished season's points needs the same change in a second file, and the failing check says which.
- **The other choice:** pin nothing. A correction is then always one change, but a slip in an old season would go live unseen.

**2. Which dates should the list accept?** All three found that Sheffield United's ruling, made in April before its season, would be refused. The architect would accept any date from 1 January. QA would date every "from the start" line 1 July. The plan does what QA says, because the column says when the points come off, not when somebody decided it. The League of Ireland has its own dates, as QA and the platform engineer ask.

**3. Can the real ratings be checked against the live site?** QA called that check good, by reading. The architect ran it and found that it can't pass, because most of the saved seasons lack their play-off games. The plan follows the architect.

## Rejected

- **QA: reword criteria 5, 12 and 18 in the design.** The design is approved, so it keeps its words. The plan's list of criteria now says what each of the three means, as QA suggested, and the tests follow that.
- **Security and platform: keep the comparison's retries, with a limit.** One try for each season is simpler, and can't go over the number of requests it announces.

## For the owner

- **The page's scripts** have about 4 KB left under their limit of 95 KB, and the plan could need more. The architect suggests deciding now what happens then.
- **The nightly update** may go over 90 seconds on the Pi, even if the test before release passes. That does no harm at night, and speeding it up would come next.
- **The words about clubs.** The security reviewer suggests that someone qualified reads "match-fixing case", "false accounting" and "inflated transfer values", if that can be arranged.
- **The supplier's terms.** Check that about 110 extra requests are allowed, and whether going over the allowance costs money.

## The owner's decisions

27 December 2026. The owner approved the plan and said yes to both questions:

1. **The limit on the page's scripts** may go from 95 KB to at most 100, if the build needs it.
2. **Finished seasons' points are pinned,** as in "Where they disagreed", point 1.

## What nobody could check

- The finished screens, because nothing is built: layout, script size and the browser tests.
- The deductions, dates and places against their sources, and against published tables.
- The Pi: its real update time, and an undo there.
- Whether the supplier's own tables include deductions.
- Real phones, screen readers, Safari and Firefox.

## The reports, word for word

The verdicts and findings are complete. Only the size of the headings is changed, and working notes to the lead are left out. Line numbers are those of the plan before its revision.

### Solution architect

VERDICT: PASS WITH CONDITIONS

The plan is sound and fits how the project already works. I built rough versions of the data tasks (1, 2, 3 and 7) in a private copy. Going from the live version to the new one, back, and forward again on one data file worked every time. Fix findings 1 to 5 in the plan before building. Each is a line or two, and none changes what was approved, unless you prefer the plan's rule in finding 1.

##### FINDINGS, worst first

**1. Task 7 gives newly promoted Premier League clubs a different starting rating from the approved design.**

- **Where:** Task 7, "The rule" (plan line 599), and its test (lines 612 to 619).
- **What is wrong:** the design says a club that was in neither league the season before starts at 1275. The plan starts it at 1500 if it joins the Premier League. The plan's test has such a club (club 3, in 2011) but never checks its rating. I ran the test's checks: all pass while the design's rule is broken.
- **For users:** it affects Norwich, QPR and Swansea, promoted in 2011. On the saved real seasons, their ratings at the end of 2011/12 come out 85 to 95 points higher than the design's rule gives. The gap fades to under 1 point today.
- **Smallest fix:** write the design's rule into Task 7: 1500 only in the first season of all, and 1275 for any later club new to both leagues. Add `assert opening(result, TOP, 3, 2011) == 1275`. If you prefer 1500, change the design instead.
- **Checked by:** running it.

**2. Task 9 could leave the joined rating line unloaded when the Team tab is opened from a link.**

- **Where:** Task 9, "Consumes: … the `team:shown` event" (line 689) and its test table.
- **What is wrong:** the page sends that event only when somebody switches to the tab or uses Back or Forward (`/home/user/beara_bones/beara_bones/data/static/data/js/season/tabs.js`, lines 19 to 33). It isn't sent when the page opens on the Team tab, or when the league or season changes while that tab is showing. No planned test covers either case.
- **For users:** somebody who reloads Leeds' page, or opens a shared link to it, could see "Championship seasons are loading" for ever.
- **Smallest fix:** say that the line loads whenever the Team tab is showing and the club or season changes, not only on the event. Add two tests: open `/data?league=39&season=2025&view=team&team=11` directly, and change the season with the Team tab open.
- **Checked by:** reading.

**3. The check that the other five leagues' ratings don't change can't pass with the saved data.**

- **Where:** "Real seasons" (line 48) and Task 7, Step 5 (line 637).
- **What is wrong:** the plan says play-off games are in each saved answer. They are missing from 66 of the 109 saved seasons, which were saved before the fixtures card went live. Ratings count play-off games. Today's unchanged rating code, run on the saved files, already differs from the live site:

| League              | Clubs whose line differs | Largest gap in the latest rating |
| ------------------- | ------------------------ | -------------------------------- |
| Ligue 1             | 28 of 38                 | 17 points                        |
| Serie A             | 24 of 41                 | 16 points                        |
| League of Ireland   | 14 of 15                 | 58 points                        |
| Bundesliga, La Liga | none                     | 0                                |

- **For users:** nothing directly. But this is the only proof of criterion 14 on real data. A check that fails for the wrong reason either stalls the build or gets waved through.
- **Smallest fix:** build the same saved seasons with the live version and with the new one, and compare those two. Use the same method for "the biggest change". No new downloads are needed.
- **Checked by:** running it.

**4. The date check would refuse correct points deductions.**

- **Where:** Task 2, line 263 (a date must fall between 1 June of the season's year and 31 August of the next), against line 266 (use the ruling's own date).
- **What is wrong:**
  - Sheffield United's ruling for 2024/25 is dated 11 April 2024 in the design's own source, so it would be refused. Southampton's probably would be too, because the case began in May 2026.
  - The League of Ireland plays by calendar year. A ruling between January and May of its current season would always be refused.
- **For users:** you would add a correct line, as the guide says, and the project's checks would block it. The table would stay wrong until somebody changed the check.
- **Smallest fix:** allow dates from 1 January of the season's year. Add Sheffield United's date and an Irish spring date as good examples in the test.
- **Checked by:** reading.

**5. One planned test expects the wrong answer.**

- **Where:** Task 2, `test_a_deduction_changes_the_order` (line 216).
- **What is wrong:** it expects Wigan to be 3rd after the deduction. The made-up season gives 2nd: Wigan has 18 points and +20 goal difference, and the next club has 18 and +4. The test's own comment agrees with 2nd.
- **For users:** nothing, unless a builder bends the table's rules to make the test pass.
- **Smallest fix:** `{9: 1, 10: 2}`.
- **Checked by:** running it. The other expected values I tried in Tasks 2, 3 and 7 were right.

**6. Nothing protects the page if the new table facts are faulty in the browser.**

- **Where:** the plan's own rule (line 17) says a fault hides that part, never the page. Tasks 5 and 6 have no step or test for it.
- **What is wrong:** only the fixtures card has such a guard today (`/home/user/beara_bones/beara_bones/data/static/data/js/season/start.js`). The new code runs inside the table, race, projection, Team tab and tiles, so an error there stops everything drawn after it.
- **For users:** an empty page below the league table, which is one of the plan's own signs to undo the release.
- **Smallest fix:** check `table_facts` once, before anything draws. If it is malformed, report it with `console.error` and treat it as null. Add one browser test that sends nonsense.
- **Checked by:** reading.

**7. "Champions" could turn into "Top of the table" on every past season.**

- **Where:** Task 6, `test_a_tie_at_the_top_names_no_champion` (line 569).
- **What is wrong:** the rule is "a finished season with no C". Before the first update after release, or when the facts are missing, no season has a C.
- **For users:** the tile would stop naming past champions until the update runs.
- **Smallest fix:** add "when `table_facts` is null, the tile stays as today", with a test.
- **Checked by:** reading.

**8. The project's structure checks will fail unless three exceptions are written.**

- **Where:** Tasks 2 and 7. Neither lists `/home/user/beara_bones/dbt_checks/seeds/dbt_project_evaluator_exceptions.csv`.
- **What is wrong:** my rough build broke two rules. `int_elo_ratings` now feeds three tables, which follows from the plan's own design. `fct_points_deductions` causes two "rejoining" findings, though another layout might avoid those.
- **For users:** nothing. It would block the merge, because GitHub runs these checks.
- **Smallest fix:** add that file to both tasks, one line and a reason for each exception.
- **Checked by:** running it.

**Small points for the lead**

- **Task 7:** the shared-scale marker is empty for a season that hasn't kicked off (ran it). Task 8 must look across all of a league's seasons, or the joined line vanishes each summer.
- **Tasks 2 and 3:** criteria 8 and 9 promise a warning in Dagster, but the planned tests only look at dbt. Add both warnings to `test_the_cards_warnings_show_on_a_table` in `/home/user/beara_bones/beara_bones/orchestration/tests/test_assets.py`.
- **Task 2:** four existing table tests in `/home/user/beara_bones/data_modelling/models/marts/unit_tests.yml` need the new table as an input. The file isn't on the task's list.
- **Task 11:** if the supplier's daily limit runs out, the command would retry up to five times for each of 110 seasons. Stop after three failures in a row.

**A decision that may come up:** the page's scripts have 4.2 KB left, which is room for about 12,000 characters. The plan could need more. It measures after Tasks 6, 9 and 10, so the answer may come only at the end. It would help to choose now: raise the limit, or name which part 3 items to drop.

##### The other questions I was asked to check

- **Criteria:** every one has a task. The weak spots are 8 and 9 (Dagster), 14 (finding 3) and 18 (finding 7).
- **One way of doing things:** yes. It reuses the hand-kept lists, the all-at-once publish, the "what did the latest update bring" test and the read models.
- **A simpler approach:** I didn't find one that meets the same criteria. Two small tables and one small address on the site is about the minimum.
- **Outside services:** only Task 11 calls one. If the joined line is slow or fails, today's chart stays.
- **Ten times the data or visitors:** no concern. The new address reads two leagues' ratings and saves the answer.
- **Building and undoing each task alone:** yes, in the order given. Part 2 can be dropped without touching part 1.

##### CHECKED

- **Read:** the plan, the design, the project map, both rule files, the trio review, and the code behind the table, places, moves, ratings, publishing, page data, page scripts, diagram and Dagster.
- **Ran, in a private copy with a rough version of Tasks 1, 2, 3 and 7:**
  - The planned deduction examples: Everton, Napoli, Atalanta, Wigan, Southampton and Marseille.
  - The champions, the unexplained-relegation warning and its silence when there is a table note. The wrong-club warning did fire for clubs missing from a season, but I didn't try the plan's two examples.
  - Leeds' and Leicester's opening ratings after a move.
  - Replacing a list kept in an old shape.
  - Old, new, old, new on one data file: 15, 17, 15 and 17 tables built, with no failure. This was the build step only.
  - The existing data tests: 49 passed. The 3 that failed do so because the number of tables and the inputs changed, as expected.
- **Ran on the saved real seasons:** with the main deductions taken off, all six Championship seasons end with the right bottom three.
- **Measured:** the public diagram is 1,094 pixels wide in my version, inside the 1,150 limit. Without the plan's fix it is 1,307, as the plan says. The table facts add about 145 bytes to a season's data.

##### NOT CHECKED

- **The deductions, dates and French and Irish places against their sources.** I took the design's word.
- **The page itself.** Nothing for the screen is built, so I couldn't judge layout, script size or the browser tests.
- **The copy into the site's database, and the update's speed.** I tried only the build step before it.
- **How far the projected chances move** with the new ratings.
- **Whether the supplier's own tables include deductions.** I didn't contact the supplier or the live site.

### QA engineer

#### Report: QA reviewer, plan review

**VERDICT: PASS WITH CONDITIONS**

The plan is sound and its main claims hold. I built a rough version of Tasks 1 to 3 and the ratings rule in a private copy, and ran it on the 110 saved real seasons:

- All six wrong Championship seasons came out with the right bottom three.
- Every finished season had one champion, and neither new warning fired.
- With the deductions removed, the relegation warning named exactly those six seasons. With the table notes removed, it named exactly La Liga 2014/15 and 2025/26. Both are what the plan expects.

The planned tests are the weak part. One can't pass, one probably can't, and three would pass on a broken feature. One list check would refuse correct lines. **Findings 1 to 9 must go into the plan before anyone builds.** All are small edits. Without them, criteria 1, 3, 5, 8, 9, 12, 16 and 18 would not be properly proved, and I would call that a BLOCK.

"Ran" means I tried it in my copy. "Read" means it comes from the plan and the code. Line numbers are the plan's unless a file is named.

##### CRITERIA

| #      | Criterion                                 | Result                       | Proof today                                                                                                     | How a non-engineer can check it                                                        |
| ------ | ----------------------------------------- | ---------------------------- | --------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------- |
| 1      | Deductions give the published final table | Condition (finding 9)        | Ran the design's list: every club found by number and name. I did not compare the results with published tables | Open any season's final table online and compare points and place with `deductions.md` |
| 2      | Six Championship bottom threes            | Good                         | Ran: all six match                                                                                              | Open Championship 2019/20: Charlton, Wigan and Hull at the bottom                      |
| 3      | Points come off from the date             | Condition (finding 8)        | Ran the plan's test: passes                                                                                     | Move the slider on Premier League 2023/24 and watch Everton                            |
| 4      | Asterisk in Overall only, words elsewhere | Small gap (finding 10)       | Read                                                                                                            | Press Home: no asterisk                                                                |
| 5      | Clubs below zero                          | Condition (finding 3)        | Ran: the planned test accepts a wrong answer                                                                    | Championship 2025/26, slider to when Sheffield Wednesday were on −10                   |
| 6      | C, P and R                                | Small gap (finding 10)       | Ran the data half on real seasons                                                                               | Championship 2024/25: Leeds show C and P                                               |
| 7      | Coloured places by season                 | Good                         | Ran the plan's test: passes for the first and last season of each row                                           | Compare the key with the design's table                                                |
| 8      | Warning when a deduction is missing       | Condition (finding 4)        | Ran: right on real data, but the planned test can't tell                                                        | In Dagster, the check is there and quiet                                               |
| 9      | Wrong line warns or fails                 | Condition (findings 5 and 7) | Ran: wrong name and wrong number warn. A wrong league doesn't                                                   | Only through the tests                                                                 |
| 10     | Two notes, each in its own place          | Good                         | Read                                                                                                            | Championship 2025/26 play-offs still show the Southampton note                         |
| 11     | Other seasons unchanged                   | Good                         | Read: the pinned files, plus the check on all seasons                                                           | Compare any German season before and after                                             |
| 12     | Leeds unbroken from either league         | Condition (finding 2)        | Ran: the event it relies on doesn't fire from a shared link                                                     | Open Leeds on the Team tab, then reload the page                                       |
| 13     | A rating carries over                     | Good                         | Ran the plan's two rating tests on a simple version: both pass                                                  | Leeds' line has no jump each summer                                                    |
| 14     | Other leagues' ratings unchanged          | Good                         | Read: checked against the live site's own answers                                                               | Bayern's rating before and after                                                       |
| 15     | Slow or failed line                       | Good                         | Read                                                                                                            | Hard to do by hand                                                                     |
| 16     | Six card changes                          | Condition (finding 6)        | Ran: Alt+Left does nothing in the test browser                                                                  | Open a club with Enter, then press Back                                                |
| 17     | Pace counts real games                    | Good                         | Read                                                                                                            | Shamrock Rovers 2026 shows no pace                                                     |
| 18     | Nothing new before the first update       | Condition (finding 1b)       | Ran: the tile says "Champions" today. Read: the plan would change it                                            | After the merge and before Refresh, a finished season still says "Champions"           |
| 19     | Accessibility and narrow phones           | Good, part by hand           | Ran: the spoken words with an asterisk and R read as the plan says                                              | Look on a real phone                                                                   |
| 20     | Size and speed limits                     | Good                         | Ran part: my version of the diagram is 1,094 pixels wide, limit 1,150. Script size and update speed not checked | The sizes are in the task reports                                                      |
| 21, 22 | Owner's checks after release              | Can be tested as written     | None yet                                                                                                        | As written                                                                             |

**Criteria to reword, because "right" isn't defined:**

- **5:** "The projected range lies between the club's points now and those points plus three for each game left."
- **12:** add "also after a reload, from a shared link, and when the tab is opened before the ratings arrive".
- **18:** add "and a finished season's top tile still says Champions".

##### FINDINGS, worst first

###### 1a. A planned test can't pass on a correct build (ran)

- **Where:** Task 2, line 216. It expects Wigan to be 3rd after the deduction.
- **What happens:** Wigan have 18 points and goal difference +20. The third club has 18 and +4. So Wigan are **2nd**, as the test's own comment implies.
- **Effect:** a builder told to make tests pass could break the table's order to suit it.
- **Fix:** `{9: 1, 10: 2}`. With that, it passes.

###### 1b. Every finished season would lose its "Champions" tile until the update (read; today's tile seen by running)

- **Where:** Task 6, line 569: "On a finished season with no C, the tile says 'Top of the table'".
- **What happens:** before the first update after the release, and after an undo and second release, no season has a C. So every finished season would change from "Champions" to "Top of the table".
- **Effect:** it breaks criterion 18, and no planned test would notice.
- **Fix:** when `table_facts` is null, the tile stays as today. Add that case to the test.

###### 2. The unbroken line may never load from a shared link or a reload (ran)

- **Where:** Task 9, lines 689 and 709. The page is to ask for the line when the "team:shown" event fires.
- **What happens:** I opened `/data?league=39&season=2025&view=team&team=11` and counted that event: **zero**. It fires only when someone switches tabs (`season/tabs.js:32`). By reading, two more cases are at risk: opening the tab before the ratings have arrived, and changing league or season while on the Team tab.
- **Effect:** someone who shares or reloads Leeds' page sees the old broken line, or "loading" for ever.
- **Fix:** ask for the line whenever the rating chart is drawn while the Team tab is on show. Add a test for the direct link, and one with the ratings held back until after the tab opens.

###### 3. The "below zero" projection test accepts a wrong answer (ran)

- **Where:** Task 6, lines 538 to 555.
- **What happens:** a club on −10 with two games left can finish between −10 and −4. I wrote a wrong fix that shows **0 to 6**. The planned test passed it, because it allows anything up to 8.
- **Effect:** the page could promise points that a club can't reach. The design names this fault.
- **Fix:** change `highPts <= 8` to `highPts <= -4`. The right fix gives −10 to −4.

###### 4. The missing-deduction warning isn't properly tested (ran)

- **Where:** Task 3, lines 311 to 324.
- **What happens:** my first version of this warning had a fault that made it fire on nearly every finished season. Both planned cases still passed: one expects a warning, and the other is silenced by its note.
- **Effect:** a warning that always fires gets ignored, and a missed deduction stays hidden for months. Step 4's check on real seasons would catch it once, but nothing would catch it later.
- **Fix:** add `assert "warn_unexplained_relegation" not in _warnings(story)`. I tried this line: it fails on the faulty version and passes on the right one. Also add `(140, 2015, True)`, a league with none below it and no note.

###### 5. The list's own check would refuse correct lines (read)

- **Where:** Task 2, line 263 (dates must fall from 1 June of the season's year to 31 August of the next) and line 266 ("from the start" uses the ruling's own date).
- **What happens:**
  - Sheffield United's 2024/25 ruling is dated 11 April 2024 in the design's own source link. That is before 1 June, so the check fails.
  - Southampton's ruling may also be too early. I couldn't confirm its date.
  - The League of Ireland's 2026 season ran from 6 February to 30 October. A ruling between February and May would be refused.
- **Effect:** the owner follows the guide to add an Irish ruling, and the merge is blocked for no visible reason.
- **Fix:** always date "from the start" lines 1 July. For league 357, allow 1 January to 31 December of the season's year. Add a good Irish line to the test.

###### 6. The Back-button test probably can't pass as written (ran)

- **Where:** Task 10, line 756: "Alt+Left returns focus".
- **What happens:** in the test browser on this computer, Alt+Left did nothing and the page stayed on the Team tab. Playwright's `page.go_back()` worked.
- **Fix:** use `page.go_back()`, and try Alt+Left once by hand in a real browser.
- **Also missing:** opening a club from the Team tab's own lists. Today that drops the keyboard's place completely. Add it to the same test.

###### 7. A mistyped league number does nothing, without a word (ran)

- **Where:** Task 2, line 267: the warning "looks only at league-seasons that are loaded".
- **What happens:** I added a line for league 4 instead of 40. The build passed, no warning showed, and no points came off. The planned form check has no such case.
- **Effect:** this is the silent failure that the design set out to prevent (criterion 9).
- **Fix:** the form check also requires a league that appears in `table_places.csv`. Add `{"league": "4"}` to the slips.

###### 8. A ruling on a matchweek's last day isn't tested (ran)

- **Where:** Task 2, lines 163 and 204 to 210. The rule says "on or after its date".
- **What happens:** I changed it to "after". The three planned date and order tests that I ran against it still passed. Four real lines fall on such a day: Everton's 4 back, Sheffield Wednesday's in November 2020 and December 2025, and Juventus's 10 off.
- **Effect:** those four would show a matchweek late.
- **Fix:** start Everton's made-up season on 13 August instead of 12, and expect `{0: 0, 15: 10, 29: 6, 35: 8}`. I ran this: it passes on the right rule and fails on the wrong one.

###### 9. After the release, nothing guards the numbers in the list (read)

- **Where:** Task 2, Step 7 and line 811. The check against published tables is done once, by a script that is thrown away.
- **What happens:** if a later edit turns Everton's 10 into 1, the form is still valid and the club is still right, so neither check speaks up.
- **Effect:** wrong points on a named club, which is the design's first failure.
- **Fix:** a small test that pins each club's net points per season, copied from the design. The project already does this for club codes (`test_the_code_list_is_the_designs`).

###### 10. Small gaps (read, unless marked)

- **Letters at earlier matchweeks:** no test moves the slider back on a finished season to see that the letters, their key and "Final table" go (line 506).
- **Asterisk in other views:** no test opens Home, Away, Last 6 or Half time in a season with a deduction (line 490).
- **Race chart grid:** with a club at −10 and a leader above 60, the grid goes up in twenties. Starting from −10 gives −10, 10, 30 and no zero line. The story's totals are too low to show this. Say "zero is always a line".
- **Missing file in Task 2 (ran):** four existing checks in `marts/unit_tests.yml` stop the whole build until they are given the new table. The file isn't in the task's list. The same goes for `test_serving.py`, `test_stages.py` and `test_assets.py`, which name the lists.
- **Lists in the nightly update:** no test compares the lists folder with the names in `CURRENT_SELECT`. Task 12, Step 1 would catch a forgotten list once. A one-line test would catch it always.

##### What existing behaviour could break

| Risk                                                      | What would catch it                                                |
| --------------------------------------------------------- | ------------------------------------------------------------------ |
| The nightly update stops over a list with a changed shape | The plan's test. I removed the setting and it failed, as it should |
| The table's order changes for clubs without a deduction   | The pinned files, and the check on all real seasons                |
| The fixtures card's play-off note doubles or vanishes     | The planned unit test                                              |
| Undo, then release again                                  | Task 12, Step 1. A good step: keep it                              |
| The "Champions" tile                                      | Nothing yet (finding 1b)                                           |

##### NOT CHECKED

- **The sources and wording of the deductions.** I didn't open any link. I used the design's amounts and dates as given.
- **Play-off games in the real-season run.** The saved copy I used was made before the card went live and has none. They don't affect points or places. They do affect ratings, which I didn't run on real seasons.
- **Most of the page work** (Tasks 5, 6, 9 and 10). None of it exists yet. I tested single points in a browser, not a finished screen.
- **Script size, the 5% speed comparison and the update's time on the Pi.** The speed test takes the middle of three runs on a shared computer, so other work running at the same time could swing it by more than 5%. Run it with nothing else going on.
- **Task 11,** which depends on the owner's trial with the supplier.
- **The full test suite.** I ran only the files that the football data changes touch. The failures there came from parts of the plan that my rough version left out.
- **Real phones, screen readers, Safari and Firefox.**

### Security reviewer

#### Security review of the build plan: league table and shared ratings

**VERDICT: PASS WITH CONDITIONS**

The plan opens no way into anyone's account, notes or private data. It adds one public, read-only address for football ratings and no new outside packages. Two things in the plan text should change before the build: finding 1 for Task 2, and finding 2 for Task 11. Finding 2 only matters if Task 11 is built.

"Tried" means I ran it on a private copy. "Read" means it comes from the plan or the code. I didn't contact the live site or the football supplier, and I didn't open any `.env` file.

##### FINDINGS (worst first)

###### 1. People's names could end up beside "match-fixing case" in public files

**Medium. Fix before Task 2. Read.**

- **Where:**
  - Plan line 267 (Task 2, Step 3) saves "the source's own words" in `deductions.md`, which is public.
  - The new "Sources" link on the page (plan line 502) opens `points_deductions.csv`, which holds each source's address.
- **What could go wrong:**
  - The plan says a reason is "about a club and never a person" (line 269). That rule covers only the reason shown on the page, not the quotes or the addresses.
  - Two source addresses already in the design (line 326) contain people's names. The one for Sampdoria and Torino has three surnames in it, next to our words "match-fixing case". The one for Napoli's appeal names a player and his ban.
  - Quotes from articles about these cases are likely to name people too. I haven't opened the articles, so I can't say whether those people were cleared.
  - This could be unfair to them, and could bring a complaint to you. Once saved, the words stay in the project's public history.
- **Smallest fix:** add to Task 2, Step 3: "Quote only the words about the club and the points. Leave out people's names. Choose a source whose address names nobody, where there is one." Swap those two addresses.

###### 2. The comparison with the supplier has no brake, and could get in the way of the nightly update

**Medium, and only if Task 11 is built. Partly tried.**

- **Where:** plan lines 777–781. It reuses the retry code in `football/extract.py` (lines 29–30 and 111–123).
- **What could go wrong:**
  - That code tries each request up to five times and can wait up to 60 seconds between tries. The plan also says to carry on when a season fails.
  - I tried one season against a stand-in that always answers "too many requests, wait 60 seconds". It used 5 requests and 240 seconds of waiting.
  - Over 110 seasons, that is up to 550 requests on the paid key instead of 110, and more than seven hours.
  - The plan doesn't make the command take the pipeline's lock (the marker that stops two football jobs running at once). The existing test download does (`football/ingest.py:21`). So it could run into the 23:45 update on the same key, and the update could fail.
- **Smallest fix:** add three rules to Task 11, Step 1, each with a test:
  1. Take the pipeline's lock, and refuse to start if another job has it.
  2. Stop the whole run the first time the supplier still says "too many requests" after the retries, or when the allowance is low. `_quota` in the same file already reads the allowance.
  3. Say the most requests it could make, not only the expected number.

###### 3. The paid key could slip out around the comparison

**Low.**

- **The owner's trial (possible, not checked).** Plan line 768 has the owner try one season on the supplier's own test page. Pages like that often show the key on screen, so a screenshot sent to the chat could include it. Looking at that page would confirm it.
  - **Fix:** tell the owner: "Send only Wigan's points, not a screenshot."
- **Error text (tried with a made-up key).** The short error message never showed the key. The full technical error did, but only when the key had a stray line break in it. That is unlikely.
  - **Fix:** the command prints only the short message. The "key never appears" test at line 780 should include a request that fails.

###### 4. The "Sources" link can break without anyone noticing

**Low. Read.**

- **Where:** plan lines 502 and 510 fix the link to one file name. Line 41 says a list that gains a column must get a new file name.
- **What could go wrong:** the first time that rule is used on this list, the link leads nowhere. The page would then make claims about named clubs with no evidence behind them. The planned test compares only the address, so it would still pass.
- **Smallest fix:** one more test, that the file the link names exists in the project.

###### 5. The check on a deduction's source is looser than the one for notes

**Low. Read.**

- **Where:** plan line 327 requires every note to have an `https://` source. For deductions, the only bad source tested is the word "Sky" (line 248).
- **Smallest fix:** use the same `https://` rule for both, and add an `http://` example to the test list.

##### What I checked and found sound

- **Permissions.** The new address (plan line 664) shows public football ratings only. It can't change anything or reach the vault. "Refresh pipeline" stays staff only, checked on the server (`views.py:292`).
- **Odd input (tried).** I sent huge, negative and malformed numbers to today's football addresses. None gave a server error. The database lookup that the new address needs also copes with a huge number.
- **Cost of the new address (tried).** Looking up an unknown club took about 3 milliseconds on this computer, on made-up data of about the size I'd expect. The plan answers "not found" and saves nothing, which is right.
- **Text shown on the page.** Reasons and notes are added as plain text, never as code. The data inside the page is escaped (`data.html:261`). The plan tests this for notes. The site's browser rules also block outside scripts.
- **`_is_published(table)` (tried).** The table name can be passed safely as a value. The builder should do that, and not paste it into the database command.
- **Alerts.** A fault in the new parts sends the owner a message without private details, at most once an hour for each fault.
- **Undo.** I agree with plan line 839. The Pi won't go back by itself after this release, because its migrations count as a database change (`scripts/self_deploy.py`, `_recover`). Merging in the morning, when you can sign in to the Pi, is the right precaution.
- **Dependencies and stored data.** No new packages. No personal data is collected, copied or deleted.

##### NEEDS A HUMAN

- **Words about clubs.** Someone qualified should look at "match-fixing case", "false accounting" and "inflated transfer values" before release, if you can arrange it. A source lowers the risk but doesn't remove it.
- **One more line for you to read.** The eight lines you read before release leave out Southampton: "spied on opponents' training". It accuses a club of misconduct this season, so I'd make it nine.
- **The supplier's terms.** Check that your plan allows about 110 extra requests, and whether going over the allowance costs money. I found no figure in the project's guides.

##### NOT CHECKED

- The live site, the Pi and its real web server settings. I read only the guide.
- The supplier's test page, allowance and prices.
- Whether each source says what the design claims. I didn't open the articles.
- The finished code, because it isn't written yet. The new address, the comparison command and the page's scripts need another look at `/release-check`.
- The outside tools used in the scratch copy for `make dbt-checks`. They never reach the site.

### Platform engineer

##### VERDICT: PASS WITH CONDITIONS

The release can go live on its own, and it can be undone. Fix findings 1 to 5 in the plan before building starts. They are small edits. Findings 6 to 9 can be fixed during the build.

| Question                                         | Answer                                                                                                                                                                                              |
| ------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Can it go live without breaking today's version? | Yes, as planned. No existing table gains or loses a column, and new facts stay hidden until an update brings them.                                                                                  |
| Can it be undone?                                | Yes. See "The way back".                                                                                                                                                                            |
| Is data added first and removed later?           | Yes. Nothing is removed, and the old lists stay behind unused.                                                                                                                                      |
| New settings, keys, services or costs?           | None, except that the one-off comparison uses the paid football key. See finding 5.                                                                                                                 |
| How will you know it is broken?                  | A server fault or a failed update sends a Telegram message. A fault in a visitor's browser, a wrong deduction or a missing ruling does not. The live checks must cover those. See findings 3 and 9. |

"Ran" means I tried it on a private copy. "Read" means I only compared the texts and code.

##### FINDINGS

**1. High: adding a new points deduction would be blocked by the plan's own tests. (Ran)**

- **Where:** plan lines 180–193, 216–233 and 798.
- **What goes wrong:** the design promises "change one line, merge it, and the table is right after that night's update". But the tests read the real list, including this season's Southampton and Marseille lines. I built a small version of Task 2 and added one made-up line at a time:
  - Leicester lose 3 points this season: `test_a_line_on_the_wrong_club_warns` fails.
  - Marseille get their point back in February: `test_a_new_ruling_counts_at_once_then_finds_its_matchweek` fails.
- **Effect:** GitHub refuses the merge. The table stays wrong until somebody rewrites the tests, and you release alone. A wrong claim about a named club could be stuck on the page the same way.
- **Fix:** give these tests a made-up list of their own. Only the check of the list's form should read the real one. Then prove it: add a made-up 2026/27 line, run all the tests, see them pass, and take the line out.
- **Also add to the guide:** for a same-day correction, press **Refresh pipeline** once the new version shows.

**2. High: some League of Ireland deductions could never be added. (Read, with the league's real dates)**

- **Where:** plan line 263. A line's date must fall between 1 June of the season's year and 31 August of the next.
- **What goes wrong:** Irish seasons start in February or March and end by November. A ruling dated February to May would be refused as a mistake.
- **Fix:** for league 357, allow 1 January to 31 December of the season's year. Test one date inside and one outside.

**3. Medium: the release steps would mislead you under pressure. (Read)**

- **Where:** plan lines 843–852. They also go into the guide and the pull request.
- **Step 2 says "The page as before".** It won't be. The six card changes show at once (design line 264), and so do the new pace and "won on the pitch" words. List what will look different, and what must not show yet: letters, footnotes and joined ratings.
- **Step 3** doesn't say to sign in on the site first, or to wait 5 minutes after the new version shows.
- **Step 4 says to go back if the time is old.** If the supplier's download failed, going back doesn't help. The last release's plan has a table for these cases ("If step 7 doesn't say 15").
- **"To go back" gives only the Revert button.** If the page doesn't open at all, the quicker way is [part 4 of "When the site is down"](https://github.com/itsbillw/beara_bones/blob/main/docs/deployment.md#4-go-back-to-the-version-before). Don't start that between 23:30 and 05:00 Spain time.
- **No step covers the one-off comparison,** which the design expects you to run after the release.
- **Fix:** reuse the last release's steps and tables, changing 15 to 17. Add how long going back takes, and the exact command for the comparison.

**4. Medium: the speed test can't show what it is meant to show. (Ran and read)**

- **Where:** plan line 795. The new version may be at most 5% slower, by the middle of three runs on this computer.
- **The test is too noisy.** The same live version took between 19.1 and 22.7 seconds over four runs, a spread of 19%. Other work was running at the time.
- **This computer has misled us before.** Last time one update here went from 26.7 to 29.3 seconds, and we estimated about 70 on the Pi. It took 82.5, up from about 61. The limit is 90.
- **Effect:** none for visitors, because it runs at night. But a pass here doesn't mean that the Pi stays under 90.
- **Fix:** run it with nothing else going on and write down every time. Also record how many seconds the new parts take, from dbt's own results. Do this after Task 3 and Task 7, not only at the end. Tell the owner that the Pi may go over 90.

**5. Medium: the comparison could use up the paid key's allowance. (Read)**

- **Where:** Task 11, plan line 780, which reuses the retry code in `football/extract.py`.
- **What goes wrong:** each request is tried up to 5 times, and the plan says to carry on after a failure. If the allowance runs out, about 110 requests could become 550 attempts. That night's update could then fail. I don't know your allowance, or whether going over it costs money.
- **Fix:** after the first answer, show how many requests are left. Stop if there aren't enough for the rest plus 50 spare, and stop after three failures in a row. Test both. Run it in the morning.

**6. Low: one of the three planned database records can't be made as written. (Ran)**

- **Where:** Task 7, plan line 590, and "three migrations" on line 65.
- **What goes wrong:** Django doesn't track changes to tables that the update owns. It answered "No changes detected".
- **Fix:** put the empty `rating_scale` column into Task 3's new table from the start. The release then has two records, and the deployment plan must say two.

**7. Low: one test expects the wrong answer. (Ran)**

- **Where:** plan line 216. It expects Wigan in 3rd place after the deduction. My trial gave 2nd.
- **Why:** they are level with the third club on points but have a better goal difference, as the plan's own comment says.
- **Fix:** change `{9: 1, 10: 3}` to `{9: 1, 10: 2}`. Otherwise a builder might bend the table's order to pass the test.

**8. Low: some new checks are never shown to fail. (Read)**

- **Where:** plan line 135 (no place has two colours) and line 327 (the notes' form). Both look only at the real, correct lists.
- **Fix:** do as the points list does. Feed each a deliberate mistake and see it caught.

**9. Low: the live checks miss the riskiest screens. (Read)**

- **Where:** plan line 847. Nothing looks at a club below zero, or at the boxes under the table.
- **Fix:** add the Championship 2021/22 (Derby) and 2025/26 (Sheffield Wednesday). The race must draw below zero, and no box on the page may be empty.

**What held up when I tried it (Ran).** I used a cut-down version: the renamed lists, the deductions table and the reload setting. On 109 real seasons I went live version, new, live, new again on one data file. Every build passed. It passed with two project folders, and with one folder updated in place as on the Pi. So the plan's first "trap" looks properly solved.

**One thing for the owner to do early:** try the supplier's test page for the Championship 2019/20. Task 11 is built only if it gives Wigan 47 points.

##### THE WAY BACK

On GitHub, open the pull request, press **Revert**, merge the new pull request when its checks are green, and press **Refresh pipeline** once the football page shows the new version code. Allow 15 to 35 minutes plus the Pi's own time, in the daytime only; nothing that anyone saved is lost, but if the football page doesn't open at all, sign in to the Pi and follow "When the site is down" instead.

There is no point of no return. The Pi can't go back by itself this time, because the release adds database records. This way back hasn't been rehearsed for this release, and no undo on the real Pi is on record.

##### NOT CHECKED

- **The real build.** It doesn't exist yet. My trial left out the ratings, the champions table, the website and the page scripts.
- **Old and new website code against each other's published tables.** I tested only the calculation half. Task 12, Step 1 covers the rest, and must not be skipped.
- **The Pi:** its real update time, how long a release takes there, and the **Refresh pipeline** button.
- **The supplier:** the key's allowance, any extra charges, and whether its tables include deductions.
- **The facts:** the deductions, sources and wording. Other reviewers and the owner cover those.
- **Page size, the project-structure checks and GitHub's own checks.** GitHub's checks first run when the pull request opens.
