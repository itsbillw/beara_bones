"""
The refresh as a Dagster job: three steps around data.batch_runner, which does the work.

A run starts in one of two ways. At night Dagster's scheduler starts it, and `nightly_session` gets everything
ready, as the command does. Any other time a command starts it (the admin's buttons run the commands), holding
the pipeline's lock already, and `run_in_dagster` runs the job inside that command.

The steps share one process, because they share the lock. Recording is second to refreshing: trouble with a
record is logged and the work goes on.
"""

import logging
import sys
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import partial
from typing import Any

import dagster as dg
from dagster._utils import interrupts
from data.batch_runner import Attempt, BatchRunner, NothingToRun
from data.models import League
from django.core.management.base import CommandError

from football import gates, heartbeat, notify
from football.stages import Source
from football.warehouse import duckdb_path
from orchestration import assets

logger = logging.getLogger(__name__)

JOB = "refresh"
KEEP_RUNS = timedelta(days=365)  # each takes about 0.6 MB
# Not STARTING: that is the nightly run before it asks for the lock. Dagster itself fails one that never gets on.
UNFINISHED = [dg.DagsterRunStatus.STARTED, dg.DagsterRunStatus.CANCELING]

Event = dg.AssetMaterialization | dg.AssetCheckEvaluation


@dataclass
class Session:
    """One run's batch, which holds the lock, and how it ended."""

    runner: BatchRunner
    begun: bool = False
    summary: str = ""
    error: BaseException | None = None

    @contextmanager
    def step(self) -> Iterator[BatchRunner]:
        self.begun = True
        try:
            yield self.runner
        except BaseException as exc:
            self.error = exc
            raise
        finally:
            sys.stdout.flush()  # or the page shows this step's output under the next one


# --- The steps ---


@dg.op(required_resource_keys={"session"}, out=dg.Out(dg.Nothing))
def load_pulls(context: dg.OpExecutionContext) -> None:
    """Get each league and season from the API, check it with dbt and Soda, and keep it if it passes."""
    with context.resources.session.step() as runner:
        names = _league_names()
        failed = {}
        for attempt in runner.load():
            _record(context, partial(_pull_events, context.instance, runner, attempt, names))
            if attempt.outcome == "failed":
                failed[f"{attempt.pair[0]} {attempt.pair[1]}"] = attempt.detail
        _record(
            context,
            lambda: [
                dg.AssetCheckEvaluation(
                    asset_key=assets.WAREHOUSE_PULLS,
                    check_name=assets.EVERY_PULL_PASSED,
                    passed=not failed,
                    metadata=failed,
                )
            ],
        )


@dg.op(required_resource_keys={"session"}, ins={"loaded": dg.In(dg.Nothing)}, out=dg.Out(dg.Nothing))
def build_and_publish(context: dg.OpExecutionContext) -> None:
    """Build and test the marts with dbt, then swap them into the site's database all at once."""
    began = datetime.now(UTC)
    with context.resources.session.step() as runner:
        runner.publish()
        _record(context, lambda: _publish_events(runner, began))


@dg.op(required_resource_keys={"session"}, ins={"published": dg.In(dg.Nothing)}, out=dg.Out(dg.Nothing))
def report(context: dg.OpExecutionContext) -> None:
    """Sum up. This step fails if a league and season failed or nothing could be published."""
    session = context.resources.session
    with session.step() as runner:
        session.summary = runner.finish()
        context.log.info(session.summary)


@dg.graph(name=JOB, description="Refresh the football data: load each league, build the tables, publish them.")
def _steps() -> None:
    report(build_and_publish(load_pulls()))


# --- What the steps record ---


def _record(context: dg.OpExecutionContext, events: Callable[[], list[Event]]) -> None:
    try:
        for event in events():
            context.log_event(event)  # type: ignore[arg-type]  # it takes checks too, whatever it says
    except Exception:
        logger.exception("Could not record this in Dagster")


def _league_names() -> dict[int, str]:
    return dict(League.objects.values_list("id", "name"))


def partition_name(pair: tuple[int, int], names: dict[int, str]) -> str:
    """ "Premier League (39) 2025": the number too, as two countries can give their leagues the same name."""
    league, season = pair
    return f"{names.get(league, 'League')} ({league}) {season}"


def _pull_events(
    instance: dg.DagsterInstance, runner: BatchRunner, attempt: Attempt, names: dict[int, str]
) -> list[Event]:
    result = attempt.result
    if result is None or not result.pull_id:
        return []
    partition = partition_name(attempt.pair, names)
    instance.add_dynamic_partitions(str(assets.LEAGUE_SEASONS.name), [partition])
    details: dict[str, Any] = {"pull": result.pull_id, "outcome": attempt.outcome, "fixtures": result.rows}
    details |= {f"seconds to {stage}": round(seconds, 2) for stage, seconds in result.timings.items()}
    events: list[Event] = []
    if runner.stage_source is Source.API:
        events.append(dg.AssetMaterialization(assets.RAW_PULLS, partition=partition, metadata=details))
    if attempt.outcome == "loaded":
        events.append(dg.AssetMaterialization(assets.WAREHOUSE_PULLS, partition=partition, metadata=details))
    return events


