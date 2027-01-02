# ADR-0032: The site draws its own link previews, two requests at a time

**Status:** Accepted, 1 January 2027.

## Context

When somebody posts a link, apps such as WhatsApp fetch the page, read the address of its picture (`og:image`), and fetch that picture. Every link to the site showed the mascot, whatever league, club or chart it led to. The owner wants each link to show what it is about ([the design](../superpowers/specs/2027-01-01-data-page-sharing-design.md)).

The page's charts are drawn by its scripts, in the visitor's browser. Chat apps don't run a page's scripts, so for them the charts aren't there. Something else has to make the picture:

- **The site draws it, when somebody asks for it,** with Pillow, a drawing library that the site already had. It is a second drawing of each chart to look after.
- **A browser on the Pi photographs the charts every night.** The pictures would match the page exactly. But the Pi would need a whole web browser, and it would make tens of thousands of pictures, most of which nobody asks for.

Drawing when asked has a danger. The site can answer eight requests at a time: two processes, with four threads each. One post on Mastodon makes many servers ask for the same picture within seconds.

## Decision

The first, at one address: `/data/preview.jpg`, with the link's own words.

- **What the drawing may work out.** The football facts stay in the published tables ([ADR-0006](0006-football-logic-in-dbt-marts.md)). A headline or a picture may do three things with them: pick the rows at the top or the bottom, take one number from another, and divide goals by games. The third is there because no published table holds goals per game, and the page's own chart already does the same sum. Anything more belongs in a mart.
- **The page never draws.** It only names the picture's address. A picture that is slow or fails can't hold up the football page. The Share menu asks for it only when somebody opens the menu, and shows no picture if the answer is the mascot.
- **At most two requests in each process may draw or wait** (`AT_ONCE` in `data/previews.py`). One draws. The second waits for it, three seconds at most, as it often wants the same picture. Everybody else gets a stand-in at once: the mascot, the site's own preview picture. So a drawing never holds more than two of a process's four threads. The owner chose the mascot for this.
- **A stand-in is never stored,** and apps may keep it for a minute only. It says nothing about the link, so the next request must be able to get the real picture. The same goes for a drawing that fails: the app gets the mascot, and the owner a message ([ADR-0025](0025-alerts-for-site-errors.md)).
- **Pictures have a store of their own,** `beara_bones/cache/previews/`, for 1,000 pictures and a week. Each is stored with a stamp: the site's version, the number of the publish, and the version of the stored figures. With another stamp it is drawn again, in the same place, so old pictures don't pile up. The stamp is read before any figures. A publish that lands during a drawing therefore means one drawing too many, and never an old picture that stays. One that can't be read, because its file is damaged, counts as not stored, and is drawn again.
- **Links with the same picture share one.** Projected finish, Game state, Season records and the Results grid have no picture of their own and borrow the league table's.
- **Nothing is drawn or kept for a league, season, matchweek, club or card that doesn't exist.** The answer is "not found". A made-up update number (`v`) gets the current picture, and makes no new one.
- **One visitor can have 20 new pictures drawn a minute,** in each process. Otherwise one person could keep the Pi drawing. Stored pictures don't count. An IPv6 address counts by its first half, because one household has all the addresses that begin with it. Visitors' addresses stay in memory, never on the disk or in the log, and go with the first new picture that somebody asks for after the minute.
- **Browsers are told not to show the picture on other sites** (`Cross-Origin-Resource-Policy`). The owner wants no charts embedded elsewhere. Apps that fetch the picture themselves aren't affected.

## Measured

On the computer it was built on, **not on the Pi**, with the demo league of 20 clubs, served as in production:

| Picture                     | Drawn | Seconds, middle and slowest | Size, middle and largest |
| --------------------------- | ----- | --------------------------- | ------------------------ |
| The season race             | 13    | 0.04 and 0.06               | 107 and 129 KB           |
| The league table, all views | 15    | 0.05 and 0.08               | 106 and 108 KB           |
| Fixtures                    | 12    | 0.05 and 0.07               | 119 and 121 KB           |
| A club                      | 12    | 0.04 and 0.04               | 69 and 75 KB             |
| The ratings                 | 1     | 0.05                        | 104 KB                   |
| Attack vs defence           | 1     | 0.04                        | 76 KB                    |

- The seconds are for the whole answer, with the season's figures already stored. A picture from the store took 0.007 seconds.
- **100 pictures of all kinds took 9.0 MB on the disk, so 1,000 take about 90 MB.** If each were as large as the largest, they would take about 130 MB. The limit for the disk was 150 MB, so 1,000 stays.
- How long the Pi takes isn't known. The log says it for each drawing: `Link preview: drew race in 1.8 s`.

## Consequences

- **Every new card costs a headline and a picture too** (`data/headlines.py`, `data/preview_facts.py` and `data/preview_picture.py`), or a line in `data/previews.py` that says it borrows the table's.
- In a rush right after an update or a release, some apps get the mascot, and may show it for as long as they like. Opening the link's picture once before posting avoids that.
- **The limit for one address doesn't stop an attack from many.** Such an attack would fill both places, and then new links show the mascot, as every link did before.
- **Two limits add up.** Badges may hold two of a process's four threads while the file store is slow ([ADR-0026](0026-the-site-gives-up-on-the-file-store.md)). With two more for pictures, all four can be taken, and pages then wait a few seconds.
- Just after a publish, the season's figures and its tables can come from different publishes for a moment, because they are stored apart. A picture that needs both is then not drawn, and the app gets the mascot. The owner can get a message about it, which is a false alarm if it comes during a football update.
- An app that lets its reader's browser fetch the picture from our address would show none, because of the header above. Which apps do that isn't known.
- If `--blocking-threads` changes, `AT_ONCE` in `data/previews.py` must change with it, as the one in `home/file_store.py`.
