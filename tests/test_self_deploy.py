"""
Tests of the self-deploy script, on a real git repository and a real `make deploy` of its own.

The test Makefile's deploy "restarts the site" by writing the checked-out commit to `running`. Only
GitHub's answer, sudo, the web server and the migrations table are stand-ins.
"""

import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import psycopg
import pytest
import requests

from football.locking import PipelineLock, is_locked
from scripts import self_deploy

MAKEFILE = """deploy:
	@test ! -e breaks-install
	@if test -e migration; then cp migration ../migrated; fi
	@test ! -e breaks-after-migrate
	@git rev-parse HEAD >> ../deploys
	@if test -e unhealthy; then echo none > ../running; else git rev-parse HEAD > ../running; fi
"""


def git(where: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=where, check=True, capture_output=True, text=True).stdout.strip()


class Pi:
    """The server's checkout, the repository it pulls from, and what the outside world says."""

    def __init__(self, tmp: Path) -> None:
        self.tmp, self.root, self.dev = tmp, tmp / "pi", tmp / "dev"
        git(tmp, "init", "-q", "--bare", "-b", "main", "origin.git")
        git(tmp, "clone", "-q", "origin.git", "dev")
        for key, value in (("user.name", "Test"), ("user.email", "test@example.com"), ("commit.gpgsign", "false")):
            git(self.dev, "config", key, value)
        (self.dev / ".gitignore").write_text(".deploy-hold\n.self-deploy.json\ndeploys.log\n")
        (self.dev / "Makefile").write_text(MAKEFILE)
        self.first = self.merge("first")
        git(tmp, "clone", "-q", "origin.git", "pi")
        (tmp / "running").write_text(self.first)
        self.runs: list[dict] | None = None  # None: every check of every commit passed
        self.alerts: list[str] = []
        self.sudo = True
        self.worker = True
        self.dagster = False

    def merge(self, *files: str, remove: tuple[str, ...] = ()) -> str:
        """A new commit on GitHub's main, with these files in it."""
        for name in files:
            (self.dev / name).write_text(name)
        for name in remove:
            (self.dev / name).unlink()
        git(self.dev, "add", "-A")
        git(self.dev, "commit", "-q", "-m", " ".join(files) or "remove")
        git(self.dev, "push", "-q", "origin", "HEAD:main")
        return git(self.dev, "rev-parse", "HEAD")

    def check(self) -> int:
        """One tick of the timer."""
        return self_deploy.Deployer(self.root).run()

    @property
    def head(self) -> str:
        return git(self.root, "rev-parse", "HEAD")

    @property
    def running(self) -> str:
        return (self.tmp / "running").read_text().strip()

    @property
    def deploys(self) -> list[str]:
        log = self.tmp / "deploys"
        return log.read_text().split() if log.exists() else []

    def state(self) -> dict:
        path = self.root / ".self-deploy.json"
        return json.loads(path.read_text()) if path.exists() else {}


def _run(conclusion: str | None = "success", path: str = "ci.yml", name: str = "CI") -> dict:
    status = "completed" if conclusion else "in_progress"
    return {"name": name, "path": f".github/workflows/{path}", "status": status, "conclusion": conclusion}


def _down(code: str, service: str = "beara-web", guide: str = self_deploy.NO_LINK) -> str:
    return (
        f"beara_bones: The site isn't answering as {code[:7]}, so I'm not releasing anything new.\n\n"
        "First open the football page. If it opens, or you're updating by hand, don't restart anything. "
        f"Follow the steps here: {guide}\n\n"
        "If it doesn't open, sign in to the Pi and restart the site. This can take a minute and a half, with nothing "
        "on the screen:\n\n"
        f"sudo systemctl restart {service}\n\n"
        "If the football page then opens within two minutes, I'll release what is waiting at my next look, between "
        "07:00 and 22:45 Spain time. If it doesn't, follow the steps at the link above."
    )


@pytest.fixture
def pi(tmp_path, monkeypatch):
    pi = Pi(tmp_path)
    monkeypatch.setenv("PIPELINE_LOCK_FILE", str(tmp_path / "lock"))
    monkeypatch.setattr(self_deploy, "HEALTH_SECONDS", 0)
    monkeypatch.delenv("RELEASE_ID", raising=False)
    monkeypatch.setattr(self_deploy, "SETTLES", 0)
    monkeypatch.setattr(self_deploy, "notify", lambda text: pi.alerts.append(text) or True)
    monkeypatch.setattr(self_deploy, "push", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        self_deploy.Deployer, "_push_runs", lambda self, commit: [_run()] if pi.runs is None else pi.runs
    )
    monkeypatch.setattr(self_deploy.Deployer, "_may_restart", lambda self: pi.sudo)
    monkeypatch.setattr(self_deploy.Deployer, "_worker_wanted", lambda self: pi.worker)
    monkeypatch.setattr(self_deploy.Deployer, "_dagster_wanted", lambda self: pi.dagster)
    monkeypatch.setattr(self_deploy.Deployer, "_pid", lambda self, service: "42")
    monkeypatch.setattr(self_deploy.Deployer, "_healthy", lambda self, commit: pi.running == commit)

    def migrations(self):
        migrated = pi.tmp / "migrated"
        return ["home.0001"] + ([migrated.read_text()] if migrated.exists() else [])

    monkeypatch.setattr(self_deploy.Deployer, "_migrations", migrations)
    return pi


# --- When it deploys ---


def test_a_new_commit_whose_checks_passed_is_deployed(pi):
    new = pi.merge("feature")
    assert pi.check() == 0
    assert (pi.head, pi.running, pi.deploys) == (new, new, [new])
    assert git(pi.root, "status", "--porcelain") == ""
    assert pi.check() == 0
    assert pi.deploys == [new]  # and only once
    assert pi.alerts == []


def test_the_log_has_a_line_for_each_deploy(pi):
    good = pi.merge("feature")
    pi.check()
    bad = pi.merge("unhealthy")
    pi.check()
    pi.check()
    lines = [line.split(" ", 1) for line in (pi.root / "deploys.log").read_text().splitlines()]
    assert [text for _, text in lines] == [
        f"Deployed {good[:7]} (was {pi.first[:7]})",
        f"Deploying {bad[:7]} failed: the site didn't come up. The site is back on {good[:7]}.",
    ]
    assert all(datetime.fromisoformat(when).tzinfo for when, _ in lines)


def test_nothing_new_does_nothing(pi):
    assert pi.check() == 0
    assert (pi.head, pi.deploys, pi.alerts) == (pi.first, [], [])


def test_only_the_newest_commit_is_deployed(pi):
    pi.merge("one")
    new = pi.merge("two")
    pi.check()
    assert pi.deploys == [new]


@pytest.mark.parametrize(
    "runs",
    [
        [],
        [_run(None)],
        [_run(), _run(None, "codeql.yml")],
        [_run(path="codeql.yml")],  # CI itself hasn't been registered yet
    ],
    ids=["none yet", "running", "one still running", "no CI yet"],
)
def test_it_waits_for_the_checks_to_finish(pi, runs):
    pi.merge("feature")
    pi.runs = runs
    assert pi.check() == 0
    assert (pi.head, pi.deploys, pi.alerts) == (pi.first, [], [])
    pi.runs = [_run(), _run("skipped", "codeql.yml")]
    pi.check()
    assert len(pi.deploys) == 1


