# Sharing and accessibility on the football page: design

**Status:** Draft of 1 January 2027, for the trio review. The owner chose the approach and the scope in conversation that day. Anything marked "my call" is a proposal the owner hasn't ruled on.

**Lane:** Standard. It changes public pages only. No stored data, sign-in or permission changes.

## Why

The owner wants to improve accessibility and sharing on the football page. I take "accessibility" to mean both easier to get at, and usable by keyboard or screen reader (software that reads the page aloud). I think the aim is for one good chart to travel on its own, and bring people back to the site. The owner has seen both readings and hasn't corrected them.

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
3. **Visitors can save a chart as a still picture,** such as a JPEG.
4. **The addresses that the page loads its figures from stay as they are.** They already answer anybody who finds them, and the charts need them. Nothing new links to them.

## Goals

- Send somebody a link, and they see what it is about before they tap it.
- The link opens on the thing that was shared, in the state it was shared in.
- Save any chart or table as a picture that says what it is and where it came from.
- Read every chart on a phone.
- Get the facts of every chart without seeing it, and use all of this from a keyboard.

## Not in this step

The owner agreed to leave these out:

- Embedding, and files of data.
- Zooming inside a chart, and a video or GIF of the race.
- Preview pictures of their own for Projected finish, Game state, Season records and the Results grid. They show the league table's picture under their own title.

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

### Three buttons

Each card on the Overview gets small buttons beside its title. So do the Team tab's own card, and three charts in it: final positions, league position and Elo rating.

```
The season race     [Points|Position] [All|Top six|Bottom six]   (Link) (Enlarge) (Share)
```

| Card or chart                                                                             | Link | Enlarge | Share |
| ----------------------------------------------------------------------------------------- | ---- | ------- | ----- |
| Season race, League table, Projected finish, Elo ratings, Attack vs defence, Results grid | Yes  | Yes     | Yes   |
| Fixtures and results, Game state, Season records                                          | Yes  | No      | Yes   |
| The three charts on the Team tab                                                          | Yes  | Yes     | Yes   |
| The Team tab's card, for the club as a whole                                              | Yes  | No      | Yes   |

Those without Enlarge are lists, or a whole tab, which don't get easier to read when larger (my call).

Head to head gets no buttons of its own (my call). The link to the club keeps the opponent that was picked.

Clicking a chart still opens a club, as it does now on the season race and "Attack vs defence". That is why Enlarge is a button.

### Link

Pressing it copies the address and says "Link copied". If the browser refuses, the address shows in a box, already selected. It is a real link, so a right-click or a long press works too (my call).

**The address says what to show:**

| Part of the address           | Meaning                                                                                                                                                            |
| ----------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `league`, `season`            | As today. The button always writes both                                                                                                                            |
| `view=team`, `team`           | As today                                                                                                                                                           |
| `show`                        | The card: `race`, `table`, `fixtures`, `projection`, `game-state`, `ratings`, `attack-defence`, `records`, `grid`. On the Team tab: `finish`, `position`, `rating` |
| `week`                        | A matchweek, for the race, the table and the fixtures. `playoffs` for the play-offs page of the fixtures                                                           |
| `by=position`                 | The race shows positions, not points                                                                                                                               |
| `clubs=top` or `clubs=bottom` | The race highlights the top or bottom six                                                                                                                          |
| `table`                       | `home`, `away`, `form` or `ht`: the table's view                                                                                                                   |
| `against`                     | The opponent picked under "Head to head", in the link to the club                                                                                                  |
| `on`                          | The date of the figures when the link was copied. The page itself ignores it                                                                                       |

- **The matchweek is written only when it isn't the latest.** So a link to the race as it stands keeps up with the season, and a link to matchweek 12 stays on matchweek 12. For the fixtures card, "the latest" is the page that it opens on.
- **Anything that doesn't fit is ignored:** an unknown card, a matchweek that the season doesn't have. The page then opens as if that part weren't there.
- **The date is there for the preview** (my call). Mastodon keeps one preview for each address, for up to two weeks. Without the date, a new post could show last week's leader. With it, each update gives a new address, and the link still opens the latest figures.
- The address bar itself doesn't change while the slider moves (my call). Only the button writes the full address.
- Old links and `#fd-fixtures` go on working.

**Landing.** The page waits until the cards above are drawn, then puts the card's title just under the header. It stays there while the projection and ratings arrive. It lets go as soon as the visitor scrolls, taps or presses a key. Keyboard and screen reader users start at that title.

### Previews

![A link today, with the mascot, and as proposed, with the season race](../../ux/data-page-sharing/link-preview-before-and-after.jpg)

