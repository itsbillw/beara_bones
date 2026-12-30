"""
Raw-pull retention: keep 90 days of pulls (``FOOTBALL_RAW_RETENTION_DAYS``). However old, two
accepted (``passed``) pulls of every (league, season) are never deleted: the newest, which keeps a
finished season, and the fullest, so that a smaller download can't remove a full season (ADR-0031).
A copy that can't be counted is kept too. Deleting can't be undone. Callers must hold ``PipelineLock``.
"""

import logging
import os
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from functools import partial
from pathlib import Path
from typing import Any, TypeGuard

from minio import Minio

from football import warehouse
from football.raw_store import PullInfo, delete_pull, list_pulls, stored_contents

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


def _is_count(value: Any) -> TypeGuard[int]:
    return type(value) is int and value >= 0  # not a bool, a float or text


def _fullness(client: Minio, bucket: str, pull: PullInfo) -> tuple[int, int] | None:
    """
    How full an accepted copy is, as (games with a result, games), or None if it can't be counted.
    The outcome file says, or for one written before it did, or one that can't be trusted, the pages.
    """
    try:
        outcome = pull.outcome or {}
        results, games = outcome.get("results"), outcome.get("rows")
        if _is_count(results) and _is_count(games):
            return results, games
        held = stored_contents(client, bucket, pull)
        return len(held.results), len(held.games)
    except Exception as exc:  # whatever went wrong, we can't tell what deleting it would lose
        logger.warning(
            "Could not count the games in pull %s, so it is kept: %s: %.200s", pull.pull_id, type(exc).__name__, exc
        )
        return None


def _age_order(pull: PullInfo) -> tuple[datetime, str]:
    return pull.pulled_at, pull.pull_id


def plan_prune(
    pulls: list[PullInfo],
    today: datetime,
    retention_days: int,
    *,
    fullness: Callable[[PullInfo], tuple[int, int] | None],
) -> list[PullInfo]:
    """
    The pulls to delete: those older than the limit, except the newest and the fullest accepted pull of
    each league-season. `fullness` gives (games with a result, games), or None for a copy that can't be
    counted, which is kept. If the newest can't be counted, every accepted pull of its season is kept.
    It is asked only when an accepted copy might go.
    """
    limit = timedelta(days=retention_days)

    def expired(pull: PullInfo) -> bool:
        return today - pull.pulled_at > limit

    accepted: dict[tuple[int, int], list[PullInfo]] = {}
    for pull in pulls:
        if pull.state == "passed":
            accepted.setdefault((pull.league, pull.season), []).append(pull)

    keep: set[str] = set()
    for copies in accepted.values():
        newest = max(copies, key=_age_order)
        keep.add(newest.pull_id)
        older = [p for p in copies if p is not newest and expired(p)]
        if not older:
            continue
        newest_size = fullness(newest)
        if newest_size is None:
            keep.update(p.pull_id for p in older)
            continue
        counted = [(newest_size, _age_order(newest))]
        for pull in older:
            size = fullness(pull)
            if size is None:
                keep.add(pull.pull_id)
            else:
                counted.append((size, _age_order(pull)))
        keep.add(max(counted)[1][1])  # by size, and the newer of two the same size
    return [p for p in pulls if expired(p) and p.pull_id not in keep]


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
    doomed = plan_prune(
        list_pulls(client, bucket), today, retention_days(), fullness=partial(_fullness, client, bucket)
    )
    ids = [p.pull_id for p in doomed]
    if dry_run:
        return ids
    for pull_id in ids:
        delete_pull(client, bucket, pull_id)
        logger.info("Deleted raw pull %s", pull_id)
    if ids and db_path.exists():
        warehouse.delete_pulls(db_path, ids)
    return ids
