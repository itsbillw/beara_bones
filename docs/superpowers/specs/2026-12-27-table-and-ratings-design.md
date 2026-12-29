# A correct league table, and ratings that follow a club: design

**Status:** Approved by the owner on 27 December 2026, after the trio review. Earlier that day the owner asked for one bundle, agreed to the three parts below, and chose the hand-kept list of points deductions. The owner then said yes to all four questions from the trio review (in git: `git show f9398f3:docs/releases/table-and-ratings/trio-review.md`), and this version has the changes. "My call" marks a choice the owner hasn't seen.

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
- **One shared English rating is as accurate as two, not better.** I told the owner "slightly better". A fairer test, on seasons not used to choose the numbers, found no difference that I can measure. The reason to do it is the unbroken line. The owner knows this and still wants it.

## Goals

- The table shows the points each club really has, at every matchweek.
- A finished season shows who won it, who went up and who went down.
- The coloured places are right for the season on show.
- A club's rating runs unbroken through both English leagues.
- Wherever a deduction changes a number, the page says why.
- The fixtures card says how often it updates, and loses its small faults.

## Not in this step

- **Spain's and Italy's tie-break rules.** Both look at the games between level clubs first. A few places will still differ from the official table, and a line under the table says so.
- **European places in past seasons.** They stay as they are today, and I haven't checked them.
- **France 2019/20's own ranking.** That season was stopped early and settled on points per game. Our table still ranks it by points, which swaps two clubs: Strasbourg were 10th and Angers 11th. It gets a note.
- Finding new deductions automatically.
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
League table                                    [Overall] Home  Away  Last 6  Half time
Final table

 1   Leeds         C P  46  ...  93
 2   West Brom     P    46  ...  83
 3   Brentford          46  ...  81
 4   Fulham        P    46  ...  81
...
22   Charlton      R    46  ...  48
23   Wigan *       R    46  ...  47
24   Hull City     R    46  ...  45

[] 1–2 Automatic promotion   [] 3–6 Promotion play-offs   [] 22–24 Relegation
C champion · P promoted · R relegated
* Wigan: 12 points taken off (went into administration). Sources
```

This season, which has no letters yet, and the same club on the Team tab:

```
 8   Southampton *      23  ...  35
