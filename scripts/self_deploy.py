"""
Deploy the newest commit on GitHub's main, once all its checks have passed (ADR-0023).

    .venv/bin/python scripts/self_deploy.py        # a systemd timer runs it: docs/deployment.md

Each run looks once. With a new commit whose checks passed, it moves the checkout to it, runs
`make deploy` and asks /healthz whether the new version is answering. If not, and the database hasn't
changed, it goes back to the commit before. It sends a Telegram message, once, for anything a person
should know. A `.deploy-hold` file in the repo root stops it.

Everything it needs is imported before the checkout moves: from then on, the files on disk belong to
another version. It isn't a management command for the same reason, and so that a commit that can't
even load its settings can still be undone.
"""

import json
import logging
import os
import re
import shutil
import subprocess  # nosec B404
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import psycopg
import requests
from dotenv import load_dotenv

from football.heartbeat import push
from football.locking import PipelineLock
from football.notify import notify

logger = logging.getLogger("self_deploy")

CI = ".github/workflows/ci.yml"
GUIDE = "docs/deployment.md#when-the-site-is-down"
# Names no file: Telegram can turn `deployment.md` into a link to a stranger's site.
NO_LINK = 'the section "When the site is down" of the deployment guide'
PASSED = {"success", "skipped", "neutral"}
HEALTH_SECONDS = 120  # how long the site may take to start
SETTLES = 20  # seconds to give the worker and Dagster to fall over in
FETCH_SECONDS = 120
MIN_FREE_BYTES = 10**9
MISSES_TOLD = 8  # looks in a row that got no answer: two hours
MAX_CUTS = 3

DAGSTER = "beara-dagster.target"
# Without these two there is no nightly refresh. Its page is only for looking at, so that may be down.
DAGSTER_ESSENTIAL = ["beara-dagster-code", "beara-dagster-daemon"]

# What git, GitHub, the database and the disk raise when they can't be reached or refuse.
TROUBLE = (requests.RequestException, psycopg.Error, subprocess.SubprocessError, OSError)


class Refused(RuntimeError):
    """It won't deploy until a person has done something; the message says what."""


