# Trio review: fixtures and results on the Overview

26 December 2026. The product advisor, UX expert and solution architect each reviewed the [design](../../superpowers/specs/2026-12-26-fixtures-widget-design.md) as it stood at commit `b43ec02`, without seeing each other's reports. The owner then answered the four questions below.

**Gap:** there is no `docs/STAKEHOLDERS.md`. The owner was offered the chance to fill it in first, and chose to carry on.

## The owner's decisions

The owner replied "yes to all, update the design" to these four. The reasons are the ones given with each recommendation, which the owner accepted.

| Question               | Decision                                                              | Reason                                                                                                                                                       |
| ---------------------- | --------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Who went up and down   | Name every club, worked out from the leagues they play in next season | One play-off winner leaves out most of the clubs that move, Leeds in 2025 among them. It also needs no shoot-out scores, which were the riskiest part to add |
| After a matchweek ends | Open the next one, with a clear link to the finished one's results    | Otherwise most days show no results at all                                                                                                                   |
| Picking a matchweek    | An ordinary drop-down with dates, in place of the grid in the mock-up | Cheaper, and easier to use by keyboard                                                                                                                       |
| Releasing it           | One release, with the card hidden until its data arrives              | Simpler than two, and just as safe                                                                                                                           |

The same reply covered five fixes: phone arrows that stay put, distinct club codes, "Dates and times can change" on later weeks, "Result not in yet" on match nights, and a tile at the top that jumps to the card.

No concern was overruled.

## What happened to each finding

"Added" means the design now covers it. "My call" marks the ones that were not in the summary the owner answered, so they need the owner's eye.

| Finding                                                                | Result                                                                                                      |
| ---------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| Product 1: the promotion line misses most clubs                        | Decided by the owner, above                                                                                 |
| Product 2: the 2026 play-offs look wrong                               | Added as a one-line note. My call. ESPN and the Irish Times both report the expulsion                       |
| Product 3 and UX 10: other leagues' play-offs open with no explanation | Added. Those seasons open on the last matchweek, and the play-offs page says what the games decide. My call |
| Product 4: two statements to correct                                   | Corrected                                                                                                   |
| Product 5 and UX 4: last week's results are hard to find               | Decided by the owner, above                                                                                 |
| Product 6: no test of usefulness                                       | Added: three people, three questions, after the release                                                     |
| UX 1: stand-in kick-off times                                          | Added                                                                                                       |
| UX 2: arrows move on a phone                                           | Added                                                                                                       |
| UX 3: clubs that share a code, and codes cut off                       | Added. The new codes are my call                                                                            |
| UX 5: the card is far down the page                                    | Added: the first tile jumps to it                                                                           |
| UX 6: counts and "Result due overnight" can be wrong                   | Added                                                                                                       |
| UX 7: a rearranged game soon is missing                                | Added as "Also coming up". My call                                                                          |
| UX 8: two tiles contradict the card                                    | Added: new words on both. My call                                                                           |
| UX 9: keyboard and screen reader gaps                                  | Added. The drop-down removes the ones about the grid                                                        |
| UX minor points                                                        | Added, except month labels in the grid, which has gone                                                      |
| Architect 1: shoot-out scores could stop the nightly update            | No longer applies. The design doesn't touch that part                                                       |
| Architect 2: the second release could take the page down               | Decided by the owner, above                                                                                 |
| Architect 3: a suspended game holds the card back                      | Added: a two-day limit                                                                                      |
| Architect 4: one oddity stops every league's update                    | Added: a warning, never a stop                                                                              |
| Architect 5: the admin's Fixtures list would fail                      | Added: tables of their own                                                                                  |
| Architect 6: old saved data after a release                            | Added, under "Left to the builder"                                                                          |
| Architect 7: step 2 would redo the promotion fact                      | Added: stored for each club and season                                                                      |

## What was checked after the reports

- **Who went up and down.** I ran the owner's chosen method on all 102 stored seasons that have a next season. The Championship gave three up and three down in all 15, with each play-off winner among those going up. The other leagues gave one to four going down. I didn't compare those with a published list.
- **Shared codes.** Seven pairs across 110 stored seasons. With the new codes, none are left.
- **Stand-in kick-off times.** 180 of the Premier League's 213 games to come, as the UX expert said.