* Southampton: 4 points taken off (spied on opponents' training). Sources

Southampton
35 pts · 11W 6D 6L
4 points taken off (spied on opponents' training)
```

- On a phone the letters and the asterisk sit beside the three-letter code. On screens of 380 pixels or less, the Form column shows the last three results instead of five, so that nothing overlaps.
- The key says which places each colour covers, so it never depends on colour alone.
- The line above a finished season says "Final table" instead of "As it stands".

### The letters

- **C** is the club in first place once every league game is over. If the top two in Spain or Italy finish level on points, no C shows, because our first place may not be the champion. That hasn't happened in any season we hold.
- **P** and **R** are the clubs that the fixtures card lists under "Went up" and "Went down". They appear at the same moment, once next season's fixtures are in. Until then the key of a finished season says "P and R will show once next season's fixtures are in".
- **A Championship winner shows both C and P,** read aloud as "champion, promoted". A play-off winner gets P. (Decided by the owner.)
- Letters show only in the Overall view, at the last matchweek. The coloured places already work only in that view.
- A letter is never colour alone, and it sits outside the club's button, so the button's name is still just the club.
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
- The Championship's two new places are new labels on the two colours that the European places already use. The hidden colour names in the data stay as they are, so the colours survive an undo.
- In the Projected finish table, the Championship's columns are headed "Top two", "Play-offs" and "Go down". (The owner changed "Go up" to "Top two" on 28 December 2026, because a play-off club goes up too.) On a phone, a small "scroll for chances" hint shows, because those columns start off the screen. (My call.)

### Points deductions

- **A list we keep by hand,** in the project beside the season notes. Each row has the league, the season, the club's id and name, the points taken off, the date it applies from, the reason in a few plain words, and a link to the source. A "Sources" link under the footnotes leads to this list in the public code repository.
- **Points given back** are a row of their own with a minus. Everton's 2023/24 is three rows: 10 off, 4 back, 2 off.
- **When a deduction counts.** It counts from the first matchweek that ends on or after its date. One set before the season counts from the start. The latest table always includes every row, even one dated after the last game. Wigan's 2019/20 deduction came after the final day.
- **Where it counts.** The Overall view and everything drawn from it: the season race, the "Top of the table" tile, the projected finish, the Team tab and the homepage's top clubs. The Home, Away, Last 6 and Half time views don't change and show no asterisk.
- **The footnote** has one line per club, with the net points at the matchweek on show. If everything was given back, there is no asterisk. At a matchweek before some or all of the points came back, the line adds "later given back", or "4 later given back".
- **The asterisk** sits outside the club's button. A screen reader says "points taken off, see the note under the table". On a computer, the footnote's words also show when the mouse is over it.
- **The explanation follows the number.** The footnote's words also show under the points on the Team tab and under the Projected finish table. The homepage's top clubs have no asterisk. (My call, for the homepage.)
- **Points can go below zero.** Derby stood at minus 3, and Sheffield Wednesday at minus 10. The table shows "−3" with no bar. The points race and the projected finish start their scales low enough. The projection must also be able to count a total below zero: today it loses those runs, and would say "1 to 649 points".
- **The season race's hover box** says "12 points taken off" or "4 points given back" at the matchweek it happened.
- **"Points per game" on the Team tab** stays as won on the pitch, so it still agrees with the Home and Away tiles beside it. "On pace for" takes the deduction off, and says so: "On pace for 74 pts, after 4 taken off". (My call.)
- **"On pace for" counts the games really scheduled,** and goes once the season is over. Today it assumes that clubs meet twice. Irish clubs meet four times, so Shamrock Rovers finished on 68 points while the page says "On pace for 34 pts".
- **Expected points** are compared with the points won on the pitch. Otherwise a punishment for bad accounts would look like bad luck. (My call.) So the page says "39 won on the pitch" in place of "39 actual", and the note under Projected finish says that expected points are compared with those.

### Notes under tables that differ from the official one

These are single lines under the table. The three for one season come from the season notes we already keep, which gain a kind: about the play-offs, or about the table. A season can have one of each, and each part of the page shows only its own kind.

- **Every season in Spain and Italy:** "Clubs level on points are ordered by goal difference here, so a few places may differ from the official table."
- **La Liga 2014/15:** "Elche finished 13th but were relegated over unpaid taxes. That saved Eibar, who officially finished 18th: Spain separates level clubs by the games between them."
- **La Liga 2025/26:** "Osasuna, Mallorca and Levante finished level on points. Spain separates them by the games between them, so Mallorca went down and the other two stayed up."
- **Ligue 1 2019/20:** "The season was stopped in March 2020. France ranked the clubs by points per game, so Strasbourg were 10th and Angers 11th. The relegation play-off was called off, so Nîmes, in 18th, stayed up." The owner added the last sentence on 28 December 2026.

The builder confirms the three from a source, as for the deductions.

### Checks on the list

**Is one missing?** Each night, the update compares who went down with who finished at the bottom, for every finished season where next season is known. A difference that no table note explains shows as a warning in Dagster, the tool that runs the nightly update, beside the two that the fixtures card added. It never stops the update, and nobody is sent a message ([ADR-0027](../../adr/0027-fixtures-facts-warn-and-never-block.md)). The guide for starting a new season already tells the owner to look for those two each summer, so this one joins them. (My call.)

It would have caught all six Championship seasons. A note about the play-offs, like the one 2025/26 already has, doesn't count as an explanation: only a note about the table does.

**Is each line on the right club?** The update also warns when a line's club didn't play in that league and season, or when its name isn't the supplier's name for that number. Without this, a wrong number would do nothing, or hit another club, without a word. A mistake in the list's form, such as a bad date or a repeated line, fails the project's checks before it can be merged.

**A new ruling in the current season** isn't caught by either. The owner or a visitor has to notice that one. The guide will say how to add a row: change one line, merge it, and the table is right after that night's update. The guide for starting a new season gains one question: "Have the play-off or relegation places changed?"

### One comparison with the supplier's own tables

The owner agreed to this. A small command asks the supplier for its final table of each season and lists every club whose points differ from ours. It takes about 110 requests on the paid key, one per league and season. It changes nothing and saves nothing.

1. **Try one season first:** the Championship 2019/20, where Wigan should have 47 points. The owner can do this at any time, before anything is built, on the supplier's own test page. I don't know whether its tables include deductions. If they don't, the command isn't built.
2. **After the release,** the owner runs it once on the Pi, after the first nightly update. Each difference is either explained or becomes a new line in the list. A deduction missing until then is no worse than today.
3. **If it works,** the owner can repeat it for the current seasons now and then, to catch new rulings.

It finds deductions that lasted to the end of a season. It can't find one that was given back. Spain and Italy can differ in places but not in points, so only points are compared. (My call.)

### The deductions to load

These come from summaries of web search results, because this session's network couldn't open the articles. Every row has an amount, a date and a source.

**How the builder confirms a row:** a named source gives the amount **and the reason**, and the club's final points and place then match a published final table. The reason shown uses the source's own words, made simpler. A search summary of either is enough, since the network may not open the page itself.

- **If the amount is sure but the date isn't,** the row goes in with the best date we have. The final table is right, and at worst a matchweek or two in the middle is off.
- **If the amount can't be confirmed,** the row is left out and the owner is told. That is a known gap and doesn't hold up the release.
- **The owner reads the words and sources of eight lines before release,** because they say "match-fixing case", "false accounting" or "inflated transfer values" about a named club: Atalanta (both), Siena, Sampdoria, Torino, Napoli 2012/13, Chievo and Juventus.
- **Eight seasons must be right before release:** the six Championship ones above, and this season's Championship and Ligue 1.

| Season                 | Club                | Points and dates                                                                | Reason to show                                           |
| ---------------------- | ------------------- | ------------------------------------------------------------------------------- | -------------------------------------------------------- |
| Premier League 2023/24 | Everton             | 10 off, 17 Nov 2023; 4 back, 26 Feb 2024; 2 off, 8 Apr 2024                     | broke spending rules                                     |
| Premier League 2023/24 | Nottingham Forest   | 4 off, 18 Mar 2024                                                              | broke spending rules                                     |
| Championship 2011/12   | Portsmouth          | 10 off, 17 Feb 2012                                                             | went into administration                                 |
| Championship 2018/19   | Birmingham          | 9 off, 22 Mar 2019                                                              | broke spending rules                                     |
| Championship 2019/20   | Wigan               | 12 off, after the last game                                                     | went into administration                                 |
| Championship 2020/21   | Sheffield Wednesday | 12 off, from the start; 6 back, 4 Nov 2020                                      | broke spending rules                                     |
| Championship 2021/22   | Derby               | 12 off, 22 Sep 2021; 9 off, 16 Nov 2021                                         | went into administration; broke spending rules           |
| Championship 2021/22   | Reading             | 6 off, 17 Nov 2021                                                              | broke spending rules                                     |
| Championship 2022/23   | Reading             | 6 off, 4 Apr 2023                                                               | broke spending rules                                     |
| Championship 2022/23   | Wigan               | 3 off, 20 Mar 2023; 3 off, 19 May 2023, after the last game                     | paid wages late                                          |
| Championship 2024/25   | Sheffield United    | 2 off, from the start                                                           | paid other clubs late                                    |
| Championship 2025/26   | Sheffield Wednesday | 12 off, 24 Oct 2025; 6 off, 1 Dec 2025                                          | went into administration; missed payments                |
| Championship 2025/26   | Leicester           | 6 off, 5 Feb 2026                                                               | broke spending rules                                     |
| Championship 2025/26   | West Brom           | 2 off, 24 Apr 2026                                                              | broke spending rules                                     |
| Championship 2026/27   | Southampton         | 4 off, from the start                                                           | spied on opponents' training                             |
| Serie A 2010/11        | Bologna             | 1 off, 2 Dec 2010; 2 off, 13 Jan 2011                                           | missed tax and wage payments                             |
| Serie A 2011/12        | Atalanta            | 6 off, from the start                                                           | match-fixing case                                        |
| Serie A 2012/13        | Siena               | 6 off, from the start                                                           | match-fixing case                                        |
| Serie A 2012/13        | Atalanta            | 2 off, from the start                                                           | match-fixing case                                        |
| Serie A 2012/13        | Sampdoria           | 1 off, from the start                                                           | match-fixing case                                        |
| Serie A 2012/13        | Torino              | 1 off, from the start                                                           | match-fixing case                                        |
| Serie A 2012/13        | Napoli              | 2 off, 18 Dec 2012; 2 back, 17 Jan 2013, so none in the final table             | match-fixing case, points deduction overturned on appeal |
| Serie A 2014/15        | Parma               | 1 off, 9 Dec 2014; 2 off, 13 Mar 2015; 4 off, 16 Apr 2015                       | missed tax and wage payments                             |
| Serie A 2018/19        | Chievo              | 3 off, 13 Sep 2018                                                              | false accounting                                         |
| Serie A 2020/21        | Napoli              | 1 off, 14 Oct 2020; 1 back, 22 Dec 2020, so none in the final table             | didn't turn up for a game at Juventus                    |
| Serie A 2022/23        | Juventus            | 15 off, 20 Jan 2023; 15 back, 20 Apr 2023; 10 off, 22 May 2023                  | inflated transfer values                                 |
| Ligue 1 2012/13        | Ajaccio             | 2 off, from the start. Sources say 1 or 2; only 2 gives their final place, 17th | crowd trouble                                            |
| Ligue 1 2016/17        | Metz                | 2 off, 5 Jan 2017; 2 back, 3 Mar 2017, so none in the final table               | firecrackers thrown at a player                          |
| Ligue 1 2021/22        | Nice                | 1 off, 8 Sep 2021                                                               | crowd trouble                                            |
| Ligue 1 2021/22        | Lyon                | 1 off, 8 Dec 2021                                                               | crowd trouble                                            |
| Ligue 1 2023/24        | Montpellier         | 1 off, 25 Oct 2023                                                              | crowd trouble                                            |
| Ligue 1 2026/27        | Marseille           | 1 off, 17 Dec 2026                                                              | missed a target for cutting wages                        |
| La Liga 2014/15        | Almería             | 3 off, after the last game                                                      | paid another club late                                   |

The owner added "points deduction overturned on appeal" to Napoli 2012/13 on 28 December 2026.

The trio review found the last three to be added: Napoli 2020/21, Metz and Almería. Almería's shows in the Spanish federation's table, but not in every published one. A second search found none for the Bundesliga or the League of Ireland. The list may still not be complete, which is why the comparison above matters.

## Part 2: ratings that follow a club

A rating is a number for a club's strength that moves after every game (an "Elo" rating).

### The rule

- The Premier League and the Championship share one set of ratings. A club keeps its rating when it moves between them.
- In the first season we hold, 2010/11, each Premier League club starts at 1500.
- A club that wasn't in either league the season before starts at 1275. So does every Championship club in 2011/12, our first Championship season, except the three that had just come down from the Premier League. They keep their rating.
- Over the summer a rating moves a fifth of the way back, as today: towards 1500 in the Premier League, and 1275 in the Championship. The league it is about to play in decides.
- After each game the sums are the same as today.
- The other five leagues keep today's rule, and their ratings don't change at all.
- The list that already says the Championship sits under the Premier League also holds the 225 points between them.

I tried this on 15,000 games. A gap between 200 and 250 works about equally well. If both leagues start level, the ratings get worse. My trial left out the play-off games, which the real ratings count. So the Leeds figures below can be a few points out, and aren't exact values to test against.

### What people see

- **Leeds,** at the end of each season: 1249 in 2011/12, 1456 when promoted in 2020, 1563 a year later, 1380 when relegated in 2023, and 1566 today. It is one line, with the Championship seasons marked.
- **Championship ratings drop** by about 200, to an average near 1290.
- **The caption** says: "Team strength from every stored result in the Premier League and Championship, on one scale. The average club in this league is on 1292. Change is over this season." The page works out the average. In my trial, the Premier League's drifted between 1500 and 1543, so "1500 is average" would be wrong. Other leagues keep their caption.
- **On the Team tab,** the dashed line is labelled "1500: where Premier League clubs started in 2010/11". A sentence under the chart says "Championship seasons shown: 2011/12 to 2019/20, 2023/24 and 2024/25." (Leeds were there before 2011/12 too, but our Championship games start then.) So the chart can be understood on a small phone, without colour, and by a screen reader.
- A season in neither league is still a gap.
- **The projected finish** starts from these ratings, so its chances may shift a little in both English leagues. The builder reports the biggest change before release.
- **The page asks for one club's line,** already joined, when somebody opens the Team tab of an English club. That is about 4 KB, where the other league's full ratings are about 82 KB on a phone. Today's chart shows first, with "Championship seasons are loading" under it. If they can't be loaded, it says "Championship seasons couldn't be loaded just now". From the Championship's page, both say "Premier League seasons". A club that has only played in one of the two leagues shows neither.

## Part 3: the card's loose ends

1. **How often it updates.** When a game on the page is in play or waiting for its result, a line under the games says "Scores aren't live. This page updates once a night." The tile says "Scores update once a night" instead of "Scores update with the pipeline". The page's description for search engines loses the word "live".
2. **"Also coming up"** gives the kick-off time, unless it isn't fixed. It counts the whole of the matchweek's last day, so a game later that evening is no longer missed.
3. **Weekdays on phones.** The day sits above the date in the same narrow column, "Tue" over "29 Dec". (My call.)
4. **Shorter play-off labels.** "Promotion Play-offs - Semi-finals" and "Semi Final" become "Semi-final", and "Finals" becomes "Final". "Relegation Round" stays. A name we don't know shows as the supplier writes it, without anything before the last " - ".
5. **"See the play-offs".** A link under the last matchweek's games, when the season has a play-offs page. Today only a bare arrow leads there.
6. **Keyboard users keep their place.** Opening a club from anywhere on the page moves the keyboard to the club's name on the Team tab. Today it is left on something hidden. Coming back with the browser's Back button returns to the club that was opened, if it is still on the page. Choosing a club in the Team drop-down doesn't move the keyboard, so people can keep going down the list.

## Approaches

**Where deductions come from.** The owner chose the first.

- **A list kept by hand.** It gives dates and reasons, and it is small. Somebody must notice each ruling.
- **The supplier's official tables.** Nothing to keep up, but a bigger build and another nightly download. I haven't checked that it gives dates or reasons, and past matchweeks need the dates.
- **An asterisk only,** with the points left on. The least work, but the table stays in the wrong order.

**How a rating follows a club.** The owner agreed to the first.

- **One shared set, with the Championship starting lower.** One line that means the same thing all the way along.
- **Two sets, with a fixed number added or taken away at each move.** The line would jump at each move for no visible reason.
- **Two sets, with the two lines drawn on one chart.** The quickest, but misleading: 1500 would mean an average club in two different leagues.

**One release or three.** One. The parts touch the same files and page, and each release costs a full round of reviews. They are built in this order: the table, the ratings, the card. None needs another, so if something runs late or too big, the later parts can be dropped without holding up the table.

## Rules the build must keep

- Deductions, places and ratings are worked out in the data models, not on the page (ADR-0006).
- **New code must work with last night's tables, and old code with the new ones.** Code goes live within minutes, but the tables change at the next update. So no column is added to, or removed from, a table that the site reads today. New facts go in a new table, and the page copes when it isn't there yet.
- **Nothing new shows until the first nightly update after the release.** That covers the letters, the footnotes, the joined ratings and their caption. Joined too early, last night's two separate ratings would show Leeds falling from 1722 to 1307 in one summer. The page asks what the latest update brought, as the fixtures card does. Asking whether the table exists isn't enough, because an old one stays behind after an undo. The six changes in part 3 don't need new data, so they show at once.
- A fault in anything new hides that part, never the page.
- Page scripts stay under their limit of 95 KB. They are at 90.8 KB, and this could add 3 to 6. The size is measured after each part, not at the end. If it would go over, the owner chooses: raise the limit, or drop named items from part 3. The page's embedded data stays under its limit too.
- **The nightly update should stay within 90 seconds** on the Pi, the small computer that runs the site ([ADR-0007](../../adr/0007-atomic-publish.md)). It took 82.5 on 27 December. The builder can't time it there, so the test before release is a comparison: on one computer, with the middle of three runs of each, the new version takes at most 5% longer than the version that is live. After the release, the real time is read once. Over 90 isn't a reason to undo it, because it runs at night. It means that speeding up the update comes next.
- The hand-kept lists must also reload in the quick update, not only in the full one.
- The shared rating gets an ADR, and so does the deductions list.
- The public description of "points" says "3 for a win, 1 for a draw". It changes to say that deductions are taken off.

## Done when

Table:

1. Every deduction loaded gives its club the final points and place of a published final table. The only exceptions allowed are ties that Spain or Italy settles by its own rule, each one listed.
2. In all six Championship seasons, the bottom three are the three clubs that went down.
3. Before a deduction's date the club has its full points, and after it the lower ones. Tested on Everton's three steps, on Napoli's in 2012/13, which was given back, and on Wigan's in 2019/20, which came after the last game.
4. A deduction shows an asterisk and its footnote in the Overall view only. Its words also show on the Team tab and under Projected finish.
5. A club below zero shows correctly in the table, the points race and the projected finish, with a believable range. On the Team tab, the pace takes the deduction off and the points per game don't.
6. Every finished season has one C, except where the top two in Spain or Italy are level. Every season with known moves has the same P and R clubs as the card, so a Championship winner shows C and P. An unfinished season has no letters. A finished one that is still waiting for P and R says so.
7. The coloured places and the numbers in the key match the table above, for the first and last season of each row.
8. A finished season with an unexplained difference gives a warning in Dagster, and the update still finishes. A play-off note doesn't silence it.
9. A line in the list with the wrong club number or name gives a warning. A line with a bad date, or a repeated one, fails the checks before a merge.
10. A season with a play-off note and a table note shows each in its own place, once.
11. Seasons with no deduction, changed places or note are the same as before, apart from the new facts, which are empty.

Ratings:

12. Leeds has one unbroken line from 2011/12 to today, on the page of either league.
13. Each club starts a season in its new league from the rating it ended with, moved by the summer rule.
14. The other five leagues' ratings are the same as before.
15. If the club's joined line is slow or fails, today's chart shows, with words that say so.

Card:

16. Each of the six changes in part 3 has a test. For the keyboard one, the test uses only the keyboard, and checks that the Team drop-down keeps it.
17. A League of Ireland club's pace counts all 36 games, and no club has a pace once its season is over.

Everything:

18. Before the first update after the release, the page works and shows no letters, no footnotes, and the ratings and caption it has today. The same is true after an undo and a second release.
19. Automatic accessibility checks pass, and the letters, asterisk and footnotes make sense when read aloud in order. At 360 and 320 pixels wide, a club's code, asterisk and letters can all be read and nothing overlaps.
20. The size limits are met on the final version, and the update passes the 5% comparison.

After the release, by the owner:

21. The comparison with the supplier's tables, if the one-season trial shows that it can work.
22. Two weeks later, three people try three questions without help: "Which clubs went up from the Championship in 2025?", "Why did Wigan go down in 2020?" and "When were Leeds at their strongest?" It works if all three can answer. It fails if anyone thinks that the table is wrong, or can't say what the letters or the asterisk mean.

## Left to the builder

- The names and shapes of the new table and of the lists' columns.
- The look of the letters and of the Championship seasons on the rating chart, within the page's style.
- How the published data says that two leagues share ratings. The page must learn it from the data, not from the code.

## How it is undone

Undo the pull request. The page changes back within minutes, and the points and ratings at the next update. Until that update, the lower points show with no footnote, and the new ratings with the old caption. Nothing is deleted, so there is nothing to restore. The new table comes with a record file, as the fixtures card's did. It changes no data, and the deployment plan will explain what to do if the owner's guide asks about it. One wrong deduction is quicker to fix: change its line in the list and merge it.

## Sources

- Southampton: [Squawka](https://www.squawka.com/en/features/southampton-analysis-spygate-recovery/). Marseille: [DH](https://www.dhnet.be/dernieres-depeches/2026/12/17/ligue-1-lom-perd-un-point-mais-a-les-mains-libres-C2IT4YS4ZVF47FSWHMQE6YOEWE/).
- Six-club play-offs: [Sky Sports](https://www.skysports.com/football/news/12040/13515549/championship-play-offs-efl-confirms-expansion-from-four-to-six-teams-from-2026-27-season-onwards).
- England: [Everton, November](https://www.premierleague.com/en/news/3788486), [February](https://www.skysports.com/football/news/11095/13075486/everton-10-point-deduction-reduced-to-six-following-appeal-verdict) and [April](https://www.aljazeera.com/sports/2024/4/8/everton-docked-two-more-points-for-second-breach-of-football-finance-rules), [Forest](https://www.premierleague.com/en/news/3936397/nottingham-forest-deducted-four-points-by-independent-commission), [Portsmouth](https://www.skysports.com/football/news/11674/7528662/pompey-docked-10-points), [Birmingham](https://www.skysports.com/football/news/11095/11672492/birmingham-handed-nine-point-deduction), [Wigan 2020](https://www.skysports.com/football/news/11682/12042391/wigan-relegation-to-league-one-confirmed-after-losing-appeal-against-12-point-deduction), [Sheffield Wednesday 2020](https://skysports.com/football/news/11703/12123776/sheffield-wednesdays-points-deduction-halved), [Derby, September](https://dcfc.co.uk/news/2021/09/efl-statement-derby-county-22nd-september-2021) and [November](https://dcfc.co.uk/news/2021/11/efl-statement-derby-county-16th-november-2021), [Reading 2021](https://www.skysports.com/football/news/11673/12471018/reading-hit-with-six-point-penalty-after-admitting-to-breaches-of-efls-profit-and-sustainability-rules) and [2023](https://www.skysports.com/football/news/11673/12849744/reading-championship-club-plunged-into-relegation-trouble-after-six-point-deduction), [Wigan 2023, March](https://www.echolive.ie/nationalsport/arid-41097868.html) and [May](https://www.thebusinessdesk.com/northwest/?p=2114915), [Sheffield United](https://www.efl.com/news/2024/april/11/efl-statement--sheffield-united-football-club), [Sheffield Wednesday 2025](https://www.skysports.com/football/news/11095/13477838/sheffield-wednesday-handed-further-six-point-deduction-for-breaching-efl-regulations-after-going-into-administration), [Leicester](https://www.rte.ie/sport/soccer/2026/0205/1556977-leicester-docked-six-points-for-breaking-efl-rules), [West Brom](https://africa.espn.com/football/story/_/id/48760519/west-brom-appeal-two-point-deduction-efl-financial-rules-breach).
- Italy: [Bologna, first](https://www.foxsports.com/stories/soccer/bologna-penalized-1-point-in-serie-a) and [second](https://www.foxsports.com/stories/soccer/bologna-officials-penalized-for-not-paying-wages), [Atalanta 2011](https://sport.sky.it/calcio/2011/08/09/calcio_scommesse_2011_sentenze_martedi) and [2012](https://forzaitalianfootball.com/2012/06/punishments-handed-out-in-round-one-of-calcio-scommesse-trials/?amp), [Siena](https://archivio.blitzquotidiano.it/sport/calcioscommesse-siena-sei-punti-penalizzazione-albinoleffe-1314817), [Sampdoria and Torino](https://www.aljazeera.com/amp/sports/2012/12/18/napoli-docked-points-for-match-fixing-charges), [Napoli](https://www.ilpost.it/2012/12/18/il-napoli-penalizzato-di-2-punti/) and [its appeal](https://amp.foxsports.com/stories/soccer/napolis-two-point-penalty-overturned), [Parma, December](https://www.skysports.com/football/news/11876/9598774/parma-docked-one-point), [March](https://www.ilpost.it/2015/03/13/il-parma-ha-ricevuto-altri-due-punti-penalizzazione-serie-aver-pagato-i-dipendenti/) and [April](https://www.ilpost.it/2015/04/16/parma-penalizzazione-quattro-punti-serie-a/), [Chievo](https://www.nbcsports.com/soccer/news/chievo-deducted-points-in-serie-a-for-false-accounting), [Juventus](https://www.fortuneita.com/2023/05/23/caso-plusvalenze-la-juventus-penalizzata-di-10-punti-ora-rischia-la-qualificazione-in-champions/).
- France: [Ajaccio](https://en.wikipedia.org/wiki/2012%E2%80%9313_AC_Ajaccio_season), [Nice](https://dicodusport.fr/blog/nice-om-des-sanctions-clementes-qui-peuvent-creer-des-jurisprudences/), [Lyon](https://www.lyonmag.com/article/119638/ol-om-arrete-un-point-retire-a-lyon-le-match-sera-rejoue), [Montpellier](https://www.dailymercato.com/news/incidents-montpellier-clermont-le-mhsc-connait-sa-sanction).
- Added after the trio review: [Napoli, October 2020](https://www.thescore.com/ita_fed/news/2038846/juventus-awarded-3-0-win-napoli-docked-1-point-for-no-show) and [December](https://global.espn.com/football/story/_/id/37609933/napoli-win-appeal-serie-forfeit-unplayed-juventus-match), [Metz, January](https://worldsoccertalk.com/2017/01/05/metz-docked-two-points-for-firecracker-attack/) and [March](https://global.espn.com/football/story/_/id/37515028/metz-win-appeal-points-deduction-firecracker-incident), Almería [at the sports court](https://www.lawinsport.com/topics/sports/item/ud-almeria-s-a-d-has-withdrawn-its-appeal?category_id=152) and [in the federation's table](https://iusport.eu/las-clasificaciones-de-la-rfef-y-de-la-lfp-difieren-en-el-descuento-de-puntos-al-almeria/).
- France 2019/20: [the final ranking](https://www.goal.com/fr/news/ligue-1-le-classement-officiel-de-la-saison-2019-2020/1kbds00md9tq11auyw1lopmcmd).
- Spain: [Elche](https://global.espn.com/football/story/_/id/37419824/elche-forcibly-relegated-la-liga-amid-financial-turmoil), [Mallorca](https://www.flashscore.com/news/laliga-mallorca-real-oviedo-report-may-22-2026/KWc9QSQs/).
