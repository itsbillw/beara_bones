# A correct league table, and ratings that follow a club: design

**Status:** Draft, waiting for `/trio-review` and the owner's approval. On 27 December 2026 the owner asked for one bundle, agreed to the three parts below, and chose the hand-kept list of points deductions. "My call" marks a choice the owner hasn't seen.

**Lane:** Standard. It changes a public page and the football data. Nothing is deleted, and the nightly download doesn't change.

## Why

The [fixtures card](2026-12-26-fixtures-widget-design.md) went live on 27 December. This is everything it left for later, in one design, one build and one release, because it all changes the same page.

I think the wider aim is still that people can follow a club's whole story as it moves between leagues.

## What I found

I checked this on the live site's data, from 2010/11 to today.

- **Two tables are wrong today.** Southampton should have four points fewer (8th, not 6th) and Marseille one fewer (still 2nd).
- **Six past Championship seasons show the wrong bottom three:** 2011/12, 2019/20, 2020/21, 2021/22, 2022/23 and 2025/26. With the known deductions taken off, all six match the clubs that really went down.
- **Championship play-offs have changed.** From 2026/27 they take six clubs, 3rd to 8th, instead of four. So the coloured places must depend on the season.
- **The red relegation places are wrong in two other leagues.** France had 20 clubs until 2022/23, but we colour 17th and 18th in every season. Ireland colours the bottom three, but only 10th goes down directly and 9th plays off. An R beside a club would make this obvious.
- **A club's rating stops when it changes league.** 35 clubs have played in both English leagues since 2010.
- **One shared English rating is as accurate as two, not better.** I told the owner "slightly better". A fairer test, on seasons not used to choose the numbers, found no difference that I can measure. The reason to do it is the unbroken line.

## Goals

- The table shows the points each club really has, at every matchweek.
- A finished season shows who won it, who went up and who went down.
- The coloured places are right for the season on show.
- A club's rating runs unbroken through both English leagues.
- The fixtures card says how often it updates, and loses its small faults.

## Not in this step

- **Spain's and Italy's tie-break rules.** Both look at the games between level clubs first. A few places will still differ from the official table.
- **European places in past seasons.** They stay as they are today, and I haven't checked them.
- **France 2019/20,** which was stopped early and settled on points per game. Our table still ranks it by points.
- Finding new deductions automatically.
- Anything to do with the vault, the server or security. The one open security item gets its own small release.
- Swiping, larger text on phones, the card growing slightly while it loads, and the faint outline on a greyed arrow.

## What would make it a failure

- It takes points off the wrong club, or for the wrong season.
- It marks the wrong club as champion, promoted or relegated.
- A new ruling is missed for months, while the page looks sure of itself.
- It stops the nightly update, or takes the football page down.

## Part 1: a correct table

### What people see

A finished season:

```
League table                                    [Overall] Home  Away  Form  Half time
As it stands

 1   Leeds         C    46  ...  93
 2   West Brom     P    46  ...  83
 3   Brentford          46  ...  81
 4   Fulham        P    46  ...  81
...
22   Charlton      R    46  ...  48
23   Wigan *       R    46  ...  47
24   Hull City     R    46  ...  45

[] Automatic promotion   [] Promotion play-offs   [] Relegation
C champion · P promoted · R relegated
* Wigan: 12 points taken off (went into administration)
```

This season, which has no letters yet:

```
 8   Southampton *      23  ...  35

* Southampton: 4 points taken off (spied on opponents' training)
```

On a phone the letter and the asterisk sit beside the three-letter code. The footnote is the only explanation, because a phone has no hover.

### The letters

- **C** is the club in first place once every league game is over. This is what the "Champions" tile already uses.
- **P** and **R** are the clubs that the fixtures card lists under "Went up" and "Went down". They appear at the same moment, once next season's fixtures are in. A play-off winner gets P.
- In the Championship the first club is both champion and promoted. It shows C only, and the key says "C champion (also promoted)" there. (My call.)
- Letters show only in the Overall view, at the last matchweek. The coloured places already work only in that view.
- A letter is never colour alone. A screen reader says "champion", "promoted" or "relegated".
- The key shows only the letters in use.

### The coloured places

