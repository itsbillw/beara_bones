"""Test support: build a DuckDB warehouse with the dbt marts from hand-made fixture pages.

Lives in the package, not tests/, so the Django tests can use it too.
"""

from datetime import UTC, datetime
from pathlib import Path

from football.gates import CURRENT_SELECT, run_dbt
from football.raw_store import make_pull_id
from football.warehouse import load_pull, record_outcome

PULLED_AT = datetime(2025, 8, 18, 6, 0, tzinfo=UTC)
MARTS_SELECT = f"+{CURRENT_SELECT}"  # plus the staging models they read


def build_marts(tmp_path: Path, pages_by_league_season: dict[tuple[int, int], dict | list[dict]]) -> Path:
    """Load each (league, season)'s page(s) as a passed pull, build the marts, return the DuckDB path."""
    db = tmp_path / "football.duckdb"
    for (league, season), pages in pages_by_league_season.items():
        pull_id = make_pull_id(league, season, PULLED_AT)
        failures = load_pull(db, pull_id, league, season, PULLED_AT, [pages] if isinstance(pages, dict) else pages)
        assert failures == [], failures
        record_outcome(db, pull_id, "passed")
    failures = run_dbt(db, None, select=MARTS_SELECT)
    assert failures == [], failures
    return db
