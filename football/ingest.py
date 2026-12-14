"""
Phase 1: Fetch fixtures and store raw JSON in the object store.

Uses ingest adapters (RapidAPI, or raw JSON already in the object store). See football/ingest_adapters.py.
"""

import logging

from dotenv import load_dotenv
from minio import Minio

from football.ingest_adapters import run_ingest
from football.object_store import get_s3_client
from football.seasons import DEFAULT_LEAGUE, league_season_parser, resolve_season

load_dotenv()

logger = logging.getLogger(__name__)


def get_client() -> Minio:
    """Backwards-compatible alias for tests that import football.ingest.get_client."""
    return get_s3_client()


def fetch_fixtures(league: int = DEFAULT_LEAGUE, season: int | None = None) -> dict:
    """Call configured ingest adapter. Returns full API response dict."""
    from football.ingest_adapters import get_ingest_adapter

    return get_ingest_adapter().fetch_fixtures(league=league, season=resolve_season(season))


if __name__ == "__main__":
    from football.logging_config import configure_logging

    args = league_season_parser("Fetch fixtures and store raw JSON in the object store.").parse_args()
    configure_logging()
    run_ingest(league=args.league, season=args.season)
