"""
The extractor: pull every page of a league-season from API-Football and store it
as an immutable raw pull (exact response bytes plus a manifest).

Headers (and the API key in them) are never logged or written to the manifest.
"""

import hashlib
import json
import logging
import os
import random
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import httpx

from football import raw_store

logger = logging.getLogger(__name__)

EXTRACTOR_VERSION = "1"
RAPIDAPI_BASE = "https://api-football-v1.p.rapidapi.com/v3"
RAPIDAPI_HOST = "api-football-v1.p.rapidapi.com"
ENDPOINT = "/v3/fixtures"
MAX_ATTEMPTS = 5
MAX_RETRY_AFTER = 60.0
LOW_QUOTA_FRACTION = 0.1
_TIMEOUT = httpx.Timeout(30.0, connect=10.0)


class ExtractError(RuntimeError):
    pass


@dataclass
class Pull:
    pull_id: str
    manifest: dict[str, Any]
    pages: list[dict[str, Any]]


class _Retry(Exception):
    """A retryable failure; ``delay`` overrides the backoff when set."""

    def __init__(self, reason: str, delay: float | None = None) -> None:
        super().__init__(reason)
        self.delay = delay


class _TooManyRequests(_Retry):
    """The supplier says the key has made too many requests."""


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _has_errors(errors: Any) -> bool:
    return bool(errors)


def _is_rate_limited(errors: Any) -> bool:
    items = errors.items() if isinstance(errors, dict) else enumerate(errors if isinstance(errors, list) else [errors])
    return any("rate" in f"{k} {v}".lower() for k, v in items)


def _retry_after(response: httpx.Response) -> float | None:
    raw = response.headers.get("retry-after")
    if raw is None:
        return None
    try:
        return min(max(float(raw), 0.0), MAX_RETRY_AFTER)
    except ValueError:
        return None


def _attempt(
    http: httpx.Client, headers: dict[str, str], page: int, params: dict[str, int], endpoint: str = "fixtures"
) -> tuple[httpx.Response, dict[str, Any]]:
    """One request; returns (response, parsed body) or raises _Retry / ExtractError."""
    try:
        # /fixtures rejects a `page` parameter ("The Page field do not exist."): send it only from page 2.
        query = params if page == 1 else {**params, "page": page}
        response = http.get(f"{RAPIDAPI_BASE}/{endpoint}", params=query, headers=headers)
    except httpx.TransportError as exc:
        raise _Retry(f"{type(exc).__name__}") from exc
    status = response.status_code
    if status == 429:
        raise _TooManyRequests("HTTP 429", _retry_after(response))
    if status >= 500:
        raise _Retry(f"HTTP {status}")
    if status != 200:
        raise ExtractError(f"Page {page}: HTTP {status}")
    try:
        parsed = json.loads(response.content)
    except ValueError as exc:
        raise ExtractError(f"Page {page}: body is not JSON") from exc
    if not isinstance(parsed, dict):
        raise ExtractError(f"Page {page}: body is not a JSON object")
    errors = parsed.get("errors")
    if _has_errors(errors):
        if _is_rate_limited(errors):
            raise _TooManyRequests("rate limit in errors")
        raise ExtractError(f"Page {page}: API reported errors: {errors!r}")
    paging = parsed.get("paging") or {}
    if paging.get("current") != page:
        raise ExtractError(f"Page {page}: paging.current is {paging.get('current')!r}")
    return response, parsed


def _fetch_page(
    http: httpx.Client,
    headers: dict[str, str],
    page: int,
    params: dict[str, int],
    sleep: Callable[[float], None],
) -> tuple[httpx.Response, dict[str, Any], int]:
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            response, parsed = _attempt(http, headers, page, params)
        except _Retry as retry:
            if attempt == MAX_ATTEMPTS:
                raise ExtractError(f"Page {page}: gave up after {MAX_ATTEMPTS} attempts ({retry})") from retry
            if retry.delay is not None:
                delay = retry.delay
            else:
                base = 2 ** (attempt - 1)
                delay = base + random.uniform(0, base)  # nosec B311 - backoff jitter, not security
            logger.warning("Page %s attempt %s failed (%s); retrying in %.1fs", page, attempt, retry, delay)
            sleep(delay)
            continue
        return response, parsed, attempt
    raise AssertionError("unreachable")  # pragma: no cover


