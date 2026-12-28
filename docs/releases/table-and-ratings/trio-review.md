# Trio review: a correct table, and ratings that follow a club

27 December 2026. The product advisor, UX expert and solution architect each reviewed the [design](../../superpowers/specs/2026-12-27-table-and-ratings-design.md) as it stood at commit `3bf50a3`, without seeing each other's reports. The owner then answered the four questions below.

**Gap:** there is still no `docs/STAKEHOLDERS.md`, so nobody could check the design against promises to anyone. The owner chose to carry on without it in the last review, and was told again in this one.

## The owner's decisions

The owner replied "Yes to all" to these four. The reasons are the ones given with each recommendation, which the owner accepted.

| Question                                                      | Decision                     | Reason                                                                                                     |
| ------------------------------------------------------------- | ---------------------------- | ---------------------------------------------------------------------------------------------------------- |
| Show both C and P for a Championship winner?                  | Yes                          | The owner asked to see who went up, and Leeds went up that way twice                                       |
| Still want the shared rating, now that it predicts no better? | Yes                          | The unbroken line is the point. Championship ratings drop by about 200                                     |
| Run a one-off comparison with the supplier's tables?          | Yes, trying one season first | The reviewers found three deductions that the list had missed. It takes about 110 requests on the paid key |
| Accept the advisers' other fixes?                             | Yes                          | See the table below                                                                                        |

No concern was overruled. The UX expert was happy with C alone for a Championship winner, and the owner chose both letters.

## What happened to each finding

"Added" means the design now covers it. "My call" marks details that were not in the summary the owner answered, so they need the owner's eye.

| Finding                                                                            | Result                                                                                                                                               |
| ---------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| Product decision 1: a Championship winner needs a P                                | Decided by the owner, above                                                                                                                          |
| Product decision 2: ask again about the shared rating                              | Decided by the owner, above                                                                                                                          |
| Product 1 and Architect 9 and 10: missing deductions, and one comparison           | Decided by the owner, above. Napoli 2020/21 and Metz 2016/17 added. The full comparison runs after the release, and compares points only. My call    |
| Product 2 and UX 9: say where the order can differ                                 | Added under Spain's and Italy's tables, and a note for France 2019/20                                                                                |
| Product 3: a C could go to the wrong club                                          | Added: no C if the top two in Spain or Italy are level. It hasn't happened in the seasons we hold                                                    |
| Product 4 and UX 10: care with claims about named clubs                            | Added: the source must give the reason, "later given back", new words for Juventus, a "Sources" link, and the owner reads eight lines before release |
| Product 5, Architect 11: "1500 is average" may not be true                         | Measured, and it isn't: the average drifts between 1500 and 1543. The caption now gives the league's own average. My call                            |
| Product 6: no test of usefulness                                                   | Added: three people, three questions, two weeks after the release                                                                                    |
| Product 7: a new format would go unnoticed                                         | Added to the guide for starting a season                                                                                                             |
| Architect 1 and UX 2: wrong things before the first update                         | Added: nothing new shows until then                                                                                                                  |
| Architect 2 and a UX minor point: clubs below zero in the projection               | Added                                                                                                                                                |
| Architect 3: a wrong club number does nothing, without a word                      | Added: a second warning, and a check before the merge                                                                                                |
| Architect 4: two criteria couldn't pass                                            | Rewritten. The first is settled by the owner's decision on C and P                                                                                   |
| Architect 5: little room for page scripts                                          | Added: measured after each part. Going over comes to the owner                                                                                       |
| Architect 6: send one club's line                                                  | Added                                                                                                                                                |
| Architect 7: keep the colour names                                                 | Added                                                                                                                                                |
| Architect 8: keep the 225 points in a list we have                                 | Added                                                                                                                                                |
| Architect 12 to 15: two notes in a season, timing, undo, the description of points | Added                                                                                                                                                |
| UX 1: a deduction is explained in one place only                                   | Added on the Team tab, under Projected finish, and on hover                                                                                          |
| UX 3: a finished season doesn't say why P and R are missing                        | Added                                                                                                                                                |
| UX 4: the letters overlap on narrow phones                                         | Added: three results in the Form column there                                                                                                        |
| UX 5: the rating line is hard to read on a phone                                   | Added: a sentence under the chart, a label on the dashed line, and words while loading or after a failure                                            |
| UX 6: the Elche note misleads, and Almería is missing                              | Both corrected                                                                                                                                       |
| UX 7: the places depend on colour                                                  | Added: the key gives the places                                                                                                                      |
| UX 8: the asterisk has no spoken words                                             | Added                                                                                                                                                |
| UX 11: Championship chances start off a phone's screen                             | Added: shorter headings and a hint. My call                                                                                                          |
| UX minor points                                                                    | Added                                                                                                                                                |

