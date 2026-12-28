"""
Uptime Kuma push heartbeats: the scheduled pipeline run, the off-site backup, the restore test and self-deploys.

``push`` never raises and never logs the push URL: its last path segment is the
monitor's token. The URL is read at call time from ``UPTIME_KUMA_PUSH_URL``, or the
variable named by ``url_env``; unset means the status is only logged. Any query on the configured URL (Kuma shows the
URL with ``?status=up&msg=OK&ping=``) is dropped and replaced.
"""

import logging
import os
import re
from typing import Literal
from urllib.parse import urlsplit, urlunsplit

import requests

logger = logging.getLogger(__name__)

TIMEOUT_SECONDS = 10
MAX_MESSAGE = 200

_PUSH_TOKEN = re.compile(r"(/api/push/)[^/?\s\"']+")


class _TokenScrubber(logging.Filter):
    """Rewrite Kuma push tokens in log records to ``/api/push/***``."""

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        if _PUSH_TOKEN.search(message):
            record.msg = _PUSH_TOKEN.sub(r"\1***", message)
            record.args = ()
        return True


def _install_scrubber() -> None:
    """urllib3 logs the request path, token included, at DEBUG. Scrub it, once."""
    pool = logging.getLogger("urllib3.connectionpool")
    if not any(isinstance(f, _TokenScrubber) for f in pool.filters):
        pool.addFilter(_TokenScrubber())


_install_scrubber()


def push(status: Literal["up", "down"], msg: str, *, url_env: str = "UPTIME_KUMA_PUSH_URL") -> None:
    """Send the status to the push monitor whose URL is in the environment variable ``url_env``."""
    url = os.environ.get(url_env, "").strip()
    if not url:
        logger.info("Uptime Kuma push not configured; heartbeat %s not sent: %s", status, msg)
        return
    parts = urlsplit(url)
    url = urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))

    def redact(value: object) -> str:
        return _PUSH_TOKEN.sub(r"\1***", str(value).replace(url, "<push url>"))

    try:
        response = requests.get(
            url,
            params={"status": status, "msg": msg[:MAX_MESSAGE], "ping": ""},
            timeout=TIMEOUT_SECONDS,
        )
        if not response.ok:
            logger.warning("Uptime Kuma heartbeat failed: HTTP %s", response.status_code)
    except Exception as exc:  # never let a heartbeat take the pipeline down
        logger.warning("Uptime Kuma heartbeat failed: %s", redact(exc))