class Deployer:
    def __init__(self, root: Path) -> None:
        self.root = root
        self._state_file = root / ".self-deploy.json"
        # What must outlive this process:
        #   started  the deploy under way: its commit, the one before, the migrations before it, whether the
        #            worker and Dagster were up, the commit `make deploy` last finished for (made), what went wrong
        #            (fault), and how often it was cut off (cuts)
        #   failed   the commit that failed, which is not tried again
        #   broken   the commit it left in place knowing that it doesn't work
        #   told     the last thing said about not deploying, so that it is said once
        #   outbox   messages not sent yet
        #   misses   looks in a row that got no answer
        self._state: dict[str, Any] = {}

    def run(self) -> int:
        """Look once, and deploy if there is something to deploy. Returns the exit code."""
        try:
            self._load()
            self._save()
        except OSError as exc:
            # Without its notes it could try a bad commit again and again. It can't note this either, so
            # it says it each time.
            logger.error("Can't use %s: %s", self._state_file, exc)
            notify(f"beara_bones: self-deploys have stopped: can't use {self._state_file.name}: {exc}")
            return 1
        self._send_waiting()
        if (self.root / ".deploy-hold").exists():
            logger.info("On hold: remove .deploy-hold to deploy again")
            push("up", "on hold", url_env="DEPLOY_PUSH_URL")
            return 0
        try:
            code = self._work()
        except Refused as exc:
            self._tell_once(str(exc))
            code = 1
        except TROUBLE as exc:
            logger.error("Could not look for a new version: %s", exc)
            misses = self._state.get("misses", 0) + 1
            if misses == MISSES_TOLD:
                text = f"I've looked for a new version {MISSES_TOLD} times in a row and couldn't: {exc}"
                self._tell(text, misses=misses)
            else:
                self._remember(misses=misses)
            return 1
        self._remember(misses=0)
        if code == 0:
            self._remember(told=None)  # nothing is wrong now, so the same trouble later is news
            push("up", "looked for a new version", url_env="DEPLOY_PUSH_URL")
        return code

    def _work(self) -> int:
        if self._state.get("started"):
            code: int | None = self._with_lock(self._finish_interrupted)
            if code is not None:
                return code
        return self._look()

    def _with_lock(self, work: Any, *args: Any) -> Any:
        """Run `work` with the pipeline's lock, or not at all (0) while a pipeline run has it.

        Deploying restarts the worker and Dagster, which would kill the run, and no run should start halfway through.
        """
        lock = PipelineLock()
        if not lock.acquire():
            logger.info("A pipeline run is under way: waiting for the next look")
            return 0
        try:
            return work(*args)
        finally:
            lock.release()

    # --- Deciding ---

    def _look(self) -> int:
        self._git("fetch", "--quiet", "origin", "main", timeout=FETCH_SECONDS)
        target, current = self._git("rev-parse", "FETCH_HEAD"), self._git("rev-parse", "HEAD")
        new = target not in (current, self._state.get("failed"))
        if new:
            self._refuse_unless_expected(target)
        broken = current == self._state.get("broken")
        if broken and self._healthy(current):
            self._remember(broken=None)
            broken = False
        elif not broken:
            self._refuse_unless_running(current)
        nothing_new = 1 if broken else 0  # said already, so don't say it again; but it isn't well either
        if target == current:
            logger.info("%s is the newest", _short(current))
            return nothing_new
        if not new:
            logger.info("%s failed before: waiting for a newer commit", _short(target))
            return nothing_new
        if not self._checks_passed(target):
            logger.info("%s: its checks haven't finished", _short(target))
            return nothing_new
        code: int = self._with_lock(self._deploy, target, current)
        return code

    def _refuse_unless_expected(self, target: str) -> None:
        new = f"{_short(target)} is not deployed"
        branch = self._git("rev-parse", "--abbrev-ref", "HEAD")
        if branch != "main":
            raise Refused(f"{new}: the server's checkout is on the branch {branch}, not main.")
        if self._changed_files():
            raise Refused(f"{new}: the server's checkout has changed files. See `git status` there.")
        if self._git("merge-base", "HEAD", target) != self._git("rev-parse", "HEAD"):
            raise Refused(f"{new}: the server's checkout has commits that GitHub's main doesn't.")
        in_the_way = self._in_the_way(target)
        if in_the_way:
            raise Refused(f"{new}: it brings files that the server already has: {', '.join(in_the_way[:5])}.")
        if shutil.disk_usage(self.root).free < MIN_FREE_BYTES:
            raise Refused(f"{new}: the server's disk is nearly full.")
        if os.getenv("RELEASE_ID", "").strip():
            raise Refused(f"{new}: RELEASE_ID is set in .env, so I couldn't tell which version is running.")
        if not self._may_restart():
            raise Refused(f"{new}: sudo wants a password to restart the services. See docs/deployment.md.")

    def _in_the_way(self, target: str) -> list[str]:
        """Files here that git doesn't know and `target` would replace.

        Git refuses too, but not for an ignored file: that it overwrites without a word.
        """
        added = self._git("diff", "--name-only", "--no-renames", "--diff-filter=A", "-z", "HEAD", target)
        names = [name for name in added.split("\0") if name]
        # A file can also be in the way of a folder.
        folders = {str(folder) for name in names for folder in Path(name).parents}
        files = {name for name in folders if os.path.lexists(self.root / name) and not (self.root / name).is_dir()}
        if files:
            files -= set(self._git("ls-files", "-z").split("\0"))
        return sorted(files | {name for name in names if os.path.lexists(self.root / name)})

    def _refuse_unless_running(self, current: str) -> None:
        """The checkout must be what the site runs, or a good deploy would look like a failure."""
        if not self._wait_until_healthy(current):
            # The message has no address, and a wrong DEPLOY_HEALTH_URL is found by it.
            logger.error("No answer as %s from %s", _short(current), self._health_url())
            raise Refused(
                f"The site isn't answering as {_short(current)}, so I'm not releasing anything new.\n\n"
                "First open the football page. If it opens, or you're updating by hand, don't restart anything. "
                f"Follow the steps here: {self._guide()}\n\n"
                "If it doesn't open, sign in to the Pi and restart the site. This can take a minute and a half, with "
                "nothing on the screen:\n\n"
                f"sudo systemctl restart {_web_service()}\n\n"
                "If the football page then opens within two minutes, I'll release what is waiting at my next look, "
                "between 07:00 and 22:45 Spain time. If it doesn't, follow the steps at the link above."
            )

    def _checks_passed(self, commit: str) -> bool:
        """True once every check of this push has passed, False while one is to come; Refused if one failed."""
        runs = self._push_runs(commit)
        if not any(run["path"] == CI for run in runs) or any(run["status"] != "completed" for run in runs):
            return False
        failed = {
            run["name"]
            for run in runs
            if run["conclusion"] not in PASSED or (run["path"] == CI and run["conclusion"] != "success")
        }
        if failed:
            raise Refused(f"{_short(commit)} is not deployed: on GitHub, {', '.join(sorted(failed))} did not pass.")
        return True

    def _push_runs(self, commit: str) -> list[dict[str, Any]]:
        """The workflow runs of the push, not the daily ones, which land on main's newest commit too."""
        repository = self._repository()
        if repository is None:
            raise Refused(f"{_short(commit)} is not deployed: origin is not a repository on GitHub.")
        response = requests.get(
            f"https://api.github.com/repos/{repository}/actions/runs",
            params={"head_sha": commit, "event": "push", "branch": "main", "per_page": "100"},
            headers={"Accept": "application/vnd.github+json"},
            timeout=30,
        )
        response.raise_for_status()
        runs: list[dict[str, Any]] = response.json()["workflow_runs"]
        return runs

    def _repository(self) -> str | None:
        """`owner/name` from the address of `origin`, or None if that isn't on GitHub."""
        origin = self._git("remote", "get-url", "origin")
        match = re.search(r"github\.com[:/]([\w.-]+/[\w.-]+?)(?:\.git)?/?$", origin)
        return match[1] if match else None

    def _guide(self) -> str:
        """Where to read what to do when the site is down."""
        repository = self._repository()
        return f"https://github.com/{repository}/blob/main/{GUIDE}" if repository else NO_LINK

    # --- Deploying. From the first note to the last, trouble is a fault to deal with, not to raise ---

    def _deploy(self, target: str, current: str) -> int:
        started = {
            "commit": target,
            "previous": current,
            "migrations": self._migrations(),
            "worker": self._worker_wanted(),
            "dagster": self._dagster_wanted(),
        }
        self._save(started=started)
        try:
            self._move_to(target)
        except TROUBLE as exc:
            self._remember(started=None)
            raise Refused(f"{_short(target)} is not deployed: {exc}") from exc
        return self._finish_deploy()

    def _finish_deploy(self) -> int:
        started = self._state["started"]
        commit, previous = started["commit"], started["previous"]
        fault = self._attempt(commit)
        if fault is not None:
            self._recover(fault)
            return 1
        self._remember(started=None, failed=None, broken=None, told=None)
        self._log(f"Deployed {_short(commit)} (was {_short(previous)})")
        return 0

    def _attempt(self, commit: str) -> str | None:
        """Deploy what is checked out; None if it is now answering, or else what went wrong."""
        started = self._state["started"]
        if started.get("made") != commit:
            # After a power cut, git can say that it moved while files it wrote are still empty.
            if self._changed_files():
                return "the checkout has changed files"
            if not self._make(commit):
                return "`make deploy` failed"
            # /healthz alone can't show this: after a reboot, the site answers as whatever is checked out.
            started["made"] = commit
            self._remember(started=started)
        if not self._wait_until_healthy(commit):
            return "the site didn't come up"
        services = [_worker()] if started["worker"] else []
        if started.get("dagster"):
            services += DAGSTER_ESSENTIAL
        pids = {service: self._pid(service) for service in services}
        if services:
            time.sleep(SETTLES)
        for service, pid in pids.items():
            if pid in ("", "0") or self._pid(service) != pid:
                return f"{service} didn't stay up"
        return None

    def _make(self, commit: str) -> bool:
        logger.info("Running make deploy for %s", _short(commit))
        try:
            return subprocess.run(["make", "deploy"], cwd=self.root, check=False).returncode == 0  # nosec B603 B607
        except OSError as exc:
            logger.error("make deploy: %s", exc)
            return False

    def _recover(self, fault: str) -> None:
        """Go back to the commit before, unless the database has changed, and say what happened."""
        started = self._state["started"]
        commit, previous = started["commit"], started["previous"]
        started["fault"] = fault
        # Marked first: whatever happens from here, this commit is not tried again.
        self._remember(started=started, failed=commit)
        logger.error("Deploying %s failed: %s", _short(commit), fault)
        try:
            # Already on the commit before: it was cut off while going back, which had been decided.
            going_back = self._git("rev-parse", "HEAD") == previous
            changed = not going_back and self._migrations() != started["migrations"]
        except TROUBLE:
            changed = True  # can't tell, so don't risk old code on a new database
        if changed:
            broken: str | None = commit
            outcome = (
                f"Its migrations changed the database (or I couldn't check), so I left {_short(commit)} in place. "
                "It needs you."
            )
        else:
            broken, outcome = self._go_back(commit, previous)
        text = f"Deploying {_short(commit)} failed: {fault}. {outcome}"
        self._log(text)
        self._tell(text, started=None, broken=broken)

    def _go_back(self, commit: str, previous: str) -> tuple[str | None, str]:
        """The commit now in place if it doesn't work, and what to say."""
        failed = f"Going back to {_short(previous)} failed too"
        try:
            self._move_to(previous)
        except TROUBLE as exc:
            return commit, f"{failed}: {exc}. The site may be down. It needs you."
        fault = self._attempt(previous)
        if fault is not None:
            return previous, f"{failed}: {fault}. The site may be down. It needs you."
        return None, f"The site is back on {_short(previous)}."

    def _finish_interrupted(self) -> int | None:
        """Sort out a deploy that a reboot or a time limit cut off. None if there is nothing to sort out."""
        started, head = self._state["started"], self._git("rev-parse", "HEAD")
        commit = started["commit"]
        if head not in (commit, started["previous"]):  # a person has taken over
            self._remember(started=None)
            return None
        started["cuts"] = cuts = started.get("cuts", 0) + 1
        self._save(started=started)
        if self._state.get("failed") == commit:  # cut off while going back
            if cuts > MAX_CUTS:
                text = f"Deploying {_short(commit)} failed, and so did going back: I keep being cut off. It needs you."
                self._log(text)
                self._tell(text, started=None, broken=head)
            else:
                self._recover(started["fault"])
            return 1
        if head != commit:  # it hadn't begun
            self._remember(started=None)
            return None
        if cuts > 1 and started.get("made") != commit:
            self._recover("it was cut off twice")
            return 1
        return self._finish_deploy()

    def _move_to(self, commit: str) -> None:
        # --keep: unlike --hard, it refuses rather than lose a changed file.
        self._git("reset", "--quiet", "--keep", commit)

    # --- Asking ---

    def _migrations(self) -> list[str]:
        """The migrations the database has had, read without Django: its code may be the broken part."""
        settings = {
            "host": os.getenv("DB_HOST", "127.0.0.1"),
            "port": os.getenv("DB_PORT", "5432"),
            "dbname": os.getenv("DB_NAME", "beara"),
            "user": os.getenv("DB_USER", "beara"),
            "password": os.getenv("DB_PASSWORD", "beara"),
        }
        with psycopg.connect(psycopg.conninfo.make_conninfo(**settings), connect_timeout=10) as conn:
            rows = conn.execute("SELECT app || '.' || name FROM django_migrations ORDER BY 1").fetchall()
        return [row[0] for row in rows]

    def _systemctl(self, *args: str) -> str:
        command = ["systemctl", *args]
        return subprocess.run(command, capture_output=True, text=True, check=False).stdout.strip()  # nosec B603

    def _worker_wanted(self) -> bool:
        """Whether the worker should be running: anything but stopped or never set up, as in the Makefile."""
        return self._systemctl("is-active", _worker()) not in ("", "inactive", "unknown")

    def _dagster_wanted(self) -> bool:
        return self._systemctl("is-active", DAGSTER) not in ("", "inactive", "unknown")

    def _pid(self, service: str) -> str:
        """Changes with each restart, while systemd calls a service that keeps crashing active each time."""
        return self._systemctl("show", "--property=MainPID", "--value", service)

    def _may_restart(self) -> bool:
        """Whether sudo lets us restart the services without a password, as `make deploy` will need to.

        Read from the rules: `sudo -l <command>` also says yes to a command that needs a password.
        """
        listing = subprocess.run(["sudo", "-n", "-l"], capture_output=True, text=True, check=False)  # nosec B603 B607
        systemctl = shutil.which("systemctl")
        if listing.returncode != 0 or systemctl is None:
            return False
        services = [_web_service()]
        if self._worker_wanted():
            services.append(_worker())
        if self._dagster_wanted():
            services.append(DAGSTER)
        return all(_passwordless(listing.stdout, systemctl, ["restart", service]) for service in services)

    def _wait_until_healthy(self, commit: str) -> bool:
        deadline = time.monotonic() + HEALTH_SECONDS
        while not self._healthy(commit):
            if time.monotonic() >= deadline:
                return False
            time.sleep(2)
        return True

    def _health_url(self) -> str:
        return os.getenv("DEPLOY_HEALTH_URL", "").strip() or "http://127.0.0.1:8001/healthz"

    def _healthy(self, commit: str) -> bool:
        """Whether the site is answering, with its database, as this commit."""
        host = os.getenv("ALLOWED_HOSTS", "").split(",")[0].strip().lstrip("*.") or "localhost"
        # As NGINX would ask it: the production settings turn away other hosts, and redirect plain HTTP.
        headers = {"Host": host, "X-Forwarded-Proto": "https"}
        try:
            with requests.Session() as session:
                session.trust_env = False  # no proxy: this is our own machine
                response = session.get(self._health_url(), headers=headers, timeout=10, allow_redirects=False)
            answer = response.json()
        except requests.RequestException, ValueError:
            return False
        version = str(answer.get("version", "")) if isinstance(answer, dict) else ""
        return response.status_code == 200 and len(version) >= 7 and commit.startswith(version)

    def _changed_files(self) -> bool:
        return bool(self._git("status", "--porcelain", "--untracked-files=no"))

    def _git(self, *args: str, timeout: int = 60) -> str:
        env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
        result = subprocess.run(  # nosec B603 B607
            ["git", *args], cwd=self.root, env=env, capture_output=True, text=True, timeout=timeout, check=False
        )
        if result.returncode != 0:
            reason = " ".join(result.stderr.split())[:300]
            raise subprocess.SubprocessError(f"git {args[0]} failed: {reason}")
        return result.stdout.strip()

    # --- Remembering and telling ---

    def _load(self) -> None:
        try:
            state = json.loads(self._state_file.read_text())
        except FileNotFoundError, ValueError:
            state = {}
        self._state = state if isinstance(state, dict) else {}

    def _save(self, **changes: Any) -> None:
        """Note the changes so that they outlast a power cut."""
        self._state |= changes
        new = self._state_file.with_suffix(".tmp")
        with new.open("w") as file:
            json.dump(self._state, file, indent=2)
            file.flush()
            os.fsync(file.fileno())
        new.replace(self._state_file)

    def _remember(self, **changes: Any) -> None:
        """_save, for when going on matters more than the note."""
        self._state |= changes
        try:
            self._save(**changes)
        except OSError as exc:
            logger.error("Can't write %s: %s", self._state_file, exc)

    def _log(self, text: str) -> None:
        """One line per deploy in deploys.log, which outlasts the journal."""
        logger.info(text)
        try:
            with (self.root / "deploys.log").open("a") as log:
                log.write(f"{datetime.now(UTC).isoformat(timespec='seconds')} {text}\n")
        except OSError as exc:
            logger.error("Can't write deploys.log: %s", exc)

    def _tell(self, text: str, **changes: Any) -> None:
        """Send `text`, once. The changes are noted with it, so that a power cut can't come in between."""
        logger.error(text)
        self._remember(**changes, outbox=[*self._state.get("outbox", []), f"beara_bones: {text}"])
        self._send_waiting()

    def _send_waiting(self) -> None:
        """Send what is in the outbox; what can't be sent stays for the next look."""
        waiting = self._state.get("outbox", [])
        if waiting:
            self._remember(outbox=[text for text in waiting if not notify(text)])

    def _tell_once(self, text: str) -> None:
        if self._state.get("told") == text:
            logger.error(text)
            return
        self._tell(text, told=text)