@pytest.mark.parametrize("conclusion", ["failure", "cancelled", "timed_out", "action_required", "startup_failure"])
def test_a_commit_whose_checks_failed_is_not_deployed(pi, conclusion):
    new = pi.merge("feature")
    pi.runs = [_run(), _run(conclusion, "codeql.yml", "CodeQL")]
    assert (pi.check(), pi.check()) == (1, 1)
    assert (pi.head, pi.deploys) == (pi.first, [])
    assert len(pi.alerts) == 1  # said once, not every quarter of an hour
    assert "CodeQL" in pi.alerts[0] and new[:7] in pi.alerts[0]

    pi.runs = None  # re-run on GitHub, and passed
    assert pi.check() == 0
    assert pi.deploys == [new]


def test_a_commit_whose_ci_was_skipped_is_not_deployed(pi):
    pi.merge("feature")
    pi.runs = [_run("skipped")]
    assert pi.check() == 1
    assert pi.deploys == [] and "CI" in pi.alerts[0]


def test_the_hold_file_stops_it(pi):
    new = pi.merge("feature")
    (pi.root / ".deploy-hold").touch()
    assert pi.check() == 0
    assert pi.deploys == []
    (pi.root / ".deploy-hold").unlink()
    pi.check()
    assert pi.deploys == [new]


def test_it_waits_for_a_pipeline_run_to_finish(pi):
    """Deploying restarts the worker, which would kill the run."""
    pi.merge("feature")
    with PipelineLock():
        assert pi.check() == 0
        assert (pi.head, pi.deploys) == (pi.first, [])
    pi.check()
    assert len(pi.deploys) == 1


def test_no_pipeline_run_can_start_while_it_deploys(pi, monkeypatch):
    pi.merge("feature")
    locked = []
    real = self_deploy.Deployer._make
    monkeypatch.setattr(self_deploy.Deployer, "_make", lambda *args: locked.append(is_locked()) or real(*args))
    pi.check()
    assert locked == [True]
    assert not is_locked()


# --- What it refuses ---


@pytest.mark.parametrize("new", [False, True])
def test_a_site_that_is_not_running_the_checkout_is_told_not_deployed_over(pi, new):
    """Pulled by hand and not deployed, or a wrong DEPLOY_HEALTH_URL, which would fail every deploy."""
    if new:
        pi.merge("feature")
    (pi.tmp / "running").write_text("something else")
    assert (pi.check(), pi.check()) == (1, 1)
    assert pi.deploys == []
    assert pi.alerts == [_down(pi.first)]
    _reboot(pi)
    assert pi.check() == 0


def test_the_message_about_a_site_that_is_down_names_its_service(pi, monkeypatch):
    monkeypatch.setenv("SYSTEMCTL_SERVICE", "my-site")
    (pi.tmp / "running").write_text("none")
    pi.check()
    assert pi.alerts == [_down(pi.first, service="my-site")]


LINK = "https://github.com/some/site/blob/main/docs/deployment.md#when-the-site-is-down"


@pytest.mark.parametrize(
    "origin",
    [
        "https://github.com/some/site.git",
        "git@github.com:some/site.git",
        "https://made-up-token@github.com/some/site.git",
    ],
)
def test_the_guide_is_linked_on_github(pi, origin):
    git(pi.root, "remote", "set-url", "origin", origin)
    assert self_deploy.Deployer(pi.root)._guide() == LINK


def test_the_message_has_the_link(pi, monkeypatch):
    monkeypatch.setattr(self_deploy.Deployer, "_repository", lambda self: "some/site")
    (pi.tmp / "running").write_text("none")
    pi.check()
    assert pi.alerts == [_down(pi.first, guide=LINK)]


def test_the_log_says_where_it_asked(pi, monkeypatch, caplog):
    """The message no longer has the address, and a wrong DEPLOY_HEALTH_URL is found by it."""
    monkeypatch.setenv("DEPLOY_HEALTH_URL", "http://127.0.0.1:9/healthz")
    (pi.tmp / "running").write_text("none")
    pi.check()
    assert "http://127.0.0.1:9/healthz" in caplog.text


def _edit(pi):
    (pi.root / "Makefile").write_text(MAKEFILE + "# mine\n")


def _other_branch(pi):
    git(pi.root, "switch", "-q", "-c", "mine")


def _own_commit(pi):
    git(pi.root, "-c", "user.name=T", "-c", "user.email=t@example.com", "commit", "-q", "--allow-empty", "-m", "mine")


def _no_sudo(pi):
    pi.sudo = False


@pytest.mark.parametrize(
    ("spoil", "says"),
    [(_edit, "changed files"), (_other_branch, "branch"), (_own_commit, "commits"), (_no_sudo, "sudo")],
)
def test_it_leaves_an_unexpected_checkout_alone_and_says_so_once(pi, spoil, says):
    pi.merge("feature")
    spoil(pi)
    head, makefile = pi.head, (pi.root / "Makefile").read_text()
    assert (pi.check(), pi.check()) == (1, 1)
    assert (pi.head, (pi.root / "Makefile").read_text(), pi.deploys) == (head, makefile, [])
    assert len(pi.alerts) == 1 and says in pi.alerts[0]


def test_a_fixed_version_name_is_refused(pi, monkeypatch):
    """With RELEASE_ID set, /healthz never names the commit, so every deploy would look like a failure."""
    pi.merge("feature")
    monkeypatch.setenv("RELEASE_ID", "v2")
    assert pi.check() == 1
    assert pi.deploys == [] and "RELEASE_ID" in pi.alerts[0]


def test_github_or_the_database_out_of_reach_changes_nothing(pi, monkeypatch):
    pi.merge("feature")

    def fail(error):
        def raises(*args):
            raise error

        return raises

    with monkeypatch.context() as patch:
        patch.setattr(self_deploy.Deployer, "_push_runs", fail(requests.ConnectionError("no route")))
        assert pi.check() == 1
    with monkeypatch.context() as patch:
        patch.setattr(self_deploy.Deployer, "_migrations", fail(psycopg.OperationalError("refused")))
        assert pi.check() == 1
    git(pi.root, "remote", "set-url", "origin", str(pi.tmp / "gone.git"))
    assert pi.check() == 1
    assert (pi.head, pi.deploys, pi.alerts, pi.state().get("started")) == (pi.first, [], [], None)


# --- When a deploy goes wrong ---


@pytest.mark.parametrize("fault", ["breaks-install", "unhealthy", "breaks-after-migrate"])
def test_a_failed_deploy_goes_back_and_is_not_tried_again(pi, fault):
    bad = pi.merge(fault)
    assert pi.check() == 1
    assert (pi.head, pi.running) == (pi.first, pi.first)
    assert len(pi.alerts) == 1
    assert bad[:7] in pi.alerts[0] and pi.first[:7] in pi.alerts[0]
    deploys = pi.deploys
    assert pi.check() == 0
    assert (pi.deploys, len(pi.alerts)) == (deploys, 1)

    fixed = pi.merge(remove=(fault,))
    assert pi.check() == 0
    assert (pi.head, pi.running) == (fixed, fixed)


@pytest.mark.parametrize("fault", ["breaks-after-migrate", "unhealthy"])
def test_a_failed_deploy_that_changed_the_database_is_left_for_a_person(pi, fault):
    bad = pi.merge("migration", fault)
    assert pi.check() == 1
    assert pi.head == bad
    assert pi.first not in pi.deploys
    assert len(pi.alerts) == 1 and "database" in pi.alerts[0]
    assert pi.check() == 1  # still broken, but said once
    assert len(pi.alerts) == 1


