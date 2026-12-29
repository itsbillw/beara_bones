# ADR-0014: Each league follows an August–May or a calendar-year season

**Status:** Accepted, 21 December 2026. The design is in git: `git show f9398f3:docs/superpowers/specs/2026-12-21-league-calendar-seasons-design.md`.

## Context

One global current season worked while every league ran August to May. The League of Ireland runs on the calendar year, so in winter its current season differs from everyone else's.

## Decision

`League.calendar` is `split` (August–May, the default) or `calendar`. Each calendar has one current season: `Season.is_current` and `Season.is_current_calendar`, each held by at most one season. The nightly refresh pairs each league with its calendar's current season. Labels follow the calendar ("2026/27" or "2026").

Two other ways were turned down:

- **A current season for each league.** It bends the most, but needs a change per league every summer.
- **The supplier's own "current season" mark.** It is automatic, but costs an extra request and a moving part for a change made once a year.

## Consequences

- Two admin actions roll the two groups over at different times of year.
- A season is finished only when it holds neither flag.
- Saving a league clears the cached payloads, since their labels depend on it.
