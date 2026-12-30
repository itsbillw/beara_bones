"""
The immutable raw-pull store: the only module that knows the S3 layout.

Layout (under ``RAW_PREFIX``)::

    league={league}/season={season}/pulled_at={YYYYMMDDTHHMMSSZ}/
        page-001.json    the response body, byte for byte
        _manifest.json   written after the last page
        _outcome.json    written once, when the gates decide

The pull id is everything after ``RAW_PREFIX/``. No key under a pull prefix is
written twice (``write_once``); only retention deletes, and only whole pulls
(``delete_pull``). A pull without a manifest is unfinished; one with a manifest
but no outcome is unchecked.
"""

import json
import re
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal

from minio import Minio
from minio.error import S3Error

from football.comparison import Contents, contents
from football.object_store import get_bytes_object, get_json_object, put_bytes_object

RAW_PREFIX = "raw/api_football/fixtures"

_PULL_ID_RE = re.compile(r"^league=(\d+)/season=(\d+)/pulled_at=(\d{8}T\d{6}Z)$")
_TS_FORMAT = "%Y%m%dT%H%M%SZ"

PullState = Literal["passed", "failed", "empty", "unchecked", "unfinished"]


def make_pull_id(league: int, season: int, pulled_at: datetime) -> str:
    """Pull id for a league-season pulled at ``pulled_at`` (UTC, whole seconds)."""
    stamp = pulled_at.astimezone(UTC).strftime(_TS_FORMAT)
    return f"league={league}/season={season}/pulled_at={stamp}"


def parse_pull_id(pull_id: str) -> tuple[int, int, datetime]:
    match = _PULL_ID_RE.match(pull_id)
    if not match:
        raise ValueError(f"Not a pull id: {pull_id!r}")
    when = datetime.strptime(match.group(3), _TS_FORMAT).replace(tzinfo=UTC)
    return int(match.group(1)), int(match.group(2)), when


def pull_prefix(pull_id: str) -> str:
    return f"{RAW_PREFIX}/{pull_id}/"


def page_key(pull_id: str, n: int) -> str:
    return f"{pull_prefix(pull_id)}page-{n:03d}.json"


def manifest_key(pull_id: str) -> str:
    return f"{pull_prefix(pull_id)}_manifest.json"


def outcome_key(pull_id: str) -> str:
    return f"{pull_prefix(pull_id)}_outcome.json"


_NOT_FOUND_CODES = {"NoSuchKey", "NoSuchObject", "NotFound"}


def _key_exists(client: Minio, bucket: str, key: str) -> bool:
    """Strict existence check: only a not-found S3 error means absent; anything else propagates."""
    try:
        client.stat_object(bucket, key)
    except S3Error as exc:
        if exc.code in _NOT_FOUND_CODES:
            return False
        raise
    return True


def write_once(client: Minio, bucket: str, key: str, data: bytes) -> None:
    """Write ``data`` to ``key``; raise ``FileExistsError`` if the key already exists."""
    # Check-then-put is not atomic; single-writer safety comes from PipelineLock.
    if _key_exists(client, bucket, key):
        raise FileExistsError(f"{bucket}/{key} already exists; raw objects are write-once")
    put_bytes_object(client, bucket, key, data)


def pull_exists(client: Minio, bucket: str, pull_id: str) -> bool:
    """True if any key exists under the pull's prefix."""
    for _ in client.list_objects(bucket, prefix=pull_prefix(pull_id), recursive=True):
        return True
    return False


@dataclass(frozen=True)
class PullInfo:
    pull_id: str
    league: int
    season: int
    pulled_at: datetime
    manifest: dict[str, Any] | None
    outcome: dict[str, Any] | None

    @property
    def state(self) -> PullState:
        if self.manifest is None:
            return "unfinished"
        if self.outcome is None:
            return "unchecked"
        status = self.outcome.get("status")
        return status if status in ("passed", "empty") else "failed"


def _pull_id_of_key(key: str) -> str | None:
    """The pull id a key belongs to, or None if it is not under a pull prefix."""
    if not key.startswith(RAW_PREFIX + "/"):
        return None
    parts = key[len(RAW_PREFIX) + 1 :].split("/")
    if len(parts) != 4:
        return None
    pull_id = "/".join(parts[:3])
    return pull_id if _PULL_ID_RE.match(pull_id) else None


