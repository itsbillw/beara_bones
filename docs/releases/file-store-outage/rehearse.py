#!/usr/bin/env python3
"""Rehearse what the site does when its file store is stuck, slow or switched off. Results: rehearsal.md.

    scripts/with_garage.sh uv run python docs/releases/file-store-outage/rehearse.py FOLDER [CONDITION ...]

FOLDER holds the code to run: `.` for this checkout, or an unpacked copy of another version. Without
conditions it does them all, except "going-back", which also needs `--old FOLDER`, the version to go back to.
It needs Docker, and the Postgres of `make db-up`. One run at a time: a second one would spoil the times.

The site runs as docs/deployment.md says, with the production settings, on the demo league. Its files are in
a throwaway Garage, behind a small relay that makes the answers slow.

It can't touch a live site. It refuses to start where there is a `.env`, gives the site every setting itself,
and makes a database, a cache and a media folder of its own, which it removes. It listens on 127.0.0.1 only,
and pauses and stops only the Garage that scripts/with_garage.sh started for it. Telegram isn't set up, so
the messages go to the site's log, where they are counted.
"""

import argparse
import hashlib
import html
import http.client
import io
import json
import os
import re
import secrets
import shutil
import signal
import socket
import statistics
import subprocess  # nosec B404
import sys
import tempfile
import threading
import time
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import psycopg
import requests
from minio import Minio
from PIL import Image
from psycopg import sql

REPO = Path(__file__).resolve().parents[3]
PAGE = "/data?league=990000"
TEAMS = range(990001, 990021)  # the demo league's, from seed_demo_football
VISITORS = 4  # who ask for the page with each lot of badges: which of the two processes answers is chance

LIMIT = 5.0  # seconds: the slowest that a football page may be, by the design
USUAL = 1.0  # seconds: a page this quick counts as "as fast as healthy"
GIVE_UP = 120.0  # seconds: when a condition is cut off
WATCH = 75.0  # seconds: the site's pause of a minute, and its next try
BACK = 120.0  # seconds between the store's return and the first visit
PATIENCE = 30.0  # seconds: how long the member waits for the vault while the store is stuck
UPLOAD = 25 * 1024 * 1024  # bytes: the most that the vault takes

# The Postgres of `make db-up`. Only a database that this script has just made there is used, and removed.
POSTGRES: dict[str, Any] = dict(host="127.0.0.1", port=5432, user="beara", password="beara")  # nosec B106

SAME = "saved, and the same when opened again"

Fingerprint = dict[int, str]


def say(text: str) -> None:
    print(text, file=sys.stderr, flush=True)


# --- The relay between the site and Garage ---


class Relay(ThreadingHTTPServer):
    """Passes each question on to Garage, and holds the answer back for as long as it is told."""

    daemon_threads = True
    request_queue_size = 128  # with the usual 5, a rush of badges would wait for the relay, not for the store

    def __init__(self, garage: str) -> None:
        super().__init__(("127.0.0.1", 0), _Question)
        self.garage = garage
        self.delay = 0.0
        self.piece_delay = 0.0  # more, for each piece of a big file
        self.asked: list[str] = []
        self.thread = threading.Thread(target=self.serve_forever, daemon=True)
        self.thread.start()

    @property
    def address(self) -> str:
        return f"http://127.0.0.1:{self.server_port}"

    def pieces(self) -> int:
        return sum("partNumber=" in asked for asked in self.asked)

    def switch_off(self) -> None:
        """Nobody at the address any more, as when the store is off."""
        self.shutdown()
        self.server_close()

    def handle_error(self, request: Any, client_address: Any) -> None:
        # The site hangs up when it has waited long enough, and a stopped Garage does too.
        if not isinstance(sys.exception(), OSError | http.client.HTTPException):
            super().handle_error(request, client_address)