The site draws these itself: 1200 by 630 pixels, dark, with large text, and made to be read at the size of a chat message.

| The link shows                                             | Picture                                                                                                                                    | Headline, for example                                                 |
| ---------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------- |
| The season race, and `/data` with no card named            | Every club's line in grey, three in colour with names and points: the top three, or the bottom three if the link highlights the bottom six | "Arsenal lead by 5 points", or "Hull City are bottom, with 14 points" |
| League table                                               | The top five: place, club, played, goal difference, points                                                                                 | As the race for the overall table. For the other views, see below     |
| Fixtures and results                                       | Up to six games with scores or dates, then "and 4 more"                                                                                    | "Matchweek 18: 29 to 30 December"                                     |
| Attack vs defence                                          | Every club as a grey dot, with the best attack and the best defence named                                                                  | "Arsenal have the best attack"                                        |
| Elo ratings                                                | The top five, with bars                                                                                                                    | "Arsenal are rated highest, on 1636"                                  |
| A club, or any of its three charts                         | Its place, points and record, and a line of its place through the season                                                                   | "Leeds United: 9th with 34 points"                                    |
| Projected finish, Game state, Season records, Results grid | The league table's picture                                                                                                                 | The card's name                                                       |

- **The title and the line under it** change too: "The season race: Premier League 2026/27", then a sentence. The browser tab names the league and season.
- **It follows the link's matchweek** for the race, the table and the fixtures. It follows Points or Position and the table's view as well.
- **Every picture of the race, the table or a club says which matchweek it is from,** such as "After matchweek 24". So an old preview is still true.
- **Fixtures show a day and no time,** because the site can't know the reader's time zone (my call).

**What the headline says when it isn't simple:**

| When                                                | Headline                                                                              |
| --------------------------------------------------- | ------------------------------------------------------------------------------------- |
| Clubs are level on points at the top                | "Arsenal and Chelsea are level on 47 points", or "Three clubs are level on 47 points" |
| The season is final and the site gives a club its C | "Arsenal are champions"                                                               |
| The season is over and no club has a C              | "Arsenal finished top"                                                                |
| An earlier matchweek                                | "Arsenal led by 5 points", with "After matchweek 12"                                  |
| No game has been played                             | "Starts on 14 August 2027", with the league, the season and no chart                  |
| The league and season have no games, or don't exist | Today's mascot picture                                                                |
| The table's Home view                               | "Arsenal have the best home record"                                                   |
| The table's Away view                               | "Arsenal have the best away record"                                                   |
| The table's Last 6 view                             | "Arsenal are the form team: 16 points from 6"                                         |
| The table's Half time view                          | "Arsenal would be top at half time"                                                   |
| A picture can't be drawn                            | Today's mascot picture. The fault is logged                                           |

Points taken off a club are already counted in the race and the overall table. The other four views leave them out, as the page does, so their headlines never say who leads the league.

### Enlarge

The card fills the screen, and everything on it goes on working: the slider, the play button, Points and Position, the table's views.

- The chart is drawn again for the space it has. Its text is never smaller than 12 pixels. Turning a phone sideways draws it again.
- If it still can't fit, as with 24 club names on a phone held sideways, the chart scrolls. The slider and the close button stay in view.
- The close button, Esc and the browser's Back button all close it. The page is where it was, and the keyboard is back on the Enlarge button.
- Pressing a club closes it and opens the club, as on the page.

### Share

A small menu, the same on a phone and a computer:

```
+----------------------------------+
| [the preview picture]            |
| Save picture                     |
| Copy link                        |
| Share with another app...        |   <- only where the device has such a menu
| Mastodon · Bluesky · WhatsApp    |
| LinkedIn                         |
+----------------------------------+
```

- **It shows the preview** (my call). People see what the other person will get, and the picture is already drawn when the chat app asks for it. The Link button asks for it quietly, for the same reason.
- **The four networks are plain links** that open in a new tab with the address filled in, and the title too where the network takes one. LinkedIn probably takes only the address. Nothing from those companies loads on the page, so they learn nothing until somebody presses one.

**Save picture:**

![A saved picture of the season race](../../ux/data-page-sharing/saved-picture.jpg)

- It is a JPEG of that card as it stands: the same matchweek, view and theme.
- It adds the card's title, the league and season, the date of the last update, and the site's address. It leaves out the buttons and hints such as "Hover a line".
- It comes out at the computer's layout and the same width on every device, so a phone doesn't give a cramped one.
- **Club badges become a disc in the club's colour with its initials,** because the badges belong to the clubs. The same goes for previews.
- On a phone that can share files, it opens the phone's own share menu with the picture, so it can go to Photos or to a chat. Elsewhere it downloads, as `season-race-premier-league-2026-27-matchweek-24.jpg`.
- For the club as a whole, "Save picture" gives the club's preview picture (my call). The whole tab would be too long.
- If it fails, the page says "Couldn't make the picture just now."
- **A picture of the Results grid or the fixtures shows real scores** (my call to allow it). It is a picture of what is on the page, and not a data file.