## What was checked after the reports

- **The three missing deductions,** in search summaries. Metz's points were suspended on appeal, which gave them back. Almería's show in the Spanish federation's table, but one report says that the league's own site left them out.
- **Spain 2014/15 in our data:** Eibar are 16th and Granada 18th, as the UX expert said.
- **France 2019/20 in our data:** points per game swaps only Strasbourg and Angers.
- **The top of the table in Spain and Italy:** never level in a finished season we hold.
- **Germany and Ireland:** a second search found no deductions since 2010 and 2019. The results were thin again.
- **Not found out:** whether the supplier's tables include deductions. Its documents didn't turn up in a search.

## Outside this design

- The project map calls proving the backups "the most urgent job". It needs the owner, and can go on alongside this.
- A League of Ireland club's "On pace for" is wrong on the live page today. The design now fixes it.

The three reports follow, word for word. Folders under `/tmp` that they mention were temporary and aren't kept.

---

# Report: Product advisor

**POSITION: SUPPORT WITH CHANGES**

Part 1 (the table) is the right thing to do next, because the site shows wrong tables in public today. Part 3 closes points left over from the last release. Part 2 (ratings) is worth doing only if the owner still wants it, now that the accuracy gain has gone.

## Decisions for the owner

**1. Should a club that wins the Championship show P as well as C? I recommend yes.**

- The owner asked to see which teams were promoted, and gave Leeds as the example.
- Leeds went up as champions in 2020 and 2025, as the last trio review found. Under "my call" they would show only C.
- The design also contradicts itself. Criterion 6 says the P clubs match the card, but the card lists Leeds under "Went up".
- Fix: show "C P", read aloud as "champion, promoted".

**2. Do you still want the shared rating?**

- You were first told that it was "slightly better". The design now says there is no measurable difference.
- What you gain is one unbroken line, for 35 clubs.
- What it costs: Championship ratings drop by about 200, and projections may shift in both English leagues.
- I would still do it, because you asked for it and it shows the data work well. But say yes again, knowing this.

**3. Is a deductions list with unknown gaps acceptable? I recommend one extra check (change 1 below).**

## Changes I would make before approval

**1. The deductions list is less complete than the design suggests.** It warns of thin searches for Spain, Germany and Ireland. I found two missing cases in Italy and France:

