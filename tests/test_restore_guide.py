"""
Tests of the guide to restoring a backup ("Restore a database backup" in docs/deployment.md): they type its
own commands.

Each test has a small server of its own: a project folder with a `.env`, a home folder, and stand-ins for
`sudo`, `systemctl` and `make`. The databases are real ones on the test server, with a random ending in their
names and an owner of their own, so the tests can run side by side and never touch another database.

Two things are changed in what is typed: the settings, as production's need secrets, and `tail -f`, which never
ends. The shell is an interactive one, so that a command that stops leaves the next line to run, as at a prompt.
"""

import gzip
import itertools
import json
import os
import re
import shlex
import shutil
import subprocess
import textwrap
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import psycopg
import pytest
from data.batch_report import BatchReport
from home.admin import AboutMeForm
from home.tests.test_about_me_form import HIDDEN, NOT_SAVED_BUT_PUBLIC, SHOWN
from psycopg import sql
from psycopg.conninfo import make_conninfo

from football.locking import PipelineLock
from football.serving import ensure_serving_schema

REPO = Path(__file__).resolve().parents[1]
STAMP = "20261228T033000Z"
TICK = f'"{AboutMeForm.Meta.labels["shown"]}"'  # the guide must call the box what the form calls it

DUMP = """\
--
-- PostgreSQL database dump
--

CREATE TABLE marker (name text);
CREATE TABLE loaded_by AS SELECT session_user AS name;
{extra}
COPY marker (name) FROM stdin;
the backup
\\.

--
-- PostgreSQL database dump complete
--

"""

# The real one runs anything as the administrator. This one runs two database tools, keeps a note of the
# services, and refuses everything else. As the real one does, it ends in an error after a service that isn't there.
SUDO = """\
#!/bin/bash
echo "sudo $*" >> "$STAND_INS/calls"
case "$1 $2 $3" in
  "-u postgres psql" | "-u postgres dropdb") shift 2; exec env {admin} "$@" ;;
  "systemctl start "* | "systemctl stop "*) failed=0; for unit in "${{@:3}}"; do
      if [ -e "$STAND_INS/$unit" ]; then echo "$2" > "$STAND_INS/$unit"; else
        echo "Failed to $2 $unit: Unit $unit not found." >&2; failed=5; fi
    done; exit "$failed" ;;
  *) echo "the stand-in for sudo doesn't run: $*" >&2; exit 97 ;;
esac
"""

SYSTEMCTL = """\
#!/bin/bash
case "$*" in
  "show -p WorkingDirectory --value beara-self-deploy") cat "$STAND_INS/project" ;;
  "is-active "*) for unit in "${@:2}"; do
      [ "$(cat "$STAND_INS/$unit" 2> /dev/null)" = start ] && echo active || echo inactive
    done ;;
  *) echo "the stand-in for systemctl doesn't do: $*" >&2; exit 97 ;;
esac
"""

MAKE = """\
#!/bin/bash
echo "make $*" >> "$STAND_INS/calls"
"""


# --- Reading the guide ---


def _parts() -> dict[str, str]:
    """The restore guide: the text under each `### ` heading, by heading."""
    text = (REPO / "docs/deployment.md").read_text()
    section = text.split("\n## Restore a database backup\n")[1].split("\n## ")[0]
    return {part.splitlines()[0]: part for part in re.split(r"^### ", section, flags=re.MULTILINE)[1:]}


def _boxes_in(text: str) -> list[str]:
    boxes = re.findall(r"^( *)```\w*\n(.*?)^\1```$", text, re.DOTALL | re.MULTILINE)
    return [textwrap.dedent(box) for _, box in boxes]


def _part_before_step_0() -> str:
    """What the guide says before its steps: when to restore, and what is good to know."""
    text = (REPO / "docs/deployment.md").read_text().split("\n## Restore a database backup\n")[1]
    return text.split("\n### Step 0.")[0]


def _part(heading: str) -> str:
    return next(part for name, part in _parts().items() if name.startswith(heading))


def _boxes(heading: str) -> list[str]:
    """The grey boxes under the heading that begins like this."""
    return _boxes_in(_part(heading))


def _box(heading: str, words: str) -> str:
    """The one box there with these words in it."""
    (box,) = [box for box in _boxes(heading) if words in box]
    return box


def _first_block() -> str:
    return _box("Step 0.", "DB=$(")


def _all_boxes() -> list[str]:
    """Those of the restore guide, and of the part that it sends the owner of a lost Pi to."""
    off_site = (REPO / "docs/deployment.md").read_text().split("\n### Restoring from off-site\n")[1].split("\n## ")[0]
    return [box for part in [*_parts().values(), off_site] for box in _boxes_in(part)]


# --- A server to type on ---


def _need_the_tools(server_version: int) -> None:
    """The commands use the machine's own tools. On GitHub they must be there: a skip would hide it."""
    missing = [tool for tool in ("bash", "dropdb", "flock", "pg_dump", "psql", "uv") if not shutil.which(tool)]
    if "pg_dump" not in missing:
        version = subprocess.run(["pg_dump", "--version"], capture_output=True, text=True, check=True).stdout
        found = re.search(r"\) (\d+)", version)
        if not found or int(found[1]) < server_version // 10000:
            missing.append(f"a pg_dump as new as the server ({version.strip()})")
    if missing:
        reason = f"the restore guide's tests need {', '.join(missing)}"
        if os.getenv("GITHUB_ACTIONS"):
            pytest.fail(reason)
        pytest.skip(reason)


class Server:
    def __init__(self, tmp: Path, admin: psycopg.Connection) -> None:
        self.admin, self.db = admin, f"guide_{uuid.uuid4().hex[:12]}"
        self.user, self.password = f"{self.db}_site", uuid.uuid4().hex
        self.restored, self.before = f"restored_{self.db}", f"before_restore_{self.db}"
        self.root, self.home, self.stand_ins = tmp / "project", tmp / "home", tmp / "stand-ins"
        self.copy, self.kept = self.home / "beara-restore", self.home / "kept-backups"
        for folder in (self.root / "backups", self.root / "data/football", self.home, self.stand_ins / "bin"):
            folder.mkdir(parents=True)
        (self.root / "beara_bones").symlink_to(REPO / "beara_bones")
        (self.root / ".env").write_text(f'DB_USER=somebody\nDB_NAME="{self.db}"\n')
        (self.root / "deploys.log").touch()
        self.backup = self.root / f"backups/{self.db}-{STAMP}.sql.gz"

        info = admin.info
        account = {"PGHOST": info.host, "PGPORT": str(info.port), "PGUSER": info.user, "PGPASSWORD": info.password}
        settings = " ".join(f"{key}={shlex.quote(value)}" for key, value in account.items())
        scripts = {"sudo": SUDO.format(admin=f"{settings} PGDATABASE=postgres"), "systemctl": SYSTEMCTL, "make": MAKE}
        for name, script in scripts.items():
            (self.stand_ins / "bin" / name).write_text(script)
            (self.stand_ins / "bin" / name).chmod(0o755)
        (self.stand_ins / "project").write_text(f"{self.root}\n")
        (self.stand_ins / "calls").touch()
        for unit in ("beara-web", "beara-worker", "beara-dagster.target"):
            (self.stand_ins / unit).write_text("start\n")

        self.env = {
            **{key: value for key, value in os.environ.items() if not key.startswith("PG")},
            "DB_HOST": info.host,
            "DB_NAME": "the-guide-must-name-it",
            "DB_PASSWORD": self.password,
            "DB_PORT": str(info.port),
            "DB_USER": self.user,
            "HISTFILE": "/dev/null",
            "HOME": str(self.home),
            "PATH": f"{self.stand_ins / 'bin'}:{os.environ['PATH']}",
            "PS1": "",
            "STAND_INS": str(self.stand_ins),
            "UV_NO_SYNC": "1",  # the tests share one environment, which no command may change
        }
        admin.execute(
            sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(sql.Identifier(self.user), sql.Literal(self.password))
        )

    def close(self) -> None:
        for name in self.databases():
            self.admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))
        self.admin.execute(sql.SQL("DROP ROLE {}").format(sql.Identifier(self.user)))

    def type(self, *boxes: str, first: bool = True, folder: Path | None = None) -> str:
        """Sign in, type the first block and then these boxes; everything that the screen shows."""
        text = "\n".join([_first_block(), *boxes] if first else boxes)
        text = text.replace("beara_bones.settings.prod", "beara_bones.settings.test").replace("tail -f", "cat")
        shell = subprocess.run(
            ["bash", "--noprofile", "--norc", "--noediting", "-i"],
            input=f"{text}\n",
            cwd=folder or self.home,
            env=self.env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=120,
            check=False,
            start_new_session=True,  # or an interactive shell takes the terminal away from pytest
        )
        return shell.stdout.removesuffix("exit\n")  # what the shell itself says when the typing ends

    def choose(self, name: str | None = None) -> str:
        """Step 0, from the name of the file on."""
        named = self.answered(_box("Step 0.", "File name"), name or self.backup.name)
        return self.type(named, _box("Step 0.", "cp "))

    def create_restored(self) -> str:
        return self.type(_box("Step 3.", "CREATE DATABASE"))

    def load(self) -> str:
        """Step 3's load; its last word."""
        self.type(_box("Step 3.", "nohup"))
        return self.wait_for_the_load()

    def wait_for_the_load(self) -> str:
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            text = (self.copy / "load.log").read_text() if (self.copy / "load.log").exists() else ""
            if text.endswith(("LOADED\n", "LOAD FAILED\n")):
                return text.splitlines()[-1]
            time.sleep(0.05)
        raise AssertionError(f"the load never ended: {text!r}")

    def write_backup(self, text: str | None = None, extra: str = "") -> None:
        self.backup.write_bytes(gzip.compress((text or DUMP.format(extra=extra)).encode()))

    def conninfo(self, name: str) -> str:
        info = self.admin.info
        return make_conninfo(host=info.host, port=info.port, user=self.user, password=self.password, dbname=name)

    def connect(self, name: str) -> psycopg.Connection:
        """As the site's own user."""
        return psycopg.connect(self.conninfo(name), autocommit=True)

    def ask(self, name: str, question: str) -> str:
        with self.connect(name) as conn:
            row = conn.execute(question).fetchone()
        assert row is not None
        return str(row[0])

    def make_database(self, name: str, marker: str | None = None) -> None:
        self.admin.execute(
            sql.SQL("CREATE DATABASE {} OWNER {} TEMPLATE template0 LC_COLLATE 'C' LC_CTYPE 'C'").format(
                sql.Identifier(name), sql.Identifier(self.user)
            )
        )
        if marker:
            with self.connect(name) as conn:
                conn.execute("CREATE TABLE marker (name text)")
                conn.execute("INSERT INTO marker VALUES (%s)", [marker])

    def databases(self) -> set[str]:
        rows = self.admin.execute("SELECT datname FROM pg_database WHERE datname LIKE %s", [f"%{self.db}%"])
        return {row[0] for row in rows}

    def holds(self) -> dict[str, str]:
        """What each database has in its marker table."""
        return {name: self.ask(name, "SELECT string_agg(name, ' and ') FROM marker") for name in self.databases()}

    def paused(self) -> bool:
        return (self.root / ".deploy-hold").exists()

    def calls(self) -> str:
        return (self.stand_ins / "calls").read_text()

    def answered(self, box: str, answer: str) -> str:
        """A box that asks for something, and what the reader types. From a file: a shell that is fed through a
        pipe reads ahead, and would take the answer for its next command."""
        (self.home / "typed").write_text(f"{answer}\n")
        return f"{box.strip()} < ~/typed"