def _int_header(response: httpx.Response, name: str) -> int | None:
    try:
        return int(response.headers[name])
    except KeyError, ValueError:
        return None


def _quota(response: httpx.Response) -> dict[str, int | None] | None:
    remaining = _int_header(response, "x-ratelimit-requests-remaining")
    limit = _int_header(response, "x-ratelimit-requests-limit")
    if remaining is None and limit is None:
        return None
    if remaining is not None and limit and remaining / limit < LOW_QUOTA_FRACTION:
        logger.warning("API quota low: %s of %s requests remaining", remaining, limit)
    return {"remaining": remaining, "limit": limit}


def pull_fixtures(
    league: int,
    season: int,
    *,
    run_id: str,
    client: Any,
    bucket: str,
    http: httpx.Client | None = None,
    now: Callable[[], datetime] = _utc_now,
    sleep: Callable[[float], None] = time.sleep,
) -> Pull:
    """Fetch all pages of a league-season and write them, then the manifest, as a new pull."""
    key = os.environ.get("RAPIDAPI_KEY")
    if not key:
        raise ExtractError("RAPIDAPI_KEY not set in environment")
    started_at = now()
    pull_id = raw_store.make_pull_id(league, season, started_at)
    if raw_store.pull_exists(client, bucket, pull_id):
        raise ExtractError(f"Pull {pull_id} already exists; raw pulls are immutable")

    headers = {"x-rapidapi-key": key, "x-rapidapi-host": RAPIDAPI_HOST}
    params = {"league": league, "season": season}
    own_http = http is None
    session = http if http is not None else httpx.Client(timeout=_TIMEOUT)
    try:
        page_entries: list[dict[str, Any]] = []
        pages: list[dict[str, Any]] = []
        quota: dict[str, int | None] | None = None
        page, total = 1, 1
        while page <= total:
            response, parsed, attempts = _fetch_page(session, headers, page, params, sleep)
            total = int((parsed.get("paging") or {}).get("total") or 1)
            data = response.content
            pkey = raw_store.page_key(pull_id, page)
            raw_store.write_once(client, bucket, pkey, data)
            items = parsed.get("response")
            page_entries.append(
                {
                    "number": page,
                    "key": pkey,
                    "http_status": response.status_code,
                    "bytes": len(data),
                    "sha256": hashlib.sha256(data).hexdigest(),
                    "results": len(items) if isinstance(items, list) else 0,
                    "attempts": attempts,
                    "received_at": now().isoformat(),
                }
            )
            pages.append(parsed)
            quota = _quota(response) or quota
            page += 1
    finally:
        if own_http:
            session.close()

    manifest: dict[str, Any] = {
        "format_version": 1,
        "extractor_version": EXTRACTOR_VERSION,
        "run_id": run_id,
        "pull_id": pull_id,
        "endpoint": ENDPOINT,
        "params": params,
        "legacy_import": False,
        "started_at": started_at.isoformat(),
        "finished_at": now().isoformat(),
        "pages": page_entries,
        "quota": quota,
    }
    raw_store.write_once(client, bucket, raw_store.manifest_key(pull_id), json.dumps(manifest).encode("utf-8"))
    return Pull(pull_id=pull_id, manifest=manifest, pages=pages)


def pages_response(pages: list[dict[str, Any]]) -> dict[str, Any]:
    """All pages' ``response`` items as one ``{"response": [...]}`` document (for crest syncing)."""
    items: list[Any] = []
    for page in pages:
        items.extend(page.get("response") or [])
    return {"response": items}
