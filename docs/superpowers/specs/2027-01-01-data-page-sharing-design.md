# Sharing and accessibility on the football page: design

**Status:** Updated on 1 January 2027 after the [trio review](../../releases/data-page-sharing/trio-review.md). **Approved by the owner** the same day, including everything marked "my call". The first release has [its plan](../plans/2027-01-01-data-page-links-and-previews.md).

**Lane:** Standard. It changes public pages only. No stored data, sign-in or permission changes.

**Before anything is built,** the owner reads the data supplier's terms ([one](https://www.api-football.com/terms), [two](https://api-sports.io/terms)). If they don't allow pictures made from the data, the previews and "Save picture" go, and the rest still stands.

## Why

The owner wants to improve accessibility and sharing on the football page. "Accessibility" means both easier to get at, and usable by keyboard or screen reader (software that reads the page aloud). I think the aim of the sharing is for one good chart to travel on its own, and bring people back to the site. The review asked who the owner would send a chart to first. That isn't answered yet.

What the page does today, tried on a private copy with the made-up league:

- **Every shared link shows the same picture:** the mascot and "A Django playground on a Raspberry Pi", whatever the league or club.
- **A link to a part of the page misses.** The page is still being drawn when the browser jumps. A link to "Attack vs defence" stopped 1,385 pixels short. The season race's title ended up behind the header.
- **The address forgets things.** It keeps the league, season, tab and club, but not the matchweek, Points or Position, or the table's view.
- **Phone text is tiny.** At 390 pixels wide, text is about 4 pixels high on a club's rating chart and 7 on "Attack vs defence".
- **Four charts tell a screen reader little more than their title:** the season race, and a club's final positions, league position and rating.

## The owner's rules

Decided on 1 January 2027:

1. **No raw data leaves the site.** No data files, and no charts embedded on other sites. Pictures only.
2. **A shared link shows a picture**, as most links do.
3. **Visitors can save a chart as a still picture,** such as a JPEG. That includes the Results grid and the fixtures, with their scores, if the supplier's terms allow it.
4. **The addresses that the page loads its figures from stay as they are.** They already answer anybody who finds them, and the charts need them. Nothing new links to them.

## Goals

- Send somebody a link, and they see what it is about before they tap it.
- The link opens on the thing that was shared, and says which league, season and matchweek it is.
- Save any chart or table as a picture that says what it is and where it came from.
- Read every chart on a phone.
- Get the facts of every chart without seeing it, and use all of this from a keyboard.

## Not in this step

The owner agreed to leave these out:

- Embedding, and files of data.
- Zooming inside a chart, and a video or GIF of the race.
- Preview pictures of their own for Projected finish, Game state, Season records and the Results grid. They show the league table's picture under their own title.
- Buttons for Mastodon, Bluesky, WhatsApp and LinkedIn, for now. A copied link can be pasted into any of them, and a phone's own share menu lists the apps on it.

My call, so say if you want any of them:

- New previews for the home, About and "How this works" pages. They keep today's picture.
- Two known faults nearby, both already on [the list of work put off](../../PROJECT_MAP.md#9-work-that-was-put-off): the Back button after a change of season, and `/data/` with a slash at the end.

## What would make it a failure

- A preview names the wrong leader, or calls a club champions too early.
- A link opens on the wrong thing, or the page jumps while somebody is reading.
- Drawing pictures slows the Pi, or the football page waits for them.
- The page gets noticeably slower to open.
- Raw data gets a way out that it didn't have.

## What people see

### Two buttons

Each card on the Overview gets a Share button beside its title, and most get Enlarge. So do the Team tab's own card, and three charts in it: final positions, league position and Elo rating.

```
The season race     [Points|Position] [All|Top six|Bottom six]     (Enlarge) (Share)
```

| Card or chart                                                                             | Share | Enlarge |
| ----------------------------------------------------------------------------------------- | ----- | ------- |
| Season race, League table, Projected finish, Elo ratings, Attack vs defence, Results grid | Yes   | Yes     |
| Fixtures and results, Game state, Season records                                          | Yes   | No      |
| The three charts on the Team tab                                                          | Yes   | Yes     |
| The Team tab's card, for the club as a whole                                              | Yes   | No      |

- Those without Enlarge are lists, or a whole tab, which don't get easier to read when larger (my call).
- Head to head gets no buttons of its own (my call). The link to the club keeps the opponent that was picked.
- On a computer the buttons have an icon and a word. On a phone they have the icon only (my call).
- A chart with nothing to show yet has no buttons.
- The first press may take a moment. The button shows that it is busy. If the menu can't load, the page says "Couldn't open that just now. Please try again."

### Share

```
+----------------------------------+
| How your link will look          |
| [the preview picture]            |
| Copy link                        |
| Share link with an app...        |   <- only where the device has such a menu
|----------------------------------|
| Save picture                     |   <- joins in the third release
+----------------------------------+
```

- **The preview shows what the other person will get** (my call). It also means that the picture is already drawn when the chat app asks for it. While it is being drawn, its space says "Drawing the preview…". If it can't be drawn, the menu works without it.
- **Copy link says which kind of link it is:** "Link copied. It will show the latest figures", or "Link copied. It opens at matchweek 12". If the browser refuses to copy, the address shows in a box, already selected.
- Nothing from another company loads on the page.

### What a link says

| Part of the address           | Meaning                                                                                                                                                            |
| ----------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `league`, `season`            | As today. Copy link always writes both                                                                                                                             |
| `view=team`, `team`           | As today                                                                                                                                                           |
| `show`                        | The card: `race`, `table`, `fixtures`, `projection`, `game-state`, `ratings`, `attack-defence`, `records`, `grid`. On the Team tab: `finish`, `position`, `rating` |
| `week`                        | The matchweek's number as the page shows it, for the race, the table and the fixtures. `playoffs` for the play-offs page of the fixtures                           |
| `by=position`                 | The race shows positions, not points                                                                                                                               |
| `clubs=top` or `clubs=bottom` | The race highlights the top or bottom six                                                                                                                          |
| `table`                       | `home`, `away`, `form` or `ht`: the table's view                                                                                                                   |
| `against`                     | The opponent picked under "Head to head", in the link to the club                                                                                                  |
| `v`                           | The number of the nightly update that the preview was made from. The page itself ignores it                                                                        |

These words are permanent: links that people have sent must go on working.

- **For the race and the table, the matchweek is written only when it isn't the latest.** So a link to the race as it stands keeps up with the season, and a link to matchweek 12 stays on matchweek 12. The slider's "Kick-off" position writes no matchweek.
- **For the fixtures, it is always written** (my call). Otherwise "this weekend's games" would open on next weekend's. It moves only the fixtures, not the race or the table.
- **The matchweek is its own number,** not its place in the list. The two differ when a whole round is postponed.
- **The update's number is there for the preview** (my call). Mastodon keeps one preview for each address, for up to two weeks. Without the number, a new post could show last week's leader.
- **Anything that doesn't fit is ignored:** an unknown card, a matchweek that the season doesn't have. The page then opens as if that part weren't there.
- **Once the visitor changes something that the address names,** the address goes back to the plain one for what is on the screen: league, season, tab and club. The browser tab's title and the address that the page gives to other apps change with it. So a phone's own share button can't send the league that they started on.
- Moving the slider never adds anything to the address bar (my call). Only Copy link and "Share link with an app" write the full address.
- Old links and `#fd-fixtures` go on working.

### Opening a link

- The page waits until the cards above are drawn, then puts the card's title just under the header. It stays there while the projection and ratings arrive. It lets go as soon as the visitor scrolls, taps or presses a key. Keyboard and screen reader users start at that title.
- **The card shows its league and season,** such as "Premier League 2025/26", as the top of the page is out of sight.
- When the race or the table isn't at the latest matchweek, the card has a "Show the latest" button.

### Previews

![A link today, with the mascot, and as proposed, with the season race](../../ux/data-page-sharing/link-preview-before-and-after.jpg)

The site draws these itself: 1200 by 630 pixels, dark, with large text, and made to be read at the size of a chat message.

| The link shows                                             | Picture                                                                                                                                    | Headline, for example                                                 |
| ---------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------- |
| The season race, and `/data` with no card named            | Every club's line in grey, three in colour with names and points: the top three, or the bottom three if the link highlights the bottom six | "Arsenal lead by 5 points", or "Hull City are bottom, with 14 points" |
| League table                                               | The top five: place, club, played, goal difference, points                                                                                 | The same as the race                                                  |
| The table's Home, Away, Last 6 or Half time view           | The top five of that view                                                                                                                  | Plain: "League table: home games"                                     |
| Fixtures and results                                       | Up to six games with scores or dates, then "and 4 more"                                                                                    | "Matchweek 18: 29 to 30 December"                                     |
| Attack vs defence                                          | Every club as a grey dot, with the best attack and the best defence named                                                                  | "Arsenal have the best attack"                                        |
| Elo ratings                                                | The top five, with bars                                                                                                                    | "Arsenal are rated highest, on 1636"                                  |
| A club, or any of its three charts                         | Its place, points and record, and a line of its place through the season                                                                   | "Leeds United: 9th with 34 points"                                    |
| Projected finish, Game state, Season records, Results grid | The league table's picture, labelled "League table"                                                                                        | The league table's own headline                                       |

- **The title and the line under the picture** change too: "The season race: Premier League 2026/27", then a sentence. For the last row above, only that title names the card. Otherwise "Projected finish" would sit over today's table and read as a forecast.
- **Every picture says when it is from,** so an old one is still true. The latest figures say "As of 1 January 2027", the date of the last update. An earlier matchweek says "After matchweek 12". A finished season says "Final table". The newest matchweek is never called finished, because it starts to count with its first game.
- It follows the link's matchweek, Points or Position, and the table's view.
- **Fixtures show a day and no time,** because the site can't know the reader's time zone (my call).

**The headline for the race and the overall table.** The first row that fits wins:

| When                                                              | Headline                                                                              |
| ----------------------------------------------------------------- | ------------------------------------------------------------------------------------- |
| The league and season have no games, or don't exist               | Today's mascot picture                                                                |
| No game has been played                                           | "Starts on 14 August 2027", or "Not started yet" without a date, and no chart         |
| The link names an earlier matchweek                               | "Arsenal led by 5 points", or "Arsenal and Chelsea were level on 30 points"           |
| The site gives a club its C, even if two clubs finished level     | "Arsenal won the league"                                                              |
| The season is over, and no club has a C because the top are level | "Barcelona and Real Madrid finished level on 76 points"                               |
| The site can't tell whether the season is over                    | "Arsenal are top, with 85 points"                                                     |
| Clubs are level at the top                                        | "Arsenal and Chelsea are level on 47 points", or "Three clubs are level on 47 points" |
| Otherwise                                                         | "Arsenal lead by 5 points"                                                            |

- **Ties elsewhere** name both clubs, or count them: "Arsenal and Chelsea have the best attack", "Three clubs are level at the bottom, on 14 points".
- Once a season is over, a club's headline is "Leeds United finished 9th, with 54 points".
- Points taken off a club are already counted in the race and the overall table. The other four views leave them out, as the page does. That is one reason why their headlines claim nothing.
- **If a picture can't be drawn,** the app gets today's mascot picture, and the owner gets a Telegram message, as for other faults on the page.

### Enlarge

The card fills the screen, and everything on it goes on working: the slider, the play button, Points and Position, the table's views, Share.

- It shows the league and season. It hides the description and keeps the controls on one line, so that the chart gets the space.
- The chart is drawn again for the space it has. Its text is never smaller than 12 pixels. Turning a phone sideways draws it again, and a phone held upright suggests that.
- If it still can't fit, as with 24 club names on a phone held sideways, the chart scrolls. The slider and the close button stay in view.
- The close button, Esc and the browser's Back button all close it. The page is where it was, and the keyboard is back on the Enlarge button.
- **Clicking the season race or "Attack vs defence" still opens a club,** as it does today. That is why Enlarge is a button. The three charts on the Team tab do nothing when clicked today, so a click enlarges them (my call).
- **On a touch screen, tapping the race seems to do nothing today.** In the enlarged view, a tap names the club and offers a link to it (my call).

### Save picture

![Three saved pictures as they would look in a chat: from a computer, and two from a phone](../../ux/data-page-sharing/saved-pictures-in-a-chat.jpg)

These are trials, cut off at the bottom. The phone ones don't have the league, date and site address yet, and still say "Hover a line".

- It is a JPEG of the card as it stands, in the shape on the screen but sharper: the same matchweek, view and theme.
- **So a picture saved on a phone can be read in a chat.** It has three-letter club codes and fewer columns, as the phone page does. One saved on a computer has full names and is wide, so people have to open it to read it.
- It adds the card's title, the league and season, "Updated 1 January 2027", and the site's address. It leaves out the buttons and hints such as "Hover a line".
- **Club badges become a disc in the club's colour with its initials,** because the badges belong to the clubs. The same goes for previews.
- It downloads, as `season-race-premier-league-2026-27-matchweek-24.jpg`. **On an iPhone or iPad** it shows on the page with "Press and hold the picture to save it" (my call). People have reported that "Save Image" went missing from the iPhone's share menu. This is tried on a real iPhone before the third release.
- For the club as a whole, "Save picture" gives the club's preview picture (my call). The whole tab would be too long.
- While it works, it says "Making the picture…". If it fails: "Couldn't make the picture just now."

### Reading charts without seeing them

- **"Show as table"** under the five charts that aren't tables already. It opens on the page, turns into "Hide table", and has no button to copy or save it.

  | Chart                    | Its table                                                                            |
  | ------------------------ | ------------------------------------------------------------------------------------ |
  | The season race          | A row for each club, a column for each matchweek: points, or places in Position mode |
  | Attack vs defence        | Club, goals scored and conceded per game                                             |
  | A club's final positions | Place, chance                                                                        |
  | A club's league position | Matchweek, place                                                                     |
  | A club's Elo rating      | A row for each season: at the start, highest, lowest, at the end                     |

- **Each chart's spoken label says the main fact,** not only the title. For example: "Points by matchweek. Ashford Rovers lead with 52 points, five ahead of Castleford City. There is a table of this chart below."
- **Everything new works by keyboard,** in a sensible order, with a visible outline and a name that includes the card: "Share The season race".
- **Buttons are at least 24 pixels square on a computer and 44 on a phone.**
- **On a phone, text inside charts is at least 11 pixels high on the page too,** not only when enlarged. Hints such as "Hover a line" say something that works on a touch screen.

### Why there is no data download

The "How this works" page gets one sentence: "There is no data download, because the football data isn't ours to pass on." The owner approved this sentence on 1 January 2027.

## Limits

- **A preview shows the figures from when it was made, not today's.** Each app decides how long to keep one.
- **A link taken from the address bar has no update number in it,** so on Mastodon its preview can be up to two weeks old. Copy link doesn't have this problem.
- **Previews can't be tried in the real apps before the first release.** They fetch the picture from the live site.
- **Search engines may list more pages.** Each season and club becomes an address in its own right. Until now they were all told to count as `/data`. Mastodon and Facebook go by the same two tags, so the previews need this. Addresses that name a card, a matchweek, a view or an update ask search engines not to list them (my call). Otherwise there would be thousands.
- **Each new card will cost more** from now on: a preview, a headline, a spoken label and a table.
- The raw results stay readable at the addresses that the page uses. See rule 4.

## How it fits the site

- **Two kinds of picture, drawn in two places.** The site draws previews, because chat apps don't run a page's scripts. The visitor's browser makes saved pictures, which costs the Pi nothing.
- **No new football facts.** Previews use the same published figures as the page. They may pick the top row and subtract, and no more ([ADR-0006](../../adr/0006-football-logic-in-dbt-marts.md)).
- **The football page never waits for a picture.** It only names the picture's address, which changes with each update.
- **The page's "canonical" address and its `og:url`** (the two tags that say which address this page counts as) carry every part that changes the preview, `v` included, always in the same order. Unknown parts are left out.
- **The date of the last update** goes into the page itself, not into the figures that the page loads, so rule 4 holds.
- **A rush of requests can't hold up the site.** It can answer eight at a time, and one Mastodon post makes many servers ask within seconds. So:
  - Each of the site's two processes draws one picture at a time.
  - A second request for the same picture waits for the first, for a few seconds at most.
  - A mascot sent as a stand-in is never stored, and may be kept for a minute at most, as with badges.
  - An old picture's address still answers, with the current picture. A made-up update number never makes a new stored picture.
  - Pictures are drawn when asked for, and kept in a store of their own with a limit. Only real leagues, seasons, matchweeks and clubs have one.
- **Nothing to install on the Pi.** The drawing tool, Pillow, is already part of the website. The lettering needs a font file in the repo: Inter, which is free and open. It must cover the accents in club names.
- **No change to the web server's settings,** and the block on other sites framing the page stays.
- **Nothing new on the page is an ordinary link to `/data`.** Chrome loads such pages in advance when the mouse rests on them, which would load the football page again and again.
- **First load stays light.** The page's scripts are 98.0 KB of a 99 KB limit. The Share menu, Enlarge, "Save picture" and "Show as table" load when first pressed. What has to be there from the start may add 4 KB at most over the three releases, and the limit goes up in the pull request that needs it ([ADR-0022](../../adr/0022-speed-budgets.md)).
- **No outside library** ([ADR-0019](../../adr/0019-javascript-modules-without-a-build.md)).
- **A new decision record** says why the site draws its own previews, and the limit on working out facts there.

## Approaches

### How much to build

1. **Everything here, in three releases (chosen by the owner after the review).** The most to look after: six preview designs, each with its own headline rules.
2. **Links that land properly, with previews for the race and clubs only.** Far less to maintain. It drops Enlarge, saved pictures, "Show as table" and readable charts on phones.

### Where the pictures come from

1. **Two kinds (chosen by the owner).** A simple, bold preview drawn by the site, and a saved picture that matches the screen. Each preview design is a second drawing to look after.
2. **One picture for both, drawn by the site.** One idea to explain. But 20 club names can't be read at the size of a chat message, and it can't match what was on screen.
3. **A browser on the Pi photographs each chart every night.** Previews would match the page exactly. It needs a whole web browser on the Pi, and tens of thousands of pictures.

### The shape of a saved picture

1. **As on the screen (chosen by the owner after the review).** The least work. Pictures differ between a phone and a computer.
2. **One narrower shape on every device.** Readable in a chat wherever it was saved. But each chart would need a second, hidden copy.

### How a picture is saved (my call)

1. **Let the browser draw a copy of the card into a picture.** One method for every card. Tried on the season race, the league table and the projection, in Chromium and in WebKitGTK, which has the same engine as Safari. All six came out clean, at 205 to 319 KB. Two at phone size, in Chromium, were 203 and 357 KB.
2. **Draw each card again by hand.** Full control, but twelve more drawings to keep in step.
3. **Add a library such as html2canvas.** The site uses none, and it would weigh more than all of this.

### How a link names a card (my call)

1. **`show=` in the address.** The site sees it, so the preview can match.
2. **`#` and a name, the usual way.** The part after `#` is never sent to the site, so every card would have the same preview.
3. **A page for each chart.** Clean addresses, but a dozen pages to build, and people would land away from the rest.

## Releasing it

Three pull requests (chosen by the owner after the review), each useful alone, with no waiting between them:

1. **Links and previews.** The Share button with Copy link, opening a link, previews and titles.
2. **Reading.** Charts that draw at any size, readable text on phones, spoken labels, and "Show as table".
3. **Enlarge and "Save picture".**

After the first goes live, the owner sends themselves one link on WhatsApp and one on Mastodon. If the preview is wrong, that is the time to know.

**Going back:** press **Revert** on that pull request. No stored data changes. Links already sent still open the football page, on the right league and season, without the rest. A picture that is already in somebody's chat can't be taken back.

## How we'll know it works

First release: links and previews

1. Each card's link opens with that card's title just under the header, on a computer and on a phone, and it is still there once everything has loaded. The card shows its league and season.
2. Scrolling, tapping or typing while the page loads stops it from moving again.
3. A link restores every part of the address in the table above. `week` is the number that the page shows, also in a season with a wholly postponed round. `v` changes nothing on the page.
4. After a change of league, season, tab, club, matchweek or view, nothing out of date is left in the address, the tab's title, or the canonical and `og:url` tags.
5. Nonsense in the address never breaks the page or its preview. Today's links and `#fd-fixtures` work as before.
6. Each row of the table of previews gives its own title, sentence, picture and description of the picture.
7. Each row of the table of headlines is right, on made-up seasons for each, and so are the ties. One season has points taken off, and one has level clubs and a C.
8. With a matchweek half played, no picture or sentence says "after" it.
9. The picture is 1200 by 630, under 300 KB, and can be read at 400 pixels wide, with the longest and the most accented club names.
10. The fixtures preview and the card on the page agree on the games, their order and the dates, on the made-up league.
11. Two links that should look different never share a canonical address, and a link copied after an update has a new one, also with two updates in a day.
12. An unknown league, season, matchweek or club is "not found", and nothing is drawn or kept. An old picture's address gives the current picture.
13. With many requests for pictures at once, and with drawing that is slow or fails, the football page still opens as fast. A failure reaches the owner by Telegram.
14. Resting the mouse on a new button doesn't load the football page again.
15. The Share menu's items do what they say, and nothing loads from another site. Without a preview, the menu still works.

Second release: reading

16. Text in charts on a phone is 11 pixels or more.
17. Every "Show as table" matches its chart's figures.
18. Each of the four charts' spoken labels gives its main fact.

Third release: Enlarge and "Save picture"

19. Every enlarged chart has text of 12 pixels or more, upright and sideways, on phones 390 and 320 pixels wide. With 24 clubs, every name can be reached and the slider stays in view.
20. The close button, Esc and Back all close it, and the keyboard returns to the button. The slider, play button and views work while enlarged.
21. A saved picture is a JPEG in the shape on the screen, at least twice as sharp, with the card's title, league, season, date and site address, no club badges and no buttons, in both themes.

Each release

22. Everything new works by keyboard alone, and the automatic accessibility check finds nothing, with each menu, table and enlarged card open, in both themes.
23. Nothing offers a data file, and other sites still can't frame any page.
24. The speed limits hold, with at most 4 KB more script at first load over all three.

All can be automatic tests, apart from the reading in 9, which needs a person. The tests run in Chromium. Saving a picture is also tried by hand in Safari's engine, on a real iPhone, and in Firefox if it can be had.

Before the first release, every headline for every stored season is listed, and the odd ones are read by a person.

### Is it useful?

There are no visitor numbers. After the third release, the owner sends a link to three people who don't know the site, and asks before they tap it: "What do you think this is?" After they open it: "Which league and season is this, and is it today's table?" Then: "Save that chart and send it to somebody." It worked if all three can do it unaided. This can join [the test with three people](../../PROJECT_MAP.md#9-work-that-was-put-off) that is still to come.

## Not checked

- **The data supplier's terms.** Nobody in this work could open the pages. Search summaries suggest that the supplier gives no licence to publish the data. If so, that concerns the site as it is today, not only pictures.
- How long the Pi takes to draw a preview. It took 0.35 seconds on this machine.
- Real previews in any app. From search results, not from the makers' own pages: [WhatsApp](https://developers.facebook.com/documentation/business-messaging/whatsapp/link-previews/) wants a picture under 600 KB. A reviewer read Mastodon's two weeks in its own code. How long the others keep a preview isn't known.
- What a phone's own share button sends. Reports say that it is the "canonical" address. They are some years old.
- Firefox, a real iPhone, a real Android phone, and a real screen reader.

## Left to the builder

- The names of the picture's address, the files and the modules, within the rules in `AGENTS.md`.
- How the cards are handed to the enlarged view, and how the charts learn their size. Measure the scripts after the first chart.
- Layout details of the previews, and their colours. The three coloured lines must be told apart by people who are colour-blind, and each has a name beside it.
- How many pictures to keep, and how many seconds a request may wait. Measure first. A full season of 20 clubs has about 400 different pictures.
- Where the buttons sit when a phone's title row is full.
- The wording of the sentence under each preview's title.
- Tests that pin today's behaviour on purpose: `beara_bones/home/tests/test_site_files.py` says that every league counts as `/data`.