| League            | Seasons            | Places                                                             |
| ----------------- | ------------------ | ------------------------------------------------------------------ |
| Championship      | to 2025/26         | 1–2 Automatic promotion, 3–6 Promotion play-offs, 22–24 Relegation |
| Championship      | from 2026/27       | 1–2 Automatic promotion, 3–8 Promotion play-offs, 22–24 Relegation |
| Ligue 1           | to 2015/16         | 18–20 Relegation                                                   |
| Ligue 1           | 2016/17 to 2021/22 | 18 Relegation play-off, 19–20 Relegation                           |
| Ligue 1           | 2022/23            | 17–20 Relegation                                                   |
| Ligue 1           | from 2023/24       | 16 Relegation play-off, 17–18 Relegation (as today)                |
| League of Ireland | all, from 2019     | 1–4 Top four (as today), 9 Relegation play-off, 10 Relegation      |

- Every other row of the list stays as it is.
- The French and Irish rows fit who went down in our data. The French rows come from that and from general knowledge. The builder confirms each one from a source before using it.
- The places also feed the projected finish, the position chart and the Team tab. Those follow by themselves.
- The Championship's two new places need their own names in the data, but reuse the two colours of the European places. (My call.)

### Points deductions

- **A list we keep by hand,** in the project beside the season notes. Each row has the league, the season, the club's id and name, the points taken off, the date it applies from, the reason in a few plain words, and a link to the source. The link is kept and not shown.
- **Points given back** are a row of their own with a minus. Everton's 2023/24 is three rows: 10 off, 4 back, 2 off.
- **When a deduction counts.** It counts from the first matchweek that ends on or after its date. One set before the season counts from the start. The latest table always includes every row, even one dated after the last game. Wigan's 2019/20 deduction came after the final day.
- **Where it counts.** The Overall view and everything drawn from it: the season race, the "Top of the table" tile, the projected finish, the Team tab and the homepage's top clubs. The Home, Away, Form and Half time views don't change and show no asterisk.
- **The footnote** has one line per club, with the net points at the matchweek on show. If everything was given back, there is no asterisk.
- **Points can go below zero.** Derby stood at minus 3, and Sheffield Wednesday at minus 10. The table shows "−3" with no bar, and the points race starts its scale low enough to show the line.
- **The season race's hover box** says "12 points taken off" at the matchweek it happened.
- **"Points per game" on the Team tab** stays as won on the pitch, so it still agrees with the Home and Away tiles beside it. "On pace for" takes the deduction off, and says so: "On pace for 74 pts, after 4 taken off". (My call.)
- **Expected points** are compared with the points won on the pitch. Otherwise a fine for bad accounts would look like bad luck. (My call.)

### Notes for the two tables that still look wrong

Two seasons keep an R outside the red places. Each gets one line under the table, from the season notes we already keep. (My call.)

- La Liga 2014/15: "Elche finished 13th but were relegated over unpaid taxes, so 18th place stayed up."
- La Liga 2025/26: "Osasuna, Mallorca and Levante finished level on points. Spain separates them by the games between them, so Mallorca were relegated."

### A check that a deduction isn't missing

Each night, the update compares who went down with who finished at the bottom, for every finished season where next season is known. A difference that no table note explains shows as a warning in Dagster, the tool that runs the nightly update, beside the two that the fixtures card added. It never stops the update, and nobody is sent a message ([ADR-0027](../../adr/0027-fixtures-facts-warn-and-never-block.md)). The guide for starting a new season already tells the owner to look for those two each summer, so this one joins them. (My call.)

It would have caught all six Championship seasons. A note about the play-offs, like the one 2025/26 already has, doesn't count as an explanation: only a note about the table does. So the notes need to say which of the two they are for, and a season can have one of each.

It can't catch a new ruling in the current season. The owner or a visitor has to notice that one. The guide will say how to add a row: change one line, merge it, and the table is right after that night's update.

### The deductions to load

These come from summaries of web search results, because this session's network couldn't open the articles. Every row has an amount, a date and a source.

**How the builder confirms a row:** a named source gives the amount, and the club's final points and place then match a published final table. A search summary of either is enough, since the network may not open the page itself.

