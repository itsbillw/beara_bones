"""
Build the dbt docs as one self-contained page, for GitHub Pages (.github/workflows/dbt-docs.yml).

    uv run python -m football.dbt_docs build/dbt-docs

dbt reads column types from built tables, so this first builds the project in a throwaway warehouse from a few
made-up fixtures. It never touches the real warehouse, and the page holds no data rows, only the models' code,
descriptions and columns.
"""

import sys
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from football.gates import DBT_PROJECT_DIR, _invoke_dbt
from football.testing import api_page, build_marts

REPO = DBT_PROJECT_DIR.parent
LEAGUE, SEASON = 39, 2025
TEAMS = {1: "Harbour Town", 2: "Hillside Rovers", 3: "Northgate", 4: "Riverside"}


def _fixtures() -> dict[str, Any]:
    """A double round robin, enough for every model to have rows."""
    first = datetime(SEASON, 8, 16, 14, tzinfo=UTC)
    pairs = [(home, away) for home in TEAMS for away in TEAMS if home != away]
    return api_page(
        LEAGUE,
        SEASON,
        [
            {
                "fixture_id": number,
                "date": first + timedelta(weeks=number // 2),
                "status_short": "FT",
                "league_name": "Example League",
                "league_round": f"Regular Season - {number // 2 + 1}",
                "home_team_id": home,
                "home_team_name": TEAMS[home],
                "away_team_id": away,
                "away_team_name": TEAMS[away],
                "goals_home": number % 3,
                "goals_away": number % 2,
                "halftime_home": 0,
                "halftime_away": 0,
            }
            for number, (home, away) in enumerate(pairs)
        ],
    )


def build_docs(out_dir: Path) -> Path:
    """Write the docs to out_dir/index.html and return its path."""
    with tempfile.TemporaryDirectory() as tmp:
        db = build_marts(Path(tmp), {(LEAGUE, SEASON): _fixtures()})
        result = _invoke_dbt(db, ["docs", "generate", "--static"])
        if not result.success:
            raise RuntimeError(f"dbt docs generate failed: {result.exception or result.result}")
        out_dir.mkdir(parents=True, exist_ok=True)
        page = out_dir / "index.html"
        html = (db.parent / "dbt" / "target" / "static_index.html").read_text()
        # dbt writes this machine's absolute paths into the page; a public page needs only the relative part.
        for folder in (Path(tmp).resolve(), Path(tmp), REPO):
            html = html.replace(f"{folder}/", "").replace(str(folder), "")
        page.write_text(html)
    return page


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    print(f"Wrote {build_docs(Path(sys.argv[1]))}")