def _pull_files(client: Minio, bucket: str, league: int | None, season: int | None) -> list[tuple[str, set[str]]]:
    """Every pull's id and file names, oldest first, from one listing of the keys: no file is read."""
    prefix = f"{RAW_PREFIX}/"
    if league is not None:
        prefix += f"league={league}/"
        if season is not None:
            prefix += f"season={season}/"
    names: dict[str, set[str]] = {}
    for obj in client.list_objects(bucket, prefix=prefix, recursive=True):
        key = obj.object_name
        pull_id = _pull_id_of_key(key)
        if pull_id is None:
            continue
        names.setdefault(pull_id, set()).add(key.rsplit("/", 1)[1])

    def wanted(pull_id: str) -> bool:
        p_league, p_season, _ = parse_pull_id(pull_id)
        return (league is None or p_league == league) and (season is None or p_season == season)

    ids = sorted(filter(wanted, names), key=lambda pull_id: (parse_pull_id(pull_id)[2], pull_id))
    return [(pull_id, names[pull_id]) for pull_id in ids]


def list_pulls(client: Minio, bucket: str, league: int | None = None, season: int | None = None) -> list[PullInfo]:
    """Every pull, oldest first, optionally for one league and/or season."""
    return [
        _read_info(client, bucket, pull_id, files) for pull_id, files in _pull_files(client, bucket, league, season)
    ]


def _read_info(client: Minio, bucket: str, pull_id: str, files: set[str]) -> PullInfo:
    manifest = get_json_object(client, bucket, manifest_key(pull_id)) if "_manifest.json" in files else None
    outcome = get_json_object(client, bucket, outcome_key(pull_id)) if "_outcome.json" in files else None
    return PullInfo(pull_id, *parse_pull_id(pull_id), manifest, outcome)


def decided_pulls_newest_first(client: Minio, bucket: str, league: int, season: int) -> Iterator[PullInfo]:
    """
    The league-season's finished pulls that have an outcome, newest first. Each is read only when it is reached,
    so a damaged record doesn't get in the way of the newer ones.
    """
    for pull_id, files in reversed(_pull_files(client, bucket, league, season)):
        if {"_manifest.json", "_outcome.json"} <= files:
            yield _read_info(client, bucket, pull_id, files)


def latest_passed_pull(client: Minio, bucket: str, league: int, season: int) -> PullInfo | None:
    """The newest finished pull of the league-season whose outcome is ``passed``. Older pulls aren't read."""
    for pull_id, files in reversed(_pull_files(client, bucket, league, season)):
        if not {"_manifest.json", "_outcome.json"} <= files:
            continue
        outcome = get_json_object(client, bucket, outcome_key(pull_id))
        if outcome.get("status") == "passed":
            manifest = get_json_object(client, bucket, manifest_key(pull_id))
            return PullInfo(pull_id, *parse_pull_id(pull_id), manifest, outcome)
    return None


def read_pages(client: Minio, bucket: str, info: PullInfo) -> list[bytes]:
    """The pull's page bodies, in manifest page order."""
    if info.manifest is None:
        raise ValueError(f"Pull {info.pull_id} has no manifest")
    pages = sorted(info.manifest.get("pages", []), key=lambda p: p["number"])
    return [get_bytes_object(client, bucket, p.get("key") or page_key(info.pull_id, p["number"])) for p in pages]


def stored_pages(client: Minio, bucket: str, info: PullInfo) -> list[dict[str, Any]]:
    """The pull's pages, decoded from JSON, in manifest page order."""
    return [json.loads(page) for page in read_pages(client, bucket, info)]


def stored_contents(client: Minio, bucket: str, info: PullInfo) -> Contents:
    """What a stored copy holds, read from its pages. Raises as contents_of does."""
    return contents_of(info, stored_pages(client, bucket, info))


def contents_of(info: PullInfo, pages: list[dict[str, Any]]) -> Contents:
    """What a copy with these pages holds. Raises if it held rows and no game can be read: that is damage."""
    held = contents(pages)
    rows = (info.outcome or {}).get("rows") or 0
    if not held.games and rows > 0:
        raise ValueError(f"it held {rows} rows, and no game can be read from its pages")
    return held


def write_outcome(
    client: Minio,
    bucket: str,
    pull_id: str,
    *,
    status: Literal["passed", "failed", "empty"],
    run_id: str,
    rows: int,
    failures: list[str],
) -> None:
    body = {
        "status": status,
        "decided_at": datetime.now(UTC).isoformat(),
        "run_id": run_id,
        "rows": rows,
        "failures": failures,
    }
    write_once(client, bucket, outcome_key(pull_id), json.dumps(body).encode("utf-8"))


def delete_pull(client: Minio, bucket: str, pull_id: str) -> int:
    """Remove every key under the pull's prefix; return how many were removed."""
    keys = [o.object_name for o in client.list_objects(bucket, prefix=pull_prefix(pull_id), recursive=True)]
    for key in keys:
        client.remove_object(bucket, key)
    return len(keys)
