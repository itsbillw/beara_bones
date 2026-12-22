"""
scripts/dagster.sh, cut off at every step: something must always be left to run the nightly refresh.

The script runs for real, in a folder of its own, with stand-ins for sudo, systemctl and the project's Python.
They keep the state of the timer and of Dagster in files, and one of them fails, or sends a signal, on cue.
"""

import os
import socket
import subprocess  # nosec B404
from dataclasses import dataclass
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent

# Counts the calls. At number FAULT_AT (or from it on, with FAULT_ON=1) it does what FAULT says.
CUE = """#!/bin/bash
echo "$(basename "$0") $*" >>"$PI/calls"
n=$(wc -l <"$PI/calls")
if [ "$n" = "$FAULT_AT" ] || { [ -n "$FAULT_ON" ] && [ "$n" -ge "$FAULT_AT" ]; }; then
  case "$FAULT" in
    fail) case "$(basename "$0")" in systemctl) ;; *) exit 1 ;; esac ;;
    sudo) case "$(basename "$0")" in sudo) exit 1 ;; esac ;;
    *) kill -s "$FAULT" "$SCRIPT_PID" ;;
  esac
fi
"""
SUDO = """
while [ "${1#-}" != "$1" ]; do shift; done
case "${1:-}" in
  systemctl) shift; COUNTED=1 exec "$PI/bin/systemctl" "$@" ;;
  *) exit 0 ;;
esac
"""
SYSTEMCTL = """
verb=$1; shift
now= ; unit=
for word in "$@"; do case "$word" in --now) now=1 ;; -*) ;; *) unit="${unit:-$word}" ;; esac; done
case "$verb" in
  cat) [ "$unit" != beara-refresh.timer ] || [ ! -e "$PI/no-timer" ] ;;
  is-active)
    if [ -e "$PI/on/$unit" ]; then state=active; else state=inactive; fi
    case "$*" in *--quiet*) ;; *) echo $state ;; esac
    [ $state = active ] ;;
  enable) [ -z "$now" ] || touch "$PI/on/$unit" ;;
  disable) [ -z "$now" ] || rm -f "$PI/on/$unit" ;;
  start | restart) touch "$PI/on/$unit" ;;
  stop) for one in "$unit"; do rm -f "$PI/on/$one"; done ;;
esac
"""


@dataclass
class Pi:
    root: Path

    @property
    def timer(self) -> bool:
        return (self.root / "on" / "beara-refresh.timer").exists()

    @property
    def dagster(self) -> bool:
        return (self.root / "on" / "beara-dagster.target").exists()

    @property
    def recording(self) -> bool:
        return "DAGSTER_HOME=" in (self.root / ".env").read_text()

    def switch(self, to: str, fault: str = "", at: int = 0, *, on: bool = False) -> subprocess.CompletedProcess[str]:
        (self.root / "calls").write_text("")
        env = {
            "PATH": f"{self.root / 'bin'}{os.pathsep}{os.environ['PATH']}",
            "PI": str(self.root),
            "FAULT": fault,
            "FAULT_AT": str(at),
            "FAULT_ON": "1" if on else "",
        }
        command = ["bash", "-c", f"export SCRIPT_PID=$$; exec bash scripts/dagster.sh {to}"]
        return subprocess.run(  # nosec B603
            command, cwd=self.root, env=env, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL
        )

    def calls(self) -> int:
        return len((self.root / "calls").read_text().splitlines())

    def as_before(self, *, dagster: bool) -> None:
        on = self.root / "on"
        for unit, active in (("beara-refresh.timer", not dagster), ("beara-dagster.target", dagster)):
            if active:
                (on / unit).touch()
            else:
                (on / unit).unlink(missing_ok=True)
        home = f"DAGSTER_HOME={self.root}/data/dagster\n" if dagster else ""
        (self.root / ".env").write_text("DB_NAME=beara\n" + home)


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port: int = sock.getsockname()[1]
    return port