class _Question(BaseHTTPRequestHandler):
    server: Relay
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:
        """The base class would write every question to stderr."""

    def _pass_on(self) -> None:
        self.server.asked.append(f"{self.command} {self.path}")
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        garage = http.client.HTTPConnection(self.server.garage)
        try:
            # The headers are signed, the address the site used among them, so they go on as they are.
            garage.putrequest(self.command, self.path, skip_host=True, skip_accept_encoding=True)
            for name, value in self.headers.items():
                garage.putheader(name, value)
            garage.endheaders(body or None)
            answer = garage.getresponse()
            content = answer.read()
        finally:
            garage.close()
        time.sleep(self.server.delay + (self.server.piece_delay if "partNumber=" in self.path else 0))
        self.send_response_only(answer.status, answer.reason)
        for name, value in answer.getheaders():
            if name.lower() not in ("connection", "content-length", "transfer-encoding"):
                self.send_header(name, value)
        length = answer.getheader("Content-Length") if self.command == "HEAD" else str(len(content))
        self.send_header("Content-Length", length or "0")
        self.end_headers()
        self.wfile.write(content)

    do_GET = do_HEAD = do_PUT = do_POST = do_DELETE = _pass_on


# --- Garage ---


class Garage:
    """The throwaway store of scripts/with_garage.sh."""

    def __init__(self) -> None:
        names = ("TEST_STORE_ENDPOINT", "TEST_STORE_ACCESS_KEY", "TEST_STORE_SECRET_KEY", "TEST_STORE_CONTAINER")
        missing = [name for name in names if not os.environ.get(name)]
        if missing:
            sys.exit(f"Run it through scripts/with_garage.sh: {', '.join(missing)} not set.")
        endpoint, self.access_key, self.secret_key, self._container = (os.environ[name] for name in names)
        self.address = urlsplit(endpoint).netloc
        if not self.address.startswith("127.0.0.1:") or not self._container.startswith("beara-garage-"):
            sys.exit("This isn't the throwaway Garage of scripts/with_garage.sh, so I won't touch it.")

    def _docker(self, command: str) -> None:
        subprocess.run(["docker", command, self._container], check=True, stdout=subprocess.DEVNULL)  # nosec B603 B607

    def pause(self) -> None:
        self._docker("pause")

    def unpause(self) -> None:
        self._docker("unpause")

    def stop(self) -> None:
        self._docker("stop")

    def fill(self) -> None:
        """A badge for each team, with a colour of its own, about as big as the real ones."""
        client = Minio(self.address, self.access_key, self.secret_key, secure=False, region="garage")
        for bucket in ("football", "learning"):
            if not client.bucket_exists(bucket):
                client.make_bucket(bucket)
        for team in TEAMS:
            noise = Image.frombytes("RGB", (150, 150), os.urandom(150 * 150 * 3))
            colour = Image.new("RGB", (150, 150), f"hsl({(team - TEAMS[0]) * 18}, 80%, 45%)")
            png = io.BytesIO()
            Image.blend(colour, noise, 0.3).save(png, "PNG")
            client.put_object("football", f"crests/team_{team}.png", io.BytesIO(png.getvalue()), len(png.getvalue()))


# --- The site ---