def _passwordless(listing: str, program: str, args: list[str]) -> bool:
    """Whether the rules `sudo -l` lists let root run this without a password. The last match counts."""
    answer = False
    for line in listing.splitlines():
        rule = re.match(r"\s+\(([^):]*)[^)]*\)\s*(.*)", line)
        if not rule or not {"ALL", "root"} & {user.strip() for user in rule[1].split(",")}:
            continue
        free = False
        for entry in rule[2].split(", "):
            while tag := re.match(r"([A-Z_]+):\s*", entry):
                if tag[1] in ("NOPASSWD", "PASSWD"):
                    free = tag[1] == "NOPASSWD"
                entry = entry[tag.end() :]
            denied, command = entry.startswith("!"), entry.lstrip("!").split()
            same = bool(command) and os.path.realpath(command[0]) == os.path.realpath(program)
            if command == ["ALL"] or (same and command[1:] in ([], args)):
                answer = free and not denied
    return answer


def _may_restart_dagster(listing: str) -> bool:
    """For scripts/dagster.sh, which adds that rule."""
    return _passwordless(listing, shutil.which("systemctl") or "systemctl", ["restart", DAGSTER])


def _web_service() -> str:
    return os.getenv("SYSTEMCTL_SERVICE", "beara-web")


def _worker() -> str:
    return os.getenv("WORKER_SERVICE", "beara-worker")


def _short(commit: str) -> str:
    return commit[:7]


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    root = Path(__file__).resolve().parents[1]
    load_dotenv(root / ".env")
    return Deployer(root).run()


if __name__ == "__main__":
    if sys.argv[1:] == ["may-restart-dagster"]:
        sys.exit(not _may_restart_dagster(sys.stdin.read()))
    sys.exit(main())
