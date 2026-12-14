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

from football.object_store import (
    ensure_bucket,
    football_bucket,
    get_bytes_object,
    get_s3_client,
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

    Raises if the original crest isn't in the store (or can't be read as an image).
    """
    key = SIZED_CREST_KEY_TEMPLATE.format(team_id=team_id, px=px)
    if object_exists(client, bucket, key):
        return get_bytes_object(client, bucket, key)
    original = get_bytes_object(client, bucket, CREST_KEY_TEMPLATE.format(team_id=team_id))
    sized = resize_crest(original, px)
    try:
        put_bytes_object(client, bucket, key, sized)
    except Exception as e:  # serving it matters more than storing it
        logger.warning("Could not store sized crest %s/%s: %s", bucket, key, e)
    return sized


def get_client() -> Minio:
    """
    Backwards-compatible alias for tests that import football.crests.get_client.
    """
    return get_s3_client()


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
    if not logo_url or not str(logo_url).strip().startswith("http"):
        logger.debug("Skipping invalid logo URL for team %s", team_id)
        return
    try:
        resp = requests.get(logo_url, timeout=10)
        resp.raise_for_status()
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
