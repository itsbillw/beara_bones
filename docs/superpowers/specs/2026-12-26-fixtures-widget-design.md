# Fixtures and results on the Overview: design

**Status:** Approved by the owner on 26 December 2026, with the five additions made after the trio review. The build plan is in git: `git show f9398f3:docs/superpowers/plans/2026-12-26-fixtures-widget.md`. The owner chose the left-right pages from a clickable mock-up, then said yes to all four recommendations from the review. The reports, decisions and reasons are in the trio review, also in git: `git show f9398f3:docs/releases/fixtures-widget/trio-review.md`. Anything marked "my call" is a proposal the owner hasn't ruled on.

**Lane:** Standard. It adds to a public page and to the football data. Nothing is deleted, and the nightly download doesn't change.

## Why

The Overview shows tables, charts and records. The Results grid near the bottom has every game, but by club, not by week. So a visitor can't easily see what is on this week or what happened last week.

Play-off games are stored, but show only in the head-to-head between two clubs. And nothing says which clubs went up or down at the end of a season.

I think the wider aim is that people can follow a club's whole story as it moves between leagues. This is the first of three steps. The others are under "What comes after".

## Goals

- See this matchweek's fixtures and results on the Overview, and get to them in one tap from the top of the page.
- Step back through every result and forward through every fixture of the season.
- See the play-off games.
- See every club that went up or down at the end of a season.

## Not in this step

- Letters beside clubs in the league table, and the Championship's own promotion and play-off places. That is step 2.
- Elo ratings that carry over between leagues. That is step 3.
- Penalty shoot-out scores. The page says "Decided on penalties".
- Points deductions. See "Limits".
- A third tab. The owner ruled it out.
- Live scores. The site updates once a night, and this doesn't change it.
- Swiping on a phone, filtering by team, and a web address for each matchweek.

## What would make it a failure

- It opens on the wrong matchweek, so people think the site is out of date.
- It names the wrong club as going up or down.
- It stops the nightly update, or takes the football page down.
- The page jumps about, or gets slower to use on a phone.

## What people see

A card called **Fixtures and results**, between the league table and the projected finish.

A matchweek under way, on a computer:

```
Fixtures and results  [Under way]      ( < 16 )  ( Matchweek 17 · 26 to 27 Dec v )  ( 18 > )
26 to 27 December · 6 played, 1 in play, 3 to come

Sat 26 Dec          Aston Villa (o)   2–0   (o) Leeds                 Half time 2–0
Sat 26 Dec              Everton (o)   0–2   (o) Sunderland            Half time 0–1
...
Sun 27 Dec    Manchester United (o)  16:30  (o) Nottingham Forest      Old Trafford
```

Between matchweeks, which is most days. The link to the last results is new:

```
Fixtures and results  [Up next]        ( < 17 )  ( Matchweek 18 · 29 to 30 Dec v )  ( 19 > )
29 to 30 December · 10 to come                              See matchweek 17's results

Tue 29 Dec            Hull City (o)  19:30  (o) Leeds                   MKM Stadium
Tue 29 Dec            Tottenham (o)  19:30  (o) Brighton     Tottenham Hotspur Stadium
...
```

On a phone the arrows sit straight under the title, so they stay put when the page turns. Each row keeps the date, both badges, the three-letter codes and the score or time. The half-time score and the ground are left out.

```
Fixtures and results
( < )  ( Matchweek 18 · 29 to 30 Dec v )  ( > )
[Up next]  29 to 30 December · 10 to come
See matchweek 17's results

29 Dec    HCI (o)  19:30  (o) LEE
29 Dec    TOT (o)  19:30  (o) BRI
```

The play-offs are the page after the last matchweek:

```
Fixtures and results                       ( < 46 )  ( Play-offs · 8 to 24 May v )  ( End )
8 to 24 May · all played

Thu 8 May      Bristol City (o)   0–3   (o) Sheffield Utd     Semi-finals, first leg
...
Sat 24 May    Sheffield Utd (o)   1–2   (o) Sunderland                         Final

Went up:    (o) Leeds   (o) Burnley   (o) Sunderland (won the play-offs)
Went down:  (o) Luton   (o) Plymouth   (o) Cardiff
```

### Moving about

