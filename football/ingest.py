"""
A diagnostic pull: fetch a league-season from API-Football and store it as a new raw pull.

It writes no outcome, so nothing loads it and retention removes it. Use the pipeline
(`run_football_pipeline`) to check data and put it on the site. Takes the pipeline lock, like every writer.
"""

import logging
import uuid

from dotenv import load_dotenv
from minio import Minio

from football.extract import pull_fixtures
from football.locking import PipelineLock, PipelineLocked
from football.object_store import ensure_bucket, football_bucket, get_s3_client
from football.seasons import DEFAULT_LEAGUE, league_season_parser, resolve_season

load_dotenv()

logger = logging.getLogger(__name__)


def get_client() -> Minio:
    """The object-store client (data.views imports it from here)."""
    return get_s3_client()


def run_ingest(league: int = DEFAULT_LEAGUE, season: int | None = None) -> str:
    """Write a new pull for the league-season (default: current season) and return its pull id."""
    lock = PipelineLock()
    if not lock.acquire():
        raise PipelineLocked("Another pipeline run is in progress; try again when it finishes.")
    with lock:
        client = get_s3_client()
        bucket = football_bucket()
        ensure_bucket(client, bucket)
        pull = pull_fixtures(league, resolve_season(season), run_id=str(uuid.uuid4()), client=client, bucket=bucket)
    logger.info("Wrote diagnostic pull %s", pull.pull_id)
    return pull.pull_id


if __name__ == "__main__":
    from football.logging_config import configure_logging

    args = league_season_parser("Fetch fixtures from API-Football and store them as a new raw pull.").parse_args()
    configure_logging()
    try:
        print(run_ingest(league=args.league, season=args.season))
    except PipelineLocked as exc:
        raise SystemExit(str(exc)) from exc
