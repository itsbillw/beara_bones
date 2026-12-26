#!/usr/bin/env python3
"""
GitHub and Telegram, for the private copy: start.sh sends their names to this machine.

- github.com hands out the repository, so `git fetch` and `git pull` work as on the real server;
- api.github.com says whether a commit's checks have passed (`github mark` decides that);
- api.telegram.org writes each message to /var/log/telegram.
"""

import json
import os
import ssl
import subprocess
from datetime import datetime
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

STATUS = {"yellow": ("in_progress", None), "green": ("completed", "success"), "red": ("completed", "failure")}


class Outside(SimpleHTTPRequestHandler):
    def do_GET(self) -> None:
        url = urlsplit(self.path)
        if url.path != "/repos/example/site/actions/runs":
            return super().do_GET()  # a file of the repository
        commit = parse_qs(url.query)["head_sha"][0]
        mark = subprocess.run(["github", "mark", commit], capture_output=True, text=True, check=True).stdout.strip()
        status, conclusion = STATUS[mark]
        run = {"name": "CI", "path": ".github/workflows/ci.yml", "status": status, "conclusion": conclusion}
        self.answer({"workflow_runs": [run]})

    def do_POST(self) -> None:
        text = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["text"]
        with open("/var/log/telegram", "a") as log:
            log.write(f"--- {datetime.now():%Y-%m-%d %H:%M:%S}\n{text}\n")
        self.answer({"ok": True})

    def answer(self, content: dict[str, object]) -> None:
        body = json.dumps(content).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args: object) -> None:
        pass


os.chdir("/srv/github")
server = ThreadingHTTPServer(("127.0.0.1", 443), Outside)
context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
context.minimum_version = ssl.TLSVersion.TLSv1_2
context.load_cert_chain("/usr/local/share/ca-certificates/outside.crt", "/etc/outside.key")
server.socket = context.wrap_socket(server.socket, server_side=True)
server.serve_forever()
