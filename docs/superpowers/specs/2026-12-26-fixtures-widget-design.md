# Fixtures and results on the Overview: design

**Status:** Draft of 26 December 2026, waiting for the owner's approval. In conversation the owner chose the left-right pages (Option A) after trying a clickable mock-up of both versions, with every Championship game showing and the play-offs as the last page. Anything marked "my call" is a proposal.

**Lane:** Standard. It adds to a public page and to the football data. Nothing is deleted.

## Why

The Overview shows tables, charts and records, but nowhere lists the games. A visitor can't see what is on this week or what happened last week without opening one team at a time.

Play-off games are worse off. They are stored, but show only in the head-to-head between two clubs, so nothing says who went up through the Championship play-offs.

I think the wider aim is that people can follow a club's whole story as it moves between leagues. This is the first of three steps. The others are under "What comes after".

## Goals

- See this matchweek's fixtures and results on opening the Overview.
- Step back through every result and forward through every fixture of the season.
- See the play-off games, and who won promotion through them.

## Not in this step

- Promoted and relegated markers in the league table, and the Championship's own promotion and play-off places. That is step 2.
- Elo ratings that carry over between leagues. That is step 3.
- A third tab. The owner ruled it out.
- Live scores. The site updates once a night, and this doesn't change it.
- Swiping on a phone, filtering by team, and a web address for each matchweek.

## What would make it a failure

- It opens on the wrong matchweek, so people think the site is out of date.
- It names the wrong promoted club.
- The page jumps about while it loads, or gets slower to use on a phone.

## What people see

A card called **Fixtures and results**, between the league table and the projected finish.

```
Fixtures and results  [Under way]            ( < 16 )  ( Matchweek 17 v )  ( 18 > )
26 to 27 December · 6 played, 1 in play, 3 to come

Sat 26 Dec          Aston Villa (o)   2–0   (o) Leeds                 Half time 2–0
Sat 26 Dec              Everton (o)   0–2   (o) Sunderland            Half time 0–1
...
Sun 27 Dec    Manchester United (o)  16:30  (o) Nottingham Forest      Old Trafford
```

On a phone each row keeps the date, both badges, the three-letter names and the score or time. The half-time score and the ground are left out.

```
Fixtures and results
[Under way]
26 to 27 December · 6 played, 1 in play, 3 to come
( < )   ( Matchweek 17 v )   ( > )

26 Dec    AVI (o)   2–0   (o) LEE
27 Dec    MUN (o)  16:30  (o) NFO
```

The play-offs are the page after the last matchweek.

```
Fixtures and results                              ( < 46 )  ( Play-offs v )  ( End )
8 to 24 May · all played

Thu 8 May      Bristol City (o)   0–3   (o) Sheffield Utd     Semi-finals, first leg
...
Sat 24 May    Sheffield Utd (o)   1–2   (o) Sunderland                         Final

(o) Sunderland won the play-offs and went up
```

### Moving about

- **Left and right** go one matchweek back or on. At either end the button stays in place, greyed out.
- **The middle button** opens a grid of every matchweek, with played ones shaded, and "Play-offs" at the end when there are any.
- **"Back to matchweek 17"** appears whenever another page is showing.
- **A club's name** opens it on the Team tab, as elsewhere on the Overview.
- The card doesn't follow the season race's slider, and doesn't move it (my call). The slider replays the past; this card mostly answers "what's on?".

### Every game of the matchweek shows

The owner first asked for ten rows at most. A page now shows its whole matchweek: 10 games in most leagues, 12 in the Championship, 9 in the German and current French leagues, 5 in the League of Ireland.

### Which page opens

1. Leave out games that are postponed, cancelled or rearranged.
2. Of the matchweeks that still have a game to play or in play, open the one whose middle game comes first.
3. If there is none, but a rearranged game is still to come, open that game's matchweek.
4. Otherwise open the play-offs, when there are any.
5. Otherwise the season is over: open the last matchweek with a result.

A game counts as **rearranged** when it is more than five days from the middle game of its matchweek. The league table's slider already uses the same five days.

I tried steps 1 and 2 on 43 seasons of the live site's data, one day at a time, 12,307 days in all. No other matchweek ever had a game two or more days sooner than the one chosen. That test used final dates, so it doesn't cover the days between a postponement and its new date.

### What each game says

