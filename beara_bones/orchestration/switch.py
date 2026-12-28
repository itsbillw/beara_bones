"""
For scripts/dagster.sh: is Dagster ready to take over the nightly refresh?

    python -m orchestration.switch clear      # before Dagster starts: forget what an earlier try left behind
    python -m orchestration.switch ready      # wait until the page, the scheduler and the schedule are all up
    python -m orchestration.switch refresh    # refresh once, started as the scheduler starts it, and wait

Each exits 0 for yes and 1 for no.
"""

import json
import subprocess  # nosec B404
import sys
import time
import urllib.request
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

PAGE = "http://127.0.0.1:3070/graphql"
ROOT = Path(__file__).resolve().parents[2]
READY_SECONDS = 300
REFRESH_SECONDS = 45 * 60
SPARE_MB = 1000  # what a refresh must leave for the site and the database
ENDED = ("SUCCESS", "FAILURE", "CANCELED")


class NotReady(Exception):
    """Why not."""


def _ask(query: str) -> dict[str, Any]:
    request = urllib.request.Request(PAGE, json.dumps({"query": query}).encode(), {"Content-Type": "application/json"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # no proxy: this is our own machine
    with opener.open(request, timeout=30) as response:
        data: dict[str, Any] = json.load(response)["data"]
    return data


def clear() -> None:
    """
    A run left waiting would start with Dagster, and so would one for a night when Dagster was off: it remembers
    when its schedule last ran. Either would be in the way of the one that `refresh` starts.
    """
    import dagster as dg

    unfinished = [status for status in dg.DagsterRunStatus if status.value not in ENDED]
    with dg.DagsterInstance.get() as instance:
        for run in instance.get_runs(dg.RunsFilter(statuses=unfinished)):
            instance.report_run_canceled(run, message="Left behind when Dagster was stopped.")
        for state in instance.all_instigator_state():
            instance.delete_instigator_state(state.instigator_origin_id, state.selector_id)


def ready() -> None:
    """Wait until everything the nightly refresh needs is running."""
    deadline = time.monotonic() + READY_SECONDS
    while (missing := _missing()) is not None:
        if time.monotonic() > deadline:
            raise NotReady(missing)
        time.sleep(2)
    print("    ready: the page answers and the scheduler has the nightly refresh")


def _missing() -> str | None:
    try:
        state = _ask(
            "{repositoriesOrError{... on RepositoryConnection{nodes{schedules{name scheduleState{status}}}}}"
            " instance{daemonHealth{allDaemonStatuses{daemonType required healthy}}}}"
        )
    except (OSError, ValueError, KeyError) as exc:
        return f"Dagster's page doesn't answer: {exc}"
    schedules = [s for node in state["repositoriesOrError"].get("nodes") or [] for s in node["schedules"]]
    if not schedules:
        return "Dagster can't load the pipeline's code"
    if any(schedule["scheduleState"]["status"] != "RUNNING" for schedule in schedules):
        return "the nightly schedule is off"
    unwell = [
        daemon["daemonType"].lower()
        for daemon in state["instance"]["daemonHealth"]["allDaemonStatuses"]
        if daemon["required"] and not daemon["healthy"]
    ]
    return f"not running: {', '.join(unwell)}" if unwell else None


def refresh() -> None:
    """One real refresh, in the service that will do the nightly ones."""
    before = lowest = _memory_available()
    run_id = _launch()
    deadline = time.monotonic() + REFRESH_SECONDS
    while True:
        lowest = min(lowest, _memory_available())
        run = _ask(f'{{runOrError(runId:"{run_id}"){{... on Run{{status startTime endTime}}}}}}')["runOrError"]
        if run["status"] in ENDED:
            break
        if time.monotonic() > deadline:
            raise NotReady(f"the refresh is still {run['status']} after {REFRESH_SECONDS // 60} minutes")
        time.sleep(1)
    if run["status"] != "SUCCESS":
        raise NotReady(f"the refresh ended as {run['status']}")
    print(f"    it worked, in {run['endTime'] - run['startTime']:.0f} s")
    print(f"    memory free: {before} MB before it, {lowest} MB at the lowest point")
    if lowest < SPARE_MB:
        raise NotReady(f"that leaves too little memory: it must be at least {SPARE_MB} MB")


def _launch() -> str:
    workspace = ROOT / "deploy" / "dagster" / "workspace.yaml"
    run_id = str(uuid.uuid4())
    dagster = str(Path(sys.executable).with_name("dagster"))
    command = [dagster, "job", "launch", "-w", str(workspace), "-j", "refresh", "--run-id", run_id]
    done = subprocess.run(command, capture_output=True, text=True, check=False)  # nosec B603
    if done.returncode:
        raise NotReady(f"the refresh could not start: {(done.stdout + done.stderr)[-1000:]}")
    return run_id


def _memory_available() -> int:
    """In MB: what programs could still use, page cache included."""
    lines = Path("/proc/meminfo").read_text().splitlines()
    return next(int(line.split()[1]) // 1024 for line in lines if line.startswith("MemAvailable:"))


COMMANDS: dict[str, Callable[[], None]] = {"clear": clear, "ready": ready, "refresh": refresh}


def main(args: list[str]) -> int:
    if len(args) != 1 or args[0] not in COMMANDS:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        COMMANDS[args[0]]()
    except KeyboardInterrupt:
        return 130
    except (NotReady, OSError) as exc:
        print(f"    no: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
