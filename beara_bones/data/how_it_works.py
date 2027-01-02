"""
The figures on the public "How this works" page: the latest run of each league-season, the gate
record, how fresh the published data is, and the last publishes.

The page is public, so these return only what is fit to show: a gate's tool and check name, never
``error_summary`` or a failure's detail (ADR-0016).
"""

import uuid
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta
from statistics import median
from typing import Any

from django.db import connection
from django.db.models import Count
from django.utils import timezone

from data.models import League, PipelineRun, Season
from data.serving_payload import published_version
from football import comparison, seasons

# As dbt's source freshness warns (sources.yml); a test keeps the two equal.
STALE_AFTER = timedelta(hours=36)
RECORD_DAYS = 30
PUBLISHES_SHOWN = 10


@dataclass(frozen=True)
class Step:
    name: str
    tool: str
    what: str
    adr: str  # the decision record's file in docs/adr/
    timing: str = ""  # the step's key in PipelineRun.timings


STEPS = (
    Step(
        "Pull",
        "API-Football",
        "Every night at 23:45, Spanish time, each league's current season is fetched.",
        "0014-per-league-calendar-seasons.md",
        "pull",
    ),
    Step(
        "Keep",
        "Garage",
        "The raw answer is stored untouched and never overwritten, so everything after this can be rebuilt from it.",
        "0003-write-once-raw-layer.md",
    ),
    Step(
        "Compare",
        "Python",
        "The pull is compared with the copy in use. One that has clearly lost games or results stops here.",
        "0033-a-shrunken-download-is-refused.md",
    ),
    Step(
        "Load",
        "dlt into DuckDB",
        "The pull goes into the warehouse, marked as not yet trusted.",
        "0002-one-stage-function.md",
        "dlt",
    ),
    Step(
        "Test",
        "dbt",
        "The pull is cleaned into a fixtures table and tested.",
        "0004-fail-closed-gates.md",
        "dbt",
    ),
    Step(
        "Check",
        "Soda",
        "A data contract is checked on the same rows. One failure in either gate and the pull stops here.",
        "0004-fail-closed-gates.md",
        "soda",
    ),
    Step(
        "Model",
        "dbt",
        "Tables, form, records and Elo ratings are worked out from the pulls that passed.",
        "0006-football-logic-in-dbt-marts.md",
        "publish_dbt",
    ),
    Step(
        "Publish",
        "Postgres",
        "The finished tables are copied across and swapped in together, so a visitor never sees half an update.",
        "0007-atomic-publish.md",
        "publish_copy",
    ),
    Step(
        "Serve",
        "Django",
        "The football page reads the published tables. If a run fails, the last good publish stays up.",
        "0008-one-serving-table-per-statement.md",
    ),
)


# PipelineRun.timings' keys, as the page names those steps ("current" makes the passed pull the one in use).
STEP_LABELS = {
    "pull": "pull",
    "dlt": "load",
    "dbt": "test",
    "soda": "check",
    "decide": "record",
    "current": "put in use",
}


def _outcome(run: PipelineRun) -> str:
    """How a finished run ended:

    - passed: the gates let the pull through;
    - empty: the API had no fixtures, so there was nothing to check;
    - finished: a success from before row counts were kept, so passed or empty;
    - blocked: a gate or the comparison refused the pull;
    - failed: anything else (the API, storage, a killed process, or the build after the gates).
    """
    if run.status == PipelineRun.Status.SUCCESS:
        if run.rows is None:
            return "finished"
        return "passed" if run.rows else "empty"
    # A refusal by a gate or the comparison comes with the stage's timings. A failed build after the pull passed
    # (CurrentBuildFailed) also has failures, but no timings.
    return "blocked" if run.failures and run.timings else "failed"


def _blocked_by(failures: list[dict[str, str]]) -> list[str]:
    """
    What refused a blocked run, as the page names it. The comparison with our copy is not a gate tool, so
    its check stands alone. Only its first failure is the refusal: a second says what happened to our copy.
    """
    if failures[0]["tool"] == comparison.TOOL:
        return [failures[0]["check"]]
    return [f"{failure['tool']}: {failure['check']}" for failure in failures]


