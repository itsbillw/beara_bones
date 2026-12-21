# Current season by league calendar: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Each league follows an "August–May" or "calendar year" calendar; each calendar has its own current season; the pipeline and every season label follow the league's calendar.

**Architecture:** `League.calendar` plus a second exclusive flag on `Season`; `season_label(year, calendar)` in `football.seasons` and `League.season_label(year)`; the pipeline pairs each league with its calendar's current season; label call sites pass the league's calendar.

**Tech Stack:** Django 6.1 (models, migrations, admin, templates), vanilla JS (`data/static/data/js/season.js`).

**Spec:** `docs/superpowers/specs/2026-12-21-league-calendar-seasons-design.md`

## Global Constraints

- Calendar values: `"split"` (label "August–May", the default) and `"calendar"` ("Calendar year").
- Labels: split 2026 → `"2026/27"`; calendar 2026 → `"2026"`.
- Migration sets `is_current_calendar=True` on the season that is `is_current` at migrate time; nothing else changes on deploy.
- `--season` / `--all-seasons` behave exactly as today (every selected league × every selected season).

## Review Focus

1. A calendar-year league when no season has `is_current_calendar`: `current("calendar")` falls back to the newest season, as `current()` does today. Test in Task 1.
2. A league id in the URL that isn't in Admin (the football page and teaser): labels fall back to August–May, no crash. Test in Task 3.
3. Head-to-head meetings across two leagues with different calendars: each meeting labelled by its own league. Test in Task 3.
4. Both admin actions with more or fewer than one season selected: refused with the existing error message. Test in Task 1.
5. Activity panel runs for a league that has since been deleted: August–May label, no crash. Test in Task 3.

---

### Task 1: Calendars, flags, labels and admin

**Files:** Modify `beara_bones/data/models.py`, `football/seasons.py`, `beara_bones/data/admin.py`; create migration `0011_league_calendar` (schema + `RunPython` copying the flag); test `beara_bones/data/tests.py` (`CurrentSeasonTests`, `SeasonAdminActionTests`, `SeasonHelperTests`), `tests/test_football.py` if `season_label` is tested there.

**Interfaces — Produces:** `League.Calendar` TextChoices (`SPLIT="split"`, `CALENDAR="calendar"`), `League.calendar`; `League.season_label(year: int) -> str`; `Season.is_current_calendar`; `SeasonQuerySet.current(calendar: str = "split") -> Season | None`; `football.seasons.season_label(season: int, calendar: str = "split") -> str`; `data.models.season_label_for(league_id: int | None, year: int) -> str` (league's calendar, split when unknown).

- [ ] Tests first: `season_label(2026, "calendar") == "2026"`, split unchanged; `current("calendar")` returns the calendar-flagged season and the newest when none; setting `is_current_calendar` unflags the other seasons' calendar flag but leaves `is_current` alone (and vice versa); migration data step (call the migration's function on a season with `is_current`) flags the same season; admin actions `make_current` (August–May) and `make_current_calendar` set the right flag and refuse ≠1 selection; `season_label_for(unknown_id, 2026) == "2026/27"`.
- [ ] Watch them fail; implement; `makemigrations --check` clean; commit.

### Task 2: Pipeline, status batch size and staff header

**Files:** Modify `run_football_pipeline.py` (`_seasons` → pairs), `pipeline_status.py` (default `total_pairs`), `data/views.py` + `home/templates/home/_page_header_data_actions.html` (current-season text), and any other view passing `current_season` (grep). Test `data.tests`.

**Interfaces — Consumes:** Task 1's `current(calendar)`, `League.calendar`.

- [ ] Tests first: default run with league 39 (split) and 357 (calendar), split current 2026 and calendar current 2025 → stage called with `(39, 2026)` and `(357, 2025)` only; `--season 2024` → both leagues × 2024; `--all-seasons` unchanged; status `total_pairs` with no lock = number of leagues with a current season (2); header text "2026/27 only" when every league is split, "2026/27 and 2026 only" (calendar current 2026) when a calendar league exists and the labels differ.
- [ ] Watch fail; implement (the command keeps its `(league, season)` loop, built as a list of pairs; the lock's `seasons` info lists the distinct years); commit.

### Task 3: Labels on every page

**Files:** Modify `serving_payload.py` (season label, `season_labels` map, h2h meetings, Elo seasons), `pipeline_status.py` (`season_label` on serialized runs, batch items, errors), `_pipeline_activity.html` (use it instead of the `season_label` filter), `data/views.py` + `data/data.html` (dropdown option text from the selected league's labels), `season.js` (relabel `#fd-season` options from `data.season_labels` in `init`). Test `data.tests` (`ServingPayloadTests` and the status/panel tests), e2e only if an existing e2e asserts labels.

**Interfaces — Consumes:** Task 1's `season_label_for`, `League.season_label`.

- [ ] Tests first: payload for league 357 (calendar) season 2025 has `season.label == "2025"` and `season_labels["2025"] == "2025"`; for league 39 `"2025/26"`; unknown league id → split; h2h meeting from a calendar league reads `"2025"`; Elo seasons for 357 read `"2025"`; panel HTML for a 357 run shows `2025` not `2025/26`; data page for `?league=357` renders the dropdown option `>2025<`; teaser label follows (via the payload).
- [ ] Watch fail; implement; run the e2e suite once (`make e2e` or the repo's command) since `season.js` changed; commit.

### Task 4: Docs

- [ ] README and `docs/deployment.md`: where "current season" is explained, describe the two calendars and the two admin actions (roll August–May leagues over in summer, calendar-year leagues in winter). Update `run_football_pipeline`'s docstring. Pre-commit clean; commit.

### Finish

- [ ] `make coverage` and `uv run pre-commit run --all-files` pass; push; reviewer subagent on the branch; PR on approval.
