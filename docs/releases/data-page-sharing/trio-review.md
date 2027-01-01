# Trio review: sharing and accessibility on the football page

1 January 2027. The product advisor, UX expert and solution architect each reviewed the [design](../../superpowers/specs/2027-01-01-data-page-sharing-design.md) as it stood at commit `9e05c5a`, without seeing each other's reports. The owner then answered the questions below, and the design was updated.

**The result:** all three support it, and all three wanted changes first.

## The owner's decisions

The owner got the questions with a recommendation for each, then a shorter version in plainer words, and replied "go with your picks". The reasons are the ones given with the recommendations.

| #   | Question                                                                          | Decision                   | Reason                                                                                                                                                                      |
| --- | --------------------------------------------------------------------------------- | -------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | Who would you send a chart to first, and why?                                     | Not answered               | The owner was told that, with nobody in mind, the advice was to build only the first release with fewer previews. As they chose the recommendations, the full design stands |
| 2   | Does "accessibility" mean easier to get at, usable with a screen reader, or both? | Both                       | The design already covers both                                                                                                                                              |
| 3   | Read the supplier's terms before the build?                                       | Yes. Not done yet          | If pictures aren't allowed, a large part of the work goes                                                                                                                   |
| 4   | Three releases instead of two?                                                    | Yes                        | Undoing a bad preview then doesn't undo the reading improvements                                                                                                            |
| 5   | Replace the Link button with "Copy link" in the Share menu?                       | Yes                        | Two buttons did the same job. The menu now comes in the first release                                                                                                       |
| 6   | Leave out the Mastodon, Bluesky, WhatsApp and LinkedIn buttons for now?           | Yes                        | A copied link or the phone's share menu does the same. Each button depends on an address that another company controls                                                      |
| 7   | Save pictures in the shape on the screen?                                         | Yes                        | Much less work, and readable when saved on a phone. Ones saved on a computer stay wide                                                                                      |
| 8   | May saved pictures of the Results grid and the fixtures show real scores?         | Yes, if the terms allow it | They are pictures of what is on the page, not data files                                                                                                                    |

**Overruled:** the UX expert wanted one narrower shape for saved pictures on every device, so that ones from a computer can be read in a chat too. The product advisor wanted Enlarge in the second release. The architect's order was taken, with Enlarge in the third.

## Checked after the reviews

- **The newest matchweek counts from its first game.** Confirmed in `fct_matchweeks.sql`, so "After matchweek 24" could be untrue.
- **A season without a champion means that the top two are level,** in a league with a rule of its own. Confirmed in `dim_season_table.sql`.
- **Chrome loads any `/data` link in advance when the mouse rests on it.** Confirmed in `base.html`.
- **A picture saved at a phone's shape can be read at chat size, and a computer's can't.** Tried with the season race and the league table. The phone's shows three-letter club codes.
- **The four borrowed previews were put to the owner** before the design was written. The product advisor hadn't been given that.

## What happened to each finding

"Added" means the design now covers it. "My call" marks details that weren't in the questions the owner answered, so they need the owner's eye.

