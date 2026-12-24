"""Telegram messages to the owner, above all when a page of the live site fails (ADR-0025).

Only settings/prod.py turns them on. A message about a page says where to look, not what went wrong: an
address or an error's text can hold a person's details or an invite's token, and Telegram is somebody
else's server.
"""

import logging
import sys
import threading
import time
import traceback
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import psycopg
from beara_bones.release import release_id
from django.conf import settings
from django.core.cache import cache
from django.http import HttpRequest

from football.notify import notify
from football.object_store import StoreTrouble

logger = logging.getLogger(__name__)

QUIET_SECONDS = 60 * 60  # the same fault is sent once an hour
MOST_FAULTS = 20  # different faults an hour, from each process of the web server

# What this process sent, or is sending, in the last hour. The cache tells the other processes, but only
# once a message has gone, and not at all when the disk is full.
_recent: dict[str, float] = {}
_recent_lock = threading.Lock()
_sending: list[threading.Thread] = []


def _database_unreachable(error: BaseException | None) -> bool:
    """True if ``error`` came from having no connection to the database, not from a query.

    The database may be stopped or starting. A refused password or too many connections look the same
    from here: Postgres gives no code for any connection it doesn't make.
    """
    seen: set[int] = set()
    while error is not None and id(error) not in seen:  # errors can point at each other
        seen.add(id(error))
        if isinstance(error, psycopg.OperationalError):
            # 08 is a broken connection; 57P01-3 a server that is stopping, has crashed or is still starting.
            return error.sqlstate is None or error.sqlstate.startswith(("08", "57P0"))
        error = error.__cause__ or error.__context__
    return False


def _place(error: BaseException) -> str:
    """The innermost line of our own code in the traceback, else the innermost line."""
    repo = Path(settings.BASE_DIR).parent
    frames = traceback.extract_tb(error.__traceback__)
    ours = [f for f in frames if Path(f.filename).is_relative_to(repo) and "site-packages" not in f.filename]
    if not frames:
        return "an unknown place"
    frame = (ours or frames)[-1]
    name = Path(frame.filename)
    return f"{name.relative_to(repo) if ours else name.name}, line {frame.lineno} ({frame.name})"


def _is_new(key: str) -> bool:
    """True if this fault should be sent now. Notes it, so that the next failure is not."""
    now = time.time()
    with _recent_lock:
        for old in [k for k, sent in _recent.items() if now - sent >= QUIET_SECONDS]:
            del _recent[old]
        if key in _recent or len(_recent) >= MOST_FAULTS:
            return False
        _recent[key] = now
    try:
        sent_by_another = cache.get(key) is not None
    except Exception:
        logger.warning("Could not look up which alerts were sent", exc_info=True)
        return True
    if sent_by_another:
        with _recent_lock:
            _recent.pop(key, None)  # the hour runs from when it was sent, which the cache knows
    return not sent_by_another


def tell(text: str, then: Callable[[bool], None]) -> None:
    """Send ``text``, and then call ``then`` with whether Telegram took it. Never raises.

    Both happen in a thread of their own, so that a slow Telegram doesn't keep the visitor waiting.
    Outside production nothing is sent, and ``then`` isn't called.
    """
    if not settings.ERROR_ALERTS:
        return

    def finish(taken: bool) -> None:
        try:
            then(taken)
        except Exception:
            logger.exception("Could not finish after an alert")

    thread = threading.Thread(target=lambda: finish(notify(text)), name="error-alert")
    try:
        thread.start()
    except RuntimeError as error:  # the machine has no room for another thread
        logger.error("Could not send an alert: %s", error)
        finish(False)
        return
    _sending[:] = [t for t in _sending if t.is_alive()] + [thread]


def _note(key: str, sent: bool) -> None:
    if not sent:
        with _recent_lock:
            _recent.pop(key, None)  # not sent: let the next failure try again
        return
    try:
        cache.set(key, True, QUIET_SECONDS)
    except Exception:
        logger.warning("Could not note that an alert was sent", exc_info=True)


def _report(error: BaseException, request: HttpRequest | None) -> None:
    if _database_unreachable(error):
        return
    # home/file_store.py tells the owner of a store in trouble, but only if reading fails too. When just
    # saving does, as with a full disk, this message is the only one.
    if isinstance(error, StoreTrouble) and not error.sending:
        return
    fault = f"{type(error).__name__} in {_place(error)}"
    version = release_id()
    key = f"error-alert:{version}:{fault}".replace(" ", "_")
    if not _is_new(key):
        return

    match = getattr(request, "resolver_match", None)
    method = request.method if request else "?"
    page = f"{method} /{match.route}" if match else f"{method}, address not known"
    since = f"{datetime.now(UTC):%Y-%m-%d %H:%M:%S} UTC"
    text = (
        f"beara_bones: a page of the site failed\n{fault}\nPage: {page}\nVersion: {version}\n\n"
        f'To see the error: sudo journalctl -u beara-web --since "{since}" | head -80\n'
        "The same fault is not sent again for an hour."
    )
    # Django logs most errors itself, but not one from a broken "not found" page.
    logger.error("Sending an alert about this error", exc_info=error)
    tell(text, lambda sent: _note(key, sent))


def page_failed(request: HttpRequest | None = None, **kwargs: Any) -> None:
    """Report the error being handled. Never raises.

    Django's signal for an error that no page caught calls this. It comes before the error page is made,
    which may fail too. A page that catches an unexpected error should call it as well.
    """
    error = sys.exc_info()[1]
    if error is None or not settings.ERROR_ALERTS:
        return
    try:
        _report(error, request)
    except Exception:
        logger.exception("Could not send an alert")


def wait() -> None:
    """Wait for the messages being sent, and for any that follow from them."""
    while running := [t for t in _sending if t.is_alive()]:
        for thread in running:
            thread.join()
