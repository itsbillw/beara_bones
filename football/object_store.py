"""
S3-compatible object storage for the football pipeline's raw pulls and the clubs' badges.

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

The client is the ``minio`` Python SDK, which speaks plain S3 to any server and
uses path-style addressing for non-AWS endpoints, as Garage expects.
"""

import json
import logging
import os
from io import BytesIO
from typing import Any
from urllib.parse import urlsplit

import urllib3
from minio import Minio
from minio.error import InvalidResponseError, S3Error, ServerError

logger = logging.getLogger(__name__)

_TRUTHY = ("true", "1", "yes", "on")
# The only codes that answer "no such file". Any other error leaves the question open.
_MISSING_CODES = ("NoSuchKey", "NoSuchBucket")

# Why a stored copy couldn't be read, in words that the owner can act on. The log has the error's kind.
DAMAGED = "a stored file is missing or damaged"
NO_ANSWER = "the file store didn't answer"
LOG_SAYS_WHY = "the log says why"


class ObjectStoreNotConfigured(RuntimeError):
    """Raised when the endpoint or credentials are missing."""


class StoreTrouble(RuntimeError):
    """The store gave no usable answer.

    ``untold`` is true if nothing else may tell the owner of it, so a page that fails on it should.
    """

    def __init__(self, message: str, *, untold: bool = False) -> None:
        super().__init__(message)
        self.untold = untold


def is_missing(error: BaseException) -> bool:
    """True when the store answered that there is no such file (or bucket)."""
    return isinstance(error, S3Error) and error.code in _MISSING_CODES


def status_of(error: BaseException) -> int | None:
    """The status of the store's answer, or None if there was no answer or it isn't known."""
    if isinstance(error, S3Error):
        return getattr(error.response, "status", None)
    if isinstance(error, ServerError):
        return error.status_code
    if isinstance(error, InvalidResponseError):  # an answer without a reason, such as an empty one
        # The client has no public name for it. If a new version moves it, this is None, which counts as trouble.
        status: int | None = getattr(error, "_code", None)
        return status
    return None


def error_kind(error: BaseException) -> str:
    """What may be logged of an error: its text can hold an address or a file's name."""
    kind = type(error).__name__
    if isinstance(error, S3Error):
        return f"{kind} {error.code}"
    if isinstance(error, (ServerError, InvalidResponseError)):  # these have no code, only the status
        return f"{kind} {status_of(error)}"
    if isinstance(error, urllib3.exceptions.MaxRetryError):  # the reason tells stuck from switched off
        return f"{kind} {type(error.reason).__name__}"
    return kind


def plain_reason(error: BaseException) -> str:
    """Which of DAMAGED, NO_ANSWER and LOG_SAYS_WHY fits an error from reading a stored copy."""
    if is_missing(error):
        return DAMAGED
    status = status_of(error)
    if (status is not None and status >= 500) or isinstance(
        error, (urllib3.exceptions.HTTPError, ConnectionError, TimeoutError)
    ):
        return NO_ANSWER
    # Bytes that aren't JSON (a ValueError), or JSON of another shape than a pull's files have.
    if isinstance(error, (ValueError, TypeError, KeyError, AttributeError)):
        return DAMAGED
    return LOG_SAYS_WHY


def _env(name: str) -> str | None:
    """Read a setting. Empty counts as unset."""
    return os.environ.get(name) or None


def football_bucket() -> str:
    return _env("S3_FOOTBALL_BUCKET") or "football"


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


def get_s3_client(http_client: urllib3.PoolManager | None = None) -> Minio:
    """Construct an S3 client from the environment (see module docstring).

    ``http_client`` carries the caller's own time limits and retries. Without it the SDK's apply.
    """
    conn = connection_settings()
    extra: dict[str, Any] = {} if http_client is None else {"http_client": http_client}
    return Minio(
        conn["endpoint"],
        access_key=conn["access_key"],
        secret_key=conn["secret_key"],
        secure=conn["secure"],
        region=conn["region"],
        **extra,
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