- **If the amount is sure but the date isn't,** the row goes in with the best date we have. The final table is right, and at worst a matchweek or two in the middle is off.
- **If the amount can't be confirmed,** the row is left out and the owner is told. That is a known gap and doesn't hold up the release.
- **Eight seasons must be right before release:** the six Championship ones above, and this season's Championship and Ligue 1.

| Season                 | Club                | Points and dates                                                                | Reason to show                                 |
| ---------------------- | ------------------- | ------------------------------------------------------------------------------- | ---------------------------------------------- |
| Premier League 2023/24 | Everton             | 10 off, 17 Nov 2023; 4 back, 26 Feb 2024; 2 off, 8 Apr 2024                     | broke spending rules                           |
| Premier League 2023/24 | Nottingham Forest   | 4 off, 18 Mar 2024                                                              | broke spending rules                           |
| Championship 2011/12   | Portsmouth          | 10 off, 17 Feb 2012                                                             | went into administration                       |
| Championship 2018/19   | Birmingham          | 9 off, 22 Mar 2019                                                              | broke spending rules                           |
| Championship 2019/20   | Wigan               | 12 off, after the last game                                                     | went into administration                       |
| Championship 2020/21   | Sheffield Wednesday | 12 off, from the start; 6 back, 4 Nov 2020                                      | broke spending rules                           |
| Championship 2021/22   | Derby               | 12 off, 22 Sep 2021; 9 off, 16 Nov 2021                                         | went into administration; broke spending rules |
| Championship 2021/22   | Reading             | 6 off, 17 Nov 2021                                                              | broke spending rules                           |
| Championship 2022/23   | Reading             | 6 off, 4 Apr 2023                                                               | broke spending rules                           |
| Championship 2022/23   | Wigan               | 3 off, 20 Mar 2023; 3 off, 19 May 2023, after the last game                     | paid wages late                                |
| Championship 2024/25   | Sheffield United    | 2 off, from the start                                                           | paid other clubs late                          |
| Championship 2025/26   | Sheffield Wednesday | 12 off, 24 Oct 2025; 6 off, 1 Dec 2025                                          | went into administration; missed payments      |
| Championship 2025/26   | Leicester           | 6 off, 5 Feb 2026                                                               | broke spending rules                           |
| Championship 2025/26   | West Brom           | 2 off, 24 Apr 2026                                                              | broke spending rules                           |
| Championship 2026/27   | Southampton         | 4 off, from the start                                                           | spied on opponents' training                   |
| Serie A 2010/11        | Bologna             | 1 off, 2 Dec 2010; 2 off, 13 Jan 2011                                           | missed tax and wage payments                   |
| Serie A 2011/12        | Atalanta            | 6 off, from the start                                                           | match-fixing case                              |
| Serie A 2012/13        | Siena               | 6 off, from the start                                                           | match-fixing case                              |
| Serie A 2012/13        | Atalanta            | 2 off, from the start                                                           | match-fixing case                              |
| Serie A 2012/13        | Sampdoria           | 1 off, from the start                                                           | match-fixing case                              |
| Serie A 2012/13        | Torino              | 1 off, from the start                                                           | match-fixing case                              |
| Serie A 2012/13        | Napoli              | 2 off, 18 Dec 2012; 2 back, 17 Jan 2013, so none in the final table             | match-fixing case                              |
| Serie A 2014/15        | Parma               | 1 off, 9 Dec 2014; 2 off, 13 Mar 2015; 4 off, 16 Apr 2015                       | missed tax and wage payments                   |
| Serie A 2018/19        | Chievo              | 3 off, 13 Sep 2018                                                              | false accounting                               |
| Serie A 2022/23        | Juventus            | 15 off, 20 Jan 2023; 15 back, 20 Apr 2023; 10 off, 22 May 2023                  | false accounting                               |
| Ligue 1 2012/13        | Ajaccio             | 2 off, from the start. Sources say 1 or 2; only 2 gives their final place, 17th | crowd trouble                                  |
| Ligue 1 2021/22        | Nice                | 1 off, 8 Sep 2021                                                               | crowd trouble                                  |
| Ligue 1 2021/22        | Lyon                | 1 off, 8 Dec 2021                                                               | crowd trouble                                  |
| Ligue 1 2023/24        | Montpellier         | 1 off, 25 Oct 2023                                                              | crowd trouble                                  |
| Ligue 1 2026/27        | Marseille           | 1 off, 17 Dec 2026                                                              | missed a target for cutting wages              |