### Reading charts without seeing them

- **"Show as table"** under the five charts that aren't tables already. It opens on the page, with no button to copy or save it.

  | Chart                    | Its table                                                                            |
  | ------------------------ | ------------------------------------------------------------------------------------ |
  | The season race          | A row for each club, a column for each matchweek: points, or places in Position mode |
  | Attack vs defence        | Club, goals scored and conceded per game                                             |
  | A club's final positions | Place, chance                                                                        |
  | A club's league position | Matchweek, place                                                                     |
  | A club's Elo rating      | A row for each season: at the start, highest, lowest, at the end                     |

- **Each chart's spoken label says the main fact,** not only the title. For example: "Points by matchweek. After matchweek 24 Ashford Rovers lead with 52, five ahead of Castleford City. There is a table of this chart below."
- **Everything new works by keyboard,** in a sensible order, with a visible outline and a name that includes the card: "Enlarge The season race".
- **Buttons are at least 24 pixels square on a computer and 44 on a phone.**
- **On a phone, text inside charts is at least 11 pixels high on the page too,** not only when enlarged (my call). The charts have to learn to draw at any size for Enlarge anyway.

## Limits

- **A preview shows the figures from when it was made, not today's.** The link itself opens the latest figures, unless it names a matchweek. Each app decides how long to keep a preview.
- **A link taken from the address bar has no date in it,** so on Mastodon its preview can be up to two weeks old. The Link and Share buttons don't have this problem.
- **Previews can't be tried in the real apps before the release.** They fetch the picture from the live site.
- **Search engines may list more pages.** Each season and club becomes an address in its own right. Until now they were all told to count as `/data`. Mastodon and Facebook go by the same two tags, so the previews need this. Addresses that name a card, a matchweek, a view or a date ask search engines not to list them (my call). Otherwise there would be thousands.
- The raw results stay readable at the addresses that the page uses. See rule 4.

## How it fits the site

- **Two kinds of picture, drawn in two places.** The site draws previews, because chat apps don't run a page's scripts. The visitor's browser makes saved pictures, which costs the Pi nothing.
- **No new football facts.** Previews use the same published figures as the page: the season, its tables at every matchweek, and the ratings.
- **The football page never waits for a picture.** It only names the picture's address, which changes with each nightly update.
- **The page's "canonical" address and its `og:url`** (the two tags that say which address this page counts as) carry every part that changes the preview, the date included, always in the same order. Unknown parts are left out.
- **The date of the last update** goes into the page itself, not into the figures that the page loads, so rule 4 holds.
- **Drawing is kept in check.** A picture is drawn once and kept until the next update, in a store of its own with a limit. Only real leagues, seasons, matchweeks and clubs have one. Only a few are drawn at once.
- **Nothing to install on the Pi.** The drawing tool, Pillow, is already part of the website. The lettering needs a font file in the repo: Inter, which is free and open. It must cover the accents in club names.
- **No change to the web server's settings,** and the block on other sites framing the page stays.
- **First load stays light.** The page's scripts are 98.0 KB of a 99 KB limit. Enlarge, Share, "Save picture" and "Show as table" load when first pressed. What has to be there from the start may add 4 KB at most, and the limit goes up in the same pull request ([ADR-0022](../../adr/0022-speed-budgets.md)).
- **No outside library** ([ADR-0019](../../adr/0019-javascript-modules-without-a-build.md)).
- **A new decision record** says why the site draws its own previews.

## Approaches

### Where the pictures come from

1. **Two kinds (chosen by the owner).** A simple, bold preview drawn by the site, and a saved picture that matches the screen. Each preview design is a second drawing to look after.
2. **One picture for both, drawn by the site.** One idea to explain. But 20 club names can't be read at the size of a chat message, and it can't match what was on screen.
3. **A browser on the Pi photographs each chart every night.** Previews would match the page exactly. It needs a whole web browser on the Pi, and thousands of pictures.

### How a picture is saved (my call)

1. **Let the browser draw a copy of the card into a picture.** One method for every card. Tried on the season race, the league table and the projection, in Chromium and in WebKitGTK, which has the same engine as Safari. All six came out clean, at 205 to 319 KB.
2. **Draw each card again by hand.** Full control, but twelve more drawings to keep in step.
3. **Add a library such as html2canvas.** The site uses none, and it would weigh more than all of this.

