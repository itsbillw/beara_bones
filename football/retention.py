"""
Raw-pull retention: keep 90 days of pulls (``FOOTBALL_RAW_RETENTION_DAYS``), plus the newest
passed pull of every (league, season) for ever. That second rule is what keeps a finished
season's last good pull. Callers must hold ``PipelineLock``.
"""

import logging
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

from minio import Minio

from football import warehouse
from football.raw_store import PullInfo, delete_pull, list_pulls

logger = logging.getLogger(__name__)

RETENTION_ENV = "FOOTBALL_RAW_RETENTION_DAYS"
DEFAULT_RETENTION_DAYS = 90


def retention_days() -> int:
    raw = os.environ.get(RETENTION_ENV)
    if raw is None or not raw.strip():
        return DEFAULT_RETENTION_DAYS
    try:
        days = int(raw)
    except ValueError:
        raise ValueError(f"{RETENTION_ENV} must be a whole number of days greater than 0, got {raw!r}") from None
    if days <= 0:
        raise ValueError(f"{RETENTION_ENV} must be a whole number of days greater than 0, got {raw!r}")
    return days


def plan_prune(pulls: list[PullInfo], today: datetime, retention_days: int) -> list[PullInfo]:
    """The pulls to delete: older than the limit and not the newest passed pull of their league-season."""
    newest_passed: dict[tuple[int, int], PullInfo] = {}
    for pull in pulls:
        if pull.state != "passed":
            continue
        key = (pull.league, pull.season)
        best = newest_passed.get(key)
        if best is None or (pull.pulled_at, pull.pull_id) > (best.pulled_at, best.pull_id):
            newest_passed[key] = pull
    limit = timedelta(days=retention_days)
    return [
        p
        for p in pulls
        if today - p.pulled_at > limit and newest_passed.get((p.league, p.season)) is not p
    ]


def prune_raw(
    client: Minio,
    bucket: str,
    db_path: Path,
    *,
    today: datetime | None = None,
    dry_run: bool = False,
) -> list[str]:
    """Delete expired pulls from S3, then their warehouse rows; return their ids (would-be ids on a dry run)."""
    today = today or datetime.now(UTC)
    doomed = plan_prune(list_pulls(client, bucket), today, retention_days())
    ids = [p.pull_id for p in doomed]
    if dry_run:
        return ids
    for pull_id in ids:
        delete_pull(client, bucket, pull_id)
        logger.info("Deleted raw pull %s", pull_id)
    if ids and db_path.exists():
        warehouse.delete_pulls(db_path, ids)
    return ids