@pytest.fixture
def pi(tmp_path):
    for folder in ("bin", "on", "scripts", "beara_bones", "deploy", ".venv/bin"):
        (tmp_path / folder).mkdir(parents=True)
    script = (REPO / "scripts" / "dagster.sh").read_text()
    assert "for port in 3070 3071;" in script
    script = script.replace("for port in 3070 3071;", f"for port in {_free_port()} {_free_port()};")
    (tmp_path / "scripts" / "dagster.sh").write_text(script)
    (tmp_path / "deploy" / "dagster").symlink_to(REPO / "deploy" / "dagster")
    # A systemctl that sudo runs has been counted already.
    systemctl = CUE.replace("#!/bin/bash\n", '#!/bin/bash\nif [ -z "$COUNTED" ]; then\n') + "fi\n" + SYSTEMCTL
    stand_ins = {
        "bin/sudo": CUE + SUDO,
        "bin/systemctl": systemctl,
        "bin/hostname": "#!/bin/bash\necho 192.168.1.5\n",
        "bin/id": "#!/bin/bash\necho bill\n",
        ".venv/bin/python": CUE,
        ".venv/bin/dagster": CUE,
    }
    for name, text in stand_ins.items():
        (tmp_path / name).write_text(text)
        (tmp_path / name).chmod(0o755)
    (tmp_path / "on" / "beara-worker").touch()
    made = Pi(tmp_path)
    made.as_before(dagster=False)
    return made


def test_on_and_off_again(pi):
    done = pi.switch("on")
    assert done.returncode == 0, done.stderr
    assert (pi.timer, pi.dagster, pi.recording) == (False, True, True)
    assert "http://192.168.1.5:3070" in done.stdout
    done = pi.switch("off")
    assert done.returncode == 0, done.stderr
    assert (pi.timer, pi.dagster, pi.recording) == (True, False, False)
    assert (pi.root / ".env").read_text().strip() == "DB_NAME=beara"


def test_on_twice_is_on(pi):
    pi.switch("on")
    assert pi.switch("on").returncode == 0
    assert (pi.timer, pi.dagster) == (False, True)
    assert (pi.root / ".env").read_text().count("DAGSTER_HOME=") == 1


@pytest.mark.parametrize("again", [False, True], ids=["first time", "already on"])
@pytest.mark.parametrize("fault", ["fail", "INT", "HUP", "TERM"])
def test_an_on_that_is_cut_off_anywhere_leaves_exactly_one_running(pi, fault, again):
    pi.as_before(dagster=again)
    assert pi.switch("on").returncode == 0
    steps = pi.calls()
    assert steps > 20
    for at in range(1, steps + 1):
        pi.as_before(dagster=again)
        done = pi.switch("on", fault, at)
        assert pi.timer != pi.dagster, (at, done.stdout)
        assert pi.recording == pi.dagster, (at, done.stdout)
        if done.returncode == 0:
            assert pi.dagster, at
        elif pi.dagster:
            assert again, (at, done.stdout)  # it stopped before it had changed anything


@pytest.mark.parametrize("fault", ["fail", "INT", "HUP", "TERM"])
def test_an_off_that_is_cut_off_anywhere_leaves_one_running(pi, fault):
    pi.as_before(dagster=True)
    pi.switch("off")
    for at in range(1, pi.calls() + 1):
        pi.as_before(dagster=True)
        done = pi.switch("off", fault, at)
        assert pi.timer or pi.dagster, (at, done.stdout)
        if done.returncode == 0:
            assert pi.timer, at


@pytest.mark.parametrize("fault", ["INT", "HUP"])
def test_a_second_interruption_does_not_stop_the_undoing(pi, fault):
    pi.switch("on")
    for at in range(1, pi.calls() + 1):
        pi.as_before(dagster=False)
        done = pi.switch("on", fault, at, on=True)
        assert pi.timer != pi.dagster, (at, done.stdout)


@pytest.mark.parametrize("to", ["on", "off"])
def test_sudo_refused_from_any_step_on_never_leaves_nothing(pi, to):
    pi.as_before(dagster=to == "off")
    pi.switch(to)
    for at in range(1, pi.calls() + 1):
        pi.as_before(dagster=to == "off")
        done = pi.switch(to, "sudo", at, on=True)
        assert pi.timer or pi.dagster, (at, done.stdout)
        if pi.timer and pi.dagster:  # Dagster's schedule stands aside for the timer, and the owner is told
            assert done.returncode, at
            assert "bash scripts/dagster.sh off" in done.stdout + done.stderr, at


def test_off_without_a_timer_says_that_nothing_is_left(pi):
    pi.as_before(dagster=True)
    (pi.root / "no-timer").touch()
    done = pi.switch("off")
    assert "nothing runs the nightly refresh" in done.stdout
    assert not pi.dagster