@contextmanager
def _new_server(tmp: Path) -> Iterator[Server]:
    conninfo = make_conninfo(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=os.getenv("DB_PORT", "5432"),
        user=os.getenv("DB_USER", "beara"),
        password=os.getenv("DB_PASSWORD", "beara"),
        dbname="postgres",
    )
    with psycopg.connect(conninfo, autocommit=True) as admin:
        _need_the_tools(admin.info.server_version)
        server = Server(tmp, admin)
        try:
            yield server
        finally:
            server.close()


@pytest.fixture
def server(tmp_path: Path) -> Iterator[Server]:
    with _new_server(tmp_path) as new:
        yield new


@pytest.fixture
def loaded(server: Server) -> Server:
    """After step 3: the live database, a backup loaded beside it, and the pause on."""
    server.make_database(server.db, "the live one")
    server.make_database(server.restored, "the backup")
    server.write_backup()
    server.choose()
    (server.copy / "load.log").write_text("LOADED\n")
    (server.copy / "load.lock").touch()
    (server.root / ".deploy-hold").touch()
    return server


# --- Steps 0 to 2: which database, which backup, and is it whole? ---


def test_the_reader_is_told_to_press_enter() -> None:
    """A copied box ends without a line break. Until Enter it waits, which looks like one that prints nothing."""
    (line,) = [line for line in _part_before_step_0().splitlines() if "copy each grey box whole" in line]
    assert "After pasting it, press Enter" in line


def test_the_first_block_finds_the_project_and_the_live_name(server: Server) -> None:
    assert server.type("pwd").splitlines()[-2:] == [server.db, str(server.root)]


def test_the_first_block_works_before_self_deploying_is_set_up(server: Server) -> None:
    """As on a new Pi. The folder is then the one that the guide uses throughout."""
    (server.stand_ins / "project").write_text("\n")
    block = _first_block()
    assert "/srv/beara_bones" in block
    shown = server.type(block.replace("/srv/beara_bones", str(server.root)), "pwd", first=False)
    assert shown.splitlines()[-2:] == [server.db, str(server.root)]


