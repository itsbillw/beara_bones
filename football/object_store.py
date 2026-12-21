"""
S3-compatible object storage for the football pipeline and the learning vault.

Production runs Garage (https://garagehq.deuxfleurs.fr); any S3 server works.
Everything that talks to the object store gets its client and bucket names from
here, so the endpoint and credentials are configured in one place.

Settings (environment variables):

    S3_ENDPOINT         host:port, or a URL (e.g. 127.0.0.1:3900, http://127.0.0.1:3900)
    S3_ACCESS_KEY       access key id (Garage: ``garage key create``)
    S3_SECRET_KEY       secret key
    S3_REGION           signing region. Required for Garage: its ``s3_region`` (default ``garage``);
                        Garage rejects requests signed for any other region. Unset = the SDK's
                        us-east-1 discovery, which suits MinIO and AWS only.
    S3_SECURE           true/false for HTTPS. Unset = from the endpoint's scheme, else true.
    S3_FOOTBALL_BUCKET  raw API pulls, crests (default ``football``)
    S3_LEARNING_BUCKET  learning vault uploads and thumbnails (default ``learning``)

The old ``MINIO_*`` names (MINIO_ENDPOINT, MINIO_ACCESS_KEY, MINIO_SECRET_KEY,
MINIO_REGION, MINIO_SECURE, MINIO_BUCKET, MINIO_LEARNING_BUCKET) still work as
deprecated fallbacks; the ``S3_*`` name wins when both are set.

The client is the ``minio`` Python SDK, which speaks plain S3 to any server and
uses path-style addressing for non-AWS endpoints, as Garage expects.
"""

import json
import logging
import os
from io import BytesIO
from typing import Any
from urllib.parse import urlsplit

from minio import Minio

logger = logging.getLogger(__name__)

# New name -> deprecated fallback.
_LEGACY_NAMES: dict[str, str] = {
    "S3_ENDPOINT": "MINIO_ENDPOINT",
    "S3_ACCESS_KEY": "MINIO_ACCESS_KEY",
    "S3_SECRET_KEY": "MINIO_SECRET_KEY",  # nosec B105  # pragma: allowlist secret
    "S3_REGION": "MINIO_REGION",
    "S3_SECURE": "MINIO_SECURE",
    "S3_FOOTBALL_BUCKET": "MINIO_BUCKET",
    "S3_LEARNING_BUCKET": "MINIO_LEARNING_BUCKET",
}
_warned_legacy: set[str] = set()

_TRUTHY = ("true", "1", "yes", "on")


class ObjectStoreNotConfigured(RuntimeError):
    """Raised when the endpoint or credentials are missing."""


def _env(name: str) -> str | None:
    """Read an S3_* setting, falling back to its deprecated MINIO_* name. Empty counts as unset."""
    value = os.environ.get(name)
    if value:
        return value
    legacy = _LEGACY_NAMES.get(name)
    if legacy:
        legacy_value = os.environ.get(legacy)
        if legacy_value:
            if legacy not in _warned_legacy:
                _warned_legacy.add(legacy)
                logger.warning("%s is deprecated; rename it to %s", legacy, name)
            return legacy_value
    return None


def is_configured() -> bool:
    """True when an endpoint and both keys are set (otherwise callers may fall back to local files)."""
    return all(_env(k) for k in ("S3_ENDPOINT", "S3_ACCESS_KEY", "S3_SECRET_KEY"))


def football_bucket() -> str:
    return _env("S3_FOOTBALL_BUCKET") or "football"


def learning_bucket() -> str:
    return _env("S3_LEARNING_BUCKET") or "learning"


def _parse_endpoint(raw: str) -> tuple[str, bool | None]:
    """Return (host[:port], secure-from-scheme or None). The SDK wants no scheme or path."""
    raw = raw.strip()
    if "://" not in raw:
        return raw.rstrip("/"), None
    parts = urlsplit(raw)
    return parts.netloc, parts.scheme.lower() == "https"


def connection_settings() -> dict[str, Any]:
    """The store's endpoint (host[:port]), secure flag, keys and region, from the environment."""
    endpoint_raw = _env("S3_ENDPOINT")
    access_key = _env("S3_ACCESS_KEY")
    secret_key = _env("S3_SECRET_KEY")
    if not (endpoint_raw and access_key and secret_key):
        raise ObjectStoreNotConfigured("Set S3_ENDPOINT, S3_ACCESS_KEY and S3_SECRET_KEY")

    endpoint, scheme_secure = _parse_endpoint(endpoint_raw)
    secure_raw = _env("S3_SECURE")
    if secure_raw is not None:
        secure = secure_raw.strip().lower() in _TRUTHY
    elif scheme_secure is not None:
        secure = scheme_secure
    else:
        secure = True
    return {
        "endpoint": endpoint,
        "secure": secure,
        "access_key": access_key,
        "secret_key": secret_key,
        "region": _env("S3_REGION"),
    }


def get_s3_client() -> Minio:
    """Construct an S3 client from the environment (see module docstring)."""
    conn = connection_settings()
    return Minio(
        conn["endpoint"],
        access_key=conn["access_key"],
        secret_key=conn["secret_key"],
        secure=conn["secure"],
        region=conn["region"],
    )


def ensure_bucket(client: Minio, bucket: str) -> None:
    """Create bucket if it does not already exist."""
    if not client.bucket_exists(bucket):
        client.make_bucket(bucket)
        logger.info("Created bucket %s", bucket)


def object_exists(client: Minio, bucket: str, key: str) -> bool:
    try:
        client.stat_object(bucket, key)
        return True
    except Exception:
        return False


def get_json_object(client: Minio, bucket: str, key: str) -> dict[str, Any]:
    """Fetch an object and decode it as a JSON object."""
    loaded = json.loads(get_bytes_object(client, bucket, key).decode("utf-8"))
    if not isinstance(loaded, dict):
        raise TypeError(f"Expected a JSON object at {bucket}/{key}, got {type(loaded).__name__}")
    return loaded


def get_bytes_object(client: Minio, bucket: str, key: str) -> bytes:
    """Fetch an object and return its raw bytes."""
    resp = client.get_object(bucket, key)
    try:
        data: bytes = resp.read()
        return data
    finally:
        resp.close()
        resp.release_conn()


def put_bytes_object(client: Minio, bucket: str, key: str, data: bytes) -> None:
    """Upload raw bytes under the given key."""
    client.put_object(bucket, key, BytesIO(data), len(data))