### How a link names a card (my call)

1. **`show=` in the address.** The site sees it, so the preview can match.
2. **`#` and a name, the usual way.** The part after `#` is never sent to the site, so every card would have the same preview.
3. **A page for each chart.** Clean addresses, but a dozen pages to build, and people would land away from the rest.

## Releasing it

Two pull requests (my call), each useful alone:

1. **Links and reading.** The Link button, landing, previews, titles, spoken labels, "Show as table", and readable text on phones.
2. **Enlarge and Share.** Both buttons, and "Save picture".

After the first goes live, the owner sends themselves one link on WhatsApp and one on Mastodon. If the preview is wrong, that is the time to know.

**Going back:** press **Revert** on the pull request. No stored data changes. Links already sent still open the football page, on the right league and season, without the rest.

## How we'll know it works

Links

1. Each card's link opens with that card's title just under the header, on a computer and on a phone, and it is still there once everything has loaded.
2. Scrolling, tapping or typing while the page loads stops it from moving again.
3. A link restores every part of the address in the table above. A matchweek is there only when it isn't the latest. The date changes nothing on the page.
4. Nonsense in the address never breaks the page or its preview.
5. Today's links and `#fd-fixtures` work as before.

Previews

6. Each row of the table of previews gives its own title, sentence, picture and description of the picture.
7. Each row of the table of headlines is right, on made-up seasons for each, one with points taken off among them.
8. The picture is 1200 by 630, under 300 KB, and can be read at 400 pixels wide, with the longest and the most accented club names.
9. A link with a matchweek shows that matchweek in its preview. Two links that should look different never share a canonical address, and the same link copied after an update has a new one.
10. The picture's address changes after an update. An unknown league, season, matchweek or club is "not found" and nothing is drawn or kept.
11. The football page opens as fast when no picture has been drawn, and when drawing fails.

Enlarge, Share and pictures

12. Every enlarged chart has text of 12 pixels or more, upright and sideways, on phones 390 and 320 pixels wide. With 24 clubs, every name can be reached and the slider stays in view.
13. The close button, Esc and Back all close it, and the keyboard returns to the button.
14. The slider, play button and views work while enlarged.
15. Every item in the Share menu does what it says, and nothing loads from another site before a press.
16. A saved picture is a JPEG with the card's title, league, season, date and site address, no club badges and no buttons, in both themes. Its size is the same from a phone.
17. Nothing offers a data file, and other sites still can't frame any page.

For everyone

18. Every "Show as table" matches its chart's figures.
19. Everything new works by keyboard alone, and the automatic accessibility check finds nothing, with each menu, table and enlarged card open, in both themes.
20. Text in charts on a phone is 11 pixels or more.
21. The speed limits hold, with at most 4 KB more script at first load.

All can be automatic tests, apart from the reading in 8, which needs a person. The tests run in Chromium. Saving a picture should also be tried by hand in Safari's engine, and in Firefox if it can be had.

### Is it useful?

There are no visitor numbers. After the second release, the owner sends a link to three people who don't know the site, and asks before they tap it: "What do you think this is?" Then: "Save that chart and send it to somebody." It worked if all three can do both unaided. This can join [the test with three people](../../PROJECT_MAP.md#9-work-that-was-put-off) that is still to come.

## Not checked

- **What the data supplier's terms say about pictures** made from the data. I couldn't open [the](https://www.api-football.com/terms) [pages](https://api-sports.io/terms) from here, so the owner is to read them before the first release.
- How long the Pi takes to draw a preview. It took 0.35 seconds on this machine.
- Real previews in WhatsApp, Mastodon, Bluesky, LinkedIn or Signal. From search results, not from the makers' own pages: [WhatsApp](https://developers.facebook.com/documentation/business-messaging/whatsapp/link-previews/) wants a picture under 600 KB, and Mastodon goes by the page's "canonical" address. A reviewer read the two weeks in Mastodon's own code. How long the others keep a preview isn't known.
- Mastodon's [official share link](https://blog.joinmastodon.org/2026/03/a-new-share-button/): the exact form of its address.
- Firefox, a real iPhone, a real Android phone, and a real screen reader.

## Left to the builder

- The names of the picture's address, the files and the modules, within the rules in `AGENTS.md`.
- How the cards are handed to the enlarged view, and how the charts learn their size.
- Layout details of the previews, and their colours. The three coloured lines must be told apart by people who are colour-blind, and each has a name beside it.
- How many pictures to keep, and how many to draw at once. Measure first.
- Where the buttons sit when a phone's title row is full.
- The wording of the sentence under each preview's title.