def latest_runs() -> list[dict[str, Any]]:
    """The newest finished run of each league-season: leagues in the site's order, newest season first."""
    runs = (
        PipelineRun.objects.exclude(status=PipelineRun.Status.RUNNING)
        .filter(league_id__isnull=False, season_year__isnull=False)
        .order_by("league_id", "season_year", "-started_at", "-id")
        .distinct("league_id", "season_year")
    )
    leagues: dict[int | None, tuple[int, League | None]] = {
        league.id: (index, league) for index, league in enumerate(League.objects.all())
    }
    current = {
        calendar: season.api_year
        for calendar in (seasons.SPLIT, seasons.CALENDAR)
        if (season := Season.objects.current(calendar))
    }
    found = []
    for run in runs:
        index, league = leagues.get(run.league_id, (len(leagues), None))
        year = run.season_year or 0
        outcome = _outcome(run)
        # A pull refused at the load has fixtures, but nothing counted them. The comparison counts them first.
        uncounted = outcome == "blocked" and run.failures[0]["tool"] != comparison.TOOL
        found.append(
            {
                "sort": (index, run.league_id, -year),
                "league": league.name if league else f"League {run.league_id}",
                "season": league.season_label(year) if league else seasons.season_label(year),
                "current": year == current.get(league.calendar if league else seasons.SPLIT),
                "outcome": outcome,
                "blocked_by": _blocked_by(run.failures) if outcome == "blocked" else [],
                "finished_at": run.finished_at,
                "rows": run.rows or None if uncounted else run.rows,
                "timings": " · ".join(
                    f"{label} {run.timings[step]:.1f}s" for step, label in STEP_LABELS.items() if step in run.timings
                ),
                "steps": run.timings,
            }
        )
    return sorted(found, key=lambda run: run["sort"])


def steps(runs: list[dict[str, Any]], recent: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """STEPS, each with its typical seconds (None where a step has no timing of its own)."""
    typical = typical_step_seconds(runs)
    for step, column in (("publish_dbt", "dbt_seconds"), ("publish_copy", "copy_seconds")):
        measured = [publish[column] for publish in recent if publish[column] is not None]
        if measured:
            typical[step] = median(measured)
    return [{"step": step, "seconds": typical.get(step.timing)} for step in STEPS]


def typical_step_seconds(runs: list[dict[str, Any]]) -> dict[str, float]:
    """The median time of each step over these runs."""
    steps: dict[str, list[float]] = {}
    for run in runs:
        for step, seconds in run["steps"].items():
            steps.setdefault(step, []).append(seconds)
    return {step: median(seconds) for step, seconds in steps.items()}


def gate_record() -> dict[str, Any]:
    """How the runs started in the last RECORD_DAYS days ended (a killed one has no finish time).
    A blocked run counts once, for the first thing that refused it."""
    since = timezone.now() - timedelta(days=RECORD_DAYS)
    runs = PipelineRun.objects.exclude(status=PipelineRun.Status.RUNNING).filter(started_at__gte=since)
    outcomes: Counter[str] = Counter()
    blocked: Counter[str] = Counter()
    for run in runs.only("status", "failures", "rows", "timings"):
        outcome = _outcome(run)
        outcomes[outcome] += 1
        if outcome == "blocked":
            blocked[run.failures[0]["tool"]] += 1
    return {
        "total": outcomes.total(),
        "passed": outcomes["passed"],
        "blocked": sorted(blocked.items()),
        "failed": outcomes["failed"],
        "empty": outcomes["empty"],
        "finished": outcomes["finished"],
    }


def _batch_id(run_id: str) -> uuid.UUID | None:
    try:
        return uuid.UUID(run_id)
    except ValueError:  # a publish named by hand
        return None


def publishes() -> list[dict[str, Any]]:
    """The last publishes, newest first, each with how many league-seasons its batch ran."""
    if published_version() is None:
        return []
    with connection.cursor() as cursor:
        cursor.execute(
            # Through jsonb, so a log from before the split columns (an old dump) reads as null, not an error.
            "SELECT run_id, finished_at, seconds, (to_jsonb(log)->>'dbt_seconds')::float,"
            " (to_jsonb(log)->>'copy_seconds')::float,"
            " (SELECT coalesce(sum(value::bigint), 0) FROM jsonb_each_text(rows)),"
            " (SELECT count(*) FROM jsonb_object_keys(rows))"
            " FROM serving.publish_log AS log ORDER BY id DESC LIMIT %s",
            [PUBLISHES_SHOWN],
        )
        rows = cursor.fetchall()
    batches = [batch for row in rows if (batch := _batch_id(row[0]))]
    sizes = dict(
        PipelineRun.objects.filter(batch_id__in=batches).order_by().values_list("batch_id").annotate(Count("id"))
    )
    return [
        {
            "finished_at": finished_at,
            "seconds": seconds,
            "dbt_seconds": dbt_seconds,
            "copy_seconds": copy_seconds,
            "rows": int(total),
            "tables": tables,
            "league_seasons": sizes.get(_batch_id(run_id), 0),
        }
        for run_id, finished_at, seconds, dbt_seconds, copy_seconds, total, tables in rows
    ]


def freshness(recent: list[dict[str, Any]]) -> dict[str, Any] | None:
    """When the site's data was last published and whether that is within STALE_AFTER; None before the first."""
    if not recent:
        return None
    published_at: datetime = recent[0]["finished_at"]
    return {"published_at": published_at, "fresh": timezone.now() - published_at <= STALE_AFTER}
