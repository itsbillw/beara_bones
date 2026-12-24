"""A file store for tests: a real server on this machine, which can be slow, stuck or switched off.

Both point the site's ``S3_*`` settings at it, so a test goes through the real ``minio`` client.
"""

import os
import socket
import struct
import sys
import threading
from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager
from http.server import BaseHTTPRequestHandler
from socketserver import ThreadingTCPServer
from typing import Any, Literal
from unittest.mock import patch
from urllib.parse import unquote, urlsplit

from minio.error import S3Error
from urllib3 import HTTPResponse

ANY_FILE = b"x" * 3000

# How the answer about a damaged file ends: the connection is closed or reset midway, nothing more comes, or no
# answer comes at all.
type Damage = Literal["closed", "reset", "stuck", "no answer"]


class _Store(ThreadingTCPServer):
    """Handles each question in a thread of its own. Closing it waits for those threads."""

    def __init__(
        self,
        delay: float | None,
        piece_delay: float,
        files: dict[str, bytes] | None,
        refusal: int | None,
        damaged: dict[str, Damage],
    ) -> None:
        self.delay = delay
        self.piece_delay = piece_delay
        self.files = files
        self.refusal = refusal
        self.damaged = damaged
        self.asked: list[str] = []
        self.closing = threading.Event()
        super().__init__(("127.0.0.1", 0), _Question)

    def handle_error(self, request: Any, client_address: Any) -> None:
        # The site hangs up when it has waited long enough. Any other error is a mistake in this file.
        if not isinstance(sys.exception(), ConnectionError):
            super().handle_error(request, client_address)


class _Question(BaseHTTPRequestHandler):
    """One question. It speaks HTTP/1.0, so the connection ends with the answer and nothing is left open."""

    server: _Store

    def log_message(self, format: str, *args: Any) -> None:
        """The base class would write every question to stderr."""

    def _question(self) -> None:
        self.server.asked.append(f"{self.command} {self.path}")
        address = urlsplit(self.path)
        _bucket, _, key = unquote(address.path).lstrip("/").partition("/")
        delay = self.server.delay
        if delay is not None and key and self.command == "PUT":
            delay += self.server.piece_delay
        # Before the body is read, as a slow store does: a big piece then also holds up its sender.
        if self.server.closing.wait(delay):
            return  # hang up without an answer
        self.rfile.read(int(self.headers.get("Content-Length", 0)))

        if not key:
            self._answer(200)  # every bucket is there
        elif self.server.refusal is not None:
            self._answer(self.server.refusal)
        elif self.command in ("GET", "POST") and key in self.server.damaged:
            self._break_off(self.server.damaged[key])
        elif self.command == "DELETE":
            self._answer(204)  # also for a file that isn't there, as Garage does
        elif self.command == "POST":  # the start or the end of an upload in pieces
            result = "InitiateMultipartUploadResult" if "uploads" in address.query else "CompleteMultipartUploadResult"
            self._answer(200, f"<{result}><UploadId>1</UploadId></{result}>".encode(), "application/xml")
        elif self.command == "PUT":
            self._answer(200)
        else:
            file = ANY_FILE if self.server.files is None else self.server.files.get(key)
            if file is None:
                missing = b"<Error><Code>NoSuchKey</Code><Message>Key not found</Message></Error>"
                self._answer(404, missing, "application/xml")
            else:
                self._answer(200, file)

    def _break_off(self, how: Damage) -> None:
        if how == "no answer":
            return
        self.send_response(200)
        self.send_header("Content-Length", str(2 * len(ANY_FILE)))
        self.end_headers()
        self.wfile.write(ANY_FILE)
        if how == "stuck":
            self.server.closing.wait()
        elif how == "reset":
            # With this option, closing it is a reset. The base class would first end it properly.
            self.connection.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
            os.close(self.connection.detach())

    do_HEAD = do_GET = do_PUT = do_POST = do_DELETE = _question

    def _answer(self, status: int, body: bytes = b"", content_type: str = "application/octet-stream") -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("ETag", '"made-up"')
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)


def _store_at(port: int) -> AbstractContextManager[Any]:
    """Point the site's settings at a port of this machine."""
    settings = {
        "S3_ENDPOINT": f"http://127.0.0.1:{port}",
        "S3_ACCESS_KEY": "test",
        "S3_SECRET_KEY": "test",  # pragma: allowlist secret
        "S3_REGION": "garage",
        "S3_SECURE": "false",
    }
    return patch.dict(os.environ, settings)


@contextmanager
def fake_store(
    delay: float | None = 0,
    *,
    piece_delay: float = 0,
    files: dict[str, bytes] | None = None,
    refusal: int | None = None,
    damaged: dict[str, Damage] | None = None,
) -> Iterator[list[str]]:
    """A store that answers each question after ``delay`` seconds, or never if it is None.

    Gives the list of what it was asked, such as ``HEAD /football/crests/team_1.png``. ``piece_delay`` is
    added for each file, or piece of one, that is sent to it. ``files`` are the only files it has; without
    them it has any file it is asked for. What it is sent, it accepts and forgets. With ``refusal``, it answers
    each question about a file with that status and an empty body, as Garage does with some that it can't read.
    For the files in ``damaged``, that says how the answer ends when one is read, or sent in pieces.
    """
    server = _Store(delay, piece_delay, files, refusal, damaged or {})
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
    thread.start()
    try:
        with _store_at(server.server_address[1]):
            yield server.asked
    finally:
        server.closing.set()
        server.shutdown()
        thread.join()
        server.server_close()


@contextmanager
def store_switched_off() -> Iterator[None]:
    """A store that nothing answers for: each connection is refused."""
    with socket.socket() as taken:
        # Taken but not listened on, so no other program can start answering there.
        taken.bind(("127.0.0.1", 0))
        with _store_at(taken.getsockname()[1]):
            yield


def s3_error(code: str, status: int = 500) -> S3Error:
    """The error that the real client raises when the store answers with this code."""
    response = HTTPResponse(status=status)
    return S3Error(response, code, message="", resource="", request_id="", host_id="")
