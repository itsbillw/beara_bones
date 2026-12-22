"""Build the marts directly, then under Dagster as it would run in production, and compare. Run by run.sh."""

import contextlib
import json
import os
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from collections.abc import Iterator
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA, BIN = ROOT / "trial-data", Path(sys.executable).parent
UI, CODE = "13070", "14070"
SETTLE = 40
HOME = DATA / "dagster-home"
started: list[subprocess.Popen] = []


def memory(root_pids: list[int]) -> float:
    """MB used by these processes and all they started, with shared memory counted once."""
    children: dict[int, list[int]] = {}
    for stat in Path("/proc").glob("[0-9]*/stat"):
        try:
            children.setdefault(int(stat.read_text().rsplit(")", 1)[1].split()[1]), []).append(int(stat.parent.name))
        except OSError:
            pass
    total, todo = 0, list(root_pids)
    while todo:
        pid = todo.pop()
        todo += children.get(pid, [])
        try:
            rollup = Path(f"/proc/{pid}/smaps_rollup").read_text()
            total += next(int(line.split()[1]) for line in rollup.splitlines() if line.startswith("Pss:"))
        except OSError, StopIteration:
            pass
    return total / 1024


class Peak(threading.Thread):
    def __init__(self, pids: list[int]) -> None:
        super().__init__(daemon=True)
        self.pids, self.most, self.over = pids, 0.0, threading.Event()

    def run(self) -> None:
        while not self.over.wait(0.5):
            self.most = max(self.most, memory(self.pids))


@contextlib.contextmanager
def quiet(log: Path) -> Iterator[None]:
    """Send what is printed to a file: dbt prints a line for each of its 88 steps."""
    sys.stdout.flush()
    screen = os.dup(1)
    with log.open("w") as file:
        os.dup2(file.fileno(), 1)
        try:
            yield
        finally:
            sys.stdout.flush()
            os.dup2(screen, 1)
            os.close(screen)


def cpu_seconds(pid: int) -> float:
    fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    return (int(fields[11]) + int(fields[12])) / os.sysconf("SC_CLK_TCK")


def start(name: str, *args: str) -> subprocess.Popen:
    log = (DATA / f"{name}.log").open("w")
    process = subprocess.Popen([*args], cwd=ROOT, stdout=log, stderr=log, start_new_session=True)
    started.append(process)
    return process