@dataclass
class Bench:
    """What every site of a run shares: a folder and a database of its own, the store and the relay."""

    folder: Path
    garage: Garage
    relay: Relay
    database: str
    member_password: str = field(default_factory=lambda: secrets.token_urlsafe(24))
    site_key: str = field(default_factory=lambda: secrets.token_urlsafe(50))

    @property
    def cache(self) -> Path:
        return self.folder / "cache"

    def environment(self, code: Path) -> dict[str, str]:
        """All that the site and its commands read. Only the way to the programs comes from outside."""
        return {
            "PATH": os.environ["PATH"],
            "HOME": str(self.folder / "home"),
            "TMPDIR": str(self.folder / "tmp"),
            "LANG": "C.UTF-8",
            # First in line, so that `football` and the rest are the ones in `code`, not this checkout's.
            "PYTHONPATH": os.pathsep.join(map(str, (self.folder / "settings", code / "beara_bones", code))),
            "PYTHONDONTWRITEBYTECODE": "1",
            "DJANGO_SETTINGS_MODULE": "rehearsal_settings",
            "DJANGO_SECRET_KEY": self.site_key,
            "ALLOWED_HOSTS": "127.0.0.1",
            "DB_NAME": self.database,
            "DB_USER": POSTGRES["user"],
            "DB_PASSWORD": POSTGRES["password"],
            "DB_HOST": POSTGRES["host"],
            "DB_PORT": str(POSTGRES["port"]),
            "S3_ENDPOINT": self.relay.address,
            "S3_ACCESS_KEY": self.garage.access_key,
            "S3_SECRET_KEY": self.garage.secret_key,
            "S3_REGION": "garage",
            "S3_SECURE": "false",
            "S3_FOOTBALL_BUCKET": "football",
            "S3_LEARNING_BUCKET": "learning",
            "FOOTBALL_DUCKDB_PATH": str(self.folder / "football.duckdb"),
            "PIPELINE_LOCK_FILE": str(self.folder / "refresh.lock"),
            "LEARNING_MAX_UPLOAD_MB": "25",
            "LEARNING_INVITE_EXPIRY_DAYS": "7",
            "LOG_LEVEL": "INFO",
            "RELEASE_ID": "rehearsal",
            "TASK_WORKER": "false",
            "CSP_REPORT_ONLY": "false",
            # Empty, so that nothing outside this computer is called.
            **dict.fromkeys(
                (
                    "TELEGRAM_BOT_TOKEN",
                    "TELEGRAM_CHAT_ID",
                    "RAPIDAPI_KEY",
                    "UPTIME_KUMA_URL",
                    "UPTIME_KUMA_PUSH_URL",
                    "BACKUP_PUSH_URL",
                    "RESTORE_TEST_PUSH_URL",
                    "DEPLOY_PUSH_URL",
                    "NETDATA_URL",
                    "BACKUP_REMOTE",
                    "RESTORE_TEST_DB_NAME",
                    "DAGSTER_HOME",
                ),
                "",
            ),
        }

    def run(self, code: Path, *command: str, **extra: str) -> str:
        done = subprocess.run(  # nosec B603
            [sys.executable, *command],
            cwd=code / "beara_bones",
            env={**self.environment(code), **extra},
            capture_output=True,
            text=True,
        )
        if done.returncode:
            sys.exit(f"{' '.join(command[:2])} failed:\n{done.stdout[-2000:]}\n{done.stderr[-4000:]}")
        return done.stdout

    def set_up(self, code: Path) -> None:
        for name in ("home", "tmp", "settings"):
            (self.folder / name).mkdir()
        (self.folder / "settings" / "rehearsal_settings.py").write_text(
            "from beara_bones.settings.prod import *\n"
            "SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = False\n"  # the member's browser here has no HTTPS
            f"STATIC_ROOT = {str(self.folder / 'static')!r}\n"
            f"MEDIA_ROOT = {str(self.folder / 'media')!r}\n"
            # Every cache that this version has, each in a folder with its name, as in the project's settings.
            "for _name, _cache in CACHES.items():\n"
            f"    _cache['LOCATION'] = {str(self.cache)!r} + ('' if _name == 'default' else f'/{{_name}}')\n"
        )
        self.check(code)
        say("Making the badges, the database and the demo league")
        self.garage.fill()
        self.run(code, "manage.py", "migrate", "--verbosity", "0")
        self.run(code, "manage.py", "collectstatic", "--noinput", "--verbosity", "0")
        self.run(code, "manage.py", "seed_demo_football", "--force")
        make_member = (
            "import os; from django.contrib.auth.models import User; "
            "User.objects.create_user('rehearsal', password=os.environ['MEMBER_PASSWORD'])"
        )
        self.run(code, "manage.py", "shell", "-c", make_member, MEMBER_PASSWORD=self.member_password)

    def check(self, code: Path) -> None:
        """Stop unless the site would run the code in `code`, with the settings above."""
        ask = (
            "import django; django.setup(); import json, football, home; from django.conf import settings as s; "
            "d = s.DATABASES['default']; print(json.dumps([football.__file__, home.__file__, d['NAME'], d['HOST'], "
            "str(s.MEDIA_ROOT), s.ERROR_ALERTS, s.DEBUG, *(str(c['LOCATION']) for c in s.CACHES.values())]))"
        )
        answer = json.loads(self.run(code, "-c", ask).splitlines()[-1])
        files, ours, caches = answer[:2], answer[2:7], answer[7:]
        if (
            ours != [self.database, "127.0.0.1", str(self.folder / "media"), True, False]
            or not all(Path(file).is_relative_to(code) for file in files)
            or not all(Path(cache).is_relative_to(self.cache) for cache in caches)
        ):
            sys.exit(f"The site wouldn't run on what I made for it, so I stop here: {answer}")