def _publish_events(runner: BatchRunner, began: datetime) -> list[Event]:
    models, tests = assets.dbt_specs()
    keys = {spec.metadata[assets.DBT_ID]: spec.key for spec in models}
    checks = {(spec.metadata or {})[assets.DBT_ID]: spec for spec in tests}
    events: list[Event] = []
    for result in gates.last_build(duckdb_path(), since=began):
        dbt_id, status = result["unique_id"], result["status"]
        details = {"seconds": round(result.get("execution_time") or 0, 2), "dbt says": result.get("message") or status}
        if dbt_id in keys and status == "success":
            events.append(dg.AssetMaterialization(keys[dbt_id], metadata=details))
        elif dbt_id in checks and status in ("pass", "warn", "fail", "error"):
            spec = checks[dbt_id]
            severity = dg.AssetCheckSeverity.WARN if status == "warn" else dg.AssetCheckSeverity.ERROR
            events.append(
                dg.AssetCheckEvaluation(
                    asset_key=spec.asset_key,
                    check_name=spec.name,
                    passed=status == "pass",
                    severity=severity,
                    metadata=details,
                )
            )
    if runner.published is not None and runner.published.published:
        for mart, rows in runner.published.rows.items():
            events.append(dg.AssetMaterialization(dg.AssetKey(["serving", mart]), metadata={"rows": rows}))
    return events


# --- Starting a run ---


@dg.resource(description="The nightly refresh, holding the pipeline's lock from the first step to the last.")
def nightly_session(context: dg.InitResourceContext) -> Iterator[Session]:
    from data.management.commands.run_football_pipeline import NOTHING_TO_RUN, Command

    runner, find_pairs = Command().prepare({"scheduled": True, "source": "dagster"})
    session = Session(runner)
    try:
        with runner.opened(find_pairs):
            if context.instance is not None:
                _tidy(context.instance, but=context.run.run_id if context.run else None)
            yield session
    except NothingToRun:
        session.error = CommandError(NOTHING_TO_RUN)
        raise session.error from None
    except BaseException as exc:
        session.error = session.error or exc
        raise
    finally:
        if session.summary and session.error is None:
            heartbeat.push("up", session.summary)
        else:
            # An interruption has no message of its own: Dagster stopping the run, or the service being stopped.
            heartbeat.push("down", str(session.error or "") or "the run was stopped before its end")


def _job(session: dg.ResourceDefinition) -> dg.JobDefinition:
    return _steps.to_job(resource_defs={"session": session}, executor_def=dg.in_process_executor)


refresh = _job(nightly_session)


@contextmanager
def _signals_left_alone() -> Iterator[None]:
    """
    Dagster takes over Ctrl-C and SIGTERM during a run. The worker needs its own: when it is restarted, it
    finishes the refresh first and then stops. With Dagster's, the refresh dies and the worker doesn't stop.
    """
    dagsters = interrupts._replace_interrupt_signal
    interrupts._replace_interrupt_signal = lambda new_signal_handler: None
    try:
        yield
    finally:
        interrupts._replace_interrupt_signal = dagsters


def run_in_dagster(runner: BatchRunner) -> str:
    """
    Do the opened runner's work as a Dagster run; returns its summary or raises its error, as run_steps() does.
    If Dagster can't start one, the work is done without it.
    """
    session = Session(runner)
    trouble: Exception | None = None
    try:
        with _signals_left_alone(), dg.DagsterInstance.get() as instance:
            _tidy(instance)
            _job(dg.ResourceDefinition.hardcoded_resource(session)).execute_in_process(
                instance=instance,
                raise_on_error=False,
                tags={"trigger": runner.trigger},
                # Dagster keeps every event; the command's own output need not show them.
                run_config={"loggers": {"console": {"config": {"log_level": "CRITICAL"}}}},
            )
    except Exception as exc:
        trouble = exc
    if session.error is not None:
        raise session.error
    if trouble is not None:
        logger.error("Trouble with Dagster", exc_info=trouble)
    if session.summary:
        return session.summary
    if session.begun:
        raise CommandError(f"The run stopped halfway: {trouble or 'Dagster ended it'}")
    notify.notify(f"Football pipeline: running without Dagster, which could not start: {trouble}")
    return runner.run_steps()


def _tidy(instance: dg.DagsterInstance, but: str | None = None) -> None:
    """Forget the runs of long ago, and end the dead ones: whoever holds the lock is the only run there is, so any
    other still marked as running was killed."""
    try:
        for run in instance.get_runs(dg.RunsFilter(created_before=datetime.now(UTC) - KEEP_RUNS), limit=50):
            instance.delete_run(run.run_id)
        for run in instance.get_runs(dg.RunsFilter(job_name=JOB, statuses=UNFINISHED)):
            if run.run_id != but:
                instance.report_run_failed(run, "This run was cut off: a newer one has the pipeline's lock.")
    except Exception:
        logger.exception("Could not tidy Dagster's history")
