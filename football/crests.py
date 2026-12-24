"""
Download team crests from API-Football logo URLs and store in the object store.
Only downloads and stores if the crest is not already present (by team id).

The originals are PNGs of up to 150 px and often 50-100 KB, but pages show them at
20-36 px (84 px in the team spotlight). ``get_sized_crest`` serves WebP copies made
once with Pillow and stored next to the original.
"""

import io
import logging
from typing import Any

import requests
from minio import Minio
from urllib3.exceptions import LocationParseError
from urllib3.util import parse_url

from football.object_store import (
    ensure_bucket,
    football_bucket,
    get_bytes_object,
    get_s3_client,
    is_missing,
    object_exists,
    put_bytes_object,
)

logger = logging.getLogger(__name__)

CRESTS_PREFIX = "crests"
CREST_KEY_TEMPLATE = f"{CRESTS_PREFIX}/team_{{team_id}}.png"
SIZED_CREST_KEY_TEMPLATE = f"{CRESTS_PREFIX}/team_{{team_id}}_{{px}}.webp"

# Longest side in px. "sm" covers the 20-36 px uses at 2x; "lg" is the 84 px spotlight
# (the originals top out at 150 px, and resizing never upscales).
CREST_SIZES = {"sm": 64, "lg": 160}


def resize_crest(data: bytes, px: int) -> bytes:
    """Shrink a crest image to fit in px x px, keeping transparency, as WebP."""
    from PIL import Image

    with Image.open(io.BytesIO(data)) as image:
        rgba = image.convert("RGBA")
    rgba.thumbnail((px, px), Image.Resampling.LANCZOS)
    out = io.BytesIO()
    rgba.save(out, "WEBP", quality=88, method=6)
    return out.getvalue()


def get_sized_crest(client: Minio, bucket: str, team_id: int, px: int) -> bytes:
    """The stored WebP copy of a team's crest, made from the original on first use.

    Raises if the original crest isn't in the store (or can't be read as an image), and passes on
    any other error from the store: trouble is not the same as a copy that was never made.
    """
    key = SIZED_CREST_KEY_TEMPLATE.format(team_id=team_id, px=px)
    try:
        client.stat_object(bucket, key)
    except Exception as e:
        if not is_missing(e):
            raise
    else:
        return get_bytes_object(client, bucket, key)
    original = get_bytes_object(client, bucket, CREST_KEY_TEMPLATE.format(team_id=team_id))
    sized = resize_crest(original, px)
    try:
        put_bytes_object(client, bucket, key, sized)
    except Exception as e:  # serving it matters more than storing it
        logger.warning("Could not store sized crest %s/%s: %s", bucket, key, e)
    return sized


def _is_api_football_url(url: str) -> bool:
    """True for an https address on api-sports.io, where API-Football keeps its images.

    The address comes from outside, so nothing else is fetched: it could point at a service on the
    home network. Read with urllib3, as requests does, so both see the same host.
    """
    try:
        parts = parse_url(url)
    except LocationParseError:
        return False
    host = (parts.host or "").lower()
    return parts.scheme == "https" and parts.port in (None, 443) and f".{host}".endswith(".api-sports.io")


def _ensure_crest(
    client: Minio,
    bucket: str,
    team_id: int,
    logo_url: str,
) -> None:
    """Download logo from logo_url and upload to the object store if not already present."""
    key = CREST_KEY_TEMPLATE.format(team_id=team_id)
    if object_exists(client, bucket, key):
        logger.debug("Crest already exists: %s/%s", bucket, key)
        return
    logo_url = str(logo_url or "").strip()
    if not logo_url:
        logger.debug("No logo URL for team %s", team_id)
        return
    if not _is_api_football_url(logo_url):
        logger.warning("Skipping the crest of team %s: %r is not an API-Football address", team_id, logo_url)
        return
    try:
        # A redirect could lead anywhere, so it isn't followed.
        resp = requests.get(logo_url, timeout=10, allow_redirects=False)
        if resp.status_code != 200:
            raise ValueError(f"HTTP {resp.status_code} from {logo_url}")
        data = resp.content
        if not data:
            return
        client.put_object(
            bucket,
            key,
            data=io.BytesIO(data),
            length=len(data),
        )
        logger.info("Stored crest for team %s at %s/%s", team_id, bucket, key)
    except Exception as e:
        logger.warning("Failed to store crest for team %s: %s", team_id, e)


def sync_crests_from_response(
    raw: dict[str, Any],
    bucket: str | None = None,
    client: Minio | None = None,
) -> None:
    """
    Extract unique teams (id, logo URL) from API response and ensure each crest
    is stored in the object store. Skips if object already exists.
    """
    rows = raw.get("response") or []
    if not rows:
        return
    seen: set[int] = set()
    teams_to_fetch: list[tuple[int, str]] = []
    for item in rows:
        teams = item.get("teams") or {}
        for side in ("home", "away"):
            t = teams.get(side) or {}
            tid = t.get("id")
            logo = t.get("logo") or t.get("crest") or ""
            if tid is not None and tid not in seen:
                seen.add(int(tid))
                teams_to_fetch.append((int(tid), logo or ""))

    if not teams_to_fetch:
        return
    resolved_bucket = bucket or football_bucket()
    c = client or get_s3_client()
    ensure_bucket(c, resolved_bucket)
    for team_id, logo_url in teams_to_fetch:
        _ensure_crest(c, resolved_bucket, team_id, logo_url)