def _cache_of(code: Path) -> dict[str, int]:
    """What the version's own cache folder holds, and when each part last changed. Nothing here may touch it."""
    folder = code / "beara_bones" / "cache"
    return {str(path): path.stat().st_mtime_ns for path in (folder, *folder.rglob("*")) if path.exists()}


@contextmanager
def bench(code: Path) -> Iterator[Bench]:
    name = f"beara_rehearsal_{secrets.token_hex(6)}"
    folder = Path(tempfile.mkdtemp(prefix="beara-rehearsal-"))
    created = False
    try:
        garage = Garage()
        _database("CREATE DATABASE {}", name)
        created = True
        made = Bench(folder, garage, Relay(garage.address), name)
        made.set_up(code)
        yield made
    finally:
        for number in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):  # a second Ctrl-C mustn't stop the tidying up
            signal.signal(number, signal.SIG_IGN)
        if created:
            _database("DROP DATABASE {} WITH (FORCE)", name)
        shutil.rmtree(folder, ignore_errors=True)


def _database(statement: str, name: str) -> None:
    with psycopg.connect(**POSTGRES, dbname="postgres", autocommit=True) as connection:
        connection.execute(sql.SQL(statement).format(sql.Identifier(name)))


@dataclass
class Visit:
    """What the visitors got who asked for all the badges and the page together."""

    page: float | None  # seconds that the slowest page took; None if one never came
    real: int  # how many badges weren't initials
    badges: float | None  # seconds until the last badge or initials were there; None if one never came


class Site:
    """The site on a web server of its own, and what is asked of it."""

    def __init__(self, bench: Bench, code: Path) -> None:
        self.bench = bench
        with socket.socket() as free:
            free.bind(("127.0.0.1", 0))
            port = free.getsockname()[1]
        self.address = f"http://127.0.0.1:{port}"
        self.log = bench.folder / f"site-{port}.log"
        self.read_to = 0
        # As docs/deployment.md starts it.
        granian = Path(sys.executable).with_name("granian")
        command = [str(granian), "--interface", "wsgi", "--workers", "2", "--blocking-threads", "4"]
        command += [
            "--respawn-failed-workers",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "beara_bones.wsgi:application",
        ]
        with self.log.open("wb") as log:
            self.server = subprocess.Popen(  # nosec B603
                command,
                cwd=code / "beara_bones",
                env=bench.environment(code),
                stdout=log,
                stderr=subprocess.STDOUT,
                start_new_session=True,  # a group of its own, to stop with all its processes
            )

    def wait_until_up(self) -> None:
        for _ in range(60):
            try:
                self.get("/healthz", 5)
                return
            except requests.RequestException, RuntimeError:
                time.sleep(0.5)
        sys.exit(f"The site didn't start:\n{self.log.read_text()[-4000:]}")

    def stop(self) -> None:
        """Ask it to stop, then make sure: threads that wait for a stuck store would keep it going."""
        for number, patience in ((signal.SIGTERM, 5), (signal.SIGKILL, 5)):
            try:
                os.killpg(self.server.pid, number)
                self.server.wait(patience)
            except ProcessLookupError, subprocess.TimeoutExpired:
                continue

    def session(self) -> requests.Session:
        """A visitor who comes in through NGINX over HTTPS. Each has a connection of its own."""
        session = requests.Session()
        session.trust_env = False  # no proxy, whatever this computer uses
        session.headers.update({"X-Forwarded-Proto": "https", "X-Real-IP": "127.0.0.1"})
        session.headers["Referer"] = self.address.replace("http:", "https:") + "/"
        return session

    def get(self, path: str, patience: float) -> requests.Response:
        with self.session() as session:
            answer = session.get(self.address + path, timeout=max(patience, 0.1))
        if answer.status_code != 200:
            raise RuntimeError(f"{path} answered {answer.status_code}")
        return answer

    def _timed(self, path: str, until: float) -> tuple[requests.Response, float] | None:
        """The answer and the seconds it took, or None if it hadn't come by ``until``."""
        began = time.monotonic()
        try:
            return self.get(path, until - began), time.monotonic() - began
        except requests.Timeout:
            return None

    def visit(self, until: float) -> Visit:
        """Ask for every badge at once and, right behind them, for the page."""
        with ThreadPoolExecutor(len(TEAMS) + VISITORS) as pool:
            badges = [pool.submit(self._timed, f"/data/crest/{team}/", until) for team in TEAMS]
            time.sleep(0.1)
            pages = [pool.submit(self._timed, PAGE, until) for _ in range(VISITORS)]
        shown = [answer for badge in badges if (answer := badge.result())]
        opened = [answer for page in pages if (answer := page.result())]
        return Visit(
            page=max(seconds for _, seconds in opened) if len(opened) == len(pages) else None,
            real=sum(_is_real(answer) for answer, _ in shown),
            badges=max(seconds for _, seconds in shown) if len(shown) == len(badges) else None,
        )

    def badges_one_by_one(self) -> Fingerprint:
        """Which picture each team has, by its fingerprint. Only the real ones."""
        answers = {team: self.get(f"/data/crest/{team}/", 30) for team in TEAMS}
        return {t: hashlib.sha256(a.content).hexdigest() for t, a in answers.items() if _is_real(a)}

    def quiet_page(self) -> float:
        """How long the page takes when nobody asks for anything else."""
        times = []
        for _ in range(5):
            answer = self._timed(PAGE, time.monotonic() + 30)
            times.append(answer[1] if answer else 30.0)
        return statistics.median(times)

    def messages(self) -> dict[str, int]:
        """The messages to the owner since the last time this was asked."""
        time.sleep(1)  # they are sent from threads of their own
        with self.log.open("rb") as log:
            log.seek(self.read_to)
            text = log.read().decode(errors="replace")
            self.read_to = log.tell()
        sent = re.findall(r"alert not sent: (.*)", text)
        outage = sum(line.startswith("The file store isn't answering (") for line in sent)
        back = sum(line == "The file store is answering again." for line in sent)
        return {"outage": outage, "back": back, "other": len(sent) - outage - back}


