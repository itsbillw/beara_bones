"""The one stage function every football load path calls, with Soda and dbt as blocking gates."""

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from football.crests import sync_crests_from_response
from football.fixtures_table import Rows
from football.gates import GateFailure, run_dbt, run_soda
from football.ingest_adapters import fetch_raw, put_raw, raw_key
from football.object_store import ensure_bucket, football_bucket, get_json_object, get_s3_client
from football.processed import load_processed_parquet, upload_processed_parquet
from football.transform import transform_raw
from football.warehouse import duckdb_path, stage_rows

logger = logging.getLogger(__name__)

Loader = Callable[[Rows, int, int], int]


class Source(StrEnum):
    API = "api"
    RAW = "raw"
    PROCESSED = "processed"


@dataclass
class StageResult:
    league: int
    season: int
    source: Source
    rows: int
    loaded: bool
    failures: list[GateFailure] = field(default_factory=list)
    timings: dict[str, float] = field(default_factory=dict)

    @property
    def passed(self) -> bool:
        return not self.failures


class GatesFailed(RuntimeError):
    """Raised by run_or_raise; the message is one failure per line."""

    def __init__(self, result: StageResult) -> None:
        super().__init__("\n".join(str(failure) for failure in result.failures))
        self.result = result


def _get_rows(league: int, season: int, source: Source) -> tuple[Rows, dict[str, Any] | None]:
    """Rows to check, plus the raw response they came from (None for processed Parquet)."""
    if source is Source.API:
        raw = fetch_raw(league, season)
        client = get_s3_client()
        bucket = football_bucket()
        ensure_bucket(client, bucket)
        put_raw(client, bucket, raw, raw_key(league, season, pending=True))
        return transform_raw(raw), raw
    if source is Source.RAW:
        raw = get_json_object(get_s3_client(), football_bucket(), raw_key(league, season))
        return transform_raw(raw), raw
    rows = load_processed_parquet(league, season)
    if rows is None:
        raise FileNotFoundError(f"No processed Parquet for league={league} season={season}")
    return rows, None


def run_league_season(
    league: int,
    season: int,
    *,
    source: Source,
    load: Loader | None,
    upload_processed: bool = True,
) -> StageResult:
    """Get rows, stage them, run Soda then dbt; only if both pass, promote, sync crests, load and upload.

    Gate failures are returned, not raised. With load=None this is a check-only run.
    """
    timings: dict[str, float] = {}

    started = time.monotonic()
    rows, raw = _get_rows(league, season, source)
    timings["rows"] = time.monotonic() - started

    db_path = duckdb_path()
    stage_rows(rows, db_path)

    started = time.monotonic()
    failures = run_soda(db_path, league, season)
    timings["soda"] = time.monotonic() - started

    started = time.monotonic()
    failures += run_dbt(db_path, None)  # runs even if Soda failed, so the report is complete
    timings["dbt"] = time.monotonic() - started

    result = StageResult(league, season, source, len(rows), False, failures, timings)
    if failures or load is None:
        return result

    started = time.monotonic()
    if raw is not None:
        if source is Source.API:
            put_raw(get_s3_client(), football_bucket(), raw, raw_key(league, season))
        sync_crests_from_response(raw)
    load(rows, league, season)
    result.loaded = True
    if source is not Source.PROCESSED and upload_processed:
        upload_processed_parquet(rows, league, season)
    timings["load"] = time.monotonic() - started
    logger.info("Loaded %s rows for league=%s season=%s from %s", len(rows), league, season, source.value)
    return result


def run_or_raise(
    league: int,
    season: int,
    *,
    source: Source,
    load: Loader | None,
    upload_processed: bool = True,
) -> StageResult:
    """Like run_league_season, but raise GatesFailed when a gate failed."""
    result = run_league_season(league, season, source=source, load=load, upload_processed=upload_processed)
    if result.failures:
        raise GatesFailed(result)
    return result
