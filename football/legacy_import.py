"""
One-off import of the pre-raw-layer files (``raw/league_{L}_season_{S}.json``) as the
first pulls under the immutable raw prefix. The originals are left in place.
"""

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from minio import Minio

from football import extract, raw_store

_RAW_RE = re.compile(r"^raw/league_(\d+)_season_(\d+)\.json$")
_PROCESSED_RE = re.compile(r"^processed/league_(\d+)_season_(\d+)\.parquet$")
NOTE = "pages were merged in memory before saving; not byte-exact"
RUN_ID = "legacy-import"


@dataclass
class ImportReport:
    imported: list[str] = field(default_factory=list)
    skipped: list[tuple[int, int]] = field(default_factory=list)
    processed_only: list[tuple[int, int]] = field(default_factory=list)
    errors: list[tuple[int, int, str]] = field(default_factory=list)


def _last_modified(obj: Any) -> datetime:
    when: datetime | None = obj.last_modified
    if when is None:
        raise ValueError("object has no last_modified")
    aware = when if when.tzinfo else when.replace(tzinfo=UTC)
    return aware.astimezone(UTC).replace(microsecond=0)


def _import_one(client: Minio, bucket: str, key: str, league: int, season: int, when: datetime) -> str:
    data = client.get_object(bucket, key)
    try:
        body = data.read()
    finally:
        data.close()
        data.release_conn()
    try:
        parsed = json.loads(body)
    except ValueError as exc:
        raise ValueError(f"not valid JSON: {exc}") from exc
    if not isinstance(parsed, dict) or not isinstance(parsed.get("response"), list):
        raise ValueError("body is not a JSON object with a 'response' list")
    rows = len(parsed["response"])

    pull_id = raw_store.make_pull_id(league, season, when)
    if raw_store.pull_exists(client, bucket, pull_id):
        raise ValueError(f"pull {pull_id} already exists but is not a complete legacy import")
    page = raw_store.page_key(pull_id, 1)
    stamp = when.isoformat()
    manifest = {
        "format_version": 1,
        "extractor_version": extract.EXTRACTOR_VERSION,
        "run_id": RUN_ID,
        "pull_id": pull_id,
        "endpoint": extract.ENDPOINT,
        "params": {"league": league, "season": season},
        "legacy_import": True,
        "note": NOTE,
        "started_at": stamp,
        "finished_at": stamp,
        "pages": [
            {
                "number": 1,
                "key": page,
                "http_status": None,
                "bytes": len(body),
                "sha256": hashlib.sha256(body).hexdigest(),
                "results": rows,
                "attempts": None,
                "received_at": stamp,
            }
        ],
        "quota": None,
    }
    raw_store.write_once(client, bucket, page, body)
    raw_store.write_once(client, bucket, raw_store.manifest_key(pull_id), json.dumps(manifest).encode("utf-8"))
    raw_store.write_outcome(client, bucket, pull_id, status="passed", run_id=RUN_ID, rows=rows, failures=[])
    return pull_id


def import_legacy_raw(client: Minio, bucket: str) -> ImportReport:
    report = ImportReport()
    raw_pairs: set[tuple[int, int]] = set()
    for obj in client.list_objects(bucket, prefix="raw/", recursive=True):
        match = _RAW_RE.match(obj.object_name)
        if not match:
            continue
        league, season = int(match.group(1)), int(match.group(2))
        raw_pairs.add((league, season))
        try:
            existing = raw_store.list_pulls(client, bucket, league, season)
            legacy = [p for p in existing if p.manifest and p.manifest.get("legacy_import")]
            if legacy:
                unchecked = [p for p in legacy if p.outcome is None]
                if not unchecked:
                    report.skipped.append((league, season))
                    continue
                # A crash left a manifest but no outcome: write only the missing, deterministic outcome.
                for p in unchecked:
                    assert p.manifest is not None
                    rows = int(p.manifest["pages"][0]["results"])
                    raw_store.write_outcome(
                        client, bucket, p.pull_id, status="passed", run_id=RUN_ID, rows=rows, failures=[]
                    )
                    report.imported.append(p.pull_id)
                continue
            report.imported.append(_import_one(client, bucket, obj.object_name, league, season, _last_modified(obj)))
        except Exception as exc:
            report.errors.append((league, season, str(exc)))

    only: set[tuple[int, int]] = set()
    for obj in client.list_objects(bucket, prefix="processed/", recursive=True):
        match = _PROCESSED_RE.match(obj.object_name)
        if match and (int(match.group(1)), int(match.group(2))) not in raw_pairs:
            only.add((int(match.group(1)), int(match.group(2))))
    report.processed_only = sorted(only)
    return report