def _is_real(badge: requests.Response) -> bool:
    """A picture from the store. The site draws the initials itself, as SVG."""
    if badge.headers["Content-Type"] not in ("image/webp", "image/png"):
        return False
    with Image.open(io.BytesIO(badge.content)) as image:
        image.load()
    return True


class Member:
    """A made-up member of the vault, in a browser."""

    def __init__(self, site: Site) -> None:
        self.site = site
        self.browser = site.session()
        self._post("/learning/login/", {"username": "rehearsal", "password": site.bench.member_password})
        page = self._post("/learning/mkdir/", {"name": f"Rehearsal {secrets.token_hex(4)}"})
        folder = re.search(r"/learning/d/([0-9a-f-]{36})/", page.text)
        if not folder:
            raise RuntimeError("The vault made no folder")
        self.folder = folder[1]

    def _post(self, path: str, data: dict[str, str], patience: float = GIVE_UP, **extra: Any) -> requests.Response:
        if "csrftoken" not in self.browser.cookies:
            self.browser.get(self.site.address + "/learning/login/", timeout=30)
        data["csrfmiddlewaretoken"] = self.browser.cookies["csrftoken"]
        answer = self.browser.post(
            self.site.address + path, data=data, allow_redirects=False, timeout=patience, **extra
        )
        if answer.is_redirect:
            answer = self.browser.get(self.site.address + answer.headers["Location"], timeout=30)
        answer.raise_for_status()
        return answer

    def upload(self, document: bytes) -> str:
        """Save it in the vault. Returns its address."""
        answer = self._post(
            "/learning/upload/",
            {"directory_id": self.folder},
            files={"file": (f"{secrets.token_hex(4)}.pdf", document, "application/pdf")},
            headers={"X-Requested-With": "XMLHttpRequest"},
        )
        return f"/learning/doc/{answer.json()['results'][0]['doc_id']}/raw/"

    def opens_and_deletes(self, address: str, document: bytes) -> str:
        """What the vault does when a document is opened and then deleted."""
        did = []
        began = time.monotonic()
        try:
            answer = self.browser.get(self.site.address + address, timeout=PATIENCE)
            opened = "the same" if answer.content == document else f"error {answer.status_code}"
            did.append(f"open: {opened} in {time.monotonic() - began:.1f} s")
            began = time.monotonic()
            page = html.unescape(self._post(address.replace("/raw/", "/delete/"), {}, PATIENCE).text)
            told = re.search(r"Not deleted\. The vault can't reach its files right now\.|Document deleted\.", page)
            listed = "still" if address.replace("/raw/", "/") in page else "no longer"
            did.append(
                f'delete: "{told[0] if told else page[:80]}" in {time.monotonic() - began:.1f} s, {listed} listed'
            )
        except requests.Timeout:
            did.append(f"no answer in {PATIENCE:.0f} s")
        return "; ".join(did)

    def saves(self, document: bytes) -> str:
        """Save it, open it again and say how that went."""
        try:
            address = self.upload(document)
            answer = self.browser.get(self.site.address + address, timeout=60)
            answer.raise_for_status()
        except requests.RequestException as error:
            return f"FAILED ({type(error).__name__})"
        return SAME if answer.content == document else "opened again, but DIFFERENT"


