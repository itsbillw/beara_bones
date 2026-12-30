"""
The one stage function every football load path calls.

A league-season goes: get a raw pull (a new API pull, or the latest passed one) → a new API pull that
has lost games or results against the passed one is refused (ADR-0031) → dlt loads it
into the warehouse → dbt builds staging and tests the pull under test (+fixtures_under_test) → Soda checks it → decide.
dlt, dbt and Soda are blocking gates; only a pull that passes them all becomes current. The site reads
the serving marts, which the publish at the end of a run (football.serving) builds from fixtures_current.
"""

import json
import logging
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Any

from football.comparison import NOT_PUT_BACK, TOOL, Accept, Contents, contents, refuse, unreadable
from football.crests import sync_crests_from_response
from football.extract import pages_response, pull_fixtures
from football.fixtures_table import Rows
from football.gates import POST_LOAD_SELECT, GateFailure, run_dbt, run_soda
from football.object_store import ensure_bucket, football_bucket, get_s3_client
from football.raw_store import PullInfo, latest_passed_pull, parse_pull_id, read_pages, write_outcome
from football.warehouse import (
    drop_under_test,
    duckdb_path,
    holds_passed_pull,
    load_pull,
    pull_outcome,
    read_under_test,
    record_outcome,
)

logger = logging.getLogger(__name__)


class Source(StrEnum):
    API = "api"
    RAW = "raw"


@dataclass
class StageResult:
    league: int
    season: int
    source: Source
    rows: int
    loaded: bool  # the pull passed and is now current in the warehouse (the publish puts it on the site)
    failures: list[GateFailure] = field(default_factory=list)
    timings: dict[str, float] = field(default_factory=dict)
    pull_id: str | None = None
    rows_under_test: Rows = field(default_factory=list, repr=False)
    empty: bool = False  # the API returned no fixtures (and no errors): nothing to check or load

    @property
    def passed(self) -> bool:
        return not self.failures


class GatesFailed(RuntimeError):
    """Raised by run_or_raise; the message is one failure per line."""

    def __init__(self, result: StageResult) -> None:
        super().__init__("\n".join(str(failure) for failure in result.failures))
        self.result = result


class CurrentBuildFailed(RuntimeError):
    """The dbt build of fixtures_current failed after the pull passed."""

    def __init__(self, pull_id: str, failures: list[GateFailure]) -> None:
        lines = "\n".join(str(failure) for failure in failures)
        super().__init__(f"Pull {pull_id} passed, but rebuilding fixtures_current failed:\n{lines}")
        self.pull_id = pull_id
        self.failures = failures


@dataclass
class _Pull:
    pull_id: str
    pulled_at: datetime
    pages: list[dict[str, Any]]
    legacy_import: bool  # made once, in December 2026, from files older than the raw layer; not byte for byte


def _stored_pages(client: Any, bucket: str, info: PullInfo) -> list[dict[str, Any]]:
    return [json.loads(page) for page in read_pages(client, bucket, info)]


def _stored_contents(client: Any, bucket: str, info: PullInfo) -> Contents:
    """What our copy holds. Raises if it held rows and no game can be read: that is damage, not an empty copy."""
    held = contents(_stored_pages(client, bucket, info))
    rows = (info.outcome or {}).get("rows") or 0
    if not held.games and rows > 0:
        raise ValueError(f"it held {rows} rows, and no game can be read from its pages")
    return held


def _compare(
    client: Any, bucket: str, league: int, season: int, new: Contents, accept: Accept | None
) -> tuple[GateFailure | None, PullInfo | None, bool]:
    """
    Why a new download must not replace the copy in use (or None); that copy, if it was found; and whether
    we have one, which is taken to be so when we couldn't look.
    The copy comes from the file store, not the data file, so this works when the data file is lost.
    """
    info = None
    try:
        info = latest_passed_pull(client, bucket, league, season)
        ours = None if info is None else _stored_contents(client, bucket, info)
    except Exception as exc:  # whatever went wrong, we can't tell what the download would lose
        why = next(iter(str(exc).strip().splitlines()), type(exc).__name__)
        logger.warning(
            "Could not read our copy of league=%s season=%s: %s: %.200s", league, season, type(exc).__name__, why
        )
        return unreadable(new, why, accept), info, True
    return refuse(new, ours, accept), info, info is not None


