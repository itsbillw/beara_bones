"""
Upload processed (clean) fixtures to the object store as Parquet; load them back for rebuild.
"""

import io
import logging

from football.fixtures_table import Rows, from_parquet_bytes, to_parquet_bytes
from football.object_store import ensure_bucket, football_bucket, get_bytes_object, get_s3_client

logger = logging.getLogger(__name__)


def _key(league: int, season: int) -> str:
    return f"processed/league_{league}_season_{season}.parquet"


def load_processed_parquet(
    league: int,
    season: int,
    bucket: str | None = None,
) -> Rows | None:
    """
    Read processed Parquet from the object store for (league, season). Returns None if object does not exist.
    """
    resolved_bucket: str = bucket or football_bucket()
    key = _key(league, season)
    try:
        client = get_s3_client()
        data = get_bytes_object(client, resolved_bucket, key)
        return from_parquet_bytes(data)
    except Exception as e:
        logger.debug("No processed parquet at %s/%s: %s", resolved_bucket, key, e)
        return None


def upload_processed_parquet(
    rows: Rows,
    league: int,
    season: int,
    bucket: str | None = None,
) -> str:
    """
    Write fixture rows to Parquet and upload to the object store (same bucket as raw, under processed/ prefix).
    Key: processed/league_{league}_season_{season}.parquet
    Returns the object key.
    """
    resolved_bucket: str = bucket or football_bucket()
    key = _key(league, season)
    data = to_parquet_bytes(rows)
    client = get_s3_client()
    ensure_bucket(client, resolved_bucket)
    client.put_object(resolved_bucket, key, io.BytesIO(data), len(data))
    logger.info("Uploaded %s to %s/%s", key, resolved_bucket, key)
    return key
