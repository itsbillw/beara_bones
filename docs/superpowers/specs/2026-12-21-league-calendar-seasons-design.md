# Current season by league calendar

_Design, 21 December 2026. Tier 1, item 3 of the repo review of 2026-12-21, now only in git history (§5.1 "One global current season"). Approved by the owner in conversation; the two-flag shape is the owner's idea._

## Intent

One `Season.is_current` drives every league, and every label reads "2025/26". The League of Ireland (API league 357) plays within one calendar year and is staying, so it is refreshed for the wrong season part of the year and labelled wrongly all year. Seasons move in two groups (August–May leagues each summer, calendar-year leagues each winter), so the current season is set per calendar, and each league says which calendar it follows.

## Goals

1. Each league has a calendar: "August–May" (default) or "calendar year".
2. Two current-season flags, one per calendar, each set from an admin action and exclusive within its calendar.
3. The pipeline refreshes, per league, the season current for its calendar.
4. Labels follow the league's calendar ("2026/27" vs "2026") on the football page (title and season dropdown), the landing teaser, head-to-head meetings, the Elo season list and the activity panel.
5. Deploying changes nothing: today's current season becomes the August–May current, and the calendar-year flag starts on the same season.

## Non-goals

- Per-league overrides (can be added later if one league ever lags its group).
- Reading the API's `/leagues` "current" field.
- Calendars other than these two.

## Approaches

- **A calendar field on League + two current flags on Season (chosen, the owner's idea).** One admin change per group a year; leagues can't drift apart by accident.
- A current season per league (FK on League): most flexible, but one edit per league each summer.
- Read `seasons[].current` from API-Football: automatic, but an extra API call and a moving part for a once-a-year change.

## Design

- **Models:** `League.calendar` (choices `split` "August–May", default, and `calendar` "Calendar year"). `Season.is_current` keeps its meaning for August–May leagues (verbose name "current (August–May)"); new `Season.is_current_calendar` ("current (calendar year)"), exclusive the same way in `save()`. `SeasonQuerySet.current(calendar="split")` returns the flagged season for that calendar, else the newest. Migration: add both fields; a data step sets `is_current_calendar` on the season that is `is_current` today. `Season.display` stays the August–May label.
- **Labels:** `football.seasons.season_label(season, calendar="split")` returns "2026" for `calendar`. A helper `League.season_label(year)` (or a module function taking a league id) is used by the payload, the teaser, head-to-head (by each meeting's league), the Elo list and the activity panel (serialized runs gain `season_label`). The season dropdown's option text uses the selected league's calendar, server-side and after a league change in the page script (the payload carries `season_labels`, year → label).
- **Pipeline:** `run_football_pipeline` without `--season`/`--all-seasons` pairs each league with `Season.objects.current(league.calendar)`; leagues whose calendar has no season are skipped with a warning. `--season`/`--all-seasons` keep today's cross product. The status panel's default batch size counts leagues with a current season.
- **Admin:** League list shows and edits `calendar`. Season list shows both flags; actions "Make current for August–May leagues" and "Make current for calendar-year leagues" replace "Make the selected season current".
- **Staff header:** the refresh button's "· 2026/27 only" text names both currents when they differ (e.g. "2026/27 and 2026").
- **Docs:** README and deployment guide: how to roll each calendar's season over.

## Left to the builder

Helper names; message wording; test split.