def _load_our_copy(league: int, season: int, ours: PullInfo | None, db_path: Path, run_id: str) -> None:
    """
    After a refusal: if the data file doesn't hold our copy (the file was lost), load it as a rebuild does.
    Otherwise the next publish would take the refused league-season off the site. It is tried even if our
    copy couldn't be read just now, or looked up (`ours` is None): the error may have passed, and a damaged
    copy raises or fails the gates. Never raises, so that the refusal is always what the caller hears of.
    """
    name = ours.pull_id if ours else f"of league={league} season={season}"
    try:
        if ours:
            held = pull_outcome(db_path, ours.pull_id) is not None
        else:
            held = holds_passed_pull(db_path, league, season)
        if held:
            return
        failures = run_league_season(league, season, source=Source.RAW, run_id=run_id).failures
    except Exception:
        logger.exception("Could not load our copy %s after the refusal", name)
        return
    if failures:
        logger.error("Our copy %s failed the gates and isn't loaded: %s", name, "; ".join(map(str, failures)))


def _not_put_back(league: int, season: int, db_path: Path) -> GateFailure | None:
    """
    A second failure for a refused run that leaves the data file without the league-season, so that the run
    doesn't read as if the site still shows our copy. The data file is asked, not the load: a load can raise
    after its pass is recorded, and the publish then still finds the pull.
    """
    try:
        if holds_passed_pull(db_path, league, season):
            return None
    except Exception:
        logger.exception("Could not ask the data file about league=%s season=%s", league, season)
    failure = GateFailure(
        TOOL,
        NOT_PUT_BACK,
        "The Pi's football data file has no copy of this league, and our stored copy couldn't be loaded into it. "
        "Until the league loads again, it can be missing from the site.",
    )
    logger.error("league=%s season=%s: %s", league, season, failure)
    return failure


def _get_pull(league: int, season: int, source: Source, run_id: str, client: Any, bucket: str) -> _Pull:
    """A new pull from the API, or the league-season's latest passed pull (FileNotFoundError if none)."""
    if source is Source.API:
        ensure_bucket(client, bucket)
        pull = pull_fixtures(league, season, run_id=run_id, client=client, bucket=bucket)
        return _Pull(pull.pull_id, parse_pull_id(pull.pull_id)[2], pull.pages, False)
    info = latest_passed_pull(client, bucket, league, season)
    if info is None:
        raise FileNotFoundError(f"No passed raw pull for league={league} season={season}")
    pages = _stored_pages(client, bucket, info)
    legacy = bool((info.manifest or {}).get("legacy_import"))
    return _Pull(info.pull_id, info.pulled_at, pages, legacy)