@pytest.mark.parametrize(
    ("kind", "answer"),
    [
        ("good", "WHOLE"),
        ("cut", "BAD"),
        ("damaged", "BAD"),
        ("missing", "BAD"),
        ("empty", "BAD"),
        ("half a backup in a sound file", "BAD"),
    ],
)
def test_the_check_tells_a_whole_backup_from_a_bad_one(server: Server, kind: str, answer: str) -> None:
    server.write_backup(extra="".join(f"-- {uuid.uuid4()}\n" for _ in range(2000)))
    whole = server.backup.read_bytes()
    if kind == "cut":
        server.backup.write_bytes(whole[: len(whole) // 2])
    elif kind == "damaged":  # all the words are there, and only the checksum at the end can tell
        server.backup.write_bytes(whole[:-8] + bytes([whole[-8] ^ 0xFF]) + whole[-7:])
    elif kind == "missing":
        server.backup.unlink()
    elif kind == "empty":
        server.backup.write_bytes(b"")
    elif kind == "half a backup in a sound file":
        text = gzip.decompress(whole).decode()
        server.write_backup(text[: len(text) // 2])
    server.choose()
    last = server.type(*_boxes("Step 2.")).splitlines()[-1]
    assert last.startswith(answer)
    assert (server.backup.name in last) == (kind != "missing")


def test_a_mistyped_file_name_never_checks_an_earlier_copy(server: Server) -> None:
    server.write_backup()
    server.choose()
    assert "WHOLE" in server.type(*_boxes("Step 2."))
    assert "No such file" in server.choose("mistyped.sql.gz")
    shown = server.type(*_boxes("Step 2."), *_boxes("Where am I?"))
    assert "BAD" in shown
    assert "WHOLE" not in shown
    assert "Copy of the backup: not there" in shown


def test_each_backup_stands_on_a_line_of_its_own(server: Server) -> None:
    """Only its name: a longer line breaks on a phone, in the middle of the name that has to be copied."""
    server.write_backup()
    assert server.type(_box("Step 0.", "ls -1 backups")).splitlines()[-1] == server.backup.name


def test_the_copy_of_the_backup_is_private(server: Server) -> None:
    server.write_backup()
    server.choose()
    assert server.copy.stat().st_mode & 0o777 == 0o700


@pytest.mark.parametrize(
    "name",
    ["$(touch harm).sql.gz", "x;touch harm;.sql.gz", "`touch harm`.sql.gz", "it's mine.sql.gz", '"; touch harm; ".gz'],
)
def test_a_backups_own_name_is_never_a_command(server: Server, name: str) -> None:
    """A file copied from a drive has whatever name somebody gave it, and the reader types it."""
    server.write_backup()
    server.backup.rename(server.root / "backups" / name)
    server.choose(name)
    assert not (server.root / "harm").exists()
    assert (server.copy / "name").read_text() == f"{name}\n"
    assert server.type(*_boxes("Step 2.")).splitlines()[-1] == f"WHOLE: {name}"


def test_an_older_spare_is_found_before_anything_begins(server: Server) -> None:
    """It would stop step 7, when the site is down already. The site's own user can see it."""
    box = _box("Step 0.", "; left")
    assert "sudo" not in box
    assert _part("Step 0.").index(box.strip()) < _part("Step 0.").index("File name")
    server.make_database(server.db)
    assert server.type(box).splitlines()[-1] == "NOTHING LEFT"
    server.make_database(server.before)
    assert server.type(box).splitlines()[-1] == server.before
    server.make_database(server.restored)
    assert server.type(box).splitlines()[-1] == f"{server.before}, {server.restored}"


def test_the_pause_and_the_football_lock(server: Server) -> None:
    pause, football = _boxes("Step 1.")
    assert football == _boxes("Step 6.")[0]
    look = "ls .deploy-hold"  # was there a pause before the reader began?
    assert f'`{look}`. "No such file" means that there is no pause' in _part("Is a restore what you need?")
    assert "No such file" in server.type(look)
    server.type(pause)
    assert server.paused()
    assert server.type(look).splitlines()[-1] == ".deploy-hold"
    lock = server.root / "data/football/.refresh.lock"
    assert server.type(football).splitlines()[-1] == "FREE"
    with PipelineLock(lock):
        assert server.type(football).splitlines()[-1] == "BUSY"


@pytest.mark.parametrize("how", ["signed in again", "in another folder"])
def test_the_football_check_never_waits_for_nothing(server: Server, how: str) -> None:
    """Elsewhere it can't see the lock at all. "BUSY" would have the reader wait two hours for no update."""
    football = _boxes("Step 1.")[1]
    shown = server.type(football, first=False) if how == "signed in again" else server.type("cd ~", football)
    assert shown.splitlines()[-1] == "type the first block again"
    assert "BUSY" not in shown and "FREE" not in shown
    assert '- "type the first block again" in an answer: nothing was done.' in _part_before_step_0()


def test_the_pause_works_before_the_first_release(server: Server) -> None:
    """`deploys.log` comes with the first release, so a new Pi that deploys by itself can lack it."""
    pause, where = _boxes("Step 1.")[0], "\n".join(_boxes("Where am I?"))
    server.make_database(server.db)
    (server.root / "deploys.log").unlink()
    for _ in range(2):  # the first block, then the box again
        assert "'deploys.log': No such file or directory" in server.type(pause)
        assert not server.paused()
    (answer,) = [line for line in _part("Step 1.").splitlines() if '"No such file or directory"' in line]
    commands = re.findall(r"`([^`]+)`", answer)
    assert len(commands) == 1, f"no way on: {answer}"
    assert "the first block printed a name" in answer.split(f"`{commands[0]}`")[0]  # else it isn't this folder
    assert server.type(commands[0], pause).splitlines()[-2:] == ["deploys.log", "inactive"]
    assert server.paused() and "Pause: ON" in server.type(where)
    shown = server.type(*_boxes("Step 10.")).splitlines()
    assert "'.deploy-hold': No such file or directory" in shown[-2] and shown[-1] == "deploys.log"
    assert not server.paused() and "Pause: off" in server.type(where)


# --- Step 3: load it beside the live database ---


def test_the_new_database_has_the_live_ones_owner_and_language(server: Server) -> None:
    server.make_database(server.db)
    assert server.create_restored().splitlines()[-1] == "CREATED"
    question = (
        "SELECT pg_get_userbyid(datdba) || ' ' || pg_encoding_to_char(encoding) || ' ' || datcollate || ' ' || datctype"
        " FROM pg_database WHERE datname = current_database()"
    )
    assert server.ask(server.restored, question) == server.ask(server.db, question)
    assert server.create_restored().splitlines()[-1] == "NOT CREATED"


@pytest.mark.parametrize(
    ("kind", "word"), [("good", "LOADED"), ("cut", "LOAD FAILED"), ("cut in a sound file", "LOAD FAILED")]
)
def test_the_load_ends_in_one_clear_word(server: Server, kind: str, word: str) -> None:
    server.make_database(server.db, "the live one")
    accounts = "CREATE TABLE account (name text, password text, email text);\nCOPY account FROM stdin;\n"
    server.write_backup(extra=f"{accounts}owner\ta-scrambled-password\towner@example.com\n\\.\n")
    whole = server.backup.read_bytes()
    if kind == "cut":  # after the last command, so that Postgres sees nothing wrong
        server.backup.write_bytes(whole[:-8])
    elif kind == "cut in a sound file":  # in the middle of a row
        server.write_backup(gzip.decompress(whole).decode().split("\towner@")[0])
    server.choose()
    server.create_restored()
    assert server.load() == word
    assert server.ask(server.db, "SELECT name FROM marker") == "the live one"
    if kind == "cut in a sound file":
        assert "a-scrambled-password" not in (server.copy / "load.log").read_text()  # it is for a screenshot
        assert server.ask(server.restored, "SELECT count(*) FROM pg_tables WHERE tableowner = session_user") == "0"


def test_the_load_runs_as_the_sites_user(server: Server) -> None:
    """A backup is a list of commands: run by the administrator, a harmful one could do anything."""
    server.make_database(server.db)
    server.write_backup()
    server.choose()
    server.create_restored()
    assert server.load() == "LOADED"
    assert server.ask(server.restored, "SELECT name FROM loaded_by") == server.user
    server.type(_box("Step 3.", "dropdb"), _box("Step 3.", "CREATE DATABASE"))
    server.write_backup(extra=f"COPY (SELECT 1) TO PROGRAM 'touch {server.root}/harm';")
    server.choose()
    assert server.load() == "LOAD FAILED"


def test_the_shell_adds_no_words_to_the_loads_own(server: Server) -> None:
    """Its notes about a background job repeat the whole box, LOAD FAILED included, under a load that went well."""
    server.make_database(server.db)
    server.write_backup()
    server.choose()
    server.create_restored()
    shown = server.type(_box("Step 3.", "nohup"), "wait")
    assert server.wait_for_the_load() == "LOADED"
    assert "[1]" not in shown and "LOAD FAILED" not in shown


def test_a_load_without_a_copy_of_the_backup_has_an_answer(server: Server) -> None:
    server.make_database(server.db)
    server.create_restored()
    assert "No such file or directory" in server.type(_box("Step 3.", "nohup"))
    answers = [line for line in _part("Step 3.").splitlines() if '"No such file or directory"' in line]
    assert len(answers) == 1 and "(#step-0-sign-in-and-choose-the-backup)" in answers[0]


def test_a_load_from_another_folder_has_an_answer(server: Server) -> None:
    """The backup is fine, so nothing has to be deleted: only the folder is wrong."""
    server.make_database(server.db)
    server.write_backup()
    server.choose()
    server.create_restored()
    server.type("cd ~", _box("Step 3.", "nohup"))
    assert server.wait_for_the_load() == "LOAD FAILED"
    assert "No such file or directory" in (server.copy / "load.log").read_text()
    (answer,) = [line for line in _part("Step 3.").splitlines() if '"No such file or directory"' in line]
    assert "with or without `LOAD FAILED`" in answer and "[the first block]" in answer.split("then this box again")[0]
    assert server.load() == "LOADED"


@pytest.mark.parametrize("there", [False, True], ids=["no such user", "another user of the server"])
def test_a_backup_of_another_user_has_an_answer_of_its_own(server: Server, there: bool) -> None:
    """As on a new Pi, set up with another name. An older backup would fail in the same way."""
    owner = server.admin.info.user if there else f"{server.db}-old"
    server.make_database(server.db, "the live one")
    server.write_backup(extra=f'ALTER TABLE public.marker OWNER TO "{owner}";')
    server.choose()
    assert "WHOLE" in server.type(*_boxes("Step 2."))
    server.create_restored()
    assert server.load() == "LOAD FAILED"
    said = re.search(r"ERROR: +(.*)", (server.copy / "load.log").read_text())
    assert said and owner in said[1]
    answers = [line for line in _part("Step 3.").splitlines() if said[1].replace(owner, "…") in line]
    assert len(answers) == 1, said[1]
    assert "LOAD FAILED" in answers[0] and "#after-losing-the-pi" in answers[0]
    assert "take the next older file" not in answers[0]
    assert server.ask(server.db, "SELECT name FROM marker") == "the live one"


def test_a_second_load_does_not_disturb_the_first(server: Server) -> None:
    """Pasted again while it runs, as after a dropped connection. Nor can anybody delete the copy under it."""
    server.make_database(server.db, "the live one")
    server.write_backup(extra="SELECT pg_advisory_lock(1);")
    server.choose()
    server.create_restored()
    (server.root / ".deploy-hold").touch()
    with server.connect(server.restored) as holding:
        holding.execute("SELECT pg_advisory_lock(1)")
        server.type(_box("Step 3.", "nohup"))
        assert "Load: RUNNING" in server.type(*_boxes("Where am I?"))
        server.type(_box("Step 3.", "nohup"))
        shown = server.type(_box("Give up", "dropdb"))
        assert "2 other sessions" in shown  # this test's own, and one load
        assert shown.splitlines()[-1] == "NOT GIVEN UP"
        assert server.paused() and server.copy.is_dir()
    assert server.wait_for_the_load() == "LOADED"
    assert (server.copy / "load.log").read_text().count("LOADED") == 1
    assert server.holds() == {server.db: "the live one", server.restored: "the backup"}


def test_a_loaded_backup_is_never_loaded_again(server: Server) -> None:
    """Pasted again after "LOADED", it would end in "LOAD FAILED", and have the reader delete a good copy."""
    server.make_database(server.db, "the live one")
    server.write_backup()
    server.choose()
    server.create_restored()
    assert server.load() == "LOADED"
    assert server.type(_box("Step 3.", "nohup")).splitlines()[-1] == "LOADED"
    time.sleep(1)  # a second load would have begun by now, and emptied the log
    assert server.wait_for_the_load() == "LOADED"
    assert STEP_4 in _look(server)[1]
    assert server.holds()[server.restored] == "the backup"


def test_a_new_database_is_loaded_whatever_was_loaded_before(server: Server) -> None:
    """Else the last word of an earlier restore would pass for this one's, over an empty database."""
    server.make_database(server.db, "the live one")
    server.write_backup()
    server.choose()
    (server.copy / "load.log").write_text("LOADED\n")
    assert server.create_restored().splitlines()[-1] == "CREATED"
    assert STEP_4 not in _look(server)[1]
    assert server.load() == "LOADED"
    assert server.holds()[server.restored] == "the backup"
    assert server.create_restored().splitlines()[-1] == "NOT CREATED"
    assert STEP_4 in _look(server)[1]  # that one is still loaded


# --- Steps 4 and 5, with the site's own tables and a backup made by the site ---


LEAVER = "leaver+old@example.com"


@pytest.fixture(scope="module")
def ready(tmp_path_factory: pytest.TempPathFactory) -> Iterator[tuple[Server, str]]:
    """After step 4: the server, and what step 4 showed. Since the backup, an account was made, two others lost
    their access, and a release has added a table."""
    with _new_server(tmp_path_factory.mktemp("restore")) as server:
        server.make_database(server.db)

        def manage(*command: str) -> None:
            env = {**server.env, "DB_NAME": server.db, "DJANGO_SETTINGS_MODULE": "beara_bones.settings.test"}
            subprocess.run(
                ["uv", "run", "python", "manage.py", *command],
                cwd=REPO / "beara_bones",
                env=env,
                check=True,
                capture_output=True,
            )

        manage("migrate")
        ensure_serving_schema(server.conninfo(server.db))
        with server.connect(server.db) as conn:
            conn.execute("INSERT INTO serving.publish_log (run_id, rows, seconds) VALUES ('before', '{}', 1)")
            conn.execute("INSERT INTO django_session VALUES ('an-old-browser', 'data', now() + interval '1 week')")
            account = (
                "INSERT INTO auth_user (username, password, is_superuser, first_name, last_name, email, is_staff,"
                " is_active, date_joined) VALUES (%s, '', false, '', '', '', false, true, now())"
            )
            conn.execute(account, ["owner"])
            for name in ("helper", LEAVER):
                conn.execute(account, [name])
            conn.execute("UPDATE auth_user SET is_superuser = true, is_staff = true WHERE username <> 'owner'")
            manage("migrate", "admin", "zero")
            manage("backup_db", "--dir", str(server.root / "backups"))
            manage("migrate")
            conn.execute(account, ["newcomer"])
            conn.execute("UPDATE auth_user SET is_superuser = false, is_staff = false")
            conn.execute("UPDATE auth_user SET is_active = false WHERE username = 'helper'")
            conn.execute("DELETE FROM auth_user WHERE username = %s", [LEAVER])
        (made,) = (server.root / "backups").iterdir()
        server.choose(made.name)
        assert "WHOLE" in server.type(*_boxes("Step 2."))
        server.create_restored()
        assert server.load() == "LOADED"
        yield server, server.type(_box("Step 4.", " migrate"), _box("Step 4.", "django_session"))


def test_the_restored_database_is_brought_up_to_date(ready: tuple[Server, str]) -> None:
    server, shown = ready
    assert re.search(r"Applying admin\.0001_initial\.+ OK", shown)
    assert shown.splitlines()[-1] == "READY"
    assert server.ask(server.restored, "SELECT count(*) FROM django_admin_log") == "0"
    assert "No migrations to apply" in server.type(_box("Step 4.", " migrate"))


def test_an_intruder_is_thought_of_before_the_restore() -> None:
    """The backup brings back the password that they may know."""
    unknown = "don't know who or what did the damage"
    (first,) = [line for line in _part_before_step_0().splitlines() if unknown in line]
    assert first.startswith("- **") and "not yet. [Stop](#what-stop-means)" in first
    (password,) = [line for line in _part("Step 4.").splitlines() if line.startswith("3. ")]
    assert re.search(rf"Change it now if you have changed it since, or if you {unknown}", password)


def test_nobody_is_signed_in_after_a_restore(ready: tuple[Server, str]) -> None:
    server, _ = ready
    count = "SELECT count(*) FROM django_session"
    assert server.ask(server.restored, count) == "0"
    assert server.ask(server.db, count) == "1"


def test_the_publish_number_never_comes_back(ready: tuple[Server, str]) -> None:
    """A browser keeps a page under the number of its publish. A number used twice would bring back an old page."""
    server, _ = ready
    publish = "INSERT INTO serving.publish_log (run_id, rows, seconds) VALUES ('after', '{}', 1) RETURNING id"
    assert int(server.ask(server.restored, publish)) > 1_700_000_000


def test_the_comparison_shows_who_the_accounts_are(ready: tuple[Server, str]) -> None:
    server, _ = ready
    shown = server.type(_box("Step 5.", "AS accounts"))
    live, restored = [part.split(server.db)[1] for part in shown.split("database ")[1:]]
    assert "newcomer, owner" in live
    assert "owner" in restored and "newcomer" not in restored
    # Who has lost their access since the backup has it again: here is where the reader can see it.
    assert "| helper (closed), newcomer" in live
    assert "| helper (administrator), " in restored
    tables = [re.search(r"tables +\| (\d+)", part) for part in (live, restored)]
    assert tables[0] and tables[1] and int(tables[0][1]) == int(tables[1][1]) > 10


def test_an_account_can_be_closed_again_before_the_swap(ready: tuple[Server, str]) -> None:
    """In the restored database alone, and only the one that is named."""
    server, _ = ready
    chosen, closing = _boxes("Step 5.")[1:]
    question = "SELECT string_agg(concat_ws(' ', username, is_active, is_staff, is_superuser), ', ') FROM auth_user"
    live, before = server.ask(server.db, question), server.ask(server.restored, question)

    def close(name: str) -> str:
        shown = server.type(server.answered(chosen, name), closing)
        assert not (server.root / "harm").exists()
        return shown.splitlines()[-1]

    # With other capitals, as the box stands, of the live database alone, and one that would rather be a command.
    harmful = ('" OR true; $(touch harm) --', "x';touch harm;'")
    for name in ("Leaver+old@example.com", "NAME", "newcomer", *harmful):
        assert close(name) == "NOT CLOSED"
    assert server.type(closing).splitlines()[-1] == "NOT CLOSED"  # without the box before it
    assert server.ask(server.restored, question) == before
    for _ in range(2):  # the second time, it says the same
        assert close(LEAVER) == f"CLOSED: {LEAVER}"
    (was,) = [account for account in before.split(", ") if account.startswith(LEAVER)]
    assert was == f"{LEAVER} t t t"
    now = set(server.ask(server.restored, question).split(", "))
    assert now == {*before.split(", "), f"{LEAVER} f f f"} - {was}
    assert server.ask(server.db, question) == live
    assert f"{LEAVER} (closed)" in server.type(_box("Step 5.", "AS accounts"))
    with server.connect(server.restored) as conn:  # a name that the admin would not take, but a shell would
        conn.execute("UPDATE auth_user SET username = 'o''brien' WHERE username = %s", [LEAVER])
        assert close("o'brien") == "CLOSED: o'brien"
        conn.execute("UPDATE auth_user SET username = %s WHERE username = 'o''brien'", [LEAVER])


def test_closing_an_account_never_ends_without_a_way_on() -> None:
    """A second refusal, or the reader's own name: before the swap nothing is lost by beginning again."""
    closed, refused = re.findall(r"^  - `(?:NOT )?CLOSED.*$", _part("Step 5."), flags=re.MULTILINE)
    assert "your own" in closed and "(#give-up-before-the-swap)" in closed
    assert "again" in refused and "(#give-up-before-the-swap)" in refused


def test_whoever_has_the_only_account_goes_straight_on() -> None:
    """The accounts of others are for those who have given some."""
    list_after_the_box, others = _part("Step 5.").split("```")[2].split("**Only if ")
    first, second = re.findall(r"^- .*$", list_after_the_box, flags=re.MULTILINE)[:2]
    assert "only your own: go on to step 6" in first and "step 8" in first  # `leagues` is only a number
    assert "below this list" in second
    assert "(#step-4-make-the-restored-database-ready), item 3" in others  # for a password that has changed
    assert "its name, not yours" in others  # step 4 asks for the reader's own name


def test_the_password_can_be_changed_before_the_swap(ready: tuple[Server, str]) -> None:
    server, _ = ready
    (server.home / "typed").write_text("a new long password\n" * 2)
    box = _box("Step 4.", "changepassword").replace("NAME", "owner").strip()
    assert "Password changed successfully" in server.type(f"{box} < ~/typed")
    password = "SELECT password FROM auth_user WHERE username = 'owner'"
    assert server.ask(server.restored, password)
    assert not server.ask(server.db, password)


def test_the_old_users_name_is_read_before_the_new_user_is_made(ready: tuple[Server, str]) -> None:
    """After losing the Pi. A backup made by the site, and one whose user has a name that needs quotes."""
    server, _ = ready
    part = _part("After losing the Pi")
    box = _box("After losing the Pi", "OWNER TO")
    assert part.index(box.strip()) < part.index("(#requirements)")

    def answer(box: str) -> list[str]:
        lines = server.type(box).splitlines()
        return lines[lines.index(server.db) + 1 :]  # what comes after the first block's own answer

    assert answer(_boxes("After losing the Pi")[0]) == []
    old = server.home / "old-backups"
    assert old.stat().st_mode & 0o777 == 0o700
    (made,) = (server.root / "backups").glob(f"{server.db}*")
    shutil.copy(made, old)
    assert answer(box) == [server.user]
    (old / "a-damaged-one.sql.gz").touch()  # the first of them, and gunzip reads nothing after it by itself
    assert answer(box)[-1] == server.user
    (old / "a-damaged-one.sql.gz").unlink()
    (old / "another.sql.gz").write_bytes(gzip.compress(b'ALTER TABLE public.marker OWNER TO "the-old-site";\n'))
    assert answer(box) == sorted([server.user, "the-old-site"])
    made.unlink()
    shutil.rmtree(server.root / "data")
    assert answer(_box("After losing the Pi", "mv ")) == []
    assert made.exists() and (server.root / "data/football").is_dir() and not old.exists()


def test_the_live_databases_size_is_shown(ready: tuple[Server, str]) -> None:
    server, _ = ready
    assert re.search(r"The live database: \d+ [kMG]B", server.type(_box("Step 3.", "pg_database_size")))


# --- The About me page: only its owner shows it (ADR-0031) ---


ABOUT_ME_SHOWN = "SELECT shown::text || ' ' || saved_form FROM home_aboutme"
# All that was typed, without the three columns that say whether and when it was shown or saved.
ABOUT_ME_WORDS = """
SELECT concat_ws(' ', (SELECT to_jsonb(a) - '{shown,saved_at,saved_form}'::text[] FROM home_aboutme a),
    (SELECT jsonb_agg(l ORDER BY id) FROM home_rightnowline l), (SELECT jsonb_agg(c ORDER BY id) FROM home_workcard c),
    (SELECT jsonb_agg(j ORDER BY id) FROM home_job j), (SELECT jsonb_agg(c ORDER BY id) FROM home_course c),
    (SELECT jsonb_agg(i ORDER BY id) FROM home_interest i))
"""


def _manage(server: Server, *command: str) -> str:
    """One of the site's own commands, on the server's live database."""
    env = {**server.env, "DB_NAME": server.db, "DJANGO_SETTINGS_MODULE": "beara_bones.settings.test"}
    done = subprocess.run(
        ["uv", "run", "python", "manage.py", *command],
        cwd=REPO / "beara_bones",
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    return done.stdout


def test_a_restore_never_shows_the_about_me_page_by_itself(server: Server) -> None:
    """The backup holds the words and the tick as they were on its day. The owner may have taken either back."""
    server.make_database(server.db)
    _manage(server, "migrate")
    _manage(server, "seed_demo_about_me", "--force")
    ensure_serving_schema(server.conninfo(server.db))
    with server.connect(server.db) as conn:
        conn.execute("UPDATE home_aboutme SET saved_form = 'the last Save'")
    _manage(server, "backup_db", "--dir", str(server.root / "backups"))
    saved = "SELECT extract(epoch FROM saved_at) FROM home_aboutme"
    before = server.ask(server.db, saved)
    (made,) = (server.root / "backups").iterdir()
    server.choose(made.name)
    server.create_restored()
    assert server.load() == "LOADED"
    shown = server.type(_box("Step 4.", " migrate"), _box("Step 4.", "django_session"))
    assert shown.splitlines()[-1] == "READY"

    assert server.ask(server.restored, ABOUT_ME_SHOWN) == "false "
    assert server.ask(server.db, ABOUT_ME_SHOWN) == "true the last Save"
    assert server.ask(server.db, saved) == before
    words = server.ask(server.restored, ABOUT_ME_WORDS)
    assert "Robin Sample" in words and words == server.ask(server.db, ABOUT_ME_WORDS)
    # A form that was opened before the restore counts as an older copy only if this has moved on.
    assert float(server.ask(server.restored, saved)) > float(before)

    (cost,) = [line for line in _part("Is a restore what you need?").splitlines() if "- The About me" in line]
    assert "hidden" in cost and "tick" in cost
    to_do = _part("Step 8.")
    assert TICK in to_do and "/admin/home/aboutme/" in to_do


# Signs in, opens the form, and keeps what a browser would send back, with the box ticked.
OPEN_THE_FORM = """
import json, pathlib
from django.contrib.auth.models import User
from django.test import Client
from django.test.utils import setup_test_environment
from home.tests.test_about_me_form import CHANGE, boxes
setup_test_environment(debug=False)
owner = Client()
owner.force_login(User.objects.create_superuser('owner'))
sent = boxes(owner.get(CHANGE))
assert sent['shown'] == 'on'
pathlib.Path({file!r}).write_text(json.dumps(sent))
"""

# Sends that form, and then looks as a visitor does.
SEND_THE_FORM = """
import json, pathlib
from django.contrib.auth.models import User
from django.test import Client
from django.test.utils import setup_test_environment
from home.models import AboutMe
from home.tests.test_about_me_form import CHANGE, STALE
from html import escape
setup_test_environment(debug=False)
owner = Client()
owner.force_login(User.objects.get(username='owner'))
answer = owner.post(CHANGE, json.loads(pathlib.Path({file!r}).read_text()))
visit = Client().get('/about/me')
print(json.dumps([answer.status_code, escape(STALE) in answer.content.decode(), AboutMe.objects.get().shown,
                  visit.status_code, {not_found!r} in visit.content.decode()]))
"""


def _words_in(template: str, pattern: str) -> str:
    """The site's own words, so that the guide can't quote what it no longer says."""
    (words,) = re.findall(pattern, (REPO / "beara_bones/home/templates" / template).read_text())
    return words


def _not_found() -> str:
    return _words_in("404.html", r'id="error-title">(.*?)</h1>')


def _guide_part(heading: str) -> str:
    guide = (REPO / "docs/deployment.md").read_text()
    return guide.split(f"\n### {heading}\n")[1].split("\n### ")[0]


def _hiding_guide() -> str:
    return _guide_part("Hide the About me page in a hurry")


def test_the_page_can_be_hidden_without_the_form(server: Server, tmp_path: Path) -> None:
    """The guide's own box, for when the form doesn't open or won't save."""
    section = _hiding_guide()
    (box,) = _boxes_in(section)
    server.make_database(server.db)
    server.env["DB_NAME"] = server.db  # on the Pi, `.env` names it
    server.env["PS2"] = ""  # the box has two lines, and a terminal shows this mark beside the typing

    _manage(server, "migrate")
    assert server.type(box, first=False).splitlines()[-1] == "0"  # no entry yet
    _manage(server, "seed_demo_about_me", "--force")
    file = str(tmp_path / "form.json")
    _manage(server, "shell", "--no-imports", "-c", OPEN_THE_FORM.format(file=file))

    assert server.type(box, first=False).splitlines()[-1] == "1"
    assert server.ask(server.db, ABOUT_ME_SHOWN) == "false "
    # Refused as an older copy, still hidden, and a visitor finds no page.
    shown = _manage(server, "shell", "--no-imports", "-c", SEND_THE_FORM.format(file=file, not_found=_not_found()))
    assert json.loads(shown.splitlines()[-1]) == [200, True, False, 404, True]

    # The form comes first, and the reader is told what each way shows when it has worked.
    assert section.index(TICK) < section.index("```")
    preview = _words_in("home/about_me.html", r'class="about-preview">(Only you can see this page\.)')
    for words in (HIDDEN, _not_found(), preview, "private window", "search engines"):
        assert words.lower() in section.lower(), words
    (still,) = [line for line in section.splitlines() if SHOWN in line]
    assert "still ticked" in still
    # A refused form shows the tick as it was sent, which isn't what visitors live by.
    (refused,) = [line for line in section.split("```")[0].splitlines() if f'"{NOT_SAVED_BUT_PUBLIC}"' in line]
    assert "still public" in refused and "change nothing but the tick" in refused
    # Whoever copies only the first of the box's two lines gets a shell that waits, and says nothing.
    (waiting,) = [line for line in section.splitlines() if line.startswith("- A line with only `>`")]
    assert "Ctrl and C" in waiting and "copy the whole box again" in waiting
    # A reader from the link at the top has not read what the restore guide says about its boxes.
    before_the_box = section.split("```")[0]
    assert all(words in before_the_box for words in ("Copy the whole box", "paste it", "press Enter"))
    undoing = _guide_part("Before you undo the release that added the About me page")
    assert "the words and the tick stay in the database" in undoing


@pytest.mark.parametrize("trouble", ["No such file or directory", "Permission denied"])
def test_the_box_that_hides_the_page_says_what_to_do_when_it_fails(server: Server, trouble: str) -> None:
    section = _hiding_guide()
    (box,) = _boxes_in(section)
    (answer,) = [line for line in section.splitlines() if line.startswith(f'- "{trouble}"')]
    server.make_database(server.db)
    server.env["DB_NAME"] = server.db  # on the Pi, `.env` names it
    server.env["PS2"] = ""  # the box has two lines, and a terminal shows this mark beside the typing
    _manage(server, "migrate")
    _manage(server, "seed_demo_about_me", "--force")
    if trouble == "Permission denied":  # another user's folder
        assert "Sign in as that one" in answer and "type the box again" in answer
        if os.geteuid() == 0:
            pytest.skip("the administrator account (root) opens a closed folder all the same")
        server.root.chmod(0)
    else:  # the project is in another folder than the box looks in
        (server.stand_ins / "project").write_text(f"{server.home / 'elsewhere'}\n")
    try:
        shown = server.type(box, first=False)
        assert trouble in shown.splitlines()[-1]
        assert server.ask(server.db, ABOUT_ME_SHOWN).startswith("true")
    finally:
        server.root.chmod(0o755)
    if trouble == "Permission denied":  # signed in as the project's user, the box as it stands
        again = [box]
    else:
        assert all(words in answer for words in ("`cd`", "`/beara_bones`", "the box's second line"))
        again = [f"cd {shlex.quote(str(server.root))}/beara_bones", box.strip().splitlines()[1]]
    assert server.type(*again, first=False).splitlines()[-1] == "1"
    assert server.ask(server.db, ABOUT_ME_SHOWN) == "false "


def test_the_reader_of_step_8_passes_the_about_me_page() -> None:
    """Whoever types the guide in order goes where a line sends them, and reads no further."""
    step = _part("Step 8.")
    (right,) = [line for line in step.splitlines() if line.startswith("- All three are right")]
    assert "About me" in right and "go on to step 10" not in right
    (wrong,) = [line for line in step.splitlines() if line.startswith("- One of them isn't")]
    assert "About me" not in wrong and wrong.endswith("go on to step 9.")
    about = step.split("**The About me page is hidden now.**")[1]
    assert step.index(wrong) < step.index("**The About me page is hidden now.**")
    end = about.strip().splitlines()[-1]
    assert "**Otherwise go on to step 10,**" in end and "leave the page hidden" in end
    # A new Pi comes here from item 8 of its own list, and its item 9 may leave step 10 out. Its reader comes
    # first, as whoever meets step 10 first may well go there.
    assert "item 9" in end and end.index("item 9") < end.index("step 10")
    for words in (TICK, SHOWN, HIDDEN, "doesn't open or refuses to save", "stays hidden"):
        assert words in about, words
    assert "Ask Claude" in about or "asking Claude" in about
    # A new Pi has a step 8 of its own, which sends the reader here to look.
    (new_pi,) = [line for line in _part("After losing the Pi").splitlines() if "as step 8 says" in line]
    assert "About me" in new_pi


# --- Steps 6 to 10: the swap, the way back, and the end ---

SWAP, SWAP_BACK = ("Step 7.", "RENAME"), ("Step 9.", "RENAME")


def test_the_swap_and_the_swap_back_change_the_names(loaded: Server) -> None:
    server = loaded
    shown = server.type(_box("Step 6.", "systemctl stop"), _boxes("Step 6.")[-1])
    assert shown.splitlines()[-3:] == ["inactive"] * 3
    assert server.type(_box(*SWAP)).splitlines()[-1] == "SWAPPED"
    assert server.holds() == {server.db: "the backup", server.before: "the live one"}
    server.type(_box("Step 8.", "systemctl start"))
    services = "beara-web beara-worker beara-dagster.target"
    assert server.calls().endswith(f"sudo systemctl start {services}\nmake publish-marts\n")
    assert server.type(_box(*SWAP_BACK)).splitlines()[-1] == "SWAPPED BACK"
    assert server.holds() == {server.db: "the live one", server.restored: "the backup"}


def test_nothing_is_published_after_a_start_that_failed(server: Server) -> None:
    """As on a Pi without Dagster. Else the answer of `make` would hide that one of the three isn't running."""
    (server.stand_ins / "beara-dagster.target").unlink()
    for box in (_box("Step 8.", "systemctl start"), _box("After losing the Pi", "systemctl start")):
        assert "Unit beara-dagster.target not found" in server.type(box)
    assert "make " not in server.calls()


@pytest.mark.parametrize(("step", "answer"), [(SWAP, "NOT SWAPPED"), (SWAP_BACK, "NOT SWAPPED BACK")])
def test_a_swap_that_fails_leaves_the_live_name(server: Server, step: tuple[str, str], answer: str) -> None:
    """With nothing to put in its place. The first of the two renames works by itself, so it must be undone."""
    server.make_database(server.db, "the live one")
    assert server.type(_box(*step)).splitlines()[-1] == answer
    assert server.holds() == {server.db: "the live one"}


def test_a_swap_while_somebody_is_connected_says_who(loaded: Server) -> None:
    server = loaded
    with server.connect(server.db) as conn:
        conn.execute("SET application_name = 'a forgotten window'")
        shown = server.type(_box(*SWAP))
        assert "is being accessed by other users" in shown
        assert shown.splitlines()[-1] == "NOT SWAPPED"
        assert "a forgotten window" in server.type(_box("Step 7.", "pg_stat_activity"))
    assert server.holds() == {server.db: "the live one", server.restored: "the backup"}


def test_a_step_typed_twice_changes_nothing(loaded: Server) -> None:
    server = loaded
    server.type(_box(*SWAP))
    assert server.type(_box(*SWAP)).splitlines()[-1] == "NOT SWAPPED"
    swapped = {server.db: "the backup", server.before: "the live one"}
    assert server.holds() == swapped
    server.type(_box("Give up", "dropdb"))
    assert server.holds() == swapped
    server.type(_box(*SWAP_BACK))
    assert server.type(_box(*SWAP_BACK)).splitlines()[-1] == "NOT SWAPPED BACK"
    assert server.holds() == {server.db: "the live one", server.restored: "the backup"}


REFUSED = ["ALREADY SWAPPED", "NOT GIVEN UP"]


def _state(server: Server) -> tuple[object, ...]:
    """All that "Give up" can change."""
    copy = {path.name: path.read_bytes() for path in server.copy.iterdir()} if server.copy.exists() else {}
    return server.holds(), server.paused(), copy, server.kept.exists()


@pytest.mark.parametrize("how", ["straight after the swap", "after a swap back that failed", "after the end"])
def test_after_the_swap_giving_up_changes_nothing(loaded: Server, how: str) -> None:
    """The restored copy is the live database by then, so "everything is as it was" would be false."""
    server = loaded
    assert server.type(_box(*SWAP)).splitlines()[-1] == "SWAPPED"
    if how == "after a swap back that failed":  # the reader has left out the item that stops the site
        with server.connect(server.db):
            assert server.type(_box(*SWAP_BACK)).splitlines()[-1] == "NOT SWAPPED BACK"
    elif how == "after the end":
        server.type(*_boxes("Step 10."))
    before = _state(server)
    for _ in range(2):
        assert server.type(_box("Give up", "dropdb")).splitlines()[-2:] == REFUSED
        assert _state(server) == before
    assert (STEP_8 if server.paused() else LATER) in _look(server)[1]
    (answer,) = [line for line in _part("Give up").splitlines() if "`ALREADY SWAPPED`" in line]
    assert "`NOT GIVEN UP`" in answer and STEP_9 in answer and STEP_8 in answer
    assert server.type(_box(*SWAP_BACK), _box("Give up", "dropdb")).splitlines()[-1] == "GIVEN UP"
    assert server.holds() == {server.db: "the live one"} and not server.paused() and not server.copy.exists()


def test_an_older_spare_does_not_stop_giving_up(loaded: Server) -> None:
    """Beside a loaded copy it is no sign of a swap. Without one, the box can't tell, and its answer says so."""
    server = loaded
    server.make_database(server.before, "an older one")
    assert server.type(_box("Give up", "dropdb")).splitlines()[-1] == "GIVEN UP"
    given_up = _state(server)
    assert given_up == ({server.db: "the live one", server.before: "an older one"}, False, {}, False)
    assert server.type(_box("Give up", "dropdb")).splitlines()[-2:] == REFUSED
    assert _state(server) == given_up
    (answer,) = [line for line in _part("Give up").splitlines() if "`ALREADY SWAPPED`" in line]
    assert re.search(r"haven't swapped this time\?.*\(#step-0-sign-in-and-choose-the-backup\), item 2", answer)


def test_giving_up_in_another_folder_changes_nothing(loaded: Server) -> None:
    """There it would miss the pause, which then stays on without a word."""
    server, before = loaded, _state(loaded)
    for folder in ("~", "beara_bones", ".."):
        shown = server.type(f"cd {folder}", _box("Give up", "dropdb"))
        assert "No such file or directory" in shown and shown.splitlines()[-1] == "NOT GIVEN UP"
        assert _state(server) == before
    answers = [line for line in _part("Give up").splitlines() if '"No such file or directory"' in line]
    assert len(answers) == 1 and "`NOT GIVEN UP`" in answers[0]
    assert "(#step-0-sign-in-and-choose-the-backup)" in answers[0]


def test_whoever_only_has_to_start_the_site_goes_back() -> None:
    """Two places send a reader to the first item alone. The next one deletes."""
    starting = _part("Give up").split("\n1. ")[1].split("\n2. ")[0]
    after_the_box = starting.split("```")[-1]
    assert "It prints nothing" in after_the_box and "not found" in after_the_box
    assert re.search(r"\*\*Sent here only [^*]*Go back now", after_the_box)
    for place in (_part("Where am I?"), _part_before_step_0()):
        (line,) = [line for line in place.splitlines() if re.search(r"item 1 of \[Give up\]", line)]
        assert "only item 1 of" in line


def test_only_a_swap_back_that_worked_leads_to_giving_up() -> None:
    items = re.split(r"^(?=\d\. )", _part("Step 9."), flags=re.MULTILINE)[1:]
    (failed,) = [line for line in "".join(items).splitlines() if "- `NOT SWAPPED BACK`" in line]
    assert "Don't go on" in failed
    assert items[-1].startswith("5. **Only after `SWAPPED BACK`") and "(#give-up-before-the-swap)" in items[-1]


def test_giving_up_leaves_no_copy_behind(loaded: Server) -> None:
    server = loaded
    server.type(_box("Step 6.", "systemctl stop"))
    shown = server.type(_box("Give up", "systemctl start"), _box("Give up", "dropdb"), _boxes("Step 6.")[-1])
    assert shown.splitlines()[-4:] == ["GIVEN UP", *["active"] * 3]
    assert server.holds() == {server.db: "the live one"}
    assert not server.copy.exists() and not server.paused()
    assert server.type(_box("Give up", "dropdb")).splitlines()[-1] == "GIVEN UP"  # twice does no harm


def test_giving_up_keeps_the_last_copy_of_a_backup(loaded: Server) -> None:
    """The Pi keeps ten, and every release makes one, so the file can be gone from `backups/` by now."""
    server = loaded
    whole, kept = server.backup.read_bytes(), server.kept / server.backup.name
    server.type(_box(*SWAP), *_boxes("Step 10."))
    server.backup.unlink()
    server.type(_boxes("Step 1.")[0], _box(*SWAP_BACK))
    for _ in range(2):  # the second time, it says the same
        shown = server.type(_box("Give up", "dropdb")).splitlines()
        assert shown[-2:] == [str(kept), "GIVEN UP, COPY KEPT"]
        assert kept.read_bytes() == whole and server.kept.stat().st_mode & 0o777 == 0o700
        assert server.holds() == {server.db: "the live one"}
        assert not server.copy.exists() and not server.paused()
        site, advice = _look(server)
        assert site == "active" and "No restore is under way" in advice and "`~/kept-backups`" in advice
    (answer,) = [line for line in _part("Give up").splitlines() if "- `GIVEN UP, COPY KEPT`" in line]
    assert "personal data" in answer and "Ask Claude before you delete it" in answer
    old_files = _part("After losing the Pi").split("the Pi never deletes the old files")[1]
    assert all("a reminder for 90 days from now" in text for text in (answer, old_files))  # or they stay for good

    # Put back as step 0 says, it can be used again, and the next try clears nothing away.
    back = "cp ~/kept-backups/* backups/"
    assert f"`{back}`" in _part("Step 0.")
    server.type(back)
    assert server.choose().splitlines()[-1] == str(kept)
    assert f"WHOLE: {server.backup.name}" in server.type(*_boxes("Step 2."))
    assert server.type(_box("Give up", "dropdb")).splitlines()[-1] == "GIVEN UP, COPY KEPT"
    assert kept.read_bytes() == server.backup.read_bytes() == whole


@pytest.mark.parametrize("second", ["another", "mistyped"])
def test_choosing_again_keeps_the_last_copy_of_a_backup(server: Server, second: str) -> None:
    """Step 0 clears the copy of the try before, whose file can be gone from `backups/` by now."""
    server.write_backup()
    first, whole = server.backup, server.backup.read_bytes()
    assert server.choose().splitlines()[-1] == server.db  # it prints nothing of its own
    first.unlink()
    server.backup = first.with_name(f"{server.db}-20261227T033000Z.sql.gz")
    server.write_backup(extra="-- another day")
    shown = server.choose("mistyped.sql.gz" if second == "mistyped" else None).splitlines()
    assert shown[-1] == str(server.kept / first.name)
    assert (server.kept / first.name).read_bytes() == whole
    checked = server.type(*_boxes("Step 2.")).splitlines()[-1]
    assert checked == (f"WHOLE: {server.backup.name}" if second == "another" else "BAD: do not use ")


def test_a_copy_that_cannot_be_kept_stays_where_it_is(loaded: Server) -> None:
    server = loaded
    server.backup.unlink()
    server.kept.touch()  # no folder of that name can be made now
    assert server.type(_box("Give up", "dropdb")).splitlines()[-1] == "NOT GIVEN UP"
    copy = server.copy / "backup.sql.gz"
    whole = copy.read_bytes()
    assert server.paused()
    assert LATER not in _look(server)[1]  # there the last box would delete it
    server.backup = server.backup.with_name("another.sql.gz")
    server.write_backup(extra="-- another day")
    server.choose()
    assert copy.read_bytes() == whole


def test_swapping_back_leaves_no_copy_behind(loaded: Server) -> None:
    server = loaded
    server.type(_box(*SWAP))
    server.type(_box(*SWAP_BACK), _box("Give up", "dropdb"))
    assert server.holds() == {server.db: "the live one"}
    assert not server.copy.exists() and not server.paused()


def test_finishing_leaves_no_copy_behind(loaded: Server) -> None:
    server = loaded
    server.type(_box(*SWAP))
    server.type(*_boxes("Step 10."))
    assert not server.paused()
    later = "Later:"
    assert "make backup-db" in _boxes(later)[0]
    assert server.type(_box(later, "dropdb")).splitlines()[-1] == "DELETED"
    server.type(_box(later, "rmdir"))
    assert server.holds() == {server.db: "the backup"}
    assert not server.copy.exists()


def test_the_reader_is_asked_whether_the_trouble_is_over() -> None:
    """A site that opens can still lack what the restore was for. Asked before the end, and before no return."""
    for text in (_part("Step 8.").split("**Only now look")[1], _part("Later:").split("**Now delete")[0]):
        assert "what you restored for is right again" in text


def test_where_am_i_tells_the_states_apart(loaded: Server) -> None:
    server = loaded
    box = "\n".join(_boxes("Where am I?"))
    services = "Site, worker, Dagster: active active active"
    before = ["Pause: ON", "Copy of the backup: there", "Load: not running", "Last load: LOADED", services]
    assert server.type(box).splitlines()[-7:] == [*before, server.db, server.restored]
    server.type(_box("Step 6.", "systemctl stop"), _box(*SWAP))
    shown = server.type(box).splitlines()[-3:]
    assert shown == ["Site, worker, Dagster: inactive inactive inactive", server.before, server.db]
    server.type(_box(*SWAP_BACK), _box("Give up", "dropdb"))
    shown = server.type(box).splitlines()[-6:]
    assert shown[:4] == ["Pause: off", "Copy of the backup: not there", "Load: not running", "Last load: none"]
    assert shown[5:] == [server.db]
    assert not server.copy.exists()


def _advice(names: set[str], load: str, last: str, pause: str, copy: str, step_9: bool = False) -> str:
    """The table of "Where am I?": the first row that fits what the box shows. Each row is taken at its word,
    so "Live and `restored_…`" also fits when the third name is there."""
    facts = {
        "The live name isn't in the list": "live" not in names,
        "`Load: RUNNING`": load == "RUNNING",
        "All three names": names == {"live", "restored", "before"},
        "Live and `before_restore_…`": {"live", "before"} <= names,
        "Live and `restored_…`": {"live", "restored"} <= names,
        "Only live": names == {"live"},
        "`Last load: LOADED`": last == "LOADED",
        "another `Last load`": last != "LOADED",
        "the pause is `ON`": pause == "ON",
        "the pause is `off`": pause == "off",
        "the copy of the backup is there": copy == "there",
        "the copy isn't there": copy == "not there",
        "you were in step 9": step_9,  # only the reader knows
    }
    rows = re.findall(r"^\| (.+?) +\| (.+?) +\|$", _part("Where am I?"), re.MULTILINE)[2:]
    assert len(rows) > 5
    return next(advice for shown, advice in rows if all(facts[words] for words in shown.split(", and ")))


def _look(server: Server) -> tuple[str, str]:
    """Type the box of "Where am I?": the site's own word, and what the table says to do."""
    lines = server.type(*_boxes("Where am I?")).splitlines()[1:]
    shown = dict(line.split(": ", 1) for line in lines if ": " in line)
    known = {server.db: "live", server.restored: "restored", server.before: "before"}
    names = {known[line] for line in lines if line in known}
    advice = _advice(names, shown["Load"], shown["Last load"], shown["Pause"], shown["Copy of the backup"])
    return shown["Site, worker, Dagster"].split()[0], advice


STEP_4, STEP_8, STEP_9 = "#step-4-make-the", "#step-8-start-the", "#step-9-only-if"
LATER = "#later-delete-the"


def test_where_am_i_has_an_answer_for_every_state() -> None:
    spares = [set[str](), {"restored"}, {"before"}, {"restored", "before"}]
    loads, lasts = ("RUNNING", "not running"), ("LOADED", "LOAD FAILED", "none")
    for state in itertools.product(spares, loads, lasts, ("ON", "off"), ("there", "not there"), (True, False)):
        spare, load, last, pause, copy, step_9 = state
        advice = _advice({"live", *spare}, load, last, pause, copy, step_9)
        swapped = spare == {"before"} and last == "LOADED" and load != "RUNNING"
        assert ("You have swapped" in advice) == (swapped and pause == "ON"), state
        assert ("restore is done" in advice) == (swapped and pause == "off"), state
        assert not swapped or "(#after-losing-the-pi)" in advice, state  # a new Pi has a step 8 of its own
        if load == "RUNNING":
            assert "again every few minutes" in advice, state
        elif "before" in spare:
            assert (STEP_8 if swapped and pause == "ON" else LATER) in advice, state
            assert swapped or "keep the copy of the backup" in advice, state
            assert swapped or "(#what-stop-means)" in advice, state  # if the four things there aren't all true
        elif not spare and copy == "there":  # with "LOADED" the reader was in "Later", else the copy is still needed
            assert ("#step-1-pause" in advice) == (last != "LOADED"), state
            assert (LATER in advice) == (last == "LOADED"), state
        elif spare == {"restored"} and step_9:
            assert "#step-9-only-if" in advice, state
        elif spare == {"restored"} and last != "LOADED":  # nothing can be loaded without the copy
            assert ("#step-3-load" in advice) == (copy == "there"), state
            assert ("#give-up-before-the-swap" in advice) == (copy == "not there"), state
        assert "(#what-stop-means)" in _advice(spare, load, last, pause, copy, step_9)  # without the live one
    # Those sent to "Later" are warned there, before the box that makes the Pi delete a backup.
    before_the_backup = _part("Later:").split("make backup-db")[0]
    assert re.search(r"^4\. .*oldest of its ten.*\(#what-stop-means\)", before_the_backup, flags=re.MULTILINE)
    before_the_table = _part("Where am I?").split("| What it shows")[0].split("```")[-1]
    assert "isn't `active`" in before_the_table and "(#give-up-before-the-swap)" in before_the_table


def test_step_3_typed_after_the_swap_makes_nothing(loaded: Server) -> None:
    """By mistake. A new `restored_` database beside the old one had "Give up" say GIVEN UP, and take the pause
    off, although the swap was not finished."""
    server = loaded
    server.type(_box(*SWAP))
    swapped = {server.db: "the backup", server.before: "the live one"}
    shown = server.create_restored().splitlines()
    assert shown[-2:] == ["OLD DATABASE THERE", "NOT CREATED"]
    (answer,) = [line for line in _part("Step 3.").splitlines() if "`OLD DATABASE THERE`" in line]
    assert "(#where-am-i)" in answer and "(#step-0-sign-in-and-choose-the-backup), item 2" in answer
    # The rest of step 3, and then the way out.
    server.type(_box("Step 3.", "dropdb"), _box("Step 3.", "nohup"), "wait")
    assert server.type(_box("Give up", "dropdb")).splitlines()[-1] == "NOT GIVEN UP"
    assert server.holds() == swapped
    assert server.paused() and (server.copy / "backup.sql.gz").exists()
    assert STEP_8 in _look(server)[1]
    assert server.type(_box(*SWAP_BACK)).splitlines()[-1] == "SWAPPED BACK"
    assert server.holds() == {server.db: "the live one", server.restored: "the backup"}


def test_a_new_restore_can_begin_once_the_older_one_is_cleared(server: Server) -> None:
    server.make_database(server.db, "the live one")
    server.make_database(server.before, "an older one")
    assert server.create_restored().splitlines()[-1] == "NOT CREATED"
    assert server.holds() == {server.db: "the live one", server.before: "an older one"}
    server.type(_box("Later:", "dropdb"))
    assert server.create_restored().splitlines()[-1] == "CREATED"


@pytest.mark.parametrize("there", [True, False], ids=["the pause on", "no pause"])
def test_where_am_i_never_guesses_at_the_pause(loaded: Server, there: bool) -> None:
    """In another folder, with the first block typed earlier, it can't see the pause at all."""
    server = loaded
    if not there:
        (server.root / ".deploy-hold").unlink()
    shown = server.type("cd ~", *_boxes("Where am I?"))
    (said,) = [line for line in shown.splitlines() if line.startswith("Pause:")]
    assert said == "Pause: can't tell, type the first block again"
    assert f"Pause: {'ON' if there else 'off'}" in server.type(*_boxes("Where am I?"))
    before_the_table = _part("Where am I?").split("| What it shows")[0].split("```")[-1]
    assert "`Pause: can't tell" in before_the_table


def test_where_am_i_never_calls_an_unfinished_restore_done(loaded: Server) -> None:
    """Swapped and not started yet, with the pause off or with the word of the load gone: step 8 is still to do."""
    server = loaded
    server.type(_box(*SWAP), *_boxes("Step 10."))
    for _ in range(2):
        advice = _look(server)[1]
        assert "You have swapped" not in advice
        assert re.match(r"\*\*[^*]*\?\*\* [^.]*\(#step-8-start-the-site-and-look\)", advice), advice  # the first thing
        server.type(_box("Step 3.", "dropdb"))  # by mistake: it clears the word of the load


def test_an_older_spare_is_not_taken_for_a_swap(server: Server) -> None:
    """An earlier restore left its old database and its log, and the reader has passed over that in step 0."""
    server.make_database(server.db, "the live one")
    server.make_database(server.before, "an older one")
    server.write_backup()
    server.copy.mkdir()
    (server.copy / "load.log").write_text("LOADED\n")
    server.choose()
    server.type(_boxes("Step 1.")[0])
    site, advice = _look(server)
    assert site == "active" and "You have swapped" not in advice and LATER in advice
    # Nor after a load whose new database has been deleted again. Step 3 makes none beside the older one.
    server.make_database(server.restored)
    assert server.load() == "LOADED"
    assert server.type(_box("Step 3.", "dropdb")).splitlines()[-1] == "DELETED"
    assert "You have swapped" not in _look(server)[1]


def test_two_leftovers_end_in_a_clean_start(loaded: Server) -> None:
    """Both old names are there. "Later" deletes the copy of the backup too, so nothing is left to load."""
    server = loaded
    server.make_database(server.before, "an older one")
    box = _box("Step 0.", "; left")
    answer = _part("Step 0.").split("- A name that begins with `before_restore_`")[1].split("\n   - ")[0]
    assert "`restored_`" in answer and "(#give-up-before-the-swap)" in answer
    assert answer.index("oldest of its ten") < answer.index("Do the whole of")  # or it is too late to stop
    server.type(_box("Later:", "dropdb"), _box("Later:", "rmdir"))
    advice = _look(server)[1]
    assert "#give-up-before-the-swap" in advice and "#step-3-load" not in advice
    server.type(_box("Give up", "dropdb"))
    assert server.type(box).splitlines()[-1] == "NOTHING LEFT"


def test_an_older_spare_never_costs_the_last_copy_of_a_backup(loaded: Server) -> None:
    """The copy can be that of the newer restore, and "Later" itself saves a backup, which removes the oldest."""
    server = loaded
    server.make_database(server.before, "an older one")
    server.backup.unlink()
    answer = _part("Step 0.").split("- A name that begins with `before_restore_`")[1].split("\n   - ")[0]
    (doing,) = [line for line in answer.splitlines() if "Do the whole of" in line]
    assert "**but not its last box**" in doing and "(#give-up-before-the-swap)" in doing
    assert "rmdir" in _boxes("Later:")[-1]  # the box that this is about
    server.type(_box("Later:", "dropdb"))
    assert server.type(_box("Give up", "dropdb")).splitlines()[-1] == "GIVEN UP, COPY KEPT"
    assert (server.kept / server.backup.name).exists()
    assert server.type(_box("Step 0.", "; left")).splitlines()[-1] == "NOTHING LEFT"


def test_an_older_spare_never_leaves_the_site_down(loaded: Server) -> None:
    """Found only by the swap: the way out starts the site, deletes the older one, and goes on."""
    server = loaded
    server.make_database(server.before, "an older one")
    shown = server.type(_box("Step 6.", "systemctl stop"), _box(*SWAP))
    assert "already exists" in shown and shown.splitlines()[-1] == "NOT SWAPPED"
    site, advice = _look(server)
    assert site == "inactive" and LATER in advice
    before_the_table = _part("Where am I?").split("| What it shows")[0].split("```")[-1]
    assert "isn't in the list" not in before_the_table  # it is started whatever the list shows
    server.type(_box("Give up", "systemctl start"))
    assert _look(server) == ("active", advice)
    server.type(_box("Later:", "dropdb"))
    assert STEP_4 in _look(server)[1]
    assert server.holds() == {server.db: "the live one", server.restored: "the backup"}


@pytest.mark.parametrize("how", ["signed in again", "in another folder"])
def test_without_the_name_every_database_command_refuses(loaded: Server, how: str) -> None:
    server = loaded
    server.make_database(server.before, "an older one")
    holds = server.holds()
    before = []
    if how == "in another folder":  # the first block found no .env, so the name is empty
        (server.stand_ins / "project").write_text(f"{server.home}\n")
        before = [_first_block()]
    needs = r"sudo -u|dbshell|site \"|DB|\bkeep\b"  # the name, or what the first block sets up with it
    boxes = [box for box in _all_boxes() if re.search(needs, box) and box != _first_block()]
    assert len(boxes) > 10
    for box in boxes:
        shown = server.type(*before, box, first=False, folder=server.root)
        assert "type the first block again" in shown, box
        assert not re.search(r"^(LOADED|CREATED|READY|SWAPPED|DELETED|GIVEN UP|NOTHING LEFT)", shown, re.MULTILINE), box
    assert "postgres" not in server.calls()
    assert server.holds() == holds
    assert server.paused() and (server.copy / "backup.sql.gz").exists()


# --- After losing the Pi: the parts of the guide that set up a new one ---


def test_every_place_for_the_database_users_name_is_listed() -> None:
    """On a new Pi it must be the old one's name, wherever the setting up types it."""
    guide = (REPO / "docs/deployment.md").read_text()
    setting_up = "\n".join(_boxes_in(guide.split("\n## Requirements\n")[1].split("\n## Updating\n")[0]))
    places = set(re.findall(r"(?<!\S)(?=(\S+)[ =]beara_bones(?![\w./]))", setting_up))
    users = {"--pwprompt", "OWNER", "-U", "DB_USER", "-O"}
    assert places == users | {"DATABASE", "DB_NAME", "beara_bones", "Description"}  # and names of other things
    (listed,) = [line for line in _part("After losing the Pi").splitlines() if "database user the old name" in line]
    assert [place for place in sorted(users | {"~/.pgpass"}) if place not in listed] == []


def test_no_question_in_the_setting_up_swallows_the_next_line() -> None:
    """Some terminals type a pasted box line by line. The next line would become the database user's password."""
    guide = (REPO / "docs/deployment.md").read_text()
    lines = [
        (line, following)
        for box in _boxes_in(guide.split("\n## Requirements\n")[1].split("\n## Updating\n")[0])
        for line, following in itertools.pairwise([*box.strip().splitlines(), ""])
        if re.search(r"--pwprompt|createsuperuser|changepassword", line)
    ]
    assert len(lines) >= 2
    assert [line for line, following in lines if following and not line.endswith("&&")] == []


def test_a_stolen_pi_takes_every_key_with_it() -> None:
    """The guide names each of them in plain words. A new one in the settings has to be added there, and here."""
    kuma = ("BACKUP_PUSH_URL", "DEPLOY_PUSH_URL", "RESTORE_TEST_PUSH_URL", "UPTIME_KUMA_PUSH_URL")
    named = [
        ("RapidAPI key", ("RAPIDAPI_KEY",)),
        ("Telegram token", ("TELEGRAM_BOT_TOKEN",)),
        ("push addresses of Uptime Kuma", kuma),
        ("database password", ("DB_PASSWORD",)),
        ("site's secret key", ("DJANGO_SECRET_KEY",)),
        ("keys of the file store", ("S3_ACCESS_KEY", "S3_SECRET_KEY")),
    ]
    example = (REPO / ".env.example").read_text()
    settings = re.findall(r"^(?:# )?(\w+(?:_KEY|_PASSWORD|_TOKEN|_PUSH_URL))=", example, flags=re.MULTILINE)
    assert sorted(settings) == sorted(setting for _, those in named for setting in those)
    before_the_items = re.split(r"^1\. ", _part("After losing the Pi"), flags=re.MULTILINE)[0]
    stolen = before_the_items.split("**Was the Pi stolen")[1]
    assert "Ask Claude the same day" in stolen
    for words in (*(words for words, _ in named), "key of the off-site storage"):
        assert words in stolen
    assert stolen.index("First copy your backups") < stolen.index("RapidAPI")  # the thief can delete those off-site
    assert "Keep the passwords of the off-site encryption" in stolen
    assert re.search(r"password of every account before the swap.*\(#step-4-[^)]*\), item 3", stolen)


def test_a_new_pi_never_swaps_back() -> None:
    """Its old database is the empty one, and swapping back ends with deleting the restored one."""
    before_the_boxes = _part("Step 9.").split("```")[0]
    (warning,) = [line for line in before_the_boxes.splitlines() if "(#after-losing-the-pi)" in line]
    assert "(#what-stop-means)" in warning


def test_a_new_pi_that_deploys_by_itself_is_paused() -> None:
    items = re.split(r"^(?=\d+\. )", _part("After losing the Pi"), flags=re.MULTILINE)[1:]
    (begin,) = [item for item in items if "leave out step 1," in item]
    assert "unless self-deploying is set up already" in begin
    assert "Leave out step 10, if you left out step 1" in items[-1]  # or the pause would stay on


def test_the_file_with_every_key_is_closed_to_others(tmp_path: Path) -> None:
    guide = (REPO / "docs/deployment.md").read_text()
    lines = "\n".join(_boxes_in(guide.split("\n## 1. Configure the app\n")[1].split("\n## ")[0])).splitlines()
    (making,) = [line for line in lines if ".env.example" in line]
    (tmp_path / ".env.example").write_text("KEY=\n")
    _type_plainly(f"cd {shlex.quote(str(tmp_path))}", "umask 022", making)
    assert (tmp_path / ".env").stat().st_mode & 0o777 == 0o600


def test_a_new_pi_sends_nothing_off_site_before_the_restore() -> None:
    """Setting that part up runs it once: the empty database would become the newest backup."""
    items = re.split(r"^(?=\d+\. )", _part("After losing the Pi"), flags=re.MULTILINE)[1:]
    later = ["(#off-site-backups-and-the-restore-test)", "(#self-deploying)"]
    (setting_up,) = [item for item in items if "(#requirements)" in item]
    assert "Leave out" in setting_up and all(link in setting_up for link in later)
    assert all(link in items[-1] for link in later)
    # The old copies are fetched before that, by a part of its own.
    assert "\n### Restoring from off-site\n" in (REPO / "docs/deployment.md").read_text()
    assert "(#restoring-from-off-site)" in items[0]
    assert not any(link in item for item in items if item not in (setting_up, items[-1]) for link in later)


def test_the_file_that_a_new_pi_asks_for_is_saved_beforehand() -> None:
    """rclone's configuration goes with the old Pi, unless the part that made it says to keep it."""
    guide = (REPO / "docs/deployment.md").read_text()
    show = 'nano "$(rclone config file | tail -n 1)"'
    setting_up = guide.split("**1. The destination.**")[1].split("**2. ")[0]
    assert "password manager" in setting_up and "Save rclone's configuration file there too" in setting_up
    assert f"`{show}`" in setting_up and show in guide.split("\n### Restoring from off-site\n")[1].split("\n## ")[0]


def _type_plainly(*lines: str) -> str:
    """What a new shell answers. No server is needed for a box that only looks at files."""
    return subprocess.run(["bash", "-ic", "\n".join(lines)], capture_output=True, text=True, check=False).stdout


def test_the_name_of_the_off_site_folder_may_have_a_space() -> None:
    guide = (REPO / "docs/deployment.md").read_text()
    boxes = _boxes_in(guide.split("\n### Restoring from off-site\n")[1].split("\n## ")[0])
    named = [box.replace("offsite:beara", "offsite:my copies") for box in boxes if "offsite:beara" in box]
    assert len(named) == 3
    tell = 'rclone() { printf "[%s]" "$@"; }'
    shown = _type_plainly(tell, *named, 'echo "[$R]"')
    assert re.findall(r"\[offsite:my copies(.*?)\]", shown) == ["", "/db", ""]


def test_the_database_backups_are_brought_from_a_drive(tmp_path: Path) -> None:
    """Whatever folder they are in, and nothing else that a copy of a whole disk holds."""
    find = _box("After losing the Pi", 'find "/mnt/drive"')
    drive, home = tmp_path / "My Passport", tmp_path / "home"
    names = ["beara_bones-20261228T033000Z.sql.gz", "beara_bones-20261227T033000Z.sql.gz"]
    others = ["other/20261228.sql.gz", "beara_bones/backups/beara_bones-20261228T033000Z.sql.gz.partial"]
    for name in (f"disk/srv/beara_bones/backups/{names[0]}", f"by hand/{names[1]}", *others):
        (drive / name).parent.mkdir(parents=True, exist_ok=True)
        (drive / name).write_text(name)
    (home / "old-backups").mkdir(parents=True)
    # In a backup of the whole disk many folders are closed to this user, and find then ends in an error.
    closed = "find() { command find \"$@\"; echo 'find: Permission denied' >&2; return 1; }"
    box = find.replace("/mnt/drive", str(drive))
    shown = _type_plainly("exec 2>&1", closed, f"HOME={shlex.quote(str(home))}", box)
    assert shown.split() == sorted(path.name for path in (home / "old-backups").iterdir()) == sorted(names)


def test_a_drive_that_the_pi_has_not_opened_stops_the_reader(tmp_path: Path) -> None:
    """A Pi without a desktop may not open a drive by itself. Then it has no folder to type, in either place."""
    items = re.split(r"^(?=\d+\. )", _part("After losing the Pi"), flags=re.MULTILINE)[1:]
    (finding,) = [line for line in items[0].splitlines() if "`lsblk`" in line]
    assert re.search(r"hasn't opened[^.]*\. \[Stop\]\(#what-stop-means\)", finding)
    (again,) = [line for item in items[1:] for line in item.splitlines() if "in place of `/mnt/drive`" in line]
    assert "as item 1 says" in again
    # Whoever types a folder all the same, one that isn't there, gets nothing to go on with.
    boxes = [box.replace("/mnt/drive", str(tmp_path / "not-there")) for box in _boxes_in("".join(items))]
    copy, chosen, search = (box for box in boxes if "not-there" in box or "SEARCHED" in box)
    (tmp_path / "old-backups").mkdir()
    assert _type_plainly(f"HOME={shlex.quote(str(tmp_path))}", copy) == ""
    assert _type_plainly(chosen, search) == "SEARCHED\n"


def test_a_drive_tells_plain_football_files_from_a_stores_own_folders(tmp_path: Path) -> None:
    """Plain files can be copied into the new store. Out of a store's own folders nobody can copy a file."""
    chosen, search = (_box("After losing the Pi", words) for words in ('R="/mnt/drive"', "SEARCHED"))
    page = "raw/api_football/fixtures/league=39/season=2024/pulled_at=20261228T214500Z/page-001.json"

    def answer(drive: str) -> list[str]:
        (tmp_path / drive).mkdir(exist_ok=True)
        return _type_plainly(chosen.replace("/mnt/drive", str(tmp_path / drive)), search).splitlines()

    def put(name: str) -> None:
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).touch()

    put(f"My Passport/my copies/football/{page}")
    put("My Passport/my copies/football/raw/another-page.json")
    put("My Passport/my copies/football/crests/team_1.png")
    line, last = answer("My Passport")
    assert last == "SEARCHED"
    # The line can be typed as it stands: it is what the box for copying asks for.
    assert _type_plainly(line, 'echo "$R"').strip() == str(tmp_path / "My Passport/my copies")

    put("garage/disk/store/meta/node_key")
    put("garage/disk/store/data/a3/5f/a35f00")
    assert answer("garage") == [f"GARAGE: {tmp_path}/garage/disk/store/meta", "SEARCHED"]

    put(f"minio/disk/football/{page}/xl.meta")  # another store's: here the page is a folder
    assert answer("minio") == ["SEARCHED"]
    assert answer("empty") == ["SEARCHED"]
    assert _type_plainly("unset R", search) == ""  # after a new sign-in


def test_a_folders_name_on_a_drive_is_never_a_command(tmp_path: Path) -> None:
    """The guide has the reader type the line that the search prints, and anybody may have named the folder."""
    chosen, search = (_box("After losing the Pi", words) for words in ('R="/mnt/drive"', "SEARCHED"))
    drive, harm = tmp_path / "drive", tmp_path / "harm"
    orders = f"touch {str(harm).replace('/', '${HOME:0:1}')}"  # a name can't hold a slash, and needn't
    for name in (f"$({orders})", f"`{orders}`", f'"; {orders}; "', f"'; {orders}; '", "it's !! a b  "):
        folder = drive / name
        (folder / "football/raw").mkdir(parents=True)
        (folder / "football/raw/page.json").touch()
        line, last = _type_plainly("HOME=/", chosen.replace("/mnt/drive", str(drive)), search).splitlines()
        assert line.startswith("R=") and last == "SEARCHED"
        typed = _type_plainly("HOME=/", line, 'printf "%s" "$R"')
        assert not harm.exists(), line
        assert typed == str(folder)
        shutil.rmtree(folder)


def test_every_answer_of_the_search_has_its_advice() -> None:
    items = re.split(r"^(?=\d+\. )", _part("After losing the Pi"), flags=re.MULTILINE)
    (item,) = [item for item in items if "SEARCHED" in item]
    assert "item 6" not in item  # item 8 sends the reader here too, after the swap
    plain, garage, nothing, other = re.findall(r"^   - (.*)$", item, flags=re.MULTILINE)
    assert "`R=`" in plain and "(#restoring-from-off-site)" in plain and "(#what-stop-means)" not in plain
    assert "`GARAGE:`" in garage and "(#what-stop-means)" in garage and "(#2-object-storage)" in garage
    assert "`SEARCHED`" in nothing and "(#what-stop-means)" in nothing
    assert "Anything else" in other and "(#what-stop-means)" in other


def test_only_a_store_without_usable_files_sends_the_reader_back_for_them() -> None:
    """By the last item but one the names are swapped, so only the football files and the rebuild are left to do."""
    items = re.split(r"^(?=\d+\. )", _part("After losing the Pi"), flags=re.MULTILINE)
    (item,) = [item for item in items if "&& make rebuild-football" in item]
    (says,) = re.findall(r"If it says ([^:]+) instead, [^:]+: do item 5, and then only `make rebuild-football`", item)
    words = re.findall(r'"([^"]+)"', says)
    for loaded, empty, skipped, failed in itertools.product((0, 1, 10), repeat=4):
        lists = ([(39, 2025)] * count for count in (empty, skipped, failed))
        line = BatchReport(0, 0, loaded, *lists).summary(check_only=False)
        sent_back = all(re.search(rf"(?<!\d){re.escape(word)}", line) for word in words)
        if loaded + empty + skipped + failed:  # with none at all there is no report
            assert sent_back == (loaded + empty + failed == 0), line
    (copied,) = [line for line in (REPO / "docs/deployment.md").read_text().splitlines() if "- `COPIED`" in line]
    assert "item 6" in copied and "item 8" in copied


# --- Rules for the words of the boxes ---


def _commands(box: str) -> list[list[str]]:
    """The box's commands, one list of words for each, cut at `&&`, `||`, `|`, `;`, `&` and brackets."""
    lexer = shlex.shlex(box.replace("\n", ";"), posix=True, punctuation_chars=True)
    lexer.whitespace_split, lexer.commenters = True, ""
    commands: list[list[str]] = [[]]
    for word in lexer:
        if set(word) <= set("&|;(){}"):
            commands.append([])
        else:
            commands[-1].append(word)
    return [command for command in commands if command]


def test_the_rules_for_every_box() -> None:
    boxes = _all_boxes()
    assert len(boxes) > 25
    for box in boxes:
        lines = box.strip().splitlines()
        # A question, such as sudo's for the password, would swallow the next line.
        assert not any(re.search(r"\bsudo\b|changepassword", line) for line in lines[:-1]), box
        # psql's own commands could open another database (\c), or run a file or a program (\i, \!).
        assert set(re.findall(r"\\(\w+|!)", box)) <= {"gexec"}, box
        for line in lines if box != _first_block() else []:
            if re.search(r"sudo -u|dbshell|DB_NAME|\bsite ", line):
                assert "${DB:?type the first block again}" in line, line
            if re.search(r"psql|dbshell", line) and "SELECT" in line and "gexec" not in line:
                assert "-P pager=off" in line, line  # a phone can't easily leave a pager
        for command in _commands(box):
            if command[0] == "rm":
                assert not re.search(r"[*?$\[]", " ".join(command)), command  # each file by its name
                assert all(option == "-f" for option in command[1:] if option.startswith("-")), command
            if "sudo" in command and "systemctl" not in command and command[:3] != ["sudo", "apt", "install"]:
                _only_the_list_of_databases(command)


def _only_the_list_of_databases(command: list[str]) -> None:
    """The administrator creates, renames, deletes and lists databases, and never opens the restored one."""
    assert command[:3] == ["sudo", "-u", "postgres"], command
    tool, words = command[3], command[4:]
    if tool == "dropdb":
        assert [word for word in words if not word.startswith("-")][0].startswith(("restored_", "before_restore_"))
        return
    assert tool == "psql" and "-X" in words, command
    while words:
        option = words.pop(0)
        assert option in {"-X", "-q", "-x", "-At", "-v", "-P", "-c", "--single-transaction"}, command
        if option in {"-v", "-P", "-c"}:
            words.pop(0)


# Databases that a guide may delete although their names don't begin like a spare one's, and why.
THROWAWAY = {
    "rehearsal_src": "made and deleted by the rehearsal on a laptop",
    "rehearsal_dst": "made and deleted by the rehearsal on a laptop",
    "nextcloud": "another program's old database, in MariaDB",
}


def test_no_box_in_any_guide_deletes_the_live_database() -> None:
    """Plans and records are left out: nobody follows them."""
    guides = [
        path
        for path in sorted((REPO / "docs").rglob("*.md"))
        if not path.is_relative_to(REPO / "docs/superpowers") and not path.is_relative_to(REPO / "docs/releases")
    ]
    assert REPO / "docs/runbooks/archive/mariadb-to-postgres.md" in guides
    found = []
    for path in guides:
        text = path.read_text()
        code = _boxes_in(text) + re.findall(r"`([^`\n]+)`", text)
        for piece in code:
            piece = re.sub(r"\$\{DB:\?[^}]*\}", "$DB", piece)
            names = re.findall(r"\bDROP\s+DATABASE\s+(?:IF\s+EXISTS\s+)?[\\\"'`]*([\w$]*)", piece, re.IGNORECASE)
            names += re.findall(r"\bdropdb\b(?:\s+-\S+)*\s+[\"']?([\w$]*)", piece)
            found += [(path.name, name) for name in names]
    wrong = [(guide, name) for guide, name in found if name not in {"restored_$DB", "before_restore_$DB", *THROWAWAY}]
    assert not wrong
    assert {name for _, name in found} == {"restored_$DB", "before_restore_$DB", *THROWAWAY}