| The game is                                         | In the middle              | Beside it                                 |
| --------------------------------------------------- | -------------------------- | ----------------------------------------- |
| Played                                              | The score                  | The half-time score                       |
| To come                                             | The kick-off time          | The ground                                |
| To come, in the matchweek that opens                | The same, in bold colour   | The ground                                |
| Date known, time not fixed                          | TBC                        | The ground                                |
| Kick-off has passed, but the site has no result yet | The kick-off time          | "Result due overnight"                    |
| In play when the site last updated                  | The score so far           | "In play at the last update"              |
| Postponed, with no new date                         | "P"                        | "Postponed"                               |
| Rearranged                                          | The score or kick-off time | "Rearranged", in its original matchweek   |
| Cancelled or abandoned                              | A dash                     | "Cancelled" or "Abandoned"                |
| Decided in extra time                               | The score                  | "After extra time"                        |
| Decided on penalties                                | The score                  | "Luton won 6–5 on penalties", for example |

These labels show on a phone too, on a second line, except the half-time score and the ground. Times are in the visitor's own time zone, as on the Team tab. The winner is in bold, by penalties if it came to that. Labels can join up, as in "Semi-finals, second leg, after extra time".

The tag beside the title says **Under way** when the matchweek that opens has begun and **Up next** when it hasn't. Other pages have no tag.

### The play-offs page

- It shows for any season with play-off games. By the live site's data these are every finished Championship season from 2011/12 to 2025/26, and some seasons in Germany, France, Ireland and, once, Italy.
- Rounds have the names that the data supplier gives them. When the same two clubs meet twice in a round, the page adds "first leg" and "second leg". So the Championship's [new six-team play-offs](https://www.skysports.com/football/news/12040/13515549/championship-play-offs-efl-confirms-expansion-from-four-to-six-teams-from-2026-27-season-onwards) need no special work.
- **"… won the play-offs and went up"** shows for the Championship only, once the final has a winner. Which leagues have the line is a setting in the data project, so another promotion play-off can be added later.
- The other leagues' play-offs decide who stays up. The older ones can turn on away goals, which the scores alone don't settle. Their games are listed, with no line about the outcome, until step 2.
- An opponent from another division, such as Hamburg against Stuttgart in 2023, isn't on this page's team list. Its name and badge show, but it isn't a link.

### Without data, and while loading

- A season with no games, or whose games have no matchweek numbers, doesn't show the card.
- The card's space is kept while the page loads, so nothing below it jumps.
- If the site's data is late, the card shows what the rest of the page shows.

### For everyone

- All the controls are real buttons, reachable by keyboard. Those that turn the page are at least 44 pixels high. The grid closes with Escape, and focus goes back to the button that opened it.
- A screen reader hears "Previous: matchweek 16", full club names on a phone too, and the new matchweek's name when the page turns.
- Colour is never the only sign: every state above has words or a number.

## The data behind it

**Already on the page:** every league game with its date, score, half-time score, ground and status. Matchweeks need no new download and no new request.

**New, worked out in the data project.** Football facts live there, once ([ADR-0006](../../adr/0006-football-logic-in-dbt-marts.md)):

| Fact                                          | Why it's needed                                  |
| --------------------------------------------- | ------------------------------------------------ |
| The matchweek to open                         | The rule above, in one tested place              |
| Which games are rearranged                    | The same rule, and the label                     |
| The penalty shoot-out score                   | Two of 15 Championship finals were level (below) |
| The play-off winner that went up              | The promotion line                               |
| Which play-off games are first or second legs | The labels                                       |

**Penalties.** The site stores the 2017 and 2023 Championship finals as draws, because it reads only the match score. The shoot-out score is in the supplier's answers, and the newest good download of every season is kept for good. From the code, the nightly load already brings it into the pipeline's own database, where nothing reads it. So old seasons should fill in by themselves, with no new download. That is read from the code, not tried on the real data.

**The promoted club** is the winner of the season's last play-off game, when that game is the only one in its round and is finished: by goals, then by the shoot-out. With no clear winner, the line doesn't show. The page never guesses.

**Size.** The play-off games are few, five a season in the Championship. The season's data must stay within its size limit ([ADR-0013](../../adr/0013-season-payload-layout-and-budget.md)), which has about 1,100 bytes left. So send the rearranged games as a short list, not as a mark on every game.

## Approaches