def test_it_never_goes_back_when_it_cannot_tell_if_the_database_changed(pi, monkeypatch):
    bad = pi.merge("unhealthy")
    answers = iter([["home.0001"]])

    def migrations(self):
        try:
            return next(answers)
        except StopIteration:
            raise psycopg.OperationalError("refused") from None

    monkeypatch.setattr(self_deploy.Deployer, "_migrations", migrations)
    assert pi.check() == 1
    assert pi.head == bad
    assert "database" in pi.alerts[0]


def test_going_back_that_fails_too_says_the_site_may_be_down(pi, monkeypatch):
    pi.merge("unhealthy")
    with monkeypatch.context() as patch:
        real = self_deploy.Deployer._make
        patch.setattr(self_deploy.Deployer, "_make", lambda self, c: False if c == pi.first else real(self, c))
        assert pi.check() == 1
    assert "may be down" in pi.alerts[0]
    assert pi.running == "none"
    assert pi.check() == 1
    assert len(pi.alerts) == 1

    fixed = pi.merge(remove=("unhealthy",))  # and the site being down doesn't hold up the fix
    assert pi.check() == 0
    assert pi.running == fixed


@pytest.mark.parametrize("pids", [("42", "43"), ("0", "0"), ("42", "0"), ("", "")])
def test_a_worker_that_does_not_stay_up_fails_the_deploy(pi, monkeypatch, pids):
    """systemd keeps restarting a worker that crashes, and calls it active each time: its pid tells."""
    pi.merge("feature")
    seen = iter([*pids, "50", "50"])  # the old version's worker stays up
    monkeypatch.setattr(self_deploy.Deployer, "_pid", lambda self, service: next(seen))
    assert pi.check() == 1
    assert (pi.running, len(pi.alerts)) == (pi.first, 1)
    assert "beara-worker didn't stay up" in pi.alerts[0]


@pytest.mark.parametrize("service", ["beara-dagster-code", "beara-dagster-daemon"])
def test_dagster_must_stay_up_too_or_there_is_no_nightly_refresh(pi, monkeypatch, service):
    pi.merge("feature")
    pi.dagster = True
    monkeypatch.setattr(
        self_deploy.Deployer,
        "_pid",
        lambda self, asked: "0" if asked == service and pi.running != pi.first else "42",
    )
    assert pi.check() == 1
    assert (pi.running, len(pi.alerts)) == (pi.first, 1)
    assert f"{service} didn't stay up" in pi.alerts[0]


def test_a_deploy_that_began_before_dagster_was_known_can_be_finished(pi, monkeypatch):
    """Its note was written by the version of this script before, which didn't mention Dagster."""
    new = pi.merge("feature")
    _cut_off(pi, monkeypatch, "_attempt")
    state = pi.state()
    del state["started"]["dagster"]
    (pi.root / ".self-deploy.json").write_text(json.dumps(state))
    assert pi.check() == 0
    assert pi.running == new


def test_a_server_without_a_worker_can_deploy(pi):
    new = pi.merge("feature")
    pi.worker = False
    assert pi.check() == 0
    assert pi.running == new


def test_a_commit_is_marked_failed_before_going_back(pi, monkeypatch):
    bad = pi.merge("unhealthy")
    _cut_off(pi, monkeypatch, "_move_to", commit=pi.first)
    assert pi.state()["failed"] == bad


# --- When it is cut off halfway: a reboot, or systemd's time limit ---


def _cut_off(pi, monkeypatch, when, *, after=False, commit=None):
    """Run once, dying as `when` is called, or just after it (for `commit`, if given)."""
    real = getattr(self_deploy.Deployer, when)

    def die(self, *args):
        if commit is None or commit in args:
            if after:
                real(self, *args)
            raise KeyboardInterrupt
        return real(self, *args)

    with monkeypatch.context() as patch:
        patch.setattr(self_deploy.Deployer, when, die)
        with pytest.raises(KeyboardInterrupt):
            pi.check()


def _reboot(pi):
    """The site starts from whatever is checked out, deployed or not."""
    (pi.tmp / "running").write_text(pi.head)


@pytest.mark.parametrize("reboot", [False, True])
@pytest.mark.parametrize(("when", "after"), [("_move_to", True), ("_make", False)])
def test_cut_off_during_a_deploy_finishes_it(pi, monkeypatch, when, after, reboot):
    """After a reboot the site answers as the new commit, though `make deploy` never finished."""
    new = pi.merge("migration")
    _cut_off(pi, monkeypatch, when, after=after)
    if reboot:
        _reboot(pi)
    assert pi.check() == 0
    assert (pi.head, pi.running, pi.deploys, pi.alerts) == (new, new, [new], [])
    assert (pi.tmp / "migrated").exists()
    assert f"Deployed {new[:7]}" in (pi.root / "deploys.log").read_text()


def test_cut_off_twice_goes_back(pi, monkeypatch):
    """A deploy that keeps hitting the time limit would do so for ever."""
    bad = pi.merge("feature")
    _cut_off(pi, monkeypatch, "_make")
    _cut_off(pi, monkeypatch, "_make")
    assert pi.check() == 1
    assert (pi.head, pi.running, len(pi.alerts)) == (pi.first, pi.first, 1)
    assert bad not in pi.deploys
    assert pi.check() == 0


def test_cut_off_after_the_restart_finds_it_worked(pi, monkeypatch):
    new = pi.merge("feature")
    _cut_off(pi, monkeypatch, "_make", after=True)
    pi.check()
    assert (pi.head, pi.running, pi.alerts) == (new, new, [])
    assert not pi.state().get("started")


def test_cut_off_while_the_site_starts_does_not_deploy_twice(pi, monkeypatch):
    new = pi.merge("feature")
    _cut_off(pi, monkeypatch, "_wait_until_healthy", commit=new)
    assert pi.check() == 0
    assert (pi.deploys, pi.alerts) == ([new], [])


def test_cut_off_before_anything_changed_starts_again(pi, monkeypatch):
    new = pi.merge("feature")
    _cut_off(pi, monkeypatch, "_move_to")
    assert pi.head == pi.first
    assert pi.check() == 0
    assert (pi.head, pi.alerts) == (new, [])


@pytest.mark.parametrize("when", ["_move_to", "_make"])
def test_cut_off_while_going_back_finishes_going_back(pi, monkeypatch, when):
    bad = pi.merge("unhealthy")
    _cut_off(pi, monkeypatch, "_recover", after=False)
    _cut_off(pi, monkeypatch, when, commit=pi.first)
    assert pi.state()["failed"] == bad
    assert pi.check() == 1
    assert (pi.head, pi.running, len(pi.alerts)) == (pi.first, pi.first, 1)
    assert pi.check() == 0


def test_cut_off_again_and_again_while_going_back_stops_and_says_so(pi, monkeypatch):
    pi.merge("unhealthy")
    for _ in range(5):
        with monkeypatch.context() as patch:

            def die(self, commit):
                raise KeyboardInterrupt

            patch.setattr(self_deploy.Deployer, "_make", die)
            try:
                pi.check()
            except KeyboardInterrupt:
                continue
    assert len(pi.alerts) == 1
    assert "needs you" in pi.alerts[0]
    assert not pi.state().get("started")


def test_cut_off_and_then_sorted_out_by_hand(pi, monkeypatch):
    pi.merge("feature")
    _cut_off(pi, monkeypatch, "_make")
    pi.merge("fix")
    git(pi.root, "pull", "-q")
    subprocess.run(["make", "deploy"], cwd=pi.root, check=True)
    assert pi.check() == 0
    assert pi.alerts == []


