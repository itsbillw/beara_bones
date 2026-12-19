"""Football fixture ingest adapters (RapidAPI, optional FOSS sources)."""

import io
import json
import logging
import os
from abc import ABC, abstractmethod
from typing import Any

import requests
from minio import Minio

from football.object_store import ensure_bucket, football_bucket, get_s3_client
from football.seasons import DEFAULT_LEAGUE, resolve_season

logger = logging.getLogger(__name__)

RAPIDAPI_BASE = "https://api-football-v1.p.rapidapi.com/v3"


class IngestAdapter(ABC):
    @abstractmethod
    def fetch_fixtures(self, league: int, season: int) -> dict[str, Any]:
        raise NotImplementedError


class RapidAPIIngest(IngestAdapter):
    """Paid RapidAPI API-Football v3 source (optional if RAPIDAPI_KEY set)."""

    def fetch_fixtures(self, league: int, season: int) -> dict[str, Any]:
        key = os.environ.get("RAPIDAPI_KEY")
        if not key:
            raise ValueError("RAPIDAPI_KEY not set in environment")
        url = f"{RAPIDAPI_BASE}/fixtures"
        params = {"league": league, "season": season}
        headers = {
            "x-rapidapi-key": key,
            "x-rapidapi-host": "api-football-v1.p.rapidapi.com",
        }
        resp = requests.get(url, params=params, headers=headers, timeout=30)
        resp.raise_for_status()
        data: dict[str, Any] = resp.json()
        if "paging" in data and data.get("response"):
            total_pages = data["paging"].get("total", 1)
            all_response = list(data.get("response", []))
            for page in range(2, total_pages + 1):
                resp2 = requests.get(
                    url,
                    params={**params, "page": page},
                    headers=headers,
                    timeout=30,
                )
                resp2.raise_for_status()
                data2 = resp2.json()
                all_response.extend(data2.get("response", []))
            data["response"] = all_response
        return data


class ManualUploadIngest(IngestAdapter):
    """Load previously uploaded raw JSON from the object store (no external API)."""

    def __init__(self, client: Minio | None = None, bucket: str | None = None) -> None:
        self.client = client or get_s3_client()
        self.bucket = bucket or football_bucket()

    def fetch_fixtures(self, league: int, season: int) -> dict[str, Any]:
        key = raw_key(league, season)
        response = self.client.get_object(self.bucket, key)
        try:
            payload = json.loads(response.read())
        finally:
            response.close()
            response.release_conn()
        if not isinstance(payload, dict):
            raise ValueError(f"Object {key} is not a JSON object")
        return payload


def get_ingest_adapter(source: str | None = None) -> IngestAdapter:
    """Resolve ingest adapter from FOOTBALL_INGEST_SOURCE env or auto-detect."""
    resolved = (source or os.environ.get("FOOTBALL_INGEST_SOURCE", "auto")).lower()
    if resolved == "rapidapi":
        return RapidAPIIngest()
    if resolved in ("storage", "minio", "manual"):
        return ManualUploadIngest()
    if resolved == "auto":
        if os.environ.get("RAPIDAPI_KEY"):
            return RapidAPIIngest()
        raise ValueError(
            "RAPIDAPI_KEY is not set; set it, or set FOOTBALL_INGEST_SOURCE=storage to reuse stored raw data",
        )
    raise ValueError(f"Unknown FOOTBALL_INGEST_SOURCE: {resolved}")


def raw_key(league: int, season: int, *, pending: bool = False) -> str:
    """Object key of the raw API response. Pending pulls wait under raw/_pending/ until they pass the gates."""
    prefix = "raw/_pending" if pending else "raw"
    return f"{prefix}/league_{league}_season_{season}.json"


def fetch_raw(league: int, season: int, source: str | None = None) -> dict[str, Any]:
    """Pull the raw response from the configured adapter. Touches no storage and syncs no crests."""
    adapter = get_ingest_adapter(source)
    logger.info(
        "Fetching via %s for league=%s season=%s",
        adapter.__class__.__name__,
        league,
        season,
    )
    return adapter.fetch_fixtures(league=league, season=season)


def put_raw(client: Minio, bucket: str, data: dict, key: str) -> str:
    body = json.dumps(data).encode("utf-8")
    client.put_object(
        bucket,
        key,
        data=io.BytesIO(body),
        length=len(body),
    )
    logger.info("Uploaded %s/%s", bucket, key)
    return key


def run_ingest(
    league: int = DEFAULT_LEAGUE,
    season: int | None = None,
    bucket: str | None = None,
    source: str | None = None,
) -> str:
    """Pull the raw response into the pending key and return that key. The real key is promoted later."""
    season = resolve_season(season)
    resolved_bucket = bucket or football_bucket()
    data = fetch_raw(league, season, source)
    client = get_s3_client()
    ensure_bucket(client, resolved_bucket)
    return put_raw(client, resolved_bucket, data, raw_key(league, season, pending=True))