### How the card works

1. **Pages, one matchweek at a time (chosen by the owner).** It always shows one whole matchweek, and any week is two taps away. It needs a rule for which page to open.
2. **One long list that scrolls inside the card.** Postponed games would fall naturally by date. But on a phone a thumb gets caught in the list, and the start of the season is a long way up.
3. **A Matches tab.** More room, but it hides the games behind a tap. The owner ruled it out.

### Who won a final that went to penalties

1. **Read the shoot-out score (my pick).** It is a fact, it's there the next day, and the page can show the score.
2. **Look at which league the club is in next season.** No new data, but there is no answer until the summer, and no score to show.
3. **Say only "decided on penalties".** The least work, but it leaves out the one thing people came for.

### Releasing it

1. **Two releases (my pick).** The first adds the new facts to the data, and changes nothing people see. The nightly update then fills them in. The second adds the card.
2. **One release.** New code goes live within minutes, but new facts arrive only with the next nightly update. Until then the football page would ask for data that isn't there and fail.

The first release needs the same care: the owner's own Fixtures list in the admin reads every column, so it must not break before the update either.

## Limits

- The league's own data comes once a night. On a match day the card shows kick-off times until the update at 23:45, Spain time.
- A rearranged game shows only in its original matchweek. Someone looking for this Tuesday's catch-up game won't find it on the page that opens. The table's "Next" column still shows it.
- The Overview gets longer: a heading and 10 to 12 more rows in most leagues. The exact height hasn't been measured.

## How we'll know it works

1. The card sits between the league table and the projected finish, on the Overview only.
2. In a season under way, it opens on the matchweek the rule gives, with the games to come highlighted.
3. When a whole matchweek is finished, the next one opens after that night's update.
4. A postponed or rearranged game doesn't hold the card on an old matchweek.
5. Left and right move one matchweek, stop at both ends, and reach the play-offs when there are any.
6. The grid opens any matchweek, and "Back to matchweek …" returns.
7. A 12-game matchweek shows 12 games.
8. Every row of the table under "What each game says" is right, on a computer and on a phone.
9. A finished Championship season opens on its play-offs and names the right club for all 15 stored finals, the 2017 and 2023 shoot-outs included.
10. A season with no play-offs has no play-offs page. A play-off outside the Championship lists its games with no line about promotion.
11. An opponent from another division shows by name, without a link.
12. A club's name opens it on the Team tab.
13. Everything works by keyboard, and the automatic accessibility check finds nothing.
14. The tables, charts and records above and below are unchanged, and the page stays within its size and speed limits.
15. Between each release and the next nightly update, the football page, the homepage and the admin all work.

Numbers 2 to 14 can be automatic tests on made-up seasons. Number 9 also needs a look at the live site after the second release, against a published list of winners. Number 15 needs a rehearsal with the old data and the new code together.

## Going back

Nothing is removed or rewritten. For either release, press **Revert** on its pull request and merge it. If both must go, revert the second one first. The old code ignores the extra facts.

## Not checked

- What the supplier calls each play-off round in the stored data. The owner can see it in the admin: **Fixtures**, then filter by league 40 and stage "Playoff". The design doesn't depend on the names, but the labels show them.
- That the shoot-out scores are in the live pipeline's database, as the code suggests. If they aren't, the old seasons have to be loaded once more from the kept downloads. A season brought in from the older files, before downloads were kept, may not have them at all; then the line stays off for that season.
- How the mock-up looks in dark mode.
- What visitors want first. There are no visitor numbers.
- What anyone has been promised. There is no `docs/STAKEHOLDERS.md`.

## Left to the builder

- Where the new facts live in the data project and how they reach the page, within the rules in `AGENTS.md`.
- The shoot-out columns exist only where a loaded season had a shoot-out, and their type was set by the first one loaded. The change must work on a new database and on the live one.
- Extending the made-up demo league with play-offs, a shoot-out, and a rearranged and a postponed game, so that tests and the speed check cover them.
- Spacing and exact colours, using the page's own card, buttons and colours.

## What comes after

- **Step 2, who went up and down:** letters beside clubs in a finished table (C, P, R), the right places marked in the Championship table, and outcomes for the other leagues' play-offs.
- **Step 3, Elo:** one shared rating for the two English leagues, so that a club's line carries on when it moves.

Each gets its own design.