@pytest.mark.parametrize("ran_make", [True, False])
def test_a_fix_made_by_hand_while_going_back_was_cut_off_is_kept(pi, monkeypatch, ran_make):
    pi.merge("unhealthy")
    _cut_off(pi, monkeypatch, "_make", commit=pi.first)
    git(pi.root, "pull", "-q")
    (pi.root / "unhealthy").unlink()
    git(pi.root, "-c", "user.name=T", "-c", "user.email=t@example.com", "commit", "-q", "-a", "-m", "my fix")
    mine = pi.head
    if ran_make:
        subprocess.run(["make", "deploy"], cwd=pi.root, check=True)
    pi.check()
    pi.check()
    assert pi.head == mine
    assert pi.running == (mine if ran_make else "none")
    assert len(pi.alerts) == (0 if ran_make else 1)


def test_a_half_written_checkout_is_not_deployed(pi, monkeypatch):
    """After a power cut, git can say that it moved while files it wrote are still empty."""
    bad = pi.merge("feature")
    _cut_off(pi, monkeypatch, "_make")
    (pi.root / "feature").write_text("")
    assert pi.check() == 1
    assert bad not in pi.deploys
    assert len(pi.alerts) == 1 and "changed files" in pi.alerts[0]


def test_going_back_is_finished_without_asking_the_database_again(pi, monkeypatch):
    """After a power cut Postgres may not be up yet, but it was already decided."""
    pi.merge("unhealthy")
    _cut_off(pi, monkeypatch, "_make", commit=pi.first)

    def refused(self):
        raise psycopg.OperationalError("refused")

    monkeypatch.setattr(self_deploy.Deployer, "_migrations", refused)
    assert pi.check() == 1
    assert (pi.head, pi.running) == (pi.first, pi.first)
    assert len(pi.alerts) == 1 and "back on" in pi.alerts[0]


@pytest.mark.parametrize("save", range(1, 8))
@pytest.mark.parametrize("files", [("unhealthy",), ("migration", "unhealthy")])
def test_the_message_survives_a_cut_at_any_save(pi, monkeypatch, files, save):
    pi.merge(*files)
    real, saves = self_deploy.Deployer._save, []

    def die(self, **changes):
        real(self, **changes)
        saves.append(changes)
        if len(saves) == save:
            raise KeyboardInterrupt

    with monkeypatch.context() as patch:
        patch.setattr(self_deploy.Deployer, "_save", die)
        try:
            pi.check()
        except KeyboardInterrupt:
            pass
    for _ in range(3):
        pi.check()
    assert pi.alerts and "failed" in pi.alerts[-1]


# --- When the server itself is in trouble ---


def test_an_error_while_moving_changes_nothing_and_is_told_once(pi):
    pi.merge("feature")
    (pi.root / ".git" / "index.lock").touch()  # as a power cut leaves it
    assert (pi.check(), pi.check()) == (1, 1)
    assert (pi.head, pi.running, pi.deploys) == (pi.first, pi.first, [])
    assert len(pi.alerts) == 1 and "index.lock" in pi.alerts[0]
    (pi.root / ".git" / "index.lock").unlink()
    assert pi.check() == 0  # not held against the commit
    assert len(pi.deploys) == 1


def test_an_error_while_going_back_is_told(pi, monkeypatch):
    bad = pi.merge("unhealthy")
    real = self_deploy.Deployer._recover

    def locked(self, *args):
        (pi.root / ".git" / "index.lock").touch()
        real(self, *args)

    monkeypatch.setattr(self_deploy.Deployer, "_recover", locked)
    assert pi.check() == 1
    assert pi.head == bad
    assert len(pi.alerts) == 1 and "may be down" in pi.alerts[0] and "index.lock" in pi.alerts[0]
    assert pi.check() == 1
    assert len(pi.alerts) == 1


@pytest.mark.parametrize("ignored", [False, True])
def test_a_file_in_the_way_of_the_new_commit_is_kept(pi, ignored):
    """Git itself would overwrite an ignored one, such as .env."""
    name = "deploys.log" if ignored else "notes.txt"
    (pi.root / name).write_text("mine")
    (pi.dev / name).write_text("theirs")
    git(pi.dev, "add", "-f", name)
    pi.merge("feature")
    assert (pi.check(), pi.check()) == (1, 1)
    assert (pi.root / name).read_text() == "mine"
    assert pi.deploys == []
    assert len(pi.alerts) == 1 and name in pi.alerts[0]


def test_a_file_where_the_new_commit_has_a_folder_is_kept(pi):
    (pi.root / "deploys.log").write_text("mine")
    (pi.dev / "deploys.log").mkdir()
    (pi.dev / "deploys.log" / "x").write_text("theirs")
    git(pi.dev, "add", "-f", "deploys.log/x")
    pi.merge("feature")
    assert pi.check() == 1
    assert (pi.root / "deploys.log").read_text() == "mine"
    assert pi.deploys == [] and "deploys.log" in pi.alerts[0]


def test_a_tracked_file_may_become_a_folder(pi):
    pi.merge("thing")
    pi.check()
    (pi.dev / "thing").unlink()
    (pi.dev / "thing").mkdir()
    (pi.dev / "thing" / "x").write_text("x")
    new = pi.merge("feature")
    assert pi.check() == 0
    assert pi.running == new


def test_an_unrelated_untracked_file_is_no_obstacle(pi):
    (pi.root / "notes.txt").write_text("mine")
    pi.merge("feature")
    assert pi.check() == 0
    assert len(pi.deploys) == 1


def test_moving_never_loses_a_changed_file(pi):
    new = pi.merge("migration")
    deployer = self_deploy.Deployer(pi.root)
    git(pi.root, "fetch", "-q")
    git(pi.root, "merge", "-q", "--ff-only", new)
    (pi.root / "migration").write_text("mine")
    with pytest.raises(subprocess.SubprocessError):
        deployer._move_to(pi.first)
    assert (pi.root / "migration").read_text() == "mine"


def test_a_nearly_full_disk_stops_it_before_it_starts(pi, monkeypatch):
    pi.merge("feature")
    monkeypatch.setattr(self_deploy.shutil, "disk_usage", lambda path: SimpleNamespace(free=10**8))
    assert pi.check() == 1
    assert pi.deploys == [] and "disk" in pi.alerts[0]


def test_when_it_cannot_write_its_notes_it_does_nothing_but_say_so(pi, monkeypatch):
    pi.merge("feature")

    def full(self, **changes):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(self_deploy.Deployer, "_save", full)
    assert pi.check() == 1
    assert pi.deploys == [] and "No space left" in pi.alerts[0]


def test_a_disk_that_fills_during_a_deploy_does_not_stop_it_going_back(pi, monkeypatch):
    pi.merge("unhealthy")
    real, full = self_deploy.Deployer._save, []

    def save(self, **changes):
        if full:
            raise OSError(28, "No space left on device")
        if "started" in changes:
            full.append(True)
        real(self, **changes)

    monkeypatch.setattr(self_deploy.Deployer, "_save", save)
    assert pi.check() == 1
    assert (pi.head, pi.running, len(pi.alerts)) == (pi.first, pi.first, 1)


def test_a_message_that_cannot_be_sent_is_sent_later(pi, monkeypatch):
    pi.merge("unhealthy")
    with monkeypatch.context() as patch:
        patch.setattr(self_deploy, "notify", lambda text: False)
        pi.check()
        pi.check()
    assert pi.alerts == []
    pi.check()
    pi.check()
    assert len(pi.alerts) == 1 and "failed" in pi.alerts[0]