I found none for La Liga, the Bundesliga or the League of Ireland, but those searches were thin. So the list may not be complete. A missing one that didn't change who went down would go unnoticed.

## Part 2: ratings that follow a club

A rating is a number for a club's strength that moves after every game (an "Elo" rating).

### The rule

- The Premier League and the Championship share one set of ratings. A club keeps its rating when it moves between them.
- In the first season we hold, 2010/11, each Premier League club starts at 1500.
- A club that wasn't in either league the season before starts at 1275. So does every Championship club in 2011/12, our first Championship season, except the three that had just come down from the Premier League. They keep their rating.
- Over the summer a rating moves a fifth of the way back, as today: towards 1500 in the Premier League, and 1275 in the Championship. The league it is about to play in decides.
- After each game the sums are the same as today.
- The other five leagues keep today's rule, and their ratings don't change at all.

I tried this on 15,000 games. A gap between 200 and 250 works about equally well. If both leagues start level, the ratings get worse. My trial left out the play-off games, which the real ratings count. So the Leeds figures below can be a few points out, and aren't exact values to test against.

### What people see

- **Leeds,** at the end of each season: 1249 in 2011/12, 1456 when promoted in 2020, 1563 a year later, 1380 when relegated in 2023, and 1566 today. It is one line, with the Championship seasons marked.
- **Championship ratings drop** by about 200, to an average near 1290. The caption explains why: "Team strength from every stored result in the Premier League and Championship. 1500 is an average Premier League club." Other leagues keep their caption.
- A season in neither league is still a gap.
- **The projected finish** starts from these ratings, so its chances may shift a little in both English leagues. The builder reports the biggest change before release.
- The other league's ratings load only when somebody opens the Team tab of an English club. If they can't be loaded, the chart shows what it shows today.

## Part 3: the card's loose ends

1. **How often it updates.** When a game on the page is in play or waiting for its result, a line under the games says "Scores aren't live. This page updates once a night." The tile says "Scores update once a night" instead of "Scores update with the pipeline". The page's description for search engines loses the word "live".
2. **"Also coming up"** gives the kick-off time, unless it isn't fixed. It counts the whole of the matchweek's last day, so a game later that evening is no longer missed.
3. **Weekdays on phones.** The day sits above the date in the same narrow column, "Tue" over "29 Dec". (My call.)
4. **Shorter play-off labels.** "Promotion Play-offs - Semi-finals" and "Semi Final" become "Semi-final", and "Finals" becomes "Final". "Relegation Round" stays. A name we don't know shows as the supplier writes it, without anything before the last " - ".
5. **"See the play-offs".** A link under the last matchweek's games, when the season has a play-offs page. Today only a bare arrow leads there.
6. **Keyboard users keep their place.** Opening a club from anywhere on the page moves the keyboard to the club's name on the Team tab. Today it is left on something hidden. Coming back with the browser's Back button returns to the club that was opened, if it is still on the page.

## Approaches

**Where deductions come from.** The owner chose the first.

- **A list kept by hand.** It gives dates and reasons, and it is small. Somebody must notice each ruling.
- **The supplier's official tables.** Nothing to keep up, but a bigger build and another nightly download. I haven't checked that it gives dates or reasons, and past matchweeks need the dates.
- **An asterisk only,** with the points left on. The least work, but the table stays in the wrong order.

**How a rating follows a club.** The owner agreed to the first.

- **One shared set, with the Championship starting lower.** One line that means the same thing all the way along.
- **Two sets, with a fixed number added or taken away at each move.** The line would jump at each move for no visible reason.
- **Two sets, with the two lines drawn on one chart.** The quickest, but misleading: 1500 would mean an average club in two different leagues.

**One release or three.** One. The parts touch the same files and page, and each release costs a full round of reviews. If one part gets stuck, the parts can still be split, because none needs another.

## Rules the build must keep