## Outside this design

- The site ignores points deductions. The design now lists this as the thing to do before step 2.
- `https://itsbillw.eu/data/`, with a slash at the end, gives "Page not found". `https://itsbillw.eu/data` works.

The three reports follow, word for word. Folders under `/tmp` that they mention were temporary and aren't kept.

---

# Report: Product advisor

**POSITION: SUPPORT WITH CHANGES**

The matchweek card is sound. I found no other week-by-week list of games on the page, the data is already loaded, and it can be undone. The rule for which week opens also fits today's live data: matchweek 17 has three games to come and 18 starts on 29 December, so 17 opens.

The play-off half needs a decision first. It doesn't answer the question the owner asked.

## What should change before approval

**1. The promotion line misses the owner's own example (most important).**

- The owner said there's "no way to see which teams were promoted or relegated", and that Leeds were "promoted via championship playoffs".
- Leeds weren't. They went up as champions [in 2020](https://www.leedsunited.com/en/news/leeds-united-are-champions) and [in 2025](https://www.premierleague.com/news/4292600). The live site has them first in both seasons.
- They lost [the 2024 play-off final](https://www.skysports.com/football/news/11095/13142448/leeds-0-1-southampton-daniel-farke-defiant-despite-clubs-sixth-defeat-in-six-play-off-attempts). So this step would show Leeds losing a final and neither promotion.
- In general, it names one of the six clubs that leave the Championship each season. The other five wait for step 2.

Options for the owner:

| Option                                                              | What visitors get                                               | Cost                                                                                                          |
| ------------------------------------------------------------------- | --------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------- |
| A. As designed                                                      | The play-off winner only, with the shoot-out score              | New data work, not yet tried on the real data, mostly for two old finals                                      |
| **B. Work it out from where each club plays next season (my pick)** | "Went up: Leeds, Burnley, Sunderland (play-offs). Went down: …" | No shoot-out score, only "Decided on penalties". The newest season has no answer until the next one is loaded |
| C. Matchweeks now, all play-off work in step 2                      | The useful part soonest                                         | Play-off games stay hidden for longer                                                                         |

B replaces two of the five new facts (the shoot-out score and the play-off winner). The site already stores both English leagues. The solution-architect should confirm that it is simple; I only infer that.

**2. Last season's play-offs will look wrong.**

- The live data has Southampton beating Middlesbrough in the 2026 semi-final (0–0, then 2–1). It then has Hull beating _Middlesbrough_ in the final.
- That is what happened: [Southampton were expelled](https://www.skysports.com/football/news/11700/13545415/southampton-expelled-from-championship-play-offs-over-spygate-with-middlesbrough-reinstated).
- Test 9 would pass, yet visitors would likely think the site had made a mistake. Add a one-line note for that season.

**3. Don't open a finished season on play-offs that have no stated outcome.** Outside the Championship, the card would open on games with no word on who stayed up. Open the last matchweek there, with the play-offs one tap on.

**4. Correct two statements.**

- "Nowhere lists the games" isn't right. The Results grid at the bottom of the Overview has every game with its score or date. What's missing is a list _by week_.
- Add a limit: after a season ends, the card stays on it until the owner switches seasons by hand (`docs/deployment.md`, "Rolling seasons over").

**5. Decide what people see the morning after.** Once a matchweek finishes, the card moves on, so its full results are never the opening page. The site updates overnight, so results are likely its strength. Keep the rule, but label the left button "Matchweek 16 results".

**6. Add a test of usefulness.** All 15 checks ask whether it was built correctly. None asks whether it helps anyone.

## STRONGEST ARGUMENT AGAINST

Fixtures and results are free and live on many other sites, and these will be up to a day old. For someone judging the owner's data skills, a fixtures list shows less than following a club between leagues, which is what waits in steps 2 and 3. So this could spend the effort on the most ordinary of the owner's requests.

I still support it: it is cheap, the owner asked for it, and it gives the charts around it some context.

## ASSUMPTIONS

Nothing shows how common the need is. There are no visitor numbers, so it rests on the owner's opinion, which is reasonable for a personal site.

| Assumption                                            | Evidence                                                                          | Risk if wrong                                             | Cheapest test                                                                               |
| ----------------------------------------------------- | --------------------------------------------------------------------------------- | --------------------------------------------------------- | ------------------------------------------------------------------------------------------- |
| **Naming the play-off winner answers "who went up?"** | Against: Leeds, above                                                             | The owner's main question stays open after release        | Ask the mock-up "How did Leeds go up in 2025?"                                              |
| **Old shoot-out scores are stored and will fill in**  | Read from the code only, as the design says                                       | The 2017 and 2023 finals have no winner, and test 9 fails | Look up those two games in the live pipeline's database first. Option B avoids the question |
| **People will find and use the card**                 | None. It sits below the race chart and a table of up to 24 rows                   | A longer page for little gain                             | Show three people the mock-up. Ask "What's on this weekend?" and "Who went up last season?" |
| The right week opens                                  | The design reports a test on 43 seasons (I didn't repeat it). Today's data agrees | The site looks out of date                                | Check it on 28 December and after the next postponement                                     |

**It worked if** all three people answer both questions unaided, and the right week opens for a month. **It failed if** they scroll past it, or say the site is out of date or wrong.

## ALTERNATIVES

- **Matchweeks only (smallest version).** Gains: the most useful part, with two new facts instead of five. Gives up: play-offs for now.
- **Promotion and relegation first, card later.** Gains: answers the owner's question and shows off the data better. Gives up: "what's on this week".
- **Don't build; add a week filter to the Results grid.** Gains: no extra card. Gives up: a good phone view, because that grid is wide.

## STAKEHOLDERS

`docs/STAKEHOLDERS.md` is missing, so these are guesses from the owner's words and the site.

- **Owner** (also runs the site alone): likely pleased, as it matches the mock-up they chose. Likely to object when Leeds's promotions don't appear.
- **Someone reviewing the repo:** likely to value the tested "which week" rule. Likely to ask first, "Is this data right?" That makes change 2 matter.
- **Football follower on a phone:** likely to like the week view. Likely to ask why today's scores aren't there.

I need four things: who the owner most wants to impress, what they should conclude, whether anything has been promised, and whether tables must match the official ones.

## WHAT WOULD CHANGE MY MIND

- **To full support:** the owner knows that A covers only play-off winners and still wants it first, and changes 2 and 3 are made.
- **To rethink:** the three people ignore the card, or the owner says the site is only for data reviewers. Then steps 2 and 3 should come first.

## Outside this design, but the owner should know

- **Points deductions will break step 2 if it uses table positions.** The live 2019/20 table has Wigan 13th and Barnsley in the relegation places. In fact [Wigan went down after a 12-point deduction](https://www.skysports.com/football/news/11682/12042391/wigan-relegation-to-league-one-confirmed-after-losing-appeal-against-12-point-deduction) and Barnsley stayed up. Option B gets this right.
- **Today's Championship table is likely wrong too.** Southampton show 39 points, with no sign of their [reported four-point deduction](https://www.squawka.com/en/features/southampton-analysis-spygate-recovery/).
- **The Championship table marks a "Top four",** which means nothing in that league.
- **`https://itsbillw.eu/data/` gives "not found".** Only `/data`, without the last slash, works. Check any link already shared.

## What I checked

- **Read:** the design, the project map, both instruction files, the page's code and the football data code.
- **Looked up on the live site:** the scores, tables and dates quoted above.
- **From search summaries only:** the outside news facts. The Sky Sports and Premier League pages couldn't be opened from here.
- **Not checked:** the mock-up, how the page looks on a phone, the live database, and whether other leagues' play-offs are stored as the design says.

I changed no files.

---

# Report: UX expert

VERDICT: PASS WITH CONDITIONS

The chosen layout is sound and people could use it. Findings 1 to 4 and 6 need a few added lines in the design before it is approved. Findings 5, 7 and 8 include small choices for the owner.

**How I checked**

- **Live page:** I used it in Chromium at computer and phone sizes. The working address is https://itsbillw.eu/data. The one I was given, with a slash at the end, shows "Page not found".
- **Mock-up:** I ran the owner's chosen version through a small stand-in for the design tool and measured it at 1180, 390, 360 and 320 pixels wide. The spacing is the mock-up's, not a finished build's.
- **Counts:** they come from the 43 seasons of site data already saved in the scratchpad. My day-by-day run used final dates, so treat those counts as approximate.

## FINDINGS (worst first)

**1. Later matchweeks: placeholder kick-off times look like real ones.**

- **What happens:** From matchweek 21, every Premier League game in a matchweek has the same kick-off, such as "Sat 16 Jan 15:00" ten times. The supplier marks them as ordinary fixtures, so the design's "TBC" rule won't catch them. Someone could plan a trip around one.
- **How many:** 180 of the 213 Premier League games left, and 144 of 276 in the Championship. In finished seasons only 77 of 1,560 matchweeks shared one kick-off. So I infer these are placeholders; I haven't confirmed it with the supplier. The Team tab already shows the same times.
- **Smallest fix:** on every page after the one that opens, add "Dates and times can change".

**2. Phone: the arrows move under your thumb after the first tap.**

- **What happens:** The tag and date line sit above the arrows. When you leave the opening page the tag goes, and everything below moves up. In the mock-up the arrows rose 27 pixels at 390 wide and 48 at 360. At 360, a second tap in the same place landed on the first game's row. In the real card that row holds club links, so it could open the Team tab by accident.
- **How many:** potentially anyone on a phone who taps twice from the opening page, which is the card's main action. The design's own phone sketch has the same order.
- **Smallest fix:** on phones, put the arrows straight under the title, with the tag and date line below. Add "the arrows don't move when the page turns" to the checks.

**3. Phone: some games can't be read from the three-letter codes.**

- **Two clubs share a code.** In the League of Ireland, Shamrock Rovers and Sligo Rovers are both SRO, and Dundalk and Drogheda are both DUN. A row would read "SRO 2–0 SRO". That is 8 of this season's 180 games. Older seasons have Valencia/Valladolid, Monaco/Montpellier and Blackburn/Blackpool.
- **Codes get cut off.** At 360 wide the mock-up showed "S…", "B…", "N…", "C…" and "M…" for 5 of 20 clubs. At 320 wide all 20 were cut.
- **Smallest fix:** give clashing clubs different codes in the data, which also mends the phone league table. Tighten the row so that three letters always fit. Add a check at 360 and 320 wide, with no two clubs in a season sharing a code.

**4. Opening page: most days it shows no results at all.**

- **What happens:** Once a matchweek is finished, the next one opens. On about 63% of days in a season (7,783 of 12,314) the card opens on fixtures only, with no game that day. The owner's words were "current match week fixtures and previous results by default". The way back is an arrow with "16" on a computer, and a bare arrow on a phone. This "Up next" page is the most common one, and the design doesn't sketch it.
- **How many:** most visits between matchweeks, especially people checking the weekend's scores.
- **Smallest fix:** on that page show a link, "See matchweek 16's results". The place for "Back to matchweek…" is empty there. Add a sketch of the page.

**5. Goal 1, "on opening the Overview", isn't met by the position.**

- **What happens:** The card would start about 3,090 pixels down on a phone, nearly four screens, and about two and a half screens down on a computer. Nothing at the top says it exists.
- **How many:** most first-time visitors, more so on phones.
- **Smallest fix:** keep the owner's position, but make the "Latest: Matchweek 17" tile at the top jump to the card. If not, reword the goal.

**6. Match days and late data: the card can contradict itself.**

- **The count goes out of date.** The design doesn't say how the summary counts games that have kicked off but have no result yet. On a Saturday evening it could say "10 to come" above ten rows saying "Result due overnight".
- **The promise can be false.** If an update fails, "Result due overnight" would still show days later.
- **How many:** everyone who visits on a match evening, and everyone when data is late.
- **Smallest fix:** say "Result not in yet" on the row, and count those games separately: "6 played, 4 awaiting results". Also say how postponed games are counted.

**7. A rearranged game tonight is missing, though a tile above names it.**

- **What happens:** The design lists this as a limit. But from the code, the "Next up" tile at the top includes rearranged games, so it could say "Today, EVE v FUL" while the card leaves that game out.
- **How many:** about 5% of game days overall (226 of 4,657), and 15% in the League of Ireland. The Premier League had 21 such days in 2021/22.
- **Smallest fix:** one line under the list: "Also this week: Everton v Fulham, Tue 12 Jan (matchweek 15)". Otherwise the owner accepts the limit knowingly.

**8. Two tiles at the top will disagree with the card.**

- **"Live now: 1 game"** (seen on the site today) against the card's "In play at the last update". The card's words are the honest ones.
- **"Season complete, Full time"** will show while the card says the play-offs are "Up next". That is from the code: the tile ignores play-off games.
- **How many:** the first after any update made during a game; the second, Championship visitors for a few weeks each May.
- **Smallest fix:** change the tiles to "In play at the last update" and "League games complete". This is a small addition to the scope.

**9. Keyboard and screen reader: three gaps.**

- "Back to matchweek 17" disappears when pressed, and an arrow switches off at either end. Keyboard users can lose their place.
- The grid shows played weeks by shade only, against "colour is never the only sign". The shade is faint (about 1.3 to 1), and the mock-up's spoken label doesn't say "played".
- Escape closes the grid, but phones have no Escape key.
- **How many:** few people, but it hits them each time.
- **Smallest fix:** move focus to the middle button after "Back to…" and after a choice in the grid. Keep the end arrow focusable. Say "Matchweek 5, played". Close the grid on a tap outside.

**10. Germany, France and Ireland: a finished season opens on play-offs with no explanation.**

- **What happens:** A finished Bundesliga season could open on two games against a club from another division. "Play-offs" may read as a title decider. I infer this from the opening rule; I haven't seen that data.
- **How many:** people browsing older seasons in those leagues.
- **Smallest fix:** open those seasons on the last matchweek, or add "These games decide who plays in this league next season".

**Minor**

- The grid gives numbers but no dates, so finding "the October games" is guesswork. Month labels would help.
- On the Team tab, tapping a game's row opens the head-to-head. Here a row does nothing, so make each club's tap area the full height of the row.
- The site's own grey text on the highlighted rows works out at 4.45 to 1, just under the 4.5 needed. The mock-up uses a darker grey.
- "Awarded" isn't in the table of game states. One stored game has it: Nantes v Toulouse, May 2026, stored as 0–0.
- Say that the card keeps its matchweek when you open a club and come back, and resets when you change league or season.

## WORKS WELL

Keep the whole matchweek on one page, the buttons that stay in place at each end, words beside every score, and the refusal to guess a promoted club. "Sunderland won the play-offs and went up" is exactly how people say it. In the mock-up the card is about 555 to 605 pixels tall on a computer and 620 to 670 on a phone, which makes the phone page about 7% longer.

## TEST WITH REAL PEOPLE

Most important first:

1. On a Monday, ask "how did your team get on at the weekend?" Do they find it, or think that the site has no results?
2. Do they find the card at all without being told?
3. After dragging the season slider to matchweek 10, do they expect this card to follow? Keeping them separate is reasonable, but the two matchweek controls are close together.
4. Can fans read codes such as SCI, OUN and AVI?
5. Does "Under way" make them think that a game is live now?

## NOT CHECKED

- **The real card.** It doesn't exist yet. Postponed, penalty, "Result due overnight" and "Up next" rows with their labels on a phone aren't in the mock-up in the design's wording.
- **Dark mode, a real phone, a real screen reader, or a slow connection.**
- **Play-off games in the stored data,** including the supplier's names for the rounds.
- **What stakeholders expect.** There is no docs/STAKEHOLDERS.md, so I couldn't judge the design against it. This is a known gap.
- **Visitor numbers.** There are none, so "how many" is worked out from the data or is my judgement.

I changed nothing in the repository. Scripts and screenshots are in /tmp/claude-0/s/423336222043/scratchpad/ux-review/. The most useful are:

- /tmp/claude-0/s/423336222043/scratchpad/ux-review/mock-360-pl.png (cut-off codes)
- /tmp/claude-0/s/423336222043/scratchpad/ux-review/mock-390-grid.png (the grid)
- /tmp/claude-0/s/423336222043/scratchpad/ux-review/v-phone-top.png (the top of the page today)

---

# Report: Solution architect

VERDICT: PASS WITH CONDITIONS

The idea is sound and mostly cheap. Its main factual claims about the code hold up, and I tried most of them. Four things should be written into the design before approval (findings 1 to 4). None needs a rethink. No plan exists yet, so I skipped the checks that need one.

**Two decisions for the owner**

1. **One release or two?** I recommend one, with a safety check in the page (finding 2). Two also works, but it needs the same check.
2. **A purpose-built pop-up grid of matchweeks, or the browser's ordinary drop-down list?** I recommend the drop-down. See "Small changes that save the most work".

## FINDINGS, worst first

**1. Adding the shoot-out score the usual way would stop the nightly update for every league.**

- **Where:** "Left to the builder", second bullet; `/home/user/beara_bones/football/warehouse.py` (`SOURCE_FIELDS`, `_FIXTURE_COLUMNS`); `/home/user/beara_bones/football/fixtures_table.py`.
- **What is wrong:** every supplier field the site reads today is declared as text. The shoot-out columns were never declared, so the loader created them as whole numbers. I declared them as text on a database that already had them. The loader refused every download, even ones with no shoot-out. All leagues share that table.
- **Why it could slip through:** I found no test that starts from a database already holding those columns, so the suite would probably pass. The design names the hazard but not the answer.
- **For users:** all leagues freeze on the last good night. The owner gets alerts. Nothing is lost, and a revert fixes it.
- **Smallest fix:** say in the design that the two columns are declared as whole numbers and stay out of the text list. That worked on all three starting points I tried: a new database, one with the columns and one without. Require a test for each.

**2. The second release can take the football page down, and the server would call it a success.**

- **Where:** "Releasing it"; criterion 15; `/home/user/beara_bones/beara_bones/data/serving_payload.py`.
- **What is wrong:** two releases are safe only if a nightly update has succeeded in between. Nothing in the design checks that. I ran page code that asks for a missing fact. The football page, its data feed and the homepage's football card all failed. `/healthz`, the only page the server checks after a release, still said OK, so there would be no automatic way back.
- **For users:** an error page until the next update or a revert.
- **Smallest fix:** if the new facts aren't there yet, show the page without the card. The site already does this when nothing has been published (`published_version()`).
- **What that allows:** with this check, two releases are no longer needed for safety. The card would simply appear after the next update.

**3. One suspended game can hold the card on an old matchweek for weeks.**

- **Where:** "Which page opens", step 2; the "In play" row of the table; `/home/user/beara_bones/data_modelling/models/intermediate/int_matches.sql`.
- **What is wrong:** the data project counts "suspended" and "interrupted" as in play. Such a game keeps its original date, so it isn't "rearranged" and always wins step 2. A game whose result never arrives does the same.
- **Tried:** I replayed the rule on the 2025/26 Premier League. After week 20 it correctly opened week 21. With one week-10 game left suspended, it opened week 10.
- **For users:** this is the design's own first failure, "people think the site is out of date". The game would also say "In play at the last update" weeks later.
- **Smallest fix:** ignore any unfinished game that kicked off more than two days before the data was downloaded, and add a "Suspended" row. Use the download time, not the clock, so tests give the same answer every day.

**4. The new facts join an all-or-nothing update.**

- **Where:** "The data behind it"; `/home/user/beara_bones/football/gates.py`; `/home/user/beara_bones/football/serving.py`.
- **What is wrong:** if any check on the new facts fails for one old season, nothing is published for any league. There is no staging copy, so the first run on all the real data is the live one.
- **A related trap:** running `make publish-marts` straight after the release fails, because the old staging step is still in place. I tried it. One normal load first, then publishing, worked.
- **For users:** yesterday's tables stay up for every league because of a play-off detail.
- **Smallest fix:** make oddities in the new facts a warning, or leave the line blank, but never a stop. In the rollout steps, press the staff **Refresh** button in the daytime. Don't use `make publish-marts`, and don't wait for 23:45.

**5. The admin worry is real, and avoidable.**

- **Where:** "Releasing it", last paragraph; `/home/user/beara_bones/beara_bones/data/admin.py`.
- **Tried:** with a new column on the match table and no update yet, the owner's Fixtures list and single-fixture pages both failed. Every public page worked. Telling the admin to skip the column fixed both.
- **Smallest fix:** put the new facts in a small table of their own. The admin then never sees them, and the check in finding 2 becomes "does this table exist?". The cost is updating a test and several documents that say "12 tables".

**6. For up to 10 minutes after the release, the new page script can receive old-shaped data.**

- **Where:** `_cache_key` in `/home/user/beara_bones/beara_bones/data/serving_payload.py`. I read this but didn't try it.
- **What is wrong:** the server's saved copy isn't tied to the release.
- **For users:** if the script assumes the new facts exist, most of the page could stay blank for those minutes.
- **Smallest fix:** add the release number to that key, one line.

**7. Step 2 would have to redo the promotion fact.**

- **Where:** "The promoted club"; "What comes after".
- **What is wrong:** step 1 plans one promoted club per season. Step 2 needs an outcome per club: champion, promoted or relegated.
- **Smallest fix:** store it now as an outcome for a club in a season, filled only for the play-off winner. Step 2 then adds to it.

## The claims you asked about

| Claim                                                         | Result                                                                                                                          |
| ------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| Shoot-out scores already reach the pipeline's database unread | **True in a trial.** They arrive as whole numbers, and the columns exist only once a shoot-out has been loaded                  |
| Old seasons fill in with no new download                      | **True in a trial.** An old season loaded by today's code showed its 4–3 after one load of a different season                   |
| Older files may lack the scores                               | **Probably less of a worry than written.** The removed import code shows they were the supplier's full answers                  |
| Going back is a plain revert                                  | **True for the data side.** The old code loaded and built normally afterwards                                                   |
| About 1,100 bytes left                                        | **True:** 1,111                                                                                                                 |
| So rearranged games must be a short list                      | **Not needed for size.** Everything new adds about 220 to 360 bytes on the 43 real seasons. A mark on every game adds 70 to 235 |
| The opening rule works                                        | **True on final dates.** I replayed 12,231 days, and no other matchweek ever had a sooner game                                  |

Two notes on size:

- The size test also pins the exact figure to within 2%, about 200 bytes, so that number may need a deliberate update.
- Its test season has no play-offs, so it won't notice what they cost.

## What it costs

- **Cheap:** the matchweek pages (the data is already on the page), the shoot-out score, the size and the way back.
- **Expensive:** 11 kinds of game in two layouts, each tested; the pop-up grid; and holding the right space for 5 to 12 rows. Extending the demo league and test files is medium-sized.
- **Risky:** touching the nightly load (findings 1 and 4), stuck games (3) and the first hours after release (2).
- **Commits you to:** a list of leagues that get the promotion line, the supplier's round names shown as they come, and a larger public data feed.

## Small changes that save the most work

1. **Use an ordinary drop-down for "Matchweek 17".** The page already uses them for league, season and team. Keyboard use, Escape, focus and the phone's own picker come free. You lose the shading of played weeks and the at-a-glance grid.
2. **Make one release with the safety check, and give the facts their own table.** This saves a second pull request, release check and wait. Press Refresh after it goes live, then check the 15 finals. The trade-off is that you don't see the data change settle on its own first. If you prefer that, keep two releases and still add the check.
3. **Keep play-off games in a separate list,** as the design implies. The table, records and projection all count through the main match list, so mixing them in would break those.

## CHECKED

- **Read:** the design, the project map, both instruction files, the eight decision records, all the code you listed, plus the caching, release, demo league and test code.
- **Ran:**
  - The real loader on seven sequences of made-up downloads.
  - A scratch copy of the data project with shoot-out columns, through load, publish build and revert.
  - Eight pages with new code on old data, in a throwaway test database.
  - Size measurements and the rule replay on the 43 live seasons.
- **State left behind:** no repository files changed. I started Postgres and left it running in case other reviewers are using it. My scripts are in `/tmp/claude-0/s/423336222043/scratchpad/sa-review/`.

## NOT CHECKED

- **The live server's database:** whether the shoot-out columns are there, and as whole numbers. I infer it from the code.
- **The supplier's play-off round names.** The live copies hold no play-off games, so "the final is the only game in its round" and the 15 winners are unproven.
- **Seasons before 2019, and 2020.** They aren't in the live copies, so the rule is untested on them.
- **Games awaiting a new date.** The copies hold only final dates.
- **The speed check.** I didn't run it. The page's own scripts are about 42 KB compressed against a 95 KB limit for all scripts, so I expect room.
- **How long Refresh takes on the Pi.**
- **What anyone has been promised,** as there is no `docs/STAKEHOLDERS.md`.