def ask(query: str) -> dict:
    request = urllib.request.Request(
        f"http://127.0.0.1:{UI}/graphql", json.dumps({"query": query}).encode(), {"Content-Type": "application/json"}
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(request, timeout=20) as response:
        return json.load(response)["data"]


def wait_for_port(port: int, seconds: int = 240) -> None:
    began = time.monotonic()
    while time.monotonic() - began < seconds:
        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1", port)) == 0:
                return
        time.sleep(1)
    raise RuntimeError(f"nothing answered on port {port}")


def wait_for_ui(seconds: int = 240) -> None:
    began = time.monotonic()
    while time.monotonic() - began < seconds:
        if any(process.poll() is not None for process in started):
            raise RuntimeError("one of Dagster's services stopped")
        try:
            answer = ask("{repositoriesOrError{__typename ... on RepositoryConnection{nodes{name}}}}")
            if answer["repositoriesOrError"].get("nodes"):
                return
        except OSError, ValueError, KeyError, TypeError:
            pass
        time.sleep(1)
    raise RuntimeError("Dagster's page never answered")


def main() -> None:
    from football.gates import CURRENT_SELECT, run_dbt

    HOME.mkdir(parents=True, exist_ok=True)
    (HOME / "dagster.yaml").write_text("telemetry:\n  enabled: false\n")
    (DATA / "workspace.yaml").write_text(f"load_from:\n  - grpc_server:\n      host: 127.0.0.1\n      port: {CODE}\n")
    os.environ |= {"DAGSTER_HOME": str(HOME), "PYTHONPATH": str(ROOT)}

    info = dict(line.split(":", 1) for line in Path("/proc/meminfo").read_text().splitlines())
    total, free = (int(info[key].split()[0]) // 1024 for key in ("MemTotal", "MemAvailable"))
    print(f"    this machine: {total} MB of memory, {free} MB available, {os.cpu_count()} cores", flush=True)

    print("3/4 Building the marts as the pipeline does today", flush=True)
    peak = Peak([os.getpid()])
    peak.start()
    began = time.monotonic()
    with quiet(DATA / "direct.log"):
        failures = run_dbt(DATA / "direct/football.duckdb", None, select=CURRENT_SELECT)
    direct = time.monotonic() - began
    peak.over.set()
    if failures:
        raise RuntimeError(f"the direct build failed: {failures[:3]}")

    print("4/4 The same under Dagster (its page, its scheduler and our code, as three services)", flush=True)
    os.environ["FOOTBALL_DUCKDB_PATH"] = str(DATA / "dagster/football.duckdb")
    subprocess.run(
        [str(BIN / "dbt"), "parse", "--quiet", "--project-dir", str(ROOT / "data_modelling"),
         "--profiles-dir", str(ROOT / "data_modelling"),
         "--target-path", str(ROOT / "data_modelling/target")],
        cwd=ROOT, check=True,
    )  # fmt: skip
    dagster = str(BIN / "dagster")
    # First its own database, then our code: the page doesn't look again for code that wasn't there yet.
    subprocess.run([dagster, "instance", "migrate"], cwd=ROOT, check=True, capture_output=True)
    booted = time.monotonic()
    code = start(
        "code", dagster, "code-server", "start", "-h", "127.0.0.1", "-p", CODE, "-f", "dagster_trial/definitions.py"
    )
    wait_for_port(int(CODE))
    page = start(
        "page", str(BIN / "dagster-webserver"), "-h", "127.0.0.1", "-p", UI, "-w", str(DATA / "workspace.yaml")
    )
    daemon = start("daemon", str(BIN / "dagster-daemon"), "run", "-w", str(DATA / "workspace.yaml"))
    wait_for_ui()
    ready = time.monotonic() - booted
    time.sleep(SETTLE)
    each = {name: memory([p.pid]) for name, p in (("page", page), ("scheduler", daemon), ("our code", code))}
    before = sum(cpu_seconds(p.pid) for p in started)
    time.sleep(20)
    idle_cpu = (sum(cpu_seconds(p.pid) for p in started) - before) / 20 * 100

    busy = Peak([p.pid for p in started])
    busy.start()
    began = time.monotonic()
    launched = subprocess.run(
        [dagster, "job", "launch", "-w", str(DATA / "workspace.yaml"), "-j", "refresh"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    if launched.returncode:
        raise RuntimeError(f"could not start the run: {launched.stderr[-800:]}")
    status = ""
    while status not in ("SUCCESS", "FAILURE", "CANCELED"):
        if time.monotonic() - began > 1200:
            raise RuntimeError(f"the run is still {status or 'not started'} after 20 minutes")
        time.sleep(1)
        runs = ask("{runsOrError(limit:1){... on Runs{results{status startTime endTime stats{... on RunStatsSnapshot"
                   "{materializations stepsFailed}}}}}}")["runsOrError"]["results"]  # fmt: skip
        status = runs[0]["status"] if runs else ""
    asked = time.monotonic() - began
    busy.over.set()
    ran = runs[0]["endTime"] - runs[0]["startTime"]

    if hold := os.environ.get("TRIAL_HOLD"):  # keep it up for a while, to look at its page
        time.sleep(int(hold))
    print(
        f"""
=== Result ===
run under Dagster:   {status}, {runs[0]["stats"]["materializations"]} tables built
memory while idle:   {sum(each.values()):.0f} MB ({", ".join(f"{name} {mb:.0f}" for name, mb in each.items())})
memory at its peak:  {busy.most:.0f} MB, against {peak.most:.0f} MB for the build today
processor idle:      {idle_cpu:.1f}% of one core
time for the build:  {ran:.0f} s, against {direct:.0f} s today ({asked:.0f} s from asking for it)
time to start:       {ready:.0f} s
memory available:    {free} MB before the trial""",
        flush=True,
    )


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))
    try:
        main()
    except (Exception, KeyboardInterrupt) as exc:
        print(f"\nThe trial failed: {type(exc).__name__}: {exc}")
        for log in sorted(DATA.glob("*.log")):
            print(f"--- {log.name}\n{log.read_text()[-1500:]}")
        sys.exit(1)
    finally:
        for process in started:
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        time.sleep(3)
        for process in started:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