| Missing        | What happened                                                                                                                                                                                                                                                                        |
| -------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Napoli 2020/21 | 1 off on [14 October 2020](https://www.thescore.com/ita_fed/news/2038846/juventus-awarded-3-0-win-napoli-docked-1-point-for-no-show), given back on [22 December 2020](https://global.espn.com/football/story/_/id/37609933/napoli-win-appeal-serie-forfeit-unplayed-juventus-match) |
| Metz 2016/17   | 2 off on [5 January 2017](https://worldsoccertalk.com/2017/01/05/metz-docked-two-points-for-firecracker-attack/), [given back on appeal](https://global.espn.com/football/story/_/id/37515028/metz-win-appeal-points-deduction-firecracker-incident) in early March 2017             |

- Both were given back, so the final tables aren't affected. But the goal says "at every matchweek", and the design does list Napoli's similar 2012/13 case.
- More searching won't prove that the list is complete. A better test is to compare our final tables, **once**, with the data supplier's own, for all of the roughly 110 stored seasons.
- This isn't the nightly download that the owner turned down, and the hand-kept list stays.
- First try one season with a known answer: Championship 2019/20, where Wigan should have 47 points. I couldn't confirm that the supplier's tables include deductions. The owner would have to run it, because it needs the paid key.
- It would find missing deductions that lasted to the end of a season, but not ones given back, like these two.

**2. Say on the page where our order can differ.** The design is titled "A correct league table", but places in Spain and Italy can still be wrong. Add one fixed line under those two leagues' tables: "Clubs level on points are ordered by goal difference. The official table looks first at the games between them."

**3. Don't give C to the wrong club.** If the top two in Spain or Italy finish level on points, our first place may not be the champion. That is the design's own second failure. Leave the C off in that case. I don't know of one in the stored seasons, so the builder should check.

**4. Take more care with what we say about named clubs.** Eight of the 30 lines say "match-fixing case" or "false accounting".

- Someone looking at Napoli's table for early January 2013 would read "match-fixing case", with no word that the points were given back that month. Add "later given back" wherever that is true.
- Juventus's source calls it the "plusvalenze" case, which is about gains on player transfers. "Inflated transfer values" is closer than "false accounting".
- The owner should read the wording and sources of those eight before release, as was asked for the Southampton note.
- The design keeps the sources but doesn't show them. Add one "Sources" link under the footnotes, to the list in the public code repository. It costs almost nothing, and it suits the audience that reviews the code.

**5. Check the claim "1500 is an average Premier League club".** The design gives the Championship's average (about 1290) but not the Premier League's. Measure it for each season before putting it in a caption.

**6. Add a test of usefulness.** All 17 criteria ask whether it was built correctly. The last step's three-person test has no recorded result either. Run both together, two weeks after release:

- "Which clubs went up from the Championship in 2025?"
- "Why did Wigan go down in 2020?"
- "When were Leeds at their strongest?"

It worked if all three people can answer unaided. It failed if anyone says that the table is wrong, or can't say what the letters or the asterisk mean.

**7. Add a line to the guide for starting a new season:** "Have the play-off or relegation places changed?" The last row for each league runs on for ever, so a new format would go unnoticed. The nightly check covers only clubs going down.

## The other "my call" choices

I would accept all of them: reusing the two colours, points per game as won on the pitch, expected points without the deduction, the two table notes, the nightly warning, and weekdays on phones.

## STRONGEST ARGUMENT AGAINST

The owner asked for an icon and an asterisk, and gets a hand-kept record of 30 punishments, built from search summaries, that one person must keep right for years. Every English rating changes, with no gain in accuracy, to close a gap in one chart. There are no visitor numbers and no recorded user test, so nothing shows that anyone but the owner wants it.

I still support it. A wrong table undermines everything else on a site meant to show data skills.

## What is known, assumed or opinion

- **Fact:** two of this season's tables are wrong. Reports say that [Southampton's appeal failed](https://global.espn.com/football/story/_/id/48828907/southampton-appeal-spygate-championship-playoff-final) and that [Marseille won't appeal](https://www.les-transferts.com/cest-officiel/om-retrait-immediat-un-point-club-ne-fera-pas-appel/).
- **Reported by the design, not rerun by me:** six Championship seasons with the wrong bottom three, and the rating trial.
- **Opinion:** that visitors miss the letters or the unbroken line. It is the owner's view, and reasonable for a personal site.

## ASSUMPTIONS

The first three are the riskiest.

| Assumption                                         | Evidence                                                                   | Risk if wrong                                                            | Cheapest test                                                              |
| -------------------------------------------------- | -------------------------------------------------------------------------- | ------------------------------------------------------------------------ | -------------------------------------------------------------------------- |
| **The list is complete and right**                 | Mixed. The five cases I looked up hold, but two are missing                | A wrong table with a confident footnote, which is worse than no footnote | The one-off comparison in change 1                                         |
| **The owner will notice a new ruling this season** | Weak. Marseille's came 10 days ago and surfaced only through this research | Wrong for months, the design's third failure                             | If the one-off comparison works, repeat it monthly for the current seasons |
| **People will understand ratings on one scale**    | None                                                                       | Championship fans think that their club got worse overnight              | Show one person the Leeds chart and the new caption                        |
| Letters are understood without help                | None, though there is a key                                                | Clutter                                                                  | The three-person test                                                      |
| One release is safe                                | The parts don't depend on each other                                       | A rating fault takes the corrected table away too                        | Keep each part separately removable                                        |

## ALTERNATIVES

- **Smallest version: deductions, footnotes and correct places only.** Gains: the public error is fixed soonest, with the least to check. Gives up: letters and ratings for now, and costs another round of reviews.
- **Parts 1 and 3 now, ratings later.** Gains: no English rating or projection changes alongside the table fix. Gives up: the Leeds line for now. This is my fallback if part 2 drags.
- **Take the final points from the supplier, and keep only reasons by hand.** Gains: no missed rulings. Gives up: dates for past matchweeks, and it depends on something nobody has checked.
- **Don't build; say on the page that deductions are ignored.** Gains: honest, and done in an hour or so of anyone's time. Gives up: a right table, and the owner's request.
- **The bundle, as the owner chose (my pick, with the changes above).** Gains: one round of reviews. Gives up: speed. Pressing Revert also takes all three parts away. So build the table first and the ratings last, so that the ratings can be dropped without holding up the rest.

**What could go without losing the outcome:** the shorter play-off labels, the "See the play-offs" link and the words in the race's hover box. All are small, so I would cut them only if time or page size runs short.

## STAKEHOLDERS

`docs/STAKEHOLDERS.md` and `docs/ROADMAP.md` are missing, and I found no project brief. These are guesses.

| Who                                | Likely to like                                                   | Likely to object to or ask first                               |
| ---------------------------------- | ---------------------------------------------------------------- | -------------------------------------------------------------- |
| **Owner,** who runs it alone       | All three requests are answered                                  | "Why has Leeds no P?" Later, one more list to keep up          |
| **Someone reviewing the code**     | Tested rules, and being told that the rating is no more accurate | "How do you know the list is complete?"                        |
| **Football follower on a phone**   | The right order, and a footnote that needs no hover              | "Why no letters in June?" They wait for next season's fixtures |
| **Supporter of a punished club**   | Seeing why the points are missing                                | The wording, above all where the points were given back        |
| **Keyboard or screen reader user** | Letters read as words, and keeping their place                   | Whether the footnote is easy to reach from the club's row      |

I still need four things: who the owner most wants to impress, what they should conclude, what has been promised, and whether tables must match the official ones. The last one now decides whether leaving out the tie-break rules is acceptable.

## WHAT WOULD CHANGE MY MIND

- **To full support:** the owner settles the three decisions, and changes 1 to 6 are made or knowingly declined.
- **To splitting the bundle:** the biggest change in the projections turns out large, or the ratings hold up the table fix.
- **To rethink:** the one-off comparison finds many differences that nobody can explain. Then a hand-kept list is the wrong base.

## Outside this design

The project map calls proving the backups "the most urgent job", and I saw no sign in the papers I read that it is done. It needs the owner rather than a build, so it can go on alongside this.

## What I checked

- **Read:** the design, the project map, the earlier design with its review, decisions, evidence, summary and deployment plan, and the code for the table, ratings, projection and hand-kept lists.
- **Looked up, from search summaries only:** Southampton, Marseille, Leicester, West Brom and Wigan 2022/23 all agree with the design. So does the La Liga 2025/26 note. I opened no articles.
- **Not checked:** the other deductions one by one, the French and Irish places, the rating figures, the live site, and whether the supplier's tables include deductions.

I ran no code and changed no files.

---

# Report: UX expert

**VERDICT: PASS WITH CONDITIONS**

The three parts are worth having, and people could use them. Findings 1 to 6 each need a line or two in the design before the owner approves it. Findings 7 to 12 are cheap and can be settled during the build.

**How I checked**

- I used the live page in Chromium, in light colours, at computer and phone sizes, on 27 December 2026.
- To test the design, I added its letters, asterisk and new headings to the live page in my own browser. That is a rough stand-in, not the finished build.
- Calling something "live" means I saw it or read it off the live page. "Read" means it comes from the code.

## FINDINGS (worst first)

**1. A points deduction is explained in one place, and two others will look like mistakes.**

- **What a user would experience:** on a phone, Southampton's footnote sits about 880 pixels below their row, more than a full screen away. The asterisk is right beside the club's name, which is a button. So someone who taps there to ask "why?" probably lands on the Team tab, and the design has no explanation there.
- **The numbers also stop adding up.** With today's live figures and four points off:

| Place                       | What it would show       | Why it looks wrong              |
| --------------------------- | ------------------------ | ------------------------------- |
| Team tab, top line          | "35 pts · 11W 6D 6L"     | 11 wins and 6 draws make 39     |
| Projected finish, table row | 35, then 38.2, then +0.8 | 35 is below 38.2, not above it  |
| Team tab, projection        | "38.2 against 39 actual" | The top of the same tab says 35 |

- **How many:** anyone who opens a club that lost points. That is Southampton and Marseille today, and 30 club-seasons in the design's list.
- **Smallest fix:**
  - Repeat the footnote's words under the points line on the Team tab.
  - Change "39 actual" to "39 won on the pitch".
  - Put the asterisk and a note on the Projected finish table too: "Expected points are compared with the 39 won on the pitch."
  - On a computer, show the same words when the mouse is over the asterisk. The page already does this for its small arrows, and the owner suggested it.

**2. For up to a day after the release, the page could show wrong things with confidence.**

- **What a user would experience:** new code goes live within minutes, but the new numbers arrive with the night's update. In between:
  - **Ratings:** the page could join the two old sets of ratings into one line. In the old data Leeds end 2024/25 on 1722 and start 2025/26 on 1307. The design itself calls that kind of chart misleading.
  - **Letters:** check 15 wants the letters to show straight away. Wigan 2019/20 would have an R in 13th place, with no footnote.
- **How many:** everyone who opens an English club's Team tab, or one of those older seasons, that day.
- **Smallest fix:** join the line, change the caption and show the letters only once the new data is there. Change check 15 to say so, and add a test for the ratings.

**3. A newly finished season says who won, but not why nobody is marked up or down.**

- **What a user would experience:** the league ends, C appears, and P and R stay away until next season's fixtures are in. That is probably when most people look for them. The fixtures card explains the wait, but the table doesn't. A bottom club with no R looks like an error.
- **How many:** everyone who looks at the newest finished season in those weeks. It applies today: the League of Ireland finished on 30 October, and the live card still says the clubs will show later.
- **Smallest fix:** one line in the table's key: "P and R will show once next season's fixtures are in".

**4. On narrow phones the letters run into the next column.**

- **What a user would experience:**

| Screen width | What happened when I added the marks                                                |
| ------------ | ----------------------------------------------------------------------------------- |
| 390 pixels   | They fit                                                                            |
| 360 pixels   | Wigan's asterisk and R ran 8 pixels past the column and touched the goal difference |
| 320 pixels   | The marks sat on top of the goal difference                                         |

- At 320 the live table already loses the three-letter codes, so only badges show. That width also matters to people who zoom in to 400% on a laptop.
- **How many:** 360 is a common Android width. 320 is rarer, but the accessibility standard (WCAG 2.2 AA) asks for it.
- **Smallest fix:** at 380 pixels and below, show the last three results in the Form column instead of five. Add a check at 360 and 320: code, asterisk and letter can all be read, and nothing overlaps.

**5. The unbroken rating line is hard to read on a phone, and a screen reader gets none of it.**

- **What a user would experience:**
  - On a 390-pixel phone the live chart is 78 pixels tall and its labels about 5 pixels high. A Championship marking there would be lost.
  - A screen reader hears only "Leeds Elo rating by date".
  - The caption about 1500 is on the Overview. On the Team tab, a Championship club sits under a dashed line that nothing explains.
  - If the second set of ratings fails to load, the gap looks as if the club was in neither league.
- **How many:** every phone user who opens an English club, which is the main reason for part 2.
- **Smallest fix:**
  - Put a sentence under the chart: "Leeds were in the Championship from 2011/12 to 2019/20, and in 2023/24 and 2024/25."
  - Label the dashed line "1500: average Premier League club".
  - While loading, or after a failure, say "Championship seasons are loading" or "couldn't be loaded just now".
  - Don't mark those seasons by colour alone. The season on show already has a shaded band.

**6. The note for La Liga 2014/15 would mislead, and a deduction is missing from that season.**

- **What a user would experience:** the note says "18th place stayed up". Our table has Granada 18th, so readers would think that Granada were saved. It was [Eibar](https://en.wikipedia.com/wiki/2014-15_La_Liga), who are 16th in our table.
- **The missing deduction:** Almería should lose three points. They [dropped their appeal in May 2015](https://www.tas-cas.org/fileadmin/user_upload/Media_Release_3919.pdf), and the ruling says that the points come off that season's total. I read this in search summaries only. Our table gives them 32 points in 19th. They would stay 19th, so the nightly check would never notice.
- **How many:** one season's readers. But it shows that "I found none for La Liga" isn't safe.
- **Smallest fix:**
  - Use this note: "Elche finished 13th but were relegated over unpaid taxes. That saved Eibar, who officially finished 18th: Spain separates level clubs by the games between them."
  - Add Almería to the list, and search once more for Spain, Germany and Ireland.
  - For 2025/26, say who stayed up too: "…so Mallorca went down and Levante stayed up."

**7. The coloured places depend on colour alone.**

- **What a user would experience:** the key links each stripe to its meaning only by colour. Amber on white has a contrast of about 2 to 1, and the standard asks for 3 to 1. The design gives amber to the Championship's play-off places.
- **How many:** colour-blind and low-vision visitors, in every league. The fault is there today, and this step relies on it more.
- **Smallest fix:** put the places in the key: "1–2 Automatic promotion", "3–8 Promotion play-offs", "22–24 Relegation". It also shows that the places change between seasons.

**8. The asterisk has no spoken words.**

- **What a user would experience:** the design says how a letter is read aloud, but not the asterisk. A screen reader may say "star", or nothing.
- **How many:** screen reader users, on every table with a deduction.
- **Smallest fix:** add hidden words: "points taken off, see the note under the table". Keep the letter and the asterisk outside the club's button, so that its name stays "Wigan".

**9. Tables that we know can differ from the official one don't say so.**

- **What a user would experience:** footnotes make the table look official. Yet in Spain and Italy, level clubs can still be in a different order. France 2019/20 was settled in a way that we don't follow.
- **How many:** two of seven leagues, every season. Several clubs are level in both today.
- **Smallest fix:** use the new table notes. For Spain and Italy: "Clubs level on points are ordered by goal difference here, so a few places may differ from the official table." Give France 2019/20 a line of its own.

**10. Nobody has to confirm the reason for a deduction.**

- **What a user would experience:** the page makes a public claim about a named club, such as "false accounting" or "spied on opponents' training". The builder must confirm the amount and the final place, but not the reason. The link isn't shown either.
- **How many:** readers of every footnote, though the harm comes only if one is wrong.
- **Smallest fix:** the named source must give the reason too. Use its wording, simplified.

**11. The new places push "Projected finish" further off a phone's screen.**

- **What a user would experience:** the table grows from 620 to 671 pixels in a space of 321. Every chance column starts off screen, with no hint to scroll. The chance of going up is what a Championship follower wants most.
- **How many:** every phone visitor to this season's Championship.
- **Smallest fix:** use the headings "Go up", "Play-offs" and "Go down" there, and add a small "scroll for chances" hint on phones.

**12. Small points**

- **"As it stands"** over a finished season should say "Final table".
- **"On pace for"** is wrong for the League of Ireland today. Shamrock Rovers finished on 68 points, and their Team tab says "On pace for 34 pts". The design rewrites this line anyway: count the games really scheduled, and drop the line once the season is over.
- **The new rating caption** leaves out "change is over this season", which explains the plus and minus numbers. Keep it.
- **Moving the keyboard to the club's name** should not happen when someone uses the Team drop-down. It would pull them out of the list as they move through it.
- **The race's hover box** needs words for points given back: "4 points given back".
- **A club below zero** also appears in Projected finish. Its scale stops at zero today, so the marker would fall outside its bar. (Read.)
- **The table's fourth button** says "Last 6" on the page, not "Form".

## WORKS WELL

- Plain footnotes that match each matchweek, "Scores aren't live. This page updates once a night.", and a "See the play-offs" link. Keep all three.
- The letters use the same facts as the card, so the two can't disagree. C alone for a Championship winner is fine, because the key explains it. The browser's Back button already returns to the right spot, so moving the keyboard there too is a natural finish.

## TEST WITH REAL PEOPLE

1. Shown Southampton with an asterisk on a phone, where do they tap, and do they find the reason? **This matters most.**
2. "Who went up in 2019/20?" Do they count Leeds, who show C and not P?
3. Shown Leeds' rating line, what do they think happened in 2020 and 2023? Do they take 1290 for a Championship club as bad, or as normal for that league?
4. Does "went into administration" make sense to someone outside Britain?

## NOT CHECKED

- **Stakeholder expectations:** `docs/STAKEHOLDERS.md` doesn't exist, so I couldn't judge the design against any promise. There are no sketches in `docs/ux/` and no visitor numbers, so "how many" is my judgement.
- **The finished look:** the letters, the Championship marking and the ratings don't exist yet.
- **Real devices:** I used no real phone, Safari, Firefox or screen reader, and not the dark colours.
- **"1500 is an average Premier League club":** this is true of today's separate ratings. Nobody has shown it for the shared ones. The builder should check it before the page says it.
- **The deductions list:** I didn't check it row by row. Almería came up while I was checking the Elche note.
- **The homepage's top clubs:** I read the code only. A club there with points off would have no asterisk, which I think is acceptable.

I changed nothing in the repository. Screenshots and scripts are in `/tmp/claude-0/s/423336222043/scratchpad/phase2/ux/`. The most useful are `/tmp/claude-0/s/423336222043/scratchpad/phase2/ux/mock-all.png` (letters at 390, 360 and 320 pixels), `/tmp/claude-0/s/423336222043/scratchpad/phase2/ux/mock-proj-390.png` and `/tmp/claude-0/s/423336222043/scratchpad/phase2/ux/39-2026-team63-390-elo.png`. That folder is temporary.

**Sources** (search summaries only; I didn't open the pages)

- [2014–15 La Liga, Wikipedia](https://en.wikipedia.com/wiki/2014-15_La_Liga)
- [Court of Arbitration for Sport, media release on Almería](https://www.tas-cas.org/fileadmin/user_upload/Media_Release_3919.pdf)
- [FourFourTwo: Relegated Almeria to be deducted three points](https://fourfourtwo.com/news/relegated-almeria-be-deducted-three-points)
- [RSSSF: Spain 2014/15](https://rsssf.org/tabless/span2015.html). Its table still shows Almería on 32, so the builder should settle which is right.

---

# Report: Solution architect

VERDICT: PASS WITH CONDITIONS

The design fits how the project already works, and its numbers mostly hold up. I would approve it once findings 1 to 5 are written in. Each is a sentence or two, and none changes what the owner asked for.

## FINDINGS, worst first

### Fix in the design before approval

**1. Until the first update after release, the rating chart could join two different scales.**

- **Where:** "How the page learns that two leagues share ratings", under Left to the builder, and criterion 15, which covers only letters and footnotes.
- **What is wrong:** code goes live within minutes, but the tables change at the next update. If the code itself says "these two leagues share ratings", it will join last night's separate ones. I checked Leeds in the saved data. The line would drop from 1657 to 1379 in summer 2020, and from 1722 to 1307 in summer 2025. The new caption would be wrong too.
- **For users:** a false collapse on the chart. It lasts until the next update, or longer if that update fails.
- **Smallest fix:** the published data must say that two leagues share ratings, and the page joins them only then. Add the ratings chart and its caption to criterion 15. Use the test the fixtures card already uses, which asks what the latest update brought (`_card_is_published` in `serving_payload.py`). Asking only "does the table exist?" isn't enough: after an undo and a second release, an old table is still there with old facts.

**2. The projected finish breaks for a club below zero.**

- **Where:** "Points can go below zero", and criterion 5. Both cover the table and the points race, but not the projection.
- **What is wrong:** the simulation can't count a final total below zero, so it loses those runs. I ran the page's own code on Sheffield Wednesday's 2025/26 season with the 18 points taken off:

| After matchweek | Stands on | Right projection | What the page would say |
| --------------- | --------- | ---------------- | ----------------------- |
| 30              | −7        | 3.4 (−2 to 9)    | 3.9 (1 to 649)          |
| 36              | −7        | −1.3 (−5 to 3)   | 0.8 (0 to 443)          |

- The scale of the final-points bar also stops at zero, so the "now" mark would fall off its left edge.
- **For users:** nothing today, because no club is near zero. The next big deduction could show "1 to 649 points".
- **Smallest fix:** let the simulation and the bar start from the lowest possible total (`goals_model.js`, `simulate`; `projection.js`, `projectionAxis`). Add the projected finish to criterion 5.

**3. A deduction with a wrong club number does nothing, or hits another club, without a word.**

- **Where:** "A list we keep by hand", and "A check that a deduction isn't missing".
- **What is wrong:** the planned check notices only when the clubs that went down change. The author's own trial shows how easy a miss is: its Siena row matched nobody, because the supplier calls the club "Robur Siena". The table above also says "Sheffield United", and the supplier says "Sheffield Utd".
- **For users:** the wrong club loses points, which is the design's first example of failure. Or the right club keeps them.
- **Smallest fix:** add a second nightly check that only warns. Every row's club number must be in that league and season, and the name must match the supplier's. Mistakes in the list's form, such as a bad date or a repeated row, should fail before the merge instead.

**4. Two criteria can't pass as written.**

- **Criterion 6** wants the same P and R clubs as the card. But the card lists the Championship's winner under "Went up", and the design gives that club C only. They disagree in all 15 finished Championship seasons.
  - **Fix:** "the same clubs as the card, except that the Championship's winner shows C".
- **Criterion 9** wants unchanged seasons to be the same "byte for byte". Any new fact sent with the page adds something to every season.
  - **Fix:** "the same apart from the new facts, which are empty". Criterion 12 needs the same words if the ratings feed gains a marker.

**5. There is little room for page scripts, and the design finds out last.**

- **Where:** "Page scripts stay under their limit of 95 KB", and criterion 17.
- **What is wrong:** the fixtures card added about 9 KB (81.6 to 90.8). This bundle has 4.2 KB left for letters, footnotes, chart changes, joined ratings and six card fixes. My guess is 3 to 6 KB, so it could go over.
- **For users:** nothing directly. The risk is a finished build that can't be released.
- **Smallest fix:** measure after each part, not at the end. Say now that going over comes back to the owner as a choice: raise the limit, or drop named items from part 3. The two savings below help.

### Small changes that would save work

**6. Send one club's ratings, not the whole other league's.**

- The design downloads every club's ratings in the other league to draw one line. For the Championship that is about 82 KB on a phone. One club's line through both leagues is about 4 KB.
- Let the server join the line, and let the page ask for one club. That means less page code and less to go wrong. If the request fails, today's chart stays, as the design wants. Draw today's line first, so that a slow answer never leaves a blank.

**7. Give the Championship's places new labels, but keep the existing colour names in the data.**

- The page uses the hidden name (`kind`) only to pick a colour, and to mark relegation-type odds as bad. "Automatic promotion" and "Promotion play-offs" can be labels on the two existing colours.
- That needs no new styling, and the colours survive an undo. New hidden names would leave those places uncoloured after an undo, until the next update. Reusing `playoff` would show a good chance of promotion in the colour for bad news.

**8. Keep the shared-rating pair in a list that already exists.**

- `league_above.csv` already says that the Championship sits under the Premier League. Add the 225-point gap there, rather than starting a second list or fixing it in code.

**9. Consider one look at the supplier's official final tables.**

- The design rejects them as a nightly source, and I agree. A one-off comparison is different: about 110 requests would check every season's points and could find deductions that nobody has listed.
- It needs the paid key, so the owner would have to run it. I haven't checked that those tables include deductions, or what the requests cost. It is optional.

### Smaller points

**10. The list probably misses one.** From general knowledge, not checked: Napoli lost 1 point in October 2020 and got it back that December. The design includes their 2012/13 case of the same kind, so 2020/21 belongs too. The final table is right either way.

**11. "1500 is an average Premier League club" won't stay true.** With the author's rule, the Premier League's average rises slowly from 1500 to between 1530 and 1545. Say "about 1500", or "every Premier League club started at 1500 in 2010/11".

**12. Two notes for one season would double that season's row.** The card's table joins to the notes by league and season only (`dim_season_fixtures.sql`), and nothing tests for a second note. Say that the card reads only play-off notes, and that a season can have one note of each kind. Test both.

**13. A 5% time limit may be smaller than the normal difference between two runs.** Compare the middle of at least three runs of each version.

**14. The undo section should mention the new table's record file.** A new table brings a file in the `migrations` folder, as the card did. It changes no data, and an undo is still safe. But if the new version fails to start, the Pi won't go back by itself, and the owner's guide will ask about that file. The deployment plan needs the same explanation as last time.

**15. The public description of points becomes wrong.** It says "3 for a win, 1 for a draw" (`marts/schema.yml`). Update it with the change.

## What is cheap, expensive and risky

- **Cheap:** taking points off in the data, the coloured places by season, the letters (the facts already reach the page), and most of part 3.
- **Expensive:** confirming about 30 deductions from sources, and testing points at every matchweek. Below-zero points also touch four places on the page, not two.
- **Risky:** the ratings, because every past Championship rating changes at once. Also the hours between the release and the first update.
- **One bundle is reasonable.** The three parts don't depend on each other. Build part 1 first, then the ratings, then the card, so that part 3 is what can be cut.

## What it commits the project to later

- **Somebody must notice each new ruling.** The nightly check can't see one in the current season.
- **Points no longer equal wins and draws.** Every later feature must say which it means.
- **The 225-point gap is a choice.** Changing it, or adding a third English division, rewrites all past ratings.
- **The coloured places need a look each summer,** in the same guide as the other checks.
- **The script limit will be nearly used up.** The next feature on this page starts with that problem.

## CHECKED

**Read:**

- The design, `AGENTS.md`, the project map and ADRs 0006, 0007, 0008, 0013 and 0027.
- The lists, the models behind the table, places, moves, notes and ratings, and `elo.py`, `gates.py`, `serving.py`, `serving_payload.py` and `serving_models.py`.
- The page scripts for the table, race, projection, ratings, Team tab and tiles.
- The card's decisions, and parts of its deployment plan, evidence and tests.

**Ran, on the saved copies of live data:**

- **Deductions:** with the listed ones taken off, all six Championship seasons match the clubs that went down. Southampton go from 6th to 8th. Marseille stay 2nd.
- **Coloured places:** the French and Irish rows fit every finished season we hold.
- **The nightly check would be quiet.** With the new places and deductions, only La Liga 2014/15 and 2025/26 differ, and both get a note.
- **Ratings:** the author's trial gives the Leeds figures in the design. 35 clubs have played in both leagues. The gain in accuracy is too small to tell from chance, as the design says.
- **The projection fault** in finding 2.

My scripts are in /tmp/claude-0/s/423336222043/scratchpad/phase2/architect/. I changed nothing in the project.

## NOT CHECKED

- **The sources for the deductions,** and their dates. I opened none of them.
- **The 82.5 seconds on the Pi,** and how much this adds. I can't reach the Pi, and I didn't time an update here.
- **The final script size.** My 3 to 6 KB is a guess.
- **How much the projected chances move** with the new ratings. The builder is due to report it.
- **ADRs 0022 and 0023.** I didn't open them. For the size limits I read the settings file, and for releases the project map.
- **The project's tests.** I didn't run them, as nothing is built yet.
- **Promises to stakeholders, and fit with a roadmap.** Neither document exists.