| Finding                                                                                    | Result                                                                                                                                 |
| ------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------- |
| Product 1, UX 1 and 3, Architect 1 and 8: headlines that are wrong, or contradict the page | Added: rules in order, ties, "As of" a date, and plain titles for the table's other views. The borrowed picture keeps its own headline |
| Product 2, Architect 3: the supplier's terms                                               | Decided by the owner                                                                                                                   |
| Product 3, UX 4: the phone's own share button, and addresses that go out of date           | Added                                                                                                                                  |
| Product 4, Architect B: three pull requests                                                | Decided by the owner                                                                                                                   |
| Product 5, UX: say why no raw data leaves the site                                         | Added as one sentence on "How this works". My call: the owner hasn't confirmed the reason                                              |
| Product 6: count how often links are opened                                                | Not taken up, and not put to the owner. Nobody has checked what the Pi logs                                                            |
| Product: try a preview on a throwaway page first                                           | Not taken up. The first release is small, and Revert undoes it                                                                         |
| Product: list every headline for every stored season                                       | Added, before the first release                                                                                                        |
| Product: does this go above "About me" on the public list?                                 | Not put to the owner yet. To be asked with the first release                                                                           |
| UX 2: no league or season in view after opening a link                                     | Added, with "Show the latest"                                                                                                          |
| UX 5: "Save picture" isn't clear, and may not save on an iPhone                            | Added: a separate part of the menu, and press and hold on an iPhone. My call                                                           |
| UX 6: a link to "the latest" changes later                                                 | Added: the message says so, and a fixtures link keeps its matchweek. My call                                                           |
| UX 7: three buttons are too many                                                           | Decided by the owner                                                                                                                   |
| UX 8: Enlarge does little on a phone                                                       | Added: no description, controls on one line, a hint to turn the phone, and a click enlarges the Team charts. My call                   |
| UX 9: tapping the race on a phone does nothing                                             | Added for the enlarged view, and new words for touch screens. My call                                                                  |
| UX 10: busy and failure messages, and empty charts                                         | Added                                                                                                                                  |
| UX 11: small things                                                                        | Added, except that "Bottom six" still colours three clubs in the preview, as more can't be read at chat size                           |
| Architect 2: many requests for pictures at once                                            | Added                                                                                                                                  |
| Architect 4: the matchweek's own number in the address                                     | Added                                                                                                                                  |
| Architect 5: loading the page on hover                                                     | Added: the new buttons aren't links                                                                                                    |
| Architect 6: tell the owner when drawing fails                                             | Added                                                                                                                                  |
| Architect 7: two updates in a day give the same link                                       | Added: the update's number, not the date                                                                                               |
| Architect A: save in the shape on the screen                                               | Decided by the owner                                                                                                                   |

## The reports

Word for word. Only the heading sizes are changed, and one remark is left out where marked.

### Product review: sharing and accessibility on the football page

I read the design, both sketches, the stakeholder list, the project map and the code behind them. I ran nothing. "Likely" marks my judgement: I haven't met these users.

#### POSITION: SUPPORT WITH CHANGES

The main idea is sound. Today every link shows the same mascot picture and the same words, whatever the league or club (confirmed in the code). Previews drawn by the site fix that, and they suit both aims in `STAKEHOLDERS.md`, learning and showing. Changes 1 to 4 below should be settled before approval.

#### STRONGEST ARGUMENT AGAINST

Nobody has been shown to want to share these charts: there are no visitor numbers, the owner is the main user, and the reason for doing it is a guess. For that, the design adds seven preview layouts, over a dozen headline rules, a share menu and 21 checks, all for one person to look after. The link most likely to go to somebody judging the owner's work is the home page, and it would still say "A Django playground on a Raspberry Pi".

#### CHANGES, most important first

**1. Some previews would say things that are wrong or misleading.** The design's own first sign of failure is a preview that "names the wrong leader". A revert can't take back a picture already sent.

- **"Arsenal finished top" appears in the one case where the site doesn't know.** An ended season normally has no C only when the top two are level on points in Spain or Italy. The site stays silent there because the league may crown the other club (`dim_season_table.sql`, `kpis.js`). Say "Arsenal and Chelsea finished level on 76 points" instead.
- **Two headline rows can apply at once, and nothing says which wins.** In the Premier League of 2011/12, the top two finished level and goal difference decided it. The preview could say "level on 89 points" instead of "champions". The C should win.
- **"After matchweek 24" can be untrue.** The site starts a matchweek as soon as one of its games is played, and a game played early moves the label on. So a Friday-night preview could say "after matchweek 24" with nine games to go. The page says "As it stands" here. For the latest figures, use the date: "As of 1 January 2027".
- **Borrowed pictures mislead.** For Projected finish, the design puts the card's name as the headline over the league table's picture. "Projected finish" above today's top five reads as a forecast. Keep the table's own headline in the picture, and put the card's name only in the link's title.
- **Ties are covered only at the top.** Best attack, best home record, form team, highest rating and bottom club have no rule. The sketch's own made-up league has two clubs level at the bottom on 14.