def test_two_hours_without_an_answer_are_told_once(pi, monkeypatch):
    git(pi.root, "remote", "set-url", "origin", str(pi.tmp / "gone.git"))
    codes = [pi.check() for _ in range(12)]
    assert set(codes) == {1}
    assert len(pi.alerts) == 1 and "8 times" in pi.alerts[0]


def test_a_look_that_got_through_starts_the_count_again(pi):
    gone, there = str(pi.tmp / "gone.git"), git(pi.root, "remote", "get-url", "origin")
    for url in [gone] * 5 + [there] + [gone] * 5:
        git(pi.root, "remote", "set-url", "origin", url)
        pi.check()
    assert pi.alerts == []


def test_the_same_trouble_a_second_time_is_told_again(pi):
    (pi.tmp / "running").write_text("none")
    pi.check()
    _reboot(pi)
    pi.check()
    (pi.tmp / "running").write_text("none")
    pi.merge("feature")
    pi.check()
    pi.check()
    assert len(pi.alerts) == 2


def test_notes_that_cannot_be_read_are_told(pi):
    pi.merge("feature")
    (pi.root / ".self-deploy.json").mkdir()
    assert pi.check() == 1
    assert pi.deploys == [] and ".self-deploy.json" in pi.alerts[0]


def test_a_message_still_goes_out_while_on_hold(pi, monkeypatch):
    pi.merge("unhealthy")
    with monkeypatch.context() as patch:
        patch.setattr(self_deploy, "notify", lambda text: False)
        pi.check()
    (pi.root / ".deploy-hold").touch()
    assert pi.check() == 0
    assert len(pi.alerts) == 1


def test_each_good_look_reports_to_kuma(pi, monkeypatch):
    """So that a dead timer or a broken .venv, which can say nothing, is noticed."""
    pushes = []
    monkeypatch.setattr(self_deploy, "push", lambda status, msg, url_env: pushes.append((status, url_env)))
    pi.check()
    pi.merge("unhealthy")
    pi.check()
    assert pushes == [("up", "DEPLOY_PUSH_URL")]


def test_a_site_known_to_be_broken_does_not_report_to_kuma_until_it_is_mended(pi, monkeypatch):
    pushes = []
    pi.merge("migration", "unhealthy")
    pi.check()
    monkeypatch.setattr(self_deploy, "push", lambda status, msg, url_env: pushes.append(status))
    assert pi.check() == 1
    assert pushes == []
    _reboot(pi)  # mended by hand
    assert pi.check() == 0
    assert pushes == ["up"]
    (pi.tmp / "running").write_text("none")  # and from now on, watched as before
    assert pi.check() == 1
    assert len(pi.alerts) == 2


# --- What it asks the outside world ---


def test_it_asks_github_for_the_pushs_runs_only(pi, monkeypatch):
    """The daily audit runs on main's newest commit too: its failing must not hold up the fix."""
    monkeypatch.undo()
    git(pi.root, "remote", "set-url", "origin", "git@github.com:someone/a.site.git")
    asked = []

    def get(url, **kwargs):
        asked.append((url, kwargs["params"]))
        return SimpleNamespace(raise_for_status=lambda: None, json=lambda: {"workflow_runs": [_run()]})

    monkeypatch.setattr(self_deploy.requests, "get", get)
    assert self_deploy.Deployer(pi.root)._push_runs("abc") == [_run()]
    url, params = asked[0]
    assert url == "https://api.github.com/repos/someone/a.site/actions/runs"
    assert (params["head_sha"], params["event"], params["branch"]) == ("abc", "push", "main")


@pytest.mark.parametrize(
    ("status", "body", "healthy"),
    [
        (200, {"status": "ok", "version": "a" * 12}, True),
        (200, {"status": "ok", "version": "b" * 12}, False),  # the old one is still up
        (503, {"status": "error", "version": "a" * 12}, False),
        (200, {"status": "ok", "version": ""}, False),
        (200, ["not ours"], False),
    ],
)
def test_healthy_means_this_commit_is_answering(pi, monkeypatch, status, body, healthy):
    monkeypatch.undo()
    monkeypatch.setenv("ALLOWED_HOSTS", ".example.com, www.example.com")
    monkeypatch.delenv("DEPLOY_HEALTH_URL", raising=False)
    asked = []

    def get(self, url, **kwargs):
        assert kwargs["timeout"] and kwargs["allow_redirects"] is False
        asked.append((url, kwargs["headers"], self.trust_env))
        return SimpleNamespace(status_code=status, json=lambda: body)

    monkeypatch.setattr(self_deploy.requests.Session, "get", get)
    assert self_deploy.Deployer(pi.root)._healthy("a" * 40) is healthy
    # As NGINX would ask, or the production settings answer with a redirect to HTTPS or a 400.
    assert asked == [("http://127.0.0.1:8001/healthz", {"Host": "example.com", "X-Forwarded-Proto": "https"}, False)]


def test_a_site_that_does_not_answer_is_not_healthy(pi, monkeypatch):
    monkeypatch.undo()
    monkeypatch.setenv("DEPLOY_HEALTH_URL", "http://127.0.0.1:1/healthz")
    assert self_deploy.Deployer(pi.root)._healthy("a" * 40) is False