- **Left and right** go one matchweek back or on. At either end the button stays in place, greyed out.
- **The middle button** is the browser's ordinary drop-down list, like the ones for league and season. It lists every matchweek with its dates, then "Play-offs" when there are any.
- **"See matchweek 17's results"** shows on the page that opens, when none of its games has started. It goes to the matchweek played most recently.
- **"Back to matchweek 18"** shows on every other page, in the same place.
- **A club's name** opens it on the Team tab, as elsewhere on the Overview. The tap area is the full height of the row. Coming back, the card is still on the same matchweek. Changing league or season starts it afresh.
- **The first tile at the top of the page** ("Latest: Matchweek 17") jumps to the card. On a phone the card starts nearly four screens down.
- The card doesn't follow the season race's slider, and doesn't move it (my call). The slider replays the past; this card mostly answers "what's on?".

### Every game of the matchweek shows

The owner first asked for ten rows at most, then chose to show every game: 10 in most leagues, 12 in the Championship, 9 in the German and current French leagues, 5 in the League of Ireland.

### Which page opens

1. Leave out any game that is postponed, cancelled or rearranged. Also leave out any that kicked off more than two days before the last download and still has no result.
2. Of the matchweeks that still have a game to play or in play, open the one whose middle game comes first.
3. If there is none, but a rearranged game is still to come, open that game's matchweek.
4. Otherwise open the play-offs, if one of their games is still to come, or if this is the Championship.
5. Otherwise open the last matchweek with a result.

A game counts as **rearranged** when it is more than five days from the middle game of its matchweek. The league table's slider already uses the same five days.

The two-day limit in step 1 stops a suspended game, or one whose result never arrives, from holding the card on an old matchweek for weeks. The review showed that happening without it. It counts from the download, not from today's date, so tests always give the same answer.

Step 4 opens a finished Championship season on its play-offs, as in the mock-up. Other leagues' play-offs are about staying up, so those seasons open on the last matchweek, with the play-offs one tap on (my call, following two of the reviewers).

Steps 1 and 2 were tried on 43 seasons of the live site's data, one day at a time. No other matchweek ever had a game two or more days sooner than the one chosen. That used final dates and didn't include the two-day limit, so it doesn't cover the days between a postponement and its new date.

### What each game says

| The game is                                         | In the middle            | Beside it                               |
| --------------------------------------------------- | ------------------------ | --------------------------------------- |
| Played                                              | The score                | The half-time score                     |
| To come                                             | The kick-off time        | The ground                              |
| To come, in the matchweek that opens                | The same, in bold colour | The ground                              |
| Date known, time not fixed                          | TBC                      | The ground                              |
| Kick-off has passed, but the site has no result yet | The kick-off time        | "Result not in yet"                     |
| In play when the site last updated                  | The score so far         | "In play at the last update"            |
| Suspended or interrupted                            | The score so far         | "Suspended"                             |
| Postponed, with no new date                         | "P"                      | "Postponed"                             |
| Rearranged                                          | The score or time        | "Rearranged", in its original matchweek |
| Cancelled or abandoned                              | A dash                   | "Cancelled" or "Abandoned"              |
| Awarded, or a walkover                              | The score                | "Awarded"                               |
| Decided in extra time                               | The score                | "After extra time"                      |
| Decided on penalties                                | The score                | "Decided on penalties"                  |

These labels show on a phone too, on a second line, except the half-time score and the ground. Times are in the visitor's own time zone, as on the Team tab. The winner is in bold; after penalties, neither club is. Labels can join up, as in "Semi-finals, second leg, after extra time".

**The line under the title** counts every game of the page once: "6 played, 4 awaiting results", or "9 to come, 1 postponed". "Awaiting results" means kick-off has passed and the site has no result.

**The tag** says "Under way" when the matchweek that opens has begun and "Up next" when it hasn't. Other pages have no tag.

**"Dates and times can change"** shows on every page after the one that opens. The supplier gives far-off matchweeks one kick-off time for every game, which looks like a stand-in: 180 of the Premier League's 213 games still to come are like that.

**"Also coming up: Everton v Fulham, Tue 12 January (matchweek 15)"** shows under the games on the page that opens, when a rearranged game from another matchweek is due before this one ends (my call). Without it, the "Next up" tile at the top could name a game that the card leaves out.

### Who went up and down