- Deductions, places and ratings are worked out in the data models, not on the page (ADR-0006).
- **New code must work with last night's tables, and old code with the new ones.** Code goes live within minutes, but the tables change at the next update. So no column is added to, or removed from, a table that the site reads today. New facts go in a new table, and the page copes when it isn't there yet.
- A fault in anything new hides that part, never the page.
- Page scripts stay under their limit of 95 KB. They are at 90.8 KB, so there is little room. The page's embedded data stays under its limit too.
- **The nightly update should stay within 90 seconds** on the Pi, the small computer that runs the site ([ADR-0007](../../adr/0007-atomic-publish.md)). It took 82.5 on 27 December. The builder can't time it there, so the test before release is a comparison: on one computer, the new version takes at most 5% longer than the version that is live. After the release, the real time is read once. Over 90 isn't a reason to undo it, because it runs at night. It means that speeding up the update comes next.
- The hand-kept lists must also reload in the quick update, not only in the full one.
- The shared rating gets an ADR, and so does the deductions list.

## Done when

Table:

1. Every deduction loaded gives its club the final points and place of a published final table. The only exceptions allowed are ties that Italy settles by its own rule, each one listed.
2. In all six Championship seasons, the bottom three are the three clubs that went down.
3. Before a deduction's date the club has its full points, and after it the lower ones. Tested on Everton's three steps, on Napoli's that was given back, and on Wigan's in 2019/20, which came after the last game.
4. A deduction shows an asterisk and its footnote in the Overall view only.
5. A club below zero shows correctly in the table and the points race. On the Team tab, the pace takes the deduction off and the points per game don't.
6. Every finished season has one C. Every season with known moves has the same P and R clubs as the card. An unfinished season has none.
7. The coloured places match the table above, for the first and last season of each row.
8. A finished season with an unexplained difference gives a warning in Dagster, and the update still finishes. A play-off note doesn't silence it.
9. Seasons with no deduction and no changed places are the same as before, byte for byte.

Ratings:

10. Leeds has one unbroken line from 2011/12 to today, on the page of either league.
11. Each club starts a season in its new league from the rating it ended with, moved by the summer rule.
12. The other five leagues' ratings are the same as before, byte for byte.
13. If the second download fails, the chart shows today's version and no error.

Card:

14. Each of the six changes in part 3 has a test. For the keyboard one, the test uses only the keyboard.

Everything:

15. The page works before the first update after the release, with no letters missing that the card already knows, and no footnotes.
16. Automatic accessibility checks pass, and the letters and footnotes make sense when read aloud in order.
17. The size limits are met on the final version, and the update passes the 5% comparison.

## Left to the builder

- The names and shapes of the new table and of the lists' columns.
- Whether the letters come from the facts the card already gets. They are all there today.
- The look of the letters and of the Championship seasons on the rating chart, within the page's style.
- How the page learns that two leagues share ratings.

## How it is undone

Undo the pull request. The page changes back within minutes, and the points and ratings at the next update. Nothing is deleted, so there is nothing to restore. One wrong deduction is quicker to fix: change its line in the list and merge it.

## Sources