**2. Read the supplier's terms before the build, not "before the first release".** I couldn't open the page either. Search summaries of [API-Football's terms](https://www.api-football.com/terms) say that it gives no licence to publish the data in your own product, and that getting any permission needed is up to you. If that's right, it concerns the whole site today, not only pictures. But pictures spread copies that can't be recalled. It is a short read, and it could change half the scope.

**3. Cover the phone's own share button.**

- **Today:** Chrome on Android and Safari on iPhone have been reported to share the page's "canonical" address (the one the page says it counts as), not the one on screen ([WebKit report](https://bugs.webkit.org/show_bug.cgi?id=250317), [ghacks, 2018](https://www.ghacks.net/2018/02/20/chrome-64-for-android-cuts-urls-automatically-when-you-share-them/)). I have this from search summaries of old pages. If it still holds, sharing that way loses the league and club altogether, which strengthens the case for this work.
- **After the design:** changing league doesn't reload the page, and the design doesn't say that the canonical address changes too. The phone could then share the league you started on. Add that, with a check.

**4. Make it three pull requests, not two.** The first one bundles previews, the least certain part, with the reading improvements. Reverting a bad preview would take the accessibility work with it.

1. Links, landing and previews.
2. Reading: phone text, spoken labels, "Show as table" and Enlarge. They share the work of drawing charts at any size.
3. Share and "Save picture".

No waiting is needed between them.

**5. Give the reason for "no raw data leaves the site".** `STAKEHOLDERS.md` is public and says the owner cares about opening up data "instead of gatekeeping it". A visitor will likely notice the clash. The README already has a fair reason: the football data isn't ours to license. The owner should confirm that this is the reason.

**6. Add a way to see use, and a sign of failure.** The three-person test shows that people can share, not that they do. Two earlier releases promised the same test, and it hasn't happened. Links made by the button carry `show=` and `on=`, so the web server's existing log could probably count how often they are opened, with no tracking added. The count would include the owner's visits and the apps' own fetches. I haven't checked what the Pi logs.

#### ASSUMPTIONS

**Facts:** the single preview picture, and the address losing its state. **Measured by the author, not repeated by me:** the missed landing and the tiny phone text. **Guesses:** that people want to share, and why the owner wants this.

The first three are the riskiest.

| Assumption                                 | Evidence                                          | Risk if wrong                                        | Cheapest test                                                                                                                                                          |
| ------------------------------------------ | ------------------------------------------------- | ---------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| The supplier's terms allow pictures        | None. Search summaries suggest caution            | Pictures, or more, have to go                        | Read the page now                                                                                                                                                      |
| Somebody will share a chart                | None                                              | A lot of upkeep for one user                         | Ask the owner: "When did you last want to send one, and to whom?"                                                                                                      |
| Previews work in the real apps             | Search results only                               | The main benefit doesn't appear                      | A throwaway public page with the sketch and the same tags, sent on WhatsApp and Mastodon. So some of this can be tried before release, though the design says it can't |
| A preview is drawn before the app gives up | 0.35 seconds on a test machine, unknown on the Pi | The first person to paste an address gets no picture | Time one drawing on the Pi                                                                                                                                             |
| Headlines are always right                 | Five gaps above                                   | Wrong claims in other people's chats                 | List every headline for every stored season and read the odd ones                                                                                                      |

#### ALTERNATIVES

| Option                                                                          | Gains                                                              | Gives up                                                    |
| ------------------------------------------------------------------------------- | ------------------------------------------------------------------ | ----------------------------------------------------------- |
| **Don't build it; do the "About me" page first**                                | Serves "showing" most directly. The public list calls it "Next"    | Shared football links stay poor                             |
| **Words only:** each link gets its own title and sentence, and keeps the mascot | Nothing to draw, so most of the benefit for little work            | The picture, which the owner asked for                      |
| **Smallest real test:** links, landing, and previews for the race and a club    | Tests the idea with two layouts                                    | The table, fixtures, ratings and attack previews come later |
| **As designed, with my changes** (my pick)                                      | Everything the owner chose, in parts that can be undone separately | The most upkeep                                             |

**What could go without losing the outcome:**

- **The special headlines for Home, Away, Last 6 and Half time.** "League table: home games" is enough, and can't be wrong.
- **The four network buttons.** "Copy link" and the phone's own share menu do the job. Each button depends on an address that another company controls, and Mastodon's is unchecked. The owner did ask for better social sharing, so it is their call.

#### STAKEHOLDERS

- **The owner** will likely enjoy the previews and having something new to explain. Likely objections: upkeep, and that clicking a chart doesn't enlarge it, which was their own wording. The design's reason is good (a click already opens a club), but they should be told plainly. Likely first question: "Will it work in WhatsApp?" The honest answer is "not checked".
- **Someone looking at the owner's work** will likely be impressed by a preview that states a fact, and put off by one that is wrong. They still won't learn from the site that the owner is a product manager.
- **Someone who wants to learn from it or reuse it** will likely value the decision record, and ask why the data is closed.
- **A football follower** will likely gain most from readable phone text and links that land properly, more than from sharing.

`STAKEHOLDERS.md` is thin on two points: who the owner would share with, and how much upkeep is too much.

#### WHAT WOULD CHANGE MY MIND

- **Towards RETHINK:** the supplier's terms forbid pictures, or the owner can't name anybody they would send a chart to.
- **Towards the smallest version:** drawing is slow on the Pi, or the apps ignore the tags.
- **Towards full support:** the headline rules are fixed and a trial preview looks right in WhatsApp.

#### DECISIONS FOR THE OWNER

1. Why do you want this: to send charts to friends, to show your work, or to learn? _It decides what to cut._
2. By "accessibility", did you mean easier to get at, usable with a screen reader, or both? _Not having corrected the design isn't a yes._
3. Will you read the supplier's terms before the build? _I recommend yes._
4. Three pull requests instead of two? _Yes._
5. Plain headlines for the table's four other views? _Yes._
6. Keep the four network buttons? _I would leave them out at first._
7. Is this now ahead of "About me"? _Either order is fine, but the public list should match. Change the home page's preview when "About me" is done._
8. May a saved picture of the Results grid show every score? _Yes, if the terms allow it._

#### NOT CHECKED

- The live site, the Pi, any real app or phone, and the design's own measurements.
- The supplier's terms and the two pages on phone sharing: this session's network blocks those sites.
- The headline faults come from reading the code, not from running a preview.

**For the main session:**

- _(One remark to the main session is left out here, as this repository is public. It changed nothing.)_
- The design says the owner "agreed" that four cards borrow the league table's picture. What I was given shows only that those cards get no picture of their own. Unless the borrowing was put to the owner, mark it "my call".

### UX review

**VERDICT: PASS WITH CONDITIONS**

The direction is right and the previews are a big improvement. Settle findings 1 to 5 in the design before the owner approves it. Number 1 would be a BLOCK if it were built as written, because it would mislead people. All five are small changes to the text of the design.

I ran today's page with the made-up league, on computer and phone sizes. None of the new features exist yet, so where I say "mocked", I imitated the design on today's page. There are no visitor numbers, so "how many" is a judgement.

#### FINDINGS, worst first

##### Settle before approval

**1. The "Projected finish" preview would show the wrong thing.**

- **What happens:** the design puts the card's name as the headline over the league table's picture. Somebody sees "Projected finish" above a top five and takes it as the forecast. It is today's table.
- **Seen in the made-up league:** the table has Castleford 2nd and Oakridge 4th. The projection has Fenwick 2nd, Brightwater 4th and Oakridge 6th.
- **Who:** everybody who sees that link. Game state, Season records and Results grid have the same mismatch, but it is only confusing there.
- **Smallest fix:** keep the table's own headline on the picture ("Ashford Rovers lead by 5 points") and label it "League table". Put the card's name only in the title text below. This still fits what the owner agreed.

**2. People who open a link can't see which league or season they are looking at.**

- **What happens:** the link puts the card's title just under the header. The league and season are only at the top of the page, now out of sight. I mocked this with last season's table on a phone. It said "League table, After matchweek 12 · drag the slider above", with no league or season, and the slider was off the screen too.
- **Who:** nearly everybody who opens a card's link. It is worst for old seasons. An enlarged card has the same gap.
- **Smallest fix:** show "Premier League 2025/26" on the card when somebody lands on it or enlarges it. The saved picture already has this line. When a table isn't the latest, add a "Show the latest table" link, as the fixtures card does for results.

**3. Some headlines would contradict the page itself.** The Season records card works per game and breaks ties differently from the table's views.

| View   | Headline would say                      | Season records says                     |
| ------ | --------------------------------------- | --------------------------------------- |
| Home   | Castleford "have the best home record"  | Fortress: Brightwater                   |
| Away   | Northcliffe "have the best away record" | Best travellers: Ashford                |
| Last 6 | Fenwick "are the form team"             | Form team: Dunmore (level on 15 points) |

- **Who:** anybody sharing those views when clubs are level or have played different numbers of games. Made-up data exaggerates this, but ties over six games are likely in real leagues.
- **Smallest fix:** say only what the view shows, such as "Most points away: Northcliffe, 30". Name both clubs when they are level.

**4. The address, and the tags behind it, go out of date as soon as somebody changes something.**

- **Seen today:** I opened an address with `show=table&week=12&on=…`, then changed the season. The old parts stayed beside the new season. So a reload or a copied address would open matchweek 12 of the wrong season.
- **Also seen:** the "canonical" tag (which address the page counts as) and the browser tab's title don't change when the league, season or club changes. The design doesn't say that they will.
- **Why it matters:** browser makers' forums report that the phone's own Share button in Safari and Chrome sends the canonical address, not the one on screen. So somebody who switches league and shares from the browser would send the wrong league. Today they would send plain `/data`.
- **Who:** probably most people who share from a phone without using the new buttons.
- **Smallest fix:** add a rule. When the visitor changes league, season, tab, club, matchweek or view, drop the parts that no longer apply, and update the title and canonical tag. Add a test for it.

**5. "Save picture" doesn't do what it seems to do.**

- **Wrong picture:** the menu shows the dark preview directly above "Save picture", but saves a different one: the full card. On the four cards in finding 1, people see a league table and get something else.
- **May not save on a phone:** it opens the phone's share menu instead. On iPhones, developers reported that "Save Image" had gone from that menu from iOS 16.2, and I found no sign of a fix. Nothing in the design promises a save option on Android either.
- **Tiny text in a chat:** I shrank the design's trial pictures to chat size. Club names in the race came out about 3 pixels high, smaller than the 4 pixels that the design calls a fault.
- **Smallest fix:** split the menu in two. "Send a link" has the preview, captioned "How your link will look". "Save this chart" has the picture. Download it on Android, and check a real iPhone before promising Photos. Save a narrower layout, about 700 to 800 wide, so the text is larger. Show "Making the picture…" meanwhile.

##### Should fix, but needn't hold up approval

**6. A link to "the latest" opens on something else later.**

- **What happens:** the goal says links open "in the state it was shared in". A friend who taps a week later sees a different leader from the message. Fixtures are worse: "this weekend's games" opens on next weekend's. The `on=` date also looks as if it fixes the figures, and it doesn't.
- **Fix:** always write the matchweek for fixtures. Tell the sender which kind of link they have: "Link copied. It keeps up with the season" or "Link copied. It opens at matchweek 12". State that a fixtures link's `week` doesn't move the league table.

**7. Three buttons on each card is one too many.**

- **What happens:** Link and "Copy link" in Share do the same job. The design adds 24 buttons to the Overview, which already has about 160 stops for a keyboard user. On a 390-pixel phone, three mocked buttons only just fit beside "The season race". They don't fit beside "Fixtures and results".
- **Fix:** have Share and Enlarge only, with "Copy link" first in Share. That makes 15. If Link stays, name it "Copy link". The design should also say whether the buttons show words or only icons.

**8. Enlarge does little on a phone.**

- **What happens:** held upright, the card goes from 366 to 390 pixels wide, and text from 11 to 12. Sideways, the title and controls take over 100 of 390 pixels, so even 20 clubs need scrolling.
- **Fix:** hide the description when enlarged, put the controls on one line, and suggest turning the phone. The owner asked to click a chart to enlarge it. On the three Team charts a click does nothing today, so let it enlarge them.

**9. Tapping the season race on a phone does nothing today.**

- **What happens:** four simulated taps on and near the first club's line opened no club and showed no name. The text says "Hover a line". The design assumes that pressing a chart opens a club.
- **Fix:** in the enlarged view, let the first tap name the club, with a link to open it. At the least, change the words on touch screens.

**10. Some moments have no wording or behaviour.**

- The first press of Enlarge or Share on a slow connection, or when it can't load.
- The Share menu while its preview is being drawn.
- The buttons on a chart that has nothing to show ("Waiting for the first results").
- **Fix:** show a busy state and a plain failure message, and leave the buttons out until there is a chart.

**11. Small things.**

- The saved picture's date has no label. Say "Updated 1 January 2027".
- "Bottom six" gives a preview with three clubs in colour.
- "Share with another app" should say whether it sends the link or the picture.
- "Show as table" needs a "Hide table" state.

**Against STAKEHOLDERS.md:** it fits "modern", "best practice" and honest limits. "No raw data leaves the site" sits awkwardly beside "opening up data and information", so give visitors one line on why. About 15 points are marked "my call". Put the few that change what people see to the owner as plain questions.

#### WORKS WELL

- The preview reads clearly at chat size, and its headline says the point. Keep it.
- Also keep: the landing that lets go when somebody scrolls, "Show as table", labels that state the main fact, Back closing Enlarge, no outside trackers, and the plain way to undo it.

#### TEST WITH REAL PEOPLE

Findings 2, 5 and 6 need this most.

1. After opening a link: "Which league and season is this, and is it today's table?"
2. On their own iPhone and Android phone: "Save this chart to your photos." Where does it end up?
3. Can they read a saved picture in a chat without zooming?
4. A week after getting a link, does the page match what they expected?
5. What do they think each button does before they press it?

#### NOT CHECKED

- **The new features themselves,** as nothing is built. I judged the landing, the button sizes and Enlarge from mock-ups.
- **Real phones, Safari, Firefox, a screen reader, and real chat apps.** Taps were simulated in Chromium, and a real finger may behave differently.
- **Phone share buttons and iPhone "Save Image".** These come from search summaries of reports from about 2023, and I didn't open the pages.
- **Colour contrast** of the new buttons and previews, as no colours are set yet.
- **Real league data, and the speed of the Pi.**

**Sources:** [WebKit bug 250317, canonical sharing](https://bugs.webkit.org/show_bug.cgi?id=250317) · [Apple forum, Safari's share button](https://developer.apple.com/forums/thread/686701) · [WebKit bug 255544, missing "Save Image"](https://bugs.webkit.org/show_bug.cgi?id=255544) · [Apple forum, the same](https://developer.apple.com/forums/thread/729782)

**Screenshots:**

- /tmp/claude-0/s/855297626048/scratchpad/ux/land-table.png (finding 2)
- /tmp/claude-0/s/855297626048/scratchpad/ux/chat.png (finding 5)
- /tmp/claude-0/s/855297626048/scratchpad/ux/mock0.png and /tmp/claude-0/s/855297626048/scratchpad/ux/mock2.png (finding 7)
- /tmp/claude-0/s/855297626048/scratchpad/ux/enl-landscape.png (finding 8)

I changed nothing in the repository. I stopped my copy of the site. The local database was down, so I started it, and it is still running.

### Architecture review

VERDICT: PASS WITH CONDITIONS

The approach is sound and fits how the site already works. Nothing needs new stored data, a new service or anything installed on the Pi, and going back is a plain Revert. Settle findings 1 to 4 in the design before the owner approves it. Findings 5 to 8 are a sentence each. I also suggest two changes that would save work.

#### FINDINGS, worst first

**1. "After matchweek 24" will often be untrue, and the design relies on it being true.**

- Where: design lines 124 and 197, and the "before and after" sketch.
- A matchweek exists as soon as its first game is played (read in `fct_matchweeks.sql`). In the demo league, matchweek 24 has 9 of its 10 games counted, yet the sketch says "after matchweek 24". In a real season this would happen on most Saturday nights.
- The page avoids this today. It says "As it stands" and "Matchweek 24 · latest".
- For users: a chat keeps saying "lead by 5 points after matchweek 24" when the matchweek ended with a lead of 2.
- Smallest fix: the newest preview and spoken label give the date, such as "As of 1 January 2027". Keep "After matchweek 12" for earlier matchweeks only.

**2. The design doesn't say what happens when many people ask for a picture at once, or ask for an old one.**

- The website can answer 8 requests at a time (2 processes of 4, in `docs/deployment.md`). ADR-0026 exists because slow badges once used up all 8. Pictures could do the same. A Mastodon post makes many servers ask within seconds.
- "Only a few are drawn at once" doesn't say what the others do. If they wait without limit, the whole site waits. If they get the mascot, that app may keep it for weeks.
- The address changes nightly, but nothing says what yesterday's address answers. Some apps fetch the picture again later, and would then show a broken one.
- Smallest fix, as rules in the design:
  - One drawing at a time in each process.
  - A second request for the same picture waits for the first, for a few seconds at most.
  - A stand-in mascot is never stored, and browsers are told to keep it for a minute at most. Badges already work this way.
  - An old address still answers, with the current picture. A made-up version number never creates a new stored picture.

**3. The supplier's terms are to be read "before the first release". That is too late.**

- Where: design line 298.
- If the terms forbid pictures made from the data, previews and "Save picture" both go. That is most of the work.
- Smallest fix: the owner reads the two pages before the build starts.

**4. `week` in the address must be the matchweek's own number, not its place in the list.**

- The race and table count places in a list of matchweeks that have a played game. The fixtures card uses the real number. They match in the demo. If a whole round is postponed, the two differ, and they shift again when it is played.
- For users: a link to matchweek 12 could later open matchweek 13. Sent links can't be corrected.
- Smallest fix: say that `week` is the number shown on the page. Also say what the slider's "Kick-off" position writes.

**5. Hovering over a Link button would load the whole football page again.**

- I tried this in Chrome. The site tells Chrome to prepare any `/data` link that the mouse rests on (`base.html`, lines 50 to 67). Three links hovered meant three full page loads from the server.
- For users: wasted work on the Pi and on the visitor's computer, from about a dozen new buttons.
- Smallest fix: leave these links out of that rule. It is one line, plus the test in `home/tests/test_pages.py` that fixes the rule's contents.

**6. A failing picture would only be written to the log, which nobody reads.**

- Elsewhere, when a part of the football page fails, the owner gets a Telegram message (`page_failed`, ADR-0025).
- Smallest fix: do the same here. Otherwise every link could show the mascot for months unnoticed.

**7. Two updates on one day give the same link.**

- `on` is a date. If the owner refreshes by hand and the nightly update also runs that day, Mastodon keeps the earlier preview. That breaks criterion 9.
- Smallest fix: use the update's own number, which the database already has, or add it to the date.

**8. Some headlines have no rule yet.**

- Two clubs tied for best attack, best defence or highest rating.
- It isn't known whether the season is over, because those facts failed to load. An old season would then say "Arsenal lead by 5 points". Use a neutral "Arsenal are top, with 85 points".
- The fixtures preview repeats rules that live in the page's script, such as leaving moved games out of the date range. Add a check that the preview and the page agree on the demo league.
- ADR-0006 keeps football facts in the data models. Picking the top row and subtracting is fine. The new decision record should say that this is the limit.

#### WHAT IS CHEAP, EXPENSIVE AND RISKY

**Cheap**

- The Link button, titles and sentences.
- The preview's figures. All are already published, and took 7 to 26 thousandths of a second to gather here.
- Keeping pages quick while pictures are drawn. With three drawings running in the same process, a page still took about 12 thousandths of a second. So a queue (finding 2) is the danger, not the drawing itself.
- Enlarge, if the card itself is made larger and not copied.

**Expensive**

- Six preview designs with about ten headline cases.
- Teaching the fixed-size charts to draw at any size. Attack vs defence and the three club charts each have one built-in size today. Only the season race adapts.
- Saving a computer-shaped picture from a phone (see suggestion A).

**Risky**

- Landing on the right card while the page is still filling in.
- "Save picture" on iPhones. Phones only allow sharing just after a tap, so the picture should be made when the Share menu opens, not when "Save picture" is pressed.
- The 4 KB allowance for scripts. Addresses, landing, buttons, labels and resizable charts must all fit. Measure after the first chart.

**With ten times the use:** I count about 400 different pictures for a full 20-club season. With about 110 seasons stored (my reading of the project map), that is roughly 44,000. So "drawn when asked for, with a limit" is right, and drawing them all in advance would be wrong. The web server's limit on badge requests won't cover pictures, so finding 2's rules are the only protection.

#### TWO CHANGES THAT WOULD SAVE WORK (the owner decides)

**A. Save the picture in the shape on screen, only sharper.**

- As designed, a phone saves a computer-shaped picture. The code can hold only one race and one table at a time, so each chart would need a second, hidden copy.
- The result also reads badly where it will be sent. The sketch is 1,419 pixels wide. On a phone 390 wide, its club names would be about 4 pixels high, which is the fault this work sets out to cure.
- What it costs: a phone's picture has short club codes and fewer table columns, and sizes differ between devices. Criterion 16 would change.
- I recommend it. Ask the ux-expert too.

**B. Three pull requests, not two.**

1. Links, landing and previews.
2. Charts that draw at any size, readable phone text, spoken labels and "Show as table".
3. Enlarge, Share and "Save picture".

The first release as designed holds over half the criteria and the parts that are hardest to test before going live. This split needs no waiting between releases.

#### WHAT IT COMMITS THE PROJECT TO

- **The address words are permanent.** `show=race`, `week` and the rest must work for as long as sent links exist.
- **Every new card costs more:** a preview or a stand-in, a headline, a table, a spoken label and a saved-picture check.
- **Six charts are drawn twice,** once by the page and once by the site. A change to one needs a look at the other.
- **Search engines will see each season and club as its own page.** Today a test makes them all count as `/data` (`home/tests/test_site_files.py`), so that test must be changed on purpose.

#### CHECKED

- **Read:**
  - the design, both sketches, the stakeholders, the project map and `AGENTS.md`
  - ADRs 0006, 0008, 0013, 0019, 0020, 0022 and 0026, and the end of 0025
  - the web server and NGINX parts of `/home/user/beara_bones/docs/deployment.md`
  - the football page's view, figures, template and main scripts
  - the matchweek model
- **Ran, on the demo league:**
  - the page in Chrome, with the hover test
  - the time to gather figures and to draw a rough preview (about 0.15 seconds here; the design's took 0.35)
  - pages loading while pictures were drawn
  - the page's download size: about 166 KB by my count, against a limit of 260 KB
- **Pillow can draw text here,** and the lockfile has a ready-made version for the Pi's type of processor.
- I stopped my server. Git shows no changes. Running the site refreshed its ignored cache folder.

#### NOT CHECKED

- Anything on the real Pi, including drawing time.
- Real previews in any app. What I say about apps fetching again later is general knowledge, not tested.
- Safari, Firefox, real phones and the "Save picture" trial. I didn't repeat the design's test.
- The supplier's terms.
- Whether 4 KB of script is enough. Nothing is built to measure.
- A season with a wholly postponed round. Finding 4 comes from reading the code.