def test_it_waits_for_the_site_to_start(pi, monkeypatch):
    answers = iter([False, False, True])
    monkeypatch.setattr(self_deploy, "HEALTH_SECONDS", 60)
    monkeypatch.setattr(self_deploy.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(self_deploy.Deployer, "_healthy", lambda self, commit: next(answers))
    assert self_deploy.Deployer(pi.root)._wait_until_healthy("a" * 40) is True


WEB, WORKER = "/usr/bin/systemctl restart beara-web", "/usr/bin/systemctl restart beara-worker"
DAGSTER = "/usr/bin/systemctl restart beara-dagster.target"


@pytest.mark.parametrize(
    ("rules", "allowed"),
    [
        (["(ALL : ALL) ALL", f"(root) NOPASSWD: {WEB}, {WORKER}", f"(root) NOPASSWD: {DAGSTER}"], True),
        (["(ALL : ALL) ALL", f"(root) NOPASSWD: {WEB}, {WORKER}"], False),
        (["(ALL) NOPASSWD: ALL"], True),
        (["(ALL : ALL) ALL", f"(root) NOPASSWD: {WEB}"], False),
        (["(ALL : ALL) ALL", "(root) NOPASSWD: /usr/bin/apt-get update"], False),
        ([f"(root) NOPASSWD: {WEB}, {DAGSTER}, PASSWD: {WORKER}"], False),
        ([f"(root) NOPASSWD: {WEB}, {WORKER}, {DAGSTER}", "(ALL : ALL) ALL"], False),  # the last match counts
        ([f"(www-data) NOPASSWD: {WEB}, {WORKER}, {DAGSTER}"], False),
        ([], False),
    ],
)
def test_sudo_must_need_no_password_for_any_of_the_services(pi, monkeypatch, rules, allowed):
    """`sudo -l <command>` says yes to a command that needs a password, so the rules are read instead."""
    monkeypatch.undo()
    listing = "Matching Defaults entries for deploy on pi:\n    env_reset\n\nUser deploy may run the following:\n"
    listing += "".join(f"    {rule}\n" for rule in rules)
    calls = []

    def run(argv, **kwargs):
        calls.append(argv)
        return SimpleNamespace(returncode=0, stdout=listing)

    monkeypatch.setattr(self_deploy.subprocess, "run", run)
    monkeypatch.setattr(self_deploy.shutil, "which", lambda name: f"/usr/bin/{name}")
    assert self_deploy.Deployer(pi.root)._may_restart() is allowed
    assert ["sudo", "-n", "-l"] in calls


@pytest.mark.parametrize(
    ("rules", "code"),
    [(f"    (ALL) ALL\n    (root) NOPASSWD: {DAGSTER}\n", 0), (f"    (root) NOPASSWD: {DAGSTER}\n    (ALL) ALL\n", 1)],
)
def test_the_switch_can_ask_whether_the_rule_for_dagster_works(tmp_path, rules, code):
    (tmp_path / "systemctl").symlink_to("/bin/true")
    rules = rules.replace("/usr/bin/systemctl", str(tmp_path / "systemctl"))
    env = os.environ | {"PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}"}
    command = [sys.executable, self_deploy.__file__, "may-restart-dagster"]
    assert subprocess.run(command, input=rules, text=True, env=env).returncode == code


def test_the_migrations_are_read_from_the_database(pi, monkeypatch, db):
    from django.db import connection

    monkeypatch.undo()
    settings = connection.settings_dict
    for name in ("HOST", "PORT", "NAME", "USER", "PASSWORD"):
        monkeypatch.setenv(f"DB_{name}", str(settings[name]))
    found = self_deploy.Deployer(pi.root)._migrations()
    assert "home.0001_initial" in found or "auth.0001_initial" in found
    with connection.cursor() as cursor:
        cursor.execute("SELECT count(*) FROM django_migrations")
        assert len(found) == cursor.fetchone()[0]


def test_it_reads_the_settings_file_and_looks_once(tmp_path, monkeypatch):
    (tmp_path / "scripts").mkdir()
    (tmp_path / ".env").write_text("DEPLOY_HEALTH_URL=http://127.0.0.1:9/healthz\n")
    seen = []
    monkeypatch.setenv("DEPLOY_HEALTH_URL", "")
    monkeypatch.delenv("DEPLOY_HEALTH_URL")
    monkeypatch.setattr(self_deploy, "__file__", str(tmp_path / "scripts" / "self_deploy.py"))
    monkeypatch.setattr(
        self_deploy.Deployer, "run", lambda self: seen.append((self.root, os.environ["DEPLOY_HEALTH_URL"])) or 3
    )
    assert self_deploy.main() == 3
    assert seen == [(tmp_path, "http://127.0.0.1:9/healthz")]


@pytest.mark.parametrize(
    ("state", "wanted"),
    [("active", True), ("failed", True), ("activating", True), ("inactive", False), ("unknown", False)],
)
def test_what_crashed_is_restarted_and_what_is_stopped_is_left(tmp_path, monkeypatch, state, wanted):
    """`make deploy` and the script must agree, or a deploy could fail on a sudo rule nobody checked."""
    for name, body in (("systemctl", f"echo {state}; test {state} = active"), ("sudo", 'echo "$@" >> "$CALLS"')):
        (tmp_path / name).write_text(f"#!/bin/sh\n{body}\n")
        (tmp_path / name).chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path), prepend=os.pathsep)
    monkeypatch.setenv("CALLS", str(tmp_path / "calls"))
    root = Path(self_deploy.__file__).resolve().parents[1]
    assert self_deploy.Deployer(root)._worker_wanted() is wanted
    assert self_deploy.Deployer(root)._dagster_wanted() is wanted
    subprocess.run(["make", "restart-services"], cwd=root, check=True, capture_output=True)
    calls = (tmp_path / "calls").read_text().splitlines()
    background = ["systemctl restart beara-worker", "systemctl restart beara-dagster.target"]
    assert calls == ["systemctl restart beara-web"] + background * wanted


# --- The guide for when the site is down (docs/deployment.md) ---

# In another folder it says so, and makes no pause there that nobody would heed.
PAUSE = "ls deploys.log && touch .deploy-hold"
RELEASE = "nohup sh -c 'make deploy && echo FINISHED || echo FAILED' > ~/deploy.log 2>&1 &"


def _part(number: int) -> str:
    """Part 0 is the beginning."""
    text = (Path(__file__).parents[1] / "docs/deployment.md").read_text()
    section = text.split("\n## When the site is down\n")[1].split("\n## ")[0]
    return re.split(r"\n### \d\. ", section)[number]


def _blocks(number: int) -> list[list[str]]:
    blocks = re.findall(r"```bash\n(.*?)```", _part(number), re.DOTALL)
    return [[line.strip() for line in block.strip().splitlines()] for block in blocks]


def commit(folder: Path, name: str, text: str) -> str:
    """Write a file, commit it and give the new code."""
    path = folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    git(folder, "add", "-A")
    who = ("-c", "user.name=Test", "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false")
    git(folder, *who, "commit", "--quiet", "-m", name)
    return git(folder, "rev-parse", "HEAD")


def test_the_message_links_to_a_section_that_exists():
    path, anchor = self_deploy.GUIDE.split("#")
    text = (Path(__file__).parents[1] / path).read_text()
    headings = [
        line.lstrip("# ").strip().lower().replace(" ", "-") for line in text.splitlines() if line.startswith("#")
    ]
    assert anchor in headings
    # A phone may open the page at its top all the same.
    assert f"](#{anchor})" in text.split("\n## ")[0]