- Southampton: [Squawka](https://www.squawka.com/en/features/southampton-analysis-spygate-recovery/). Marseille: [DH](https://www.dhnet.be/dernieres-depeches/2026/12/17/ligue-1-lom-perd-un-point-mais-a-les-mains-libres-C2IT4YS4ZVF47FSWHMQE6YOEWE/).
- Six-club play-offs: [Sky Sports](https://www.skysports.com/football/news/12040/13515549/championship-play-offs-efl-confirms-expansion-from-four-to-six-teams-from-2026-27-season-onwards).
- England: [Everton, November](https://www.premierleague.com/en/news/3788486), [February](https://www.skysports.com/football/news/11095/13075486/everton-10-point-deduction-reduced-to-six-following-appeal-verdict) and [April](https://www.aljazeera.com/sports/2024/4/8/everton-docked-two-more-points-for-second-breach-of-football-finance-rules), [Forest](https://www.premierleague.com/en/news/3936397/nottingham-forest-deducted-four-points-by-independent-commission), [Portsmouth](https://www.skysports.com/football/news/11674/7528662/pompey-docked-10-points), [Birmingham](https://www.skysports.com/football/news/11095/11672492/birmingham-handed-nine-point-deduction), [Wigan 2020](https://www.skysports.com/football/news/11682/12042391/wigan-relegation-to-league-one-confirmed-after-losing-appeal-against-12-point-deduction), [Sheffield Wednesday 2020](https://skysports.com/football/news/11703/12123776/sheffield-wednesdays-points-deduction-halved), [Derby, September](https://dcfc.co.uk/news/2021/09/efl-statement-derby-county-22nd-september-2021) and [November](https://dcfc.co.uk/news/2021/11/efl-statement-derby-county-16th-november-2021), [Reading 2021](https://www.skysports.com/football/news/11673/12471018/reading-hit-with-six-point-penalty-after-admitting-to-breaches-of-efls-profit-and-sustainability-rules) and [2023](https://www.skysports.com/football/news/11673/12849744/reading-championship-club-plunged-into-relegation-trouble-after-six-point-deduction), [Wigan 2023, March](https://www.echolive.ie/nationalsport/arid-41097868.html) and [May](https://www.thebusinessdesk.com/northwest/?p=2114915), [Sheffield United](https://www.efl.com/news/2024/april/11/efl-statement--sheffield-united-football-club), [Sheffield Wednesday 2025](https://www.skysports.com/football/news/11095/13477838/sheffield-wednesday-handed-further-six-point-deduction-for-breaching-efl-regulations-after-going-into-administration), [Leicester](https://www.rte.ie/sport/soccer/2026/0205/1556977-leicester-docked-six-points-for-breaking-efl-rules), [West Brom](https://africa.espn.com/football/story/_/id/48760519/west-brom-appeal-two-point-deduction-efl-financial-rules-breach).
- Italy: [Bologna, first](https://www.foxsports.com/stories/soccer/bologna-penalized-1-point-in-serie-a) and [second](https://www.foxsports.com/stories/soccer/bologna-officials-penalized-for-not-paying-wages), [Atalanta 2011](https://sport.sky.it/calcio/2011/08/09/calcio_scommesse_2011_sentenze_martedi) and [2012](https://forzaitalianfootball.com/2012/06/punishments-handed-out-in-round-one-of-calcio-scommesse-trials/?amp), [Siena](https://archivio.blitzquotidiano.it/sport/calcioscommesse-siena-sei-punti-penalizzazione-albinoleffe-1314817), [Sampdoria and Torino](https://sport.sky.it/calcio/2012/08/10/calcioscommesse_processo_sportivo_conte_bonucci_pepe_sentenze), [Napoli](https://www.ilpost.it/2012/12/18/il-napoli-penalizzato-di-2-punti/) and [its appeal](https://www.rte.ie/sport/soccer/2013/0117/363296-emotional-cannavaro-has-six-month-ban-revoked), [Parma, December](https://www.skysports.com/football/news/11876/9598774/parma-docked-one-point), [March](https://www.ilpost.it/2015/03/13/il-parma-ha-ricevuto-altri-due-punti-penalizzazione-serie-aver-pagato-i-dipendenti/) and [April](https://www.ilpost.it/2015/04/16/parma-penalizzazione-quattro-punti-serie-a/), [Chievo](https://www.nbcsports.com/soccer/news/chievo-deducted-points-in-serie-a-for-false-accounting), [Juventus](https://www.fortuneita.com/2023/05/23/caso-plusvalenze-la-juventus-penalizzata-di-10-punti-ora-rischia-la-qualificazione-in-champions/).
- France: [Ajaccio](https://en.wikipedia.org/wiki/2012%E2%80%9313_AC_Ajaccio_season), [Nice](https://dicodusport.fr/blog/nice-om-des-sanctions-clementes-qui-peuvent-creer-des-jurisprudences/), [Lyon](https://www.lyonmag.com/article/119638/ol-om-arrete-un-point-retire-a-lyon-le-match-sera-rejoue), [Montpellier](https://www.dailymercato.com/news/incidents-montpellier-clermont-le-mhsc-connait-sa-sanction).
- Spain: [Elche](https://global.espn.com/football/story/_/id/37419824/elche-forcibly-relegated-la-liga-amid-financial-turmoil), [Mallorca](https://www.flashscore.com/news/laliga-mallorca-real-oviedo-report-may-22-2026/KWc9QSQs/).