def run_league_season(
    league: int,
    season: int,
    *,
    source: Source,
    check_only: bool = False,
    run_id: str | None = None,
    accept: Accept | None = None,
) -> StageResult:
    """
    Get the pull, load it with dlt, run dbt then Soda; decide. Gate failures are returned, not raised.

    An API pull is first compared with the latest passed pull (football.comparison, ADR-0031). A refused one
    is a failure like any other, and is never loaded; our copy is loaded in its place if the data file lacks
    it, and a second failure says so if the file is still without one. `accept` holds the numbers that the
    owner said to accept. A RAW pull is never compared.

    With check_only nothing is decided or written: a passing result carries rows_under_test, for a diff.
    Otherwise an API pull gets an `_outcome.json` (passed, failed, or empty when the API returned no
    fixtures); a RAW re-check never changes an old pull's outcome. An empty pull skips dlt and the gates.
    On a pass the outcome is written first, then the warehouse outcome and crests, then a dbt build of
    fixtures_current makes the pull current (raising CurrentBuildFailed if it fails;
    the pass stands). That ends the stage: the site reads the serving marts, which the publish at the
    end of the run builds and swaps in, so a passed pull reaches the site only then.
    """
    run_id = run_id or str(uuid.uuid4())
    client = get_s3_client()
    bucket = football_bucket()
    db_path = duckdb_path()
    timings: dict[str, float] = {}

    started = time.monotonic()
    pull = _get_pull(league, season, source, run_id, client, bucket)
    refusal = ours = results = None
    have_copy = False
    if source is Source.API:
        new = contents(pull.pages)
        results = len(new.results)
        refusal, ours, have_copy = _compare(client, bucket, league, season, new, accept)
    timings["pull"] = time.monotonic() - started

    if refusal:
        games = len(new.games)
        logger.warning("Pull %s was refused: %s", pull.pull_id, refusal)  # first, in case the write fails
        if not check_only:
            write_outcome(
                client,
                bucket,
                pull.pull_id,
                status="failed",
                run_id=run_id,
                rows=games,
                failures=[str(refusal)],
                results=results,
            )
        refused = [refusal]
        if have_copy and not check_only:
            _load_our_copy(league, season, ours, db_path, run_id)
            if missing := _not_put_back(league, season, db_path):
                refused.append(missing)
        return StageResult(league, season, source, games, False, refused, timings, pull_id=pull.pull_id)

    if not any(page.get("response") for page in pull.pages):
        # No fixtures and no API errors (the extractor fails on those): the API has no data for this
        # league-season, e.g. seasons before a league's coverage starts, or before fixtures are out.
        # Not a failure: nothing to check, load or alert on. A RAW re-check leaves the old outcome.
        if not check_only and source is Source.API:
            write_outcome(
                client, bucket, pull.pull_id, status="empty", run_id=run_id, rows=0, failures=[], results=results
            )
        logger.info("Pull %s has no fixtures; nothing to check or load", pull.pull_id)
        return StageResult(league, season, source, 0, False, [], timings, pull_id=pull.pull_id, empty=True)

    started = time.monotonic()
    failures = load_pull(
        db_path, pull.pull_id, league, season, pull.pulled_at, pull.pages, legacy_import=pull.legacy_import
    )
    timings["dlt"] = time.monotonic() - started

    rows: Rows = []
    if not failures:  # a dlt refusal skips straight to the decision
        started = time.monotonic()
        # Only the pull-under-test chain; fixtures_current and its tests run in the post-load build.
        # Dropping the table first means a dbt failure can't leave an earlier pull's rows for Soda.
        drop_under_test(db_path)
        failures += run_dbt(db_path, pull.pull_id, select="+fixtures_under_test")
        timings["dbt"] = time.monotonic() - started

        started = time.monotonic()
        failures += run_soda(db_path, league, season)  # runs even if dbt failed, so the report is complete
        timings["soda"] = time.monotonic() - started

        try:
            rows = read_under_test(db_path, pull.pull_id)
        except Exception:  # dbt failed to build fixtures_under_test: the run already has failures
            if not failures:
                raise
            logger.warning("Could not read fixtures_under_test for pull %s", pull.pull_id, exc_info=True)

    result = StageResult(league, season, source, len(rows), False, failures, timings, pull_id=pull.pull_id)
    if check_only:
        if not failures:
            result.rows_under_test = rows
        return result

    if failures:
        if source is Source.API:
            write_outcome(
                client,
                bucket,
                pull.pull_id,
                status="failed",
                run_id=run_id,
                rows=len(rows),
                failures=[str(f) for f in failures],
                results=results,
            )
        logger.warning("Pull %s failed the gates: %s", pull.pull_id, "; ".join(map(str, failures)))
        return result

    result.rows_under_test = rows
    started = time.monotonic()
    if source is Source.API:
        write_outcome(
            client, bucket, pull.pull_id, status="passed", run_id=run_id, rows=len(rows), failures=[], results=results
        )
    if source is Source.API or pull_outcome(db_path, pull.pull_id) is None:
        # A rebuild into an empty warehouse restores the outcome, so the build below makes it current.
        record_outcome(db_path, pull.pull_id, "passed")
    sync_crests_from_response(pages_response(pull.pages))
    result.loaded = True
    timings["decide"] = time.monotonic() - started

    # The gate build ran before the outcome was recorded; rebuild fixtures_current now
    # that this pull has passed. The pass stands either way.
    started = time.monotonic()
    current_failures = run_dbt(db_path, pull.pull_id, select=POST_LOAD_SELECT)
    timings["current"] = time.monotonic() - started
    if current_failures:
        raise CurrentBuildFailed(pull.pull_id, current_failures)
    logger.info("Pull %s is current: %s rows for league=%s season=%s", pull.pull_id, len(rows), league, season)
    return result


def run_or_raise(
    league: int,
    season: int,
    *,
    source: Source,
    run_id: str | None = None,
    accept: Accept | None = None,
) -> StageResult:
    """Like run_league_season (not check-only), but raise GatesFailed when a gate failed."""
    result = run_league_season(league, season, source=source, run_id=run_id, accept=accept)
    if result.failures:
        raise GatesFailed(result)
    return result