def _pdf(size: int) -> bytes:
    """A one-page PDF of exactly ``size`` bytes, never the same twice. An object that no page shows fills it."""

    def build(filling: bytes) -> bytes:
        objects = [
            b"<</Type/Catalog/Pages 2 0 R>>",
            b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
            b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 400]>>",
            b"<</Length %09d>>stream\n%b\nendstream" % (len(filling), filling),
        ]
        out, places = b"%PDF-1.4\n", []
        for number, content in enumerate(objects, 1):
            places.append(len(out))
            out += b"%d 0 obj\n%b\nendobj\n" % (number, content)
        table = b"".join(b"%010d 00000 n \n" % place for place in places)
        end = b"trailer\n<</Size 5/Root 1 0 R>>\nstartxref\n%09d\n%%%%EOF\n" % len(out)
        return out + b"xref\n0 5\n0000000000 65535 f \n" + table + end

    return build(os.urandom(size - len(build(b""))))


# --- The conditions. Each empties the badge cache, then visits twice ---


@dataclass
class Row:
    """One line of the table."""

    name: str
    first: Visit | None = None
    again: Visit | None = None
    visited: bool = True  # False for a line about the vault alone
    note: str = ""
    messages: dict[str, int] = field(default_factory=dict)
    ok: bool = False

    def __str__(self) -> str:
        cells, unseen = [self.name], "not reached" if self.visited else "-"
        for visit in (self.first, self.again):
            cells += [_seconds(visit.page), f"{visit.real} of {len(TEAMS)}"] if visit else [unseen] * 2
        sent = [f"{count} {kind}" for kind, count in self.messages.items() if count]
        cells += [", ".join(sent) or "none", self.note, "yes" if self.ok else "**no**"]
        return f"| {' | '.join(cells)} |"


def _seconds(time_taken: float | None) -> str:
    return f"over {GIVE_UP:.0f} s" if time_taken is None else f"{time_taken:.2f} s"


def _all_real(row: Row) -> bool:
    return all(visit is not None and visit.real == len(TEAMS) for visit in (row.first, row.again))


def _under(limit: float, *visits: Visit | None) -> bool:
    return all(visit is not None and visit.page is not None and visit.page < limit for visit in visits)


@contextmanager
def running(bench: Bench, code: Path, *, keep_cache: bool = False) -> Iterator[Site]:
    """The site just after a start, once somebody has seen every badge and the page.

    So each badge has its small copy in the store, as those of a site in use have.
    """
    if not keep_cache and bench.cache.exists():
        shutil.rmtree(bench.cache)
    untouched = _cache_of(code)
    site = Site(bench, code)
    try:
        site.wait_until_up()
        if not keep_cache:
            site.get(PAGE, 30)
            if len(site.badges_one_by_one()) != len(TEAMS):
                sys.exit("With a healthy store, some badges are missing before the rehearsal begins.")
            say(f"  a quiet page takes {site.quiet_page():.3f} s")
        site.messages()
        # The site notes there what it told the owner of an outage. One that is left over would change what it tells.
        if left := [file.name for file in (bench.cache / "file_store_notes").glob("*")]:
            sys.exit(f"There are notes of an earlier outage before this one begins: {left}")
        yield site
    finally:
        site.stop()
    if _cache_of(code) != untouched:
        sys.exit(f"{code}/beara_bones/cache has changed. Either the site here wrote to it, or another one runs there.")


