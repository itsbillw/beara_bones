# ADR-0029: The Premier League and the Championship share one rating scale

**Status:** Accepted, 27 December 2026.

## Context

An Elo rating is a number for a club's strength that moves after every game. Each league was rated on its own, from 1500, and a club that joined a league got the average rating of the clubs that had left it. So a club's rating stopped when it went up or down, and a new one began. 35 clubs have played in both English leagues since 2010, and each of their lines broke. The two numbers couldn't be compared either: 1500 meant an average club in both leagues.

## Decision

- **The two leagues are rated together, on one scale.** A club keeps its rating when it moves between them. `rate_together` in `football/elo.py` does it. After a game the sums are the same as before.
- **The Championship starts 225 points lower.** In the first season we hold, a club starts at 1500 in the Premier League. A club that was in neither league the season before starts at 1275, whichever of the two it joins.
- **Each summer a rating moves a fifth of the way back to its league's start:** 1500 in the Premier League, 1275 in the Championship. The league that the club is about to play in decides.
- **The list says which leagues share a scale.** `data_modelling/seeds/league_ladder.csv` already said that the Championship is below the Premier League. It now also holds the 225 points between them. Leagues share a scale only when both have games in the warehouse. The list gained a column, so it has a new name ([ADR-0028](0028-points-deductions-kept-by-hand.md)): it was `league_above.csv`.
- **The published data says it too.** `rating_scale` in `dim_season_table` holds the id of the top league on the scale, on both leagues. It comes from the same rows as the ratings, so the two can't disagree. The tables of ratings keep their columns.
- **The other leagues keep `rate`,** and so their old rule.

The 225 points come from a trial on 15,000 games, made for [the design](../superpowers/specs/2026-12-27-table-and-ratings-design.md). A gap between 200 and 250 worked about equally well. If both leagues started level, the ratings got worse.

## Consequences

- A club has one unbroken line through both leagues. A season in neither is still a gap, and the club starts again after it.
- **The ratings are no better at predicting results.** A fair test, on seasons that weren't used to choose the numbers, found no difference that we could measure. The unbroken line is the reason to do it. (The sums themselves were checked: a second version, written separately, gave the same number in all 30,486 rows.)
- Championship ratings read about 200 points lower than before, in every season.
- **The Premier League's average isn't 1500,** nor is the Championship's 1275. Clubs take their points with them when they move, so the averages drift. On 28 December 2026 the average club stood at 1533 in the Premier League and 1290 in the Championship. No caption may say that 1500 is average in these two leagues.
- `rating_scale` is empty until a season's first game is played, because a season without a game has no ratings. To ask whether a league shares a scale, look at all of its seasons.
- A new line in the list changes the ratings of both of its leagues, in every season.
