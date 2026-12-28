# What one rating scale changed on the real seasons

Measured on 28 December 2026, on the 109 real league seasons that the live site shows. The version that is live now and this branch were each built from the same games.

**The outcome:** the shared ratings do what was agreed, and no fault was found in them. The nightly update took 4.8% longer, just inside the limit of 5%. **The projected finish moves more than "a little" for a few clubs.** The biggest change is West Ham's chance of going straight up, from 9.5% to 17.2%.

Two terms:

- A **rating** is a number for a club's strength. It goes up after a good result and down after a bad one.
- **Projected points** are what the page expects a club to finish the season with. It plays the remaining games 5,000 times by computer and takes the average. Each club's rating at the start of the season is one of the things it uses.

## The biggest changes in 2026/27

These compare the old ratings with the new ones, with everything else the same. The clubs that move most have just changed league, because they now bring their own rating with them. Until now, every club that was new to a league started on the same number.

The 5,000 runs use chance, so some movement means nothing. The last column shows how far a figure moved at most when only the luck changed, over 20 tries. The column before it is the average change over those 20 tries, which is the fairer measure of the ratings' effect.

**Premier League**

| What                               | Club     | Old ratings | New ratings | Average change | Luck alone, at most |
| ---------------------------------- | -------- | ----------- | ----------- | -------------- | ------------------- |
| Projected points                   | Hull     | 53.6        | 52.0        | −1.6           | 0.5                 |
| Chance of the title                | Arsenal  | 56.7%       | 56.0%       | −0.4           | 2.5                 |
| Chance of the top four             | Leeds    | 13.0%       | 19.1%       | +4.5           | 3.2                 |
| Chance of fifth, the Europa League | Hull     | 4.1%        | 2.6%        | −1.5           | 1.7                 |
| Chance of going down               | Coventry | 68.6%       | 64.8%       | −4.9           | 2.5                 |

The title race and fifth place moved no more than luck can move them. The number of whole points shown changes for 4 of the 20 clubs, by one or two. Hull and Bournemouth swap 10th and 11th in the projected order.

**Championship**

| What                                | Club     | Old ratings | New ratings | Average change | Luck alone, at most |
| ----------------------------------- | -------- | ----------- | ----------- | -------------- | ------------------- |
| Projected points                    | West Ham | 74.0        | 77.2        | +3.3           | 0.5                 |
| Chance of the title                 | Wolves   | 17.7%       | 22.0%       | +5.4           | 1.4                 |
| Chance of the top two, straight up  | West Ham | 9.5%        | 17.2%       | +8.4           | 1.8                 |
| Chance of the play-offs, 3rd to 8th | West Ham | 57.5%       | 64.2%       | +6.2           | 2.6                 |
| Chance of going down                | Burnley  | 46.9%       | 38.8%       | −8.5           | 2.7                 |

West Ham, Wolves and Burnley came down last summer. Each used to start level with the clubs coming up. Now each starts above most of the league, so each looks stronger. West Ham go from 7th to 4th in the projected order, and nine clubs change places in it. The number of whole points shown changes for 9 of the 24 clubs.

Southampton's projected points also fall, from 79 to 75. That is the four points taken off them this season, not the ratings.

These changes don't make the projection better or worse at guessing results: the test made for the design found no difference that could be measured ([ADR-0029](../../adr/0029-one-rating-scale-for-two-leagues.md)).

## What was checked

- **The other five leagues didn't change.** All 50,977 of their rating rows are the same in both versions.
- **Leeds have one unbroken line** from 2011/12 to today, with a rating for every one of their 680 games. The page draws it as one line, from either league's page. It ends 2011/12 on 1249 and stands at 1566 today.
- **Every club opens where the rule says.** There were 45 moves up, 48 moves down and 48 arrivals from outside the two leagues. All open within one point of the rule, which is rounding. A second version of the sums, written separately, gave the same number in all 30,486 rows.
- **Championship ratings read about 210 lower.** The average club is on 1290, and it was 1500. In the Premier League it is on 1533.
- **All 109 seasons open** with no error, and with the table, the fixtures, the ratings and the notes in place. Each of the 103 finished seasons names a champion, who is first in our table. The other six are this season's, still being played.
- **One finished season has games without a result:** Ligue 1 2019/20, which was stopped in March 2020. The page says "Final table", names Paris Saint Germain as champions, shows the 101 games as "Cancelled", and explains the season under the table.
- **The checks gave one warning, the same in both versions:** St. Pauli and Paderborn share the short code "SPA" in the 2025/26 Bundesliga. None of the new checks gave a warning.

## How long the update takes

Building and publishing the tables, three times for each version, taking turns, with nothing else running:

| Seconds  | Live version        | This branch         | Difference of the middle times |
| -------- | ------------------- | ------------------- | ------------------------------ |
| Build    | 13.94, 13.29, 13.10 | 14.49, 13.70, 14.01 | 5.4% longer                    |
| Publish  | 2.32, 2.26, 2.39    | 2.45, 2.33, 2.30    | 0.4% longer                    |
| **Both** | 16.31, 15.61, 15.53 | 17.00, 16.06, 16.36 | **4.8% longer**                |

"Both" is a little more than the two added up, as it includes starting and stopping.

**The margin is thin.** One version's times swing by more than the gap to the limit. So six more rounds were run, in the other order: 4.7% longer. The four and a half to five per cent looks real, but three runs could have landed on either side of 5%.

- **The ratings** took 0.56 seconds in the live version and 0.51 in this one, so they aren't what takes longer.
- **The new tables, lists and checks** take about 0.7 seconds together, and the ones that they replace took 0.2. That is most of the difference.

## What this doesn't prove

- **That the update stays under 90 seconds on the Pi.** This computer isn't the Pi, which is about three times slower. The update took 82.5 seconds there on 27 December. If it grows by the same share, it would take about 86. That is a sum, not a measurement: read the real time after the release.
- **That the supplier's own data gives the same result.** The games came from the live site's answers, not from the supplier. The live version, built from them here, gave the same season data as the live site in all 109 seasons, but for how the League of Ireland's seasons are labelled, which is a setting on the site.
- **That these chances stay as they are.** They move with every round of games.