- **How it's worked out:** from the leagues the clubs play in next season. A club **went up** if it is then in the league above. It **went down** if it is then in neither its old league nor the league above. The only league above that the site has is the Premier League, above the Championship.
- **Where it shows:** under the games on the last matchweek and on the play-offs page, clubs in table order. The Championship has both lines. Other leagues have "Went down" only.
- **The play-offs' part:** a club that went up and played in the play-offs is marked "(won the play-offs)". One that went down and played in them is marked "(lost the play-offs)".
- **Before next season's fixtures are in,** a finished season says "Clubs going up and down will show here once next season's fixtures are in". For the Championship, that means both English leagues. A half-loaded season must never name anyone.

I tried this on all 102 stored seasons that have a next season. The Championship gave three up and three down in all 15 seasons, with each play-off winner among them, including the 2017 and 2023 finals that went to penalties. The other leagues gave between one and four going down.

### The play-offs page

- It shows for any season with play-off games. By the live site's data these are every finished Championship season from 2011/12 to 2025/26, and some seasons in Germany, France, Ireland and, once, Italy.
- Rounds have the names that the data supplier gives them. When the same two clubs meet twice in a round, the page adds "first leg" and "second leg". So the Championship's [new six-team play-offs](https://www.skysports.com/football/news/12040/13515549/championship-play-offs-efl-confirms-expansion-from-four-to-six-teams-from-2026-27-season-onwards) need no special work.
- Outside the Championship it says "These games decide who plays in this league next season", so nobody takes them for a title decider.
- An opponent from another division, such as Hamburg against Stuttgart in 2023, isn't on this page's team list. Its name and badge show, but it isn't a link.
- **A note for 2025/26** (my call). Southampton beat Middlesbrough in that semi-final, yet Middlesbrough played the final, because [Southampton were expelled](https://global.espn.com/football/story/_/id/48818048/southampton-expelled-championship-playoffs-spygate-middlesbrough). Without a word on it, visitors would think the site is wrong. The note reads: "Southampton won their semi-final but were then expelled, so Middlesbrough played in the final."

### Changes elsewhere on the page

- **Club codes.** Seven pairs of clubs share a three-letter code, so a phone would show "SRO 2–0 SRO". At least one club of each pair gets a new code, everywhere codes are used, the phone league table included. The codes are my call:

  | Pair                             | Today | Becomes     |
  | -------------------------------- | ----- | ----------- |
  | Blackburn and Blackpool          | BLA   | BLA and BPL |
  | Drogheda United and Dundalk      | DUN   | DRO and DUN |
  | Malaga and Mallorca              | MAL   | MGA and MAL |
  | Monaco and Montpellier           | MON   | MON and MTP |
  | Nancy and Nantes                 | NAN   | NCY and NAN |
  | Shamrock Rovers and Sligo Rovers | SRO   | SHA and SLI |
  | Valencia and Valladolid          | VAL   | VAL and VLD |

- **Two tiles at the top** would contradict the card (my call). "Live now" becomes "In play at the last update". "Season complete" becomes "League games complete" while play-off games are still to come.

### Without data, and while loading

- A season with no games, or whose games have no matchweek numbers, doesn't show the card.
- The card's space is kept while the page loads, so nothing below it jumps.
- If the new facts aren't in the site's data yet, the page shows without the card, and everything else works as today.
- If the site's data is late, the card shows what the rest of the page shows.

### For everyone

- All the controls are real buttons, links and lists, reachable by keyboard. Those that turn the page are at least 44 pixels high.
- When "See matchweek 17's results" or "Back to matchweek 18" is pressed and goes away, focus moves to the drop-down. The arrow that greys out at either end keeps focus.
- A screen reader hears "Previous: matchweek 16", full club names on a phone too, and the new matchweek's name when the page turns.
- Colour is never the only sign: every state above has words or a number.
- The codes show in full on the narrowest phones, 320 pixels wide. Grey text on highlighted rows meets the 4.5 to 1 contrast rule; today's grey just misses it.

## The data behind it

**Already on the page:** every league game with its date, score, half-time score, ground and status.

**New, worked out in the data project.** Football facts live there, once ([ADR-0006](../../adr/0006-football-logic-in-dbt-marts.md)):

| Fact                                          | Why it's needed                     |
| --------------------------------------------- | ----------------------------------- |
| The matchweek to open                         | The rule above, in one tested place |
| Which games are rearranged                    | The same rule, and the label        |
| Which play-off games are first or second legs | The labels                          |
| For each club and season: went up, went down  | The two lines, and step 2's letters |

Three short hand-written lists go beside them: which league is above which, the eight new codes, and notes such as the one on Southampton.

**Nothing new is downloaded or loaded.** All of it comes from games already stored. The review found that adding shoot-out scores in the usual way would have stopped the nightly update for every league. This design doesn't touch that part.

**The new facts must never stop the nightly update.** All leagues are published together or not at all. So anything odd in them raises a warning and leaves that line off the page. A new pair of clashing codes is a warning too.

**In tables of their own,** not as new columns on existing ones. Otherwise the owner's Fixtures list in the admin would fail between the release and the next update.

**Play-off games travel in a list of their own.** The table, the records and the projection all count through the main list of games, and must not count these.

**Size.** The season's data has about 1,100 bytes left under its limit ([ADR-0013](../../adr/0013-season-payload-layout-and-budget.md)). The review measured the additions, as first designed, at about 220 to 360 bytes. The two lines need only a few club numbers, so I expect them to fit too.

## Approaches

### How the card works

1. **Pages, one matchweek at a time (chosen by the owner).** It always shows one whole matchweek, and any week is two taps away. It needs a rule for which page to open.
2. **One long list that scrolls inside the card.** Postponed games would fall naturally by date. But on a phone a thumb gets caught in the list, and the start of the season is a long way up.
3. **A Matches tab.** More room, but it hides the games behind a tap. The owner ruled it out.

### How to pick a matchweek

1. **An ordinary drop-down list with dates (chosen by the owner after the review).** It works by keyboard and with the phone's own picker, and the dates help people find a week. It is also the cheapest.
2. **The pop-up grid of numbers in the mock-up.** Every week at a glance, with played weeks shaded. But it has no dates, is faint to read, and needs its own keyboard and closing behaviour.

### Who went up and down

1. **Compare with next season's leagues (chosen by the owner after the review).** It names every club, not only the play-off winner, and needs no new download. It is right even where points were deducted. The newest season has no answer until the next one is loaded.
2. **Name the play-off winner from the final's score and shoot-out.** There the next day, with the shoot-out score. But it leaves out the other five clubs, Leeds in 2025 among them, and changes the riskiest part of the nightly update.
3. **Matchweeks only, and leave all of this to step 2.** The smallest version, but the play-offs stay hidden for longer.

### Releasing it

1. **One release, with the card hidden until its data arrives (chosen by the owner after the review).** One pull request and one release check. The page works before and after the data comes.
2. **Two releases, data first.** The data change settles on its own before anyone sees it. But it is safe only if an update succeeds in between, so it needs the same check anyway.

## Releasing it, step by step

1. The owner merges the pull request. The new code goes live within minutes. The page works as it did, without the card.
2. The owner opens `/data` to see that it still works. The server's own check after a release doesn't look at that page.
3. In the daytime, the owner signs in, presses **Refresh pipeline** at the top of the football page and waits for it to finish. The card then appears. There is no need to wait for 23:45.
4. The owner opens this season, a finished Championship season and a finished Bundesliga season.

If the refresh fails, the site keeps yesterday's data and the page stays as it was.

## Limits

- Scores come once a night. On a match day the card shows kick-off times until the update at 23:45, Spain time.
- A rearranged game shows only in its original matchweek, apart from the "Also coming up" line.
- After a season ends, the card stays on it until the owner switches seasons in the admin, as the rest of the page does.
- **The table can disagree with the card.** The site ignores points deductions. In 2019/20 its table has Barnsley in the bottom three and Wigan 13th, but Wigan went down after losing 12 points. The card gets this right, just below a table that has it wrong.
- "Went down" really means "isn't there next season". A club that left for another reason, such as money, would read the same.
- The phone page gets about 7% longer. In the mock-up the card is about 600 pixels tall on a computer and 650 on a phone.

## How we'll know it works

1. The card sits between the league table and the projected finish, on the Overview only.
2. In a season under way, it opens on the matchweek the rule gives, with the games to come highlighted.
3. When a whole matchweek is finished, the next one opens after that night's update, with a link to the finished one's results.
4. A postponed, rearranged or suspended game, or one with no result after two days, doesn't hold the card on an old matchweek.
5. Left and right move one matchweek, stop at both ends, and reach the play-offs when there are any. The arrows don't move when the page turns, at 390, 360 and 320 pixels wide as well as on a computer.
6. The drop-down lists every matchweek with its dates and opens any of them. "Back to matchweek …" returns.
7. A 12-game matchweek shows 12 games.
8. Every row of the table under "What each game says" is right, on a computer and on a phone, and the counts under the title add up to the number of games.
9. Every finished season with a next season names the clubs that went up and down. The Championship has three of each in all 15 seasons, the 2017 and 2023 play-off winners and Wigan in 2020 included.
10. A finished season with no next season, or only part of one, names nobody and says why.
11. A finished Championship season opens on its play-offs. Finished seasons elsewhere open on the last matchweek.
12. A season with no play-offs has no play-offs page.
13. A play-off opponent from another division shows by name, without a link.
14. A club's name opens it on the Team tab, and the card is on the same matchweek afterwards.
15. No two clubs in a season share a code, and codes show in full at 320 pixels wide.
16. A rearranged game due before the opening matchweek ends shows under "Also coming up".
17. The first tile jumps to the card, and no tile contradicts it.
18. Everything works by keyboard without losing the reader's place, and the automatic accessibility check finds nothing.
19. The tables, charts and records above and below are unchanged, apart from the codes, and the page stays within its size and speed limits.
20. With the new code and the old data, the football page, its data feeds, the homepage and the admin all work, and the card is absent. It appears after the next update.
21. An oddity in the new facts doesn't stop the nightly update.

Numbers 1 to 21 can be automatic tests on made-up seasons. Number 9 also needs a look at the live site after the release, against published lists.

### Is it useful?

There are no visitor numbers, so this needs people. After the release, the owner asks three of them to use the page unaided:

- "What's on this weekend?"
- "How did your team get on last weekend?"
- "Which clubs went up from the Championship in 2025?"

It worked if all three can answer. It didn't if they scroll past the card, or say the site is wrong or out of date.

## Going back

Nothing is removed or rewritten. Press **Revert** on the pull request and merge it. The card goes at once. The old codes come back with the next update, or a press of **Refresh pipeline**. The old code ignores the extra tables.

## Not checked

- What the supplier calls each play-off round in the stored data. The owner can see it in the admin: **Fixtures**, then filter by league 40 and stage "Playoff". The design doesn't depend on the names, but the labels show them.
- The clubs going down in the other leagues against a published list. They look right to me, no more than that.
- That the identical kick-off times are stand-ins. It is a guess from their pattern.
- How long a refresh takes on the Raspberry Pi.
- Dark mode, a real phone and a real screen reader.
- The mock-up still shows the older version: the grid, and no "Up next" page.
- What anyone has been promised. There is no `docs/STAKEHOLDERS.md`.

## Left to the builder

- How the new facts are split into tables and reach the page, within the rules in `AGENTS.md`. Several documents and a test say there are 12 published tables; they need updating.
- How to tell that a next season is complete enough to use.
- For up to 10 minutes after a release, the new page code can meet data saved by the old code. Tie the saved copy to the release, as the page's other cache already is.
- One size test expects the exact figure to within 2%. If it must change, change it on purpose and say so. Its test season has no play-offs, so measure one that has.
- Extending the made-up demo league with play-offs, a game decided on penalties, a next season, and a rearranged, a postponed and a suspended game, so that tests and the speed check cover them.
- Spacing and exact colours, using the page's own card, buttons and colours.

## What comes after

- **Step 2, letters and points deductions in the table:** C, P and R beside clubs in a finished table, and the right places marked in the Championship table. It reads the facts this step stores.
- **Points deductions** go with step 2, because the letters look wrong beside a table in the wrong order. The owner suggested an asterisk on the club's row and a short footnote under the table. My proposal is to take the points off as well, since readers expect an asterisk to mean that. A footnote works on a phone, where there is no mouse to hover with. It needs one more short hand-written list: club, season, points, date and reason. It matters today too: press reports say Southampton lose four points this season, and the site's table shows all 39 they won.
- **Step 3, Elo:** one shared rating for the two English leagues, so that a club's line carries on when it moves.

Each gets its own design.