def test_every_link_inside_the_guide_has_a_heading():
    """Its parts send the reader to one another. The anchors are what GitHub makes of the headings."""
    text = (Path(__file__).parents[1] / "docs/deployment.md").read_text()
    prose = re.sub(r"^ *```.*?^ *```$", "", text, flags=re.DOTALL | re.MULTILINE)
    headings = re.findall(r"^#+ (.+)$", prose, re.MULTILINE)
    anchors = [re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-") for heading in headings]
    links = [link for part in range(6) for link in re.findall(r"\]\(#([^)]+)\)", _part(part))]
    assert links
    assert {link for link in links if anchors.count(link) != 1} == set()  # GitHub renames the second of two


def test_the_guide_begins_in_the_project_folder():
    assert _blocks(0)[0][0] == 'cd "$(systemctl show -p WorkingDirectory --value beara-self-deploy)" && ls deploys.log'


def test_the_guide_tells_the_time_in_spain_before_the_night_rule():
    """The rule is in Spain time, and a phone shows its own."""
    beginning = _part(0)
    line = "TZ=Europe/Madrid date +%H:%M"
    assert line in _blocks(0)[0]
    assert beginning.index(line) < beginning.index("23:30")
    clock = subprocess.run(["bash", "-c", line], capture_output=True, text=True, check=True).stdout
    assert re.fullmatch(r"\d\d:\d\d\n", clock)


def test_the_guide_asks_for_codes_as_long_as_those_in_the_log():
    """Git's own length grows with the repository, and a longer code would find nothing in deploys.log."""
    assert _blocks(0)[0][-1] == "git rev-parse --short=7 HEAD"
    assert [part for part in range(6) if "--short HEAD" in _part(part)] == []


def test_the_first_part_is_the_command_of_the_message():
    assert _blocks(1)[0] == ["sudo systemctl restart beara-web"]


@pytest.mark.parametrize("newest", ["harmless", "had before", "changes the database", "out of reach"])
def test_a_newer_version_is_tried_unless_the_check_prints_something(pi, newest):
    """The guide's own commands. Nobody has to know whether the newer version is a fix.

    The Pi itself never tries a version twice. And going back compares with what was pulled, so one more
    change of the database could turn it into a stop.
    """
    checks = [block for block in _blocks(2) if any("FETCH_HEAD" in line for line in block)]
    assert len(checks) == 1
    says = ""
    if newest == "had before":
        says = pi.merge("unhealthy")[:7]
        assert (pi.check(), pi.head) == (1, pi.first)
    elif newest == "changes the database":
        says = "app/migrations/0002.py"
        commit(pi.dev, says, "")
        git(pi.dev, "push", "--quiet", "origin", "HEAD:main")
    else:
        pi.merge("harmless")
    if newest == "out of reach":
        says = "fatal: "
        git(pi.root, "remote", "set-url", "origin", str(pi.tmp / "nowhere"))
    script = "\n".join(checks[0])
    result = subprocess.run(["bash", "-c", script], cwd=pi.root, capture_output=True, text=True, check=False)
    printed = result.stdout + result.stderr
    assert says in printed
    assert bool(printed) == bool(says)
    assert pi.head == pi.first  # it only asks


@pytest.mark.parametrize(("part", "move"), [(3, "git pull --ff-only"), (4, "git reset --keep GOOD")])
def test_a_release_by_hand_pauses_first_and_lets_go_last(part, move):
    blocks = _blocks(part)
    steps = [PAUSE, move, RELEASE, "rm .deploy-hold"]
    places = [next(i for i, block in enumerate(blocks) if step in block) for step in steps]
    assert places == sorted(set(places))  # in this order, and never two in one block
    assert blocks[places[0]][0] == PAUSE
    assert blocks[places[0]][-1] == "systemctl is-active beara-self-deploy"
    assert blocks[places[3]][-1] == "ls .deploy-hold deploys.log"


@pytest.mark.parametrize("step", [PAUSE, RELEASE, "rm .deploy-hold"])
def test_both_releases_by_hand_have_the_same_blocks(step):
    """They stand in both parts in full, so a change to one must reach the other."""
    fix, back = (next(block for block in _blocks(part) if step in block) for part in (3, 4))
    assert fix == back


# Every answer that must end in a stop, by part and in the guide's order. "..." leaves out what is between.
STOPS = {
    0: ["If `deploys.log` isn't listed although the names are the same:"],
    1: [],
    2: [
        "- **`rejecting connections`:** ... If it doesn't within ten minutes:",
        "- **Anything else:**",
        "Delete nothing to make room, even if the disk is full (`100%`). Now",
    ],
    3: [
        "- `activating`: ... If it still says so after 45 minutes:",
        '"error", "fatal" or "Please specify which branch" in the answer:',
        "- The code isn't in the list:",
        "- Neither after 45 minutes:",
        "- Anything else:",
    ],
    4: [
        "- `activating`: ... If it still says so after 45 minutes:",
        '| The message said "I keep being cut off" ... | None:',
        '| Any other line, such as "Going back to LIVE failed too", or no line, ... is no answer here:',
        "It prints the version that was there before LIVE. If it prints nothing, or LIVE itself:",
        '- "fatal" in the answer: ... If it says so again:',
        "- Anything else, also when it prints nothing:",
        '- "ambiguous argument" in the answer: ... If it says so again:',
        '- Any other "error" or "fatal":',
        "- `FAILED`, or the site isn't back after those two minutes, or neither word after 45 minutes:",
        '- It lists nothing, or says "fatal" again:',
        "- GitHub says that it can't revert one of them, or its checks fail: revert no more, and",
        "- A red cross:",
        "- Anything else:",
    ],
    5: [
        '**If your message says that something other than `beara-web` "didn\'t stay up":',
        "- `activating`: ... If it still says so after 45 minutes:",
        "- The codes differ, and the pause is on: ... Don't go on with it:",
        '| "On hold" ... If you have stopped,',
        "| Anything else, ... If it names something for you to do and you can't tell what:",
    ],
}


@pytest.mark.parametrize("number", STOPS)
def test_every_answer_that_must_stop_still_stops(number):
    """A new stop needs a line above, and one that goes needs a good reason."""
    lines = [line.strip() for line in _part(number).splitlines() if "](#what-stop-means)" in line]
    stops = [re.split(r" ?\[[^\[]+\]\(#what-stop-means\)", line)[0] for line in lines]
    assert len(stops) == len(STOPS[number]), stops
    for stop, wanted in zip(stops, STOPS[number], strict=True):
        begins, _, ends = wanted.rpartition("...")
        assert stop.startswith(begins.strip()) and stop.endswith(ends.strip()), (stop, wanted)
        assert begins or stop == wanted


def test_a_stop_leaves_the_pause_and_everything_else_as_they_are():
    steps = _part(0).split('\n### What "stop" means\n')[1].split("\n### ")[0].strip().splitlines()
    assert steps[:2] == [
        "1. Leave the file `.deploy-hold` where it is, if it is there. "
        "If the pause is on, set a reminder on your phone.",
        "2. Change nothing more, on the Pi or on GitHub.",
    ]
    # Only the last block of parts 3 and 4 takes the pause off.
    assert ["rm .deploy-hold" in _part(number) for number in range(6)] == [False, False, False, True, True, False]
    assert not re.search(r"\b(rm|remove|delete)\b[^.]*\.deploy-hold", "\n".join(steps), re.IGNORECASE)


def test_only_a_silent_check_leads_to_the_newer_version():
    """Anything that it prints can be a version that failed, or a change of the database."""
    answer = next(line.strip() for line in _part(2).splitlines() if "All three lines print nothing" in line)
    silent, others = answer.split(": go to [part 3](#3-release-the-new-version-by-hand). ")
    assert silent == "All three lines print nothing"
    assert 'Again "fatal", or anything else: ' in others
    assert re.findall(r"\]\(#(.+?)\)", others) == ["start-here", "4-go-back-to-the-version-before"]


def test_each_answer_of_the_database_leads_where_it_should():
    answers = dict(re.findall(r"^- \*\*`(.+?)`:\*\* (.+)$", _part(2).split("\n#### ")[0], re.MULTILINE))
    assert {answer: re.findall(r"\]\(#(.+?)\)", text) for answer, text in answers.items()} == {
        "accepting connections": ["the-database-is-back", "it-is-the-site"],
        "rejecting connections": ["the-database-is-back", "what-stop-means"],
        "no response": ["start-the-database"],
    }
    assert "Don't restart it" in answers["rejecting connections"]


def test_the_guide_starts_the_database_by_the_name_that_the_setup_gives_it():
    text = (Path(__file__).parents[1] / "docs/deployment.md").read_text()
    setup = text.split("\n## When the site is down\n")[0]
    start = _part(2).split("\n#### Start the database\n")[1]
    command = re.findall(r"```bash\n(.*?)\n```", start, re.DOTALL)[0]
    assert command in re.findall(r"^sudo systemctl restart \S+$", setup, re.MULTILINE)
    assert f"After=network.target {command.split()[-1]}.service" in setup


def test_going_back_goes_to_the_right_version():
    """The first row that fits counts, so their order matters too."""
    rows = re.findall(r"^ *\| (.+?) +\| (.+?) +\|$", _part(4), re.MULTILINE)
    stop = "[stop](#what-stop-means)"
    wanted = [
        ("What happened", "GOOD is"),
        ("---", "---"),
        ('"I keep being cut off"', f"None: {stop}"),
        ("You come from part 3, and the football page opened when you began it, whatever its code", "LIVE itself"),
        ('"Deployed LIVE (was …)"', 'The code after "was"'),
        ('"Deploying LIVE failed" and "I left LIVE in place"', "The code that the grey box below this table prints"),
        ('Any other line, such as "Going back to LIVE failed too", or no line', f"answer here: {stop}"),
    ]
    assert len(rows) == len(wanted)
    for (happened, good), (says, version) in zip(rows, wanted, strict=True):
        assert says in happened
        assert good.endswith(version)


def test_going_back_is_safe_after_these_changes_of_the_database_only():
    """The old version can work with what was added, not without what was removed or renamed."""
    lines = _part(4).splitlines()
    safe = next(i for i, line in enumerate(lines) if "`migrations.AddField`" in line)
    names = {"migrations.Migration", "migrations.AddField", "migrations.AddIndex", "migrations.CreateModel"}
    assert set(re.findall(r"migrations\.\w+", lines[safe])) == names
    assert "nothing else" in lines[safe]
    assert lines[safe].endswith("Go to step 4.")
    assert lines[safe + 1].strip().startswith("- Anything else, also when it prints nothing: [stop](#what-stop-means)")


def test_going_back_asks_about_the_database_first():
    blocks = _blocks(4)
    asks = blocks.index(["git --no-pager diff --name-only GOOD HEAD -- '*/migrations/*'"])
    assert asks < blocks.index(["git reset --keep GOOD"])


def test_going_back_from_a_release_left_in_place_finds_a_fix_released_by_hand(pi):
    """The guide's own commands. A release by hand writes nothing in deploys.log: only git knows of it."""
    blocks = _blocks(4)
    asks = blocks.index(["git --no-pager diff --name-only GOOD HEAD -- '*/migrations/*'"])

    def answers(live: str) -> list[str]:
        commands = [block[0].replace("LIVE", live[:7]) for block in blocks[asks - 2 : asks]]
        return [
            subprocess.run(["bash", "-c", line], cwd=pi.root, capture_output=True, text=True, check=True).stdout.strip()
            for line in commands
        ]

    pi.merge("crashes later")
    assert pi.check() == 0
    fix = pi.merge("fix")
    git(pi.root, "pull", "--quiet", "--ff-only")
    (pi.tmp / "running").write_text(fix)
    bad = pi.merge("migration", "unhealthy")
    assert (pi.check(), pi.head) == (1, bad)
    log, before = answers(bad)
    assert f"Deploying {bad[:7]} failed" in log and f"I left {bad[:7]} in place" in log  # the row that asks git
    assert before == fix[:7]
    pi.merge("newer")
    git(pi.root, "pull", "--quiet", "--ff-only")
    git(pi.root, "reset", "--quiet", "--keep", bad)
    assert answers(bad)[1] == fix[:7]  # not the version that was pulled last
    assert git(pi.root, "log", "-g", "--format=%H").splitlines()[-1] == pi.first
    assert answers(pi.first)[1] == pi.first[:7]  # nothing before it: the guide says to stop at LIVE itself


def test_going_back_lists_the_pull_requests_to_revert(tmp_path):
    """The guide's own commands. The newest comes first, as it may build on the older one."""
    git(tmp_path, "init", "--quiet", "--initial-branch", "main")
    who = ("-c", "user.name=Test", "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false")
    good = commit(tmp_path, "good", "")
    for number in (12, 13):
        git(tmp_path, "switch", "--quiet", "--create", f"change-{number}")
        commit(tmp_path, f"change {number}", "")
        git(tmp_path, "switch", "--quiet", "main")
        git(tmp_path, *who, "merge", "--quiet", "--no-ff", "-m", f"Merge pull request #{number}", f"change-{number}")
    blocks = [block for block in _blocks(4) if block[0].startswith("git reset") or "ORIG_HEAD" in block[0]]
    assert [len(block) for block in blocks] == [1, 1]
    git(tmp_path, *blocks[0][0].replace("GOOD", good[:7]).split()[1:])
    assert git(tmp_path, "rev-parse", "HEAD") == good

    def subjects(command: str) -> list[str]:
        return [line.split(" ", 1)[1] for line in git(tmp_path, *command.split()[1:]).splitlines()]

    listed = blocks[1][0]
    assert subjects(listed) == ["Merge pull request #13", "Merge pull request #12"]
    assert subjects(listed.replace("HEAD..ORIG_HEAD", "ORIG_HEAD..HEAD")) == []


def test_going_back_finds_that_the_script_failed_to_go_back(pi, monkeypatch):
    """The guide's own command, on the script's own log. The version was released well once, so an older line
    names one before it. The guide must stop here, not go further back."""
    good = pi.merge("feature")
    assert pi.check() == 0
    pi.merge("unhealthy")
    real = self_deploy.Deployer._make
    monkeypatch.setattr(self_deploy.Deployer, "_make", lambda self, c: False if c == good else real(self, c))
    assert (pi.check(), pi.head) == (1, good)
    log = (pi.root / "deploys.log").read_text()
    assert f"Deployed {good[:7]} (was {pi.first[:7]})" in log
    command = next(line for block in _blocks(4) for line in block if "deploys.log" in line and "grep" in line)
    script = command.replace("LIVE", good[:7])
    found = subprocess.run(["bash", "-c", script], cwd=pi.root, capture_output=True, text=True, check=True).stdout
    quoted = "Going back to LIVE failed too"
    assert f'"{quoted}"' in _part(4)
    assert quoted.replace("LIVE", good[:7]) in found


def test_the_last_part_quotes_what_the_script_says(pi, caplog):
    """Its table goes by the words in the log."""
    caplog.set_level("INFO")
    cells = re.findall(r"^ *\| (.*?) +\|", _part(5), re.MULTILINE)
    quotes = [quote for cell in cells for quote in re.findall(r'"(.+?)"', cell)]
    assert {"abc1234 is the newest", "On hold"} <= set(quotes)
    pi.check()  # the newest
    pi.merge("feature")
    pi.check()  # deployed
    pi.merge("unhealthy")
    pi.check()  # failed
    pi.check()  # failed before
    hold = pi.root / ".deploy-hold"
    hold.touch()
    pi.check()
    hold.unlink()
    pi.merge("newer", remove=("unhealthy",))
    pi.runs = [_run("failure")]
    pi.check()  # not deployed
    (pi.tmp / "running").write_text("none")
    pi.check()  # not answering
    for quote in quotes:
        pattern = re.escape(quote).replace("abc1234", "[0-9a-f]{7}").replace("…", ".+")
        assert re.search(pattern, caplog.text), quote


def test_going_back_sees_a_removed_column_in_any_of_the_pull_requests(tmp_path):
    """The guide's own command, on two changes of the database, the newer one written on one line."""
    git(tmp_path, "init", "--quiet")
    good = commit(tmp_path, "app/migrations/0001.py", "")
    needs = "    dependencies = [migrations.swappable_dependency(X)]\n"
    adds = '    operations = [\n        migrations.AddField("a"),\n    ]\n'
    commit(tmp_path, "app/migrations/0002.py", f"class Migration(migrations.Migration):\n{needs}{adds}")
    command = next(line for block in _blocks(4) for line in block if "grep -oE" in line).replace("GOOD", good)

    def kinds() -> list[str]:
        result = subprocess.run(["bash", "-c", command], cwd=tmp_path, capture_output=True, text=True, check=True)
        return result.stdout.split()

    assert kinds() == ["migrations.AddField", "migrations.Migration"]
    commit(tmp_path, "app/migrations/0003.py", 'operations = [migrations.RemoveField("a", "b")]\n')
    assert "migrations.RemoveField" in kinds()