def forget_badges(bench: Bench) -> None:
    for file in (bench.cache / "crests").glob("*.djcache"):
        file.unlink(missing_ok=True)


def visit_twice(site: Site, row: Row, until: float | None = None) -> None:
    """The second visit is left out if the first was cut off."""
    until = until or time.monotonic() + GIVE_UP
    row.first = site.visit(until)
    if row.first.page is not None and row.first.badges is not None:
        row.again = site.visit(until)


def healthy(bench: Bench, code: Path) -> Iterator[Row]:
    with running(bench, code) as site:
        member, stop, uploads = Member(site), threading.Event(), []

        def keep_uploading() -> None:
            while not stop.is_set():
                uploads.append(member.saves(_pdf(UPLOAD)))

        forget_badges(bench)
        bench.relay.asked.clear()
        with ThreadPoolExecutor(1) as pool:
            uploading = pool.submit(keep_uploading)
            while not bench.relay.pieces() and not uploading.done():
                time.sleep(0.01)
            row = Row("Healthy, with an upload under way")
            visit_twice(site, row)
            stop.set()
            uploading.result()
        row.messages = site.messages()
        row.note = f"uploads of 25 MB: {len(uploads)}, {' and '.join(set(uploads))}"
        row.ok = _all_real(row) and not any(row.messages.values()) and set(uploads) == {SAME}
        yield row


def _slow(name: str, delay: float, every_badge: bool = False) -> Callable[[Bench, Path], Iterator[Row]]:
    def condition(bench: Bench, code: Path) -> Iterator[Row]:
        with running(bench, code) as site:
            row = Row(name)
            forget_badges(bench)
            bench.relay.delay = delay
            try:
                visit_twice(site, row)
            finally:
                bench.relay.delay = 0
            row.messages = site.messages()
            row.ok = _under(LIMIT, row.first, row.again) and (_all_real(row) or not every_badge)
            yield row

    return condition


def upload(bench: Bench, code: Path) -> Iterator[Row]:
    with running(bench, code) as site:
        member, document = Member(site), _pdf(UPLOAD)
        forget_badges(bench)
        bench.relay.asked.clear()
        bench.relay.piece_delay = 10
        try:
            with ThreadPoolExecutor(1) as pool:
                began = time.monotonic()
                saving = pool.submit(member.saves, document)
                time.sleep(2)  # the first pieces are on their way
                row = Row("Upload of 25 MB, 10 s more for each piece")
                visit_twice(site, row)
                outcome = saving.result()
                took = time.monotonic() - began
        finally:
            bench.relay.piece_delay = 0
        row.note = f"{bench.relay.pieces()} pieces, {took:.0f} s, {outcome}"
        row.messages = site.messages()
        row.ok = outcome == SAME
        yield row


def _outage(site: Site, name: str) -> Row:
    """Visits as the store stops answering, then every five seconds for over a minute."""
    began, row = time.monotonic(), Row(name)
    forget_badges(site.bench)
    visit_twice(site, row, began + GIVE_UP)
    later: list[Visit] = []
    while row.again and time.monotonic() < began + WATCH:
        time.sleep(5)
        later.append(site.visit(began + GIVE_UP))
    if later:
        slowest = max(GIVE_UP if visit.page is None else visit.page for visit in later)
        row.note = f"slowest page in the {WATCH:.0f} s after: {slowest:.2f} s"
    row.messages = site.messages()
    row.ok = (
        _under(LIMIT, row.first, *later)
        and _under(USUAL, row.again)
        and row.messages == {"outage": 1, "back": 0, "other": 0}
    )
    return row


