# Picking the build up in a new session

Written on 27 December 2026. The owner paused the build after Task 6 of 12, because the session was close to its usage limit. **Don't start Task 7 until the owner says so;** the message below does. Delete this file when the build is finished.

## For the owner

Start a new session on this repository, choose the branch `claude/kind-bohr-iinfi2`, and paste this:

> Carry on with the table and ratings build. Read docs/releases/table-and-ratings/resume.md and follow it. I approved the design and the plan on 27 December 2026, and I approve carrying on with the build. Work on the branch claude/kind-bohr-iinfi2.

Everything that is finished is on that branch. Nothing is live.

## For the session that carries on

1. Read [the plan](../../superpowers/plans/2026-12-27-table-and-ratings.md): "Where the build stands" says which task is next. Read the design it names, and [`decisions.md`](decisions.md).
2. If the last commit belongs to a task that isn't marked done there, that task was built but not reviewed. Review it first.
3. Build with Superpowers' subagent-driven-development. Its workspace and log are not in the repo, so they are gone: make new ones, and copy into the log the finished tasks with their commits, the rulings and the deferred minors.
4. One builder at a time, the specialist the plan names. After each task a fresh reviewer, then fixes, then a short second look. Add new rulings and minors to `decisions.md` as you go.
5. After each task, bring "Where the build stands" up to date and push.
6. When the last task is done: the final review of the whole branch, `decisions.md` complete, push, and ask the owner to run `/release-check`. No pull request before that.

What helped the builders:

- **The made-up story season** (`football.testing.story_pages`) is what most tests use. `build_marts(..., lists={...})`, `publish_pages(..., lists=...)` and `_publish(..., lists=...)` put a made-up list in place of a real one.
- **Where a choice changes what people see** and the design doesn't settle it, the builder asks, and one short question goes to the ux-expert.
- **Real seasons found what made-up ones couldn't.** Look at 40/2025 (Sheffield Wednesday below zero, three deductions), 40/2026 (Southampton), 140/2014 (two notes) and 39/2023 (points given back).

## Setting up

- **Tests** need Postgres: `service postgresql start`. The whole suite takes about 6 minutes.
- **Browser tests:** if Playwright can't find its browser, point `PLAYWRIGHT_BROWSERS_PATH` at a folder that holds the installed Chromium under the version name Playwright asks for. Lighthouse: `CHROME_PATH=/opt/pw-browsers/chromium make lighthouse`.
- **`make dbt-checks`** can't run in the cloud environment. The plan's "Before starting" says how to run the same check on a scratch copy.
- **A local site with the real seasons** keeps a database connection for each request thread. Set `CONN_MAX_AGE` to 0 for it, or it uses up Postgres's 100 connections and other tests fail.

### The real seasons

The saved copies were in the old session's temporary folder. Get them again only when a task needs them: one request at a time, two seconds apart, and not between 23:30 and 05:00 in Madrid. **Never commit them.**

| League                | Seasons      |
| --------------------- | ------------ |
| 39 Premier League     | 2010 to 2026 |
| 40 Championship       | 2011 to 2026 |
| 61 Ligue 1            | 2010 to 2026 |
| 78 Bundesliga         | 2010 to 2026 |
| 135 Serie A           | 2010 to 2026 |
| 140 La Liga           | 2010 to 2026 |
| 357 League of Ireland | 2019 to 2026 |

Save `https://itsbillw.eu/data/api/season?league=39&season=2010` as `s39-2010.json`, and so on for all 109. Then this script, kept outside the repo, builds the warehouse from them with the code of the folder it is run in. It takes about 100 seconds. Run it in this checkout and in an unpacked copy of the live version (`git archive origin/main`), and compare the two.

```python
"""cd <a checkout> && uv run python real_seasons.py <folder of saved answers> <output folder>"""

import json
import re
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
SAVED = Path(sys.argv[1])
PULLED_AT = datetime(2026, 12, 27, tzinfo=UTC)


def saved() -> dict[tuple[int, int], dict]:
    """The saved answers by (league, season), without the seasons that have no games."""
    found = {}
    for path in sorted(SAVED.glob("s*-*.json")):
        league, season = map(int, re.findall(r"\d+", path.name))
        answer = json.loads(path.read_text())
        if answer.get("matches"):
            found[league, season] = answer
    return found


def _row(game: dict, names: dict[int, str], league_name: str, round_name: str) -> dict:
    row = {
        "fixture_id": game["id"],
        "date": datetime.fromisoformat(game["date"]) if game["date"] else None,
        "status_short": game["status"],
        "league_name": league_name,
        "league_round": round_name,
        "venue_name": game["venue"],
        "home_team_id": game["home"],
        "home_team_name": names[game["home"]],
        "away_team_id": game["away"],
        "away_team_name": names[game["away"]],
    }
    scores = {"goals_home": "hg", "goals_away": "ag", "halftime_home": "hth", "halftime_away": "hta"}
    return row | {column: game[key] for column, key in scores.items() if game[key] is not None}


def pages() -> dict[tuple[int, int], dict]:
    from football.api_pages import api_page

    built = {}
    for (league, season), answer in saved().items():
        card = answer.get("fixtures") or {}
        outside = card.get("clubs") or []
        outside = outside if isinstance(outside, list) else [{"id": int(k), **v} for k, v in outside.items()]
        names = {club["id"]: club["name"] for club in [*answer["teams"], *outside]}
        league_name = answer["league"]["name"]
        rows = [_row(g, names, league_name, f"Regular Season - {g['round']}") for g in answer["matches"]]
        rows += [_row(g, names, league_name, g["name"]) for g in card.get("playoffs") or []]
        built[league, season] = api_page(league, season, rows)
    return built


if __name__ == "__main__":
    from football.testing import build_marts

    out = Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    (out / "football.duckdb").unlink(missing_ok=True)
    real = pages()
    print(len(real), "seasons;", build_marts(out, real, pulled_at=PULLED_AT))
```