def stuck(bench: Bench, code: Path) -> Iterator[Row]:
    with running(bench, code) as site:
        member, document = Member(site), _pdf(100_000)
        address = member.upload(document)
        # The warm-up has just filled the badge cache, and this is the one condition that keeps it.
        bench.relay.asked.clear()
        bench.garage.pause()
        try:
            row = Row("Badges seen before, then stuck")
            visit_twice(site, row)
            row.note = f"{len(bench.relay.asked)} questions to the store"
            row.messages = site.messages()
            row.ok = _all_real(row)
            yield row
            yield _outage(site, "Stuck for over a minute")
            yield _vault(member, "The vault, while stuck", address, document, ("error 500", "Not deleted.", "still"))
        finally:
            bench.garage.unpause()
        say(f"  the store is back; waiting {BACK:.0f} s")
        time.sleep(BACK)
        forget_badges(bench)
        row = Row("Back, 2 minutes later")
        visit_twice(site, row)
        row.messages = site.messages()
        row.ok = _all_real(row) and row.messages == {"outage": 0, "back": 1, "other": 0}
        yield row
        yield _vault(
            member, "The vault, once it is back", address, document, ("the same", "Document deleted.", "no longer")
        )


def _vault(member: Member, name: str, address: str, document: bytes, wanted: tuple[str, ...]) -> Row:
    began = time.monotonic()
    row = Row(name, visited=False, note=member.opens_and_deletes(address, document))
    quick = time.monotonic() - began < LIMIT
    row.messages = member.site.messages()
    row.ok = quick and all(words in row.note for words in wanted) and not any(row.messages.values())
    return row


def off(bench: Bench, code: Path) -> Iterator[Row]:
    with running(bench, code) as site:
        bench.garage.stop()
        bench.relay.switch_off()
        yield _outage(site, "Off")


def going_back(bench: Bench, new: Path, old: Path) -> Iterator[Row]:
    with running(bench, new) as site:
        before = site.badges_one_by_one()
    with running(bench, old, keep_cache=True) as site:
        bench.relay.asked.clear()
        row = Row("Going back: the old code with the new code's saved badges")
        visit_twice(site, row)
        same = site.badges_one_by_one() == before
        row.note = f"{len(bench.relay.asked)} questions to the store; {'the same' if same else 'OTHER'} pictures"
        row.messages = site.messages()
        row.ok = _all_real(row) and same and not bench.relay.asked
        yield row


# In the order they run: "off" comes last, because Garage would come back at another address.
CONDITIONS: dict[str, Callable[[Bench, Path], Iterator[Row]]] = {
    "healthy": healthy,
    "rather-slow": _slow("Rather slow: 0.15 s for each answer", 0.15, every_badge=True),
    "slower": _slow("Slower: 0.3 s", 0.3),
    "slow": _slow("Slow: 2.5 s", 2.5),
    "upload": upload,
    "stuck": stuck,  # rows that belong together: badges seen before, stuck, the vault meanwhile, and back
    "off": off,
}


def _code(folder: str) -> Path:
    code = Path(folder).resolve()
    if not (code / "beara_bones" / "manage.py").is_file():
        sys.exit(f"{code} doesn't hold the site's code.")
    if (code / ".env").exists():
        sys.exit(f"{code} has a .env, so it may be a live site. I won't start here.")
    return code


def main() -> int:
    parser = argparse.ArgumentParser(description="Rehearse the site without its file store.")
    parser.add_argument("code", help="folder with the code to run")
    parser.add_argument("conditions", nargs="*", help=f"{', '.join(CONDITIONS)}, going-back")
    parser.add_argument("--old", help="for going-back: folder with the version to go back to")
    options = parser.parse_args()
    _code(str(REPO))
    code, wanted = _code(options.code), options.conditions or list(CONDITIONS)
    old = _code(options.old) if options.old else None
    if unknown := set(wanted) - {*CONDITIONS, "going-back"}:
        parser.error(f"no such condition: {', '.join(sorted(unknown))}")
    if ("going-back" in wanted) != (old is not None):
        parser.error("going-back and --old belong together")
    for number in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(number, lambda *_: sys.exit(1))

    rows: list[Row] = []

    def note(row: Row) -> None:
        say(str(row))
        rows.append(row)

    with bench(code) as made:
        if old:
            made.check(old)
            for row in going_back(made, code, old):
                note(row)
        for name, condition in CONDITIONS.items():
            if name in wanted:
                say(f"{name}:")
                for row in condition(made, code):
                    note(row)
    print("| The store is | `/data` | Real badges | `/data` again | Real badges | Messages | Also | As it should be |")
    print(f"| {' | '.join(['---'] * 8)} |")
    print(*rows, sep="\n")
    return 0 if all(row.ok for row in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
