"""The site's only way to the file store: it gives up quickly, and leaves a store in trouble alone.

A page has one of the few threads that answer visitors. If each waited for a store that is stuck, the
whole site would stop. So a request waits for seconds at most, only two at once may ask the store, and
after trouble nobody asks for a minute. Then one request tries again, and the others are still refused
until the store has answered it.

Use ``badge_store`` or ``vault_store`` around everything that is asked of the store, and nothing else: slow
work would keep others from their turn, and any file or network error inside counts as the store's. Each
process of the web server remembers trouble for itself.

The owner gets a message when trouble lasts, and one when it is over. For that the processes share notes,
so that each is sent once.
"""

import logging
import math
import os
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from typing import NamedTuple
from xml.etree.ElementTree import ParseError  # nosec B405 - only the error's name; nothing is parsed here
from zoneinfo import ZoneInfo

import certifi
import urllib3
from django.core.cache import cache
from minio import Minio
from minio.error import MinioException, S3Error, ServerError
from urllib3.exceptions import HTTPError, MaxRetryError

from football import object_store
from football.object_store import StoreTrouble, is_missing
from home import error_alerts

logger = logging.getLogger(__name__)

CONNECT_SECONDS = 1
ANSWER_SECONDS = 3
SENDING_SECONDS = 30  # to connect and to answer, for each piece of a file

AT_ONCE = 2  # places at the store, in each process
BADGE_WAIT = 0.5  # a badge gives up when no place has come free for this long
QUEUE_SECONDS = 4  # or when badges have been queuing for this long on end
BUSY_SECONDS = 5  # after one gave up, how long other badges don't wait at all
VAULT_WAIT = 3.0  # how long a vault page waits for a place, in all

PAUSE_SECONDS = 60
LASTING_SECONDS = 60  # the owner is told of trouble that is at least this old

# The notes that the processes share, in the cache. They outlive a restart.
_SINCE = "file-store-since"  # when the trouble began, by the calendar
_TOLD = "file-store-told"  # the owner was told of it, and not yet that it is over
_TELLING = "file-store-telling"  # a process is telling the owner now

_SPAIN = ZoneInfo("Europe/Madrid")
# Python's own names of the months are in the machine's language.
_MONTHS = "January February March April May June July August September October November December".split()

# What the store and the network raise. "No such file" is one of them, but it is an answer.
_NO_ANSWER = (HTTPError, MinioException, OSError, ParseError)
# The store read the question and refused it: malformed, or the file or its name is too big.
_BAD_REQUEST = (400, 413, 414)

# The clock of the pause, which tests move. Waiting for a place always goes by the real one.
_now = time.monotonic


@dataclass(eq=False)
class _Trouble:
    """One outage, from the first failure until the store answers. Each has an object of its own."""

    paused_until: float
    trying: bool = False  # a request has the turn to try again


class _Place(NamedTuple):
    """What a request that was let in needs to remember."""

    trouble: _Trouble | None  # as it was noted when the request got its place
    turn: _Trouble | None  # the trouble in which this request has the turn to try again


class _Gate:
    """Who may ask the store. ``changed`` guards the rest, and nothing slow happens while it is held."""

    def __init__(self) -> None:
        self.changed = threading.Condition()
        self.free = AT_ONCE
        self.freed_at = -math.inf  # when a place last came free
        self.queue_began = -math.inf  # since when badges have been queuing, one after another
        self.queue_seen = -math.inf  # when a badge was last waiting
        self.busy_until = -math.inf  # until then, badges don't wait
        self.trouble: _Trouble | None = None
        # This process's own notes, for when the shared ones can't be used. The lock doesn't guard them.
        self.own_notes: dict[str, float] = {}

    def enter(self, *, badge: bool, clearing_up: bool) -> _Place:
        """Take a place, or raise StoreTrouble if the store isn't to be asked."""
        with self.changed:
            turn = None if clearing_up else self._take_turn()
            try:
                if badge:
                    self._wait_as_badge()
                else:
                    self._wait_as_vault_page()
            finally:
                self._give_back(turn)
            # Trouble may have come, gone or grown longer while this request waited, so it asks afresh.
            # The lock has been held since the wait ended: nobody can have taken the turn in between.
            turn = None if clearing_up else self._take_turn()
            self.free -= 1
            return _Place(self.trouble, turn)

    def leave(self, place: _Place, answered: bool | None) -> bool | None:
        """Give the place back. ``answered`` is None if the request says nothing about the store.

        Returns the same, but None for old news too.
        """
        with self.changed:
            self.free += 1
            self.freed_at = time.monotonic()
            self._give_back(place.turn)
            # A request from before the trouble is old news. It neither ends the pause nor makes it longer.
            if self.trouble is not None and self.trouble is not place.trouble:
                answered = None
            if answered is not None:
                self._note(answered)
            self.changed.notify_all()
            return answered

    def _note(self, answered: bool) -> None:
        if answered:
            self.trouble = None
        elif self.trouble is None:
            self.trouble = _Trouble(_now() + PAUSE_SECONDS)
        else:
            self.trouble.paused_until = _now() + PAUSE_SECONDS

    def _take_turn(self) -> _Trouble | None:
        """Refuse the request if there is trouble, unless the pause is over and nobody is trying yet.

        Then this request is the one that tries again. The turn it gets must be given back.
        """
        trouble = self.trouble
        if trouble is None:
            return None
        if trouble.trying or _now() < trouble.paused_until:
            raise StoreTrouble("Not asked: the file store is in trouble")
        trouble.trying = True
        return trouble

    @staticmethod
    def _give_back(turn: _Trouble | None) -> None:
        # A newer trouble has an object of its own, so an old turn can't end the new one's.
        if turn is not None:
            turn.trying = False

    def _wait_as_badge(self) -> None:
        """Wait while places keep coming free, but not in a long queue: a page may be waiting behind it."""
        arrived = now = time.monotonic()
        while not self.free:
            if now < self.busy_until:
                raise StoreTrouble("Not asked: the file store is busy")
            if now - self.queue_seen > BADGE_WAIT:
                self.queue_began = now
            give_up_at = min(max(arrived, self.freed_at) + BADGE_WAIT, self.queue_began + QUEUE_SECONDS)
            if now >= give_up_at:
                self.busy_until = now + BUSY_SECONDS
                self.changed.notify_all()  # the badges already waiting give up too
                raise StoreTrouble("Not asked: the file store is busy")
            # Only a badge that really waits counts as queuing. If those refused above did too, the queue
            # would never end, and no badge would be let to wait again.
            self.queue_seen = now
            self.changed.wait(give_up_at - now)
            self.queue_seen = now = time.monotonic()

    def _wait_as_vault_page(self) -> None:
        if not self.changed.wait_for(lambda: self.free, VAULT_WAIT):
            raise StoreTrouble("Not asked: the file store is busy")


_gate = _Gate()


def reset() -> None:
    """Forget everything, for tests. A request that is still inside leaves by the old gate."""
    global _gate
    _gate = _Gate()


def _client(sending: bool) -> Minio:
    """A client with the site's own limits, and no second try."""
    connect, answer = (SENDING_SECONDS, SENDING_SECONDS) if sending else (CONNECT_SECONDS, ANSWER_SECONDS)
    pool = urllib3.PoolManager(
        # The first limit also holds while a question, or a piece of a file, is being sent.
        timeout=urllib3.Timeout(connect=connect, read=answer),
        retries=urllib3.Retry(total=0),
        # As the SDK does it. It sends three pieces of a file at once, and a smaller pool would log the address.
        maxsize=10,
        cert_reqs="CERT_REQUIRED",
        ca_certs=os.environ.get("SSL_CERT_FILE") or certifi.where(),
    )
    return object_store.get_s3_client(http_client=pool)


def _kind(error: Exception) -> str:
    """What may be logged of an error: its text can hold an address, a file's name or a member's number."""
    kind = type(error).__name__
    if isinstance(error, S3Error):
        return f"{kind} {error.code}"
    if isinstance(error, ServerError):  # a question about a file that was answered with 500, 502 or 503
        return f"{kind} {error.status_code}"
    if isinstance(error, MaxRetryError):  # says only that it gave up; the reason tells stuck from switched off
        return f"{kind} {type(error.reason).__name__}"
    return kind


def _ask_cache[T](question: Callable[[], T], otherwise: T) -> T:
    """The answer of the cache, which has the shared notes, or ``otherwise`` if it can't be used."""
    try:
        return question()
    except Exception as error:
        # No traceback: it would show the store's error as well, and that can name the file.
        logger.warning("Could not use the notes on the file store: %s", _kind(error))
        return otherwise


def _note_told(gate: _Gate) -> None:
    try:
        cache.set(_TOLD, True, timeout=None)
    except Exception as error:
        logger.warning("Could not note what the owner was told: %s", _kind(error))
        gate.own_notes[_TOLD] = True


def _forget(gate: _Gate, key: str) -> bool:
    """Delete a note. True if it was there: only one of the requests that ask at once gets that answer."""
    own = gate.own_notes.pop(key, None) is not None
    return _ask_cache(lambda: cache.delete(key), False) or own


def _after_trouble(gate: _Gate) -> None:
    """Tell the owner if the trouble has lasted, unless they know."""
    now = time.time()
    own_since = gate.own_notes.setdefault(_SINCE, now)
    since = _ask_cache(lambda: cache.get_or_set(_SINCE, now, timeout=None) or now, own_since)
    if now - since < LASTING_SECONDS:
        return
    if _TOLD in gate.own_notes or _ask_cache(lambda: cache.get(_TOLD), None):
        return
    # Adding a note to a cache of files takes two steps. So two processes that fail in the same instant may
    # both send the message. That is rare, and does no harm.
    if _ask_cache(lambda: cache.add(_TELLING, True, LASTING_SECONDS), True):
        error_alerts.tell(_outage_text(since, now), lambda taken: _note_told(gate) if taken else None)


def _after_answer(gate: _Gate) -> None:
    """Tell the owner that the trouble is over, if they were told of it."""
    told = _forget(gate, _TOLD)
    _forget(gate, _SINCE)
    if told:
        error_alerts.tell("The file store is answering again.", lambda taken: None if taken else _note_told(gate))


def _outage_text(since: float, now: float) -> str:
    began, today = datetime.fromtimestamp(since, _SPAIN), datetime.fromtimestamp(now, _SPAIN)
    when = f"{began:%H:%M}"
    if began.date() != today.date():
        when = f"{began.day} {_MONTHS[began.month - 1]}, {when}"
    return (
        f"The file store isn't answering ({when}, Spain time). Football pages work, but some badges may show "
        "initials. Vault files can't be opened or saved. I'll tell you when the site next gets an answer from it."
    )


@contextmanager
def _ask(*, badge: bool = False, sending: bool = False, clearing_up: bool = False) -> Iterator[Minio]:
    gate = _gate
    place = gate.enter(badge=badge, clearing_up=clearing_up)
    answered = None  # stays so after an error of our own, which says nothing about the store
    try:
        yield _client(sending)
        answered = True
    except _NO_ANSWER as error:
        if is_missing(error):
            answered = True
            raise
        if not (isinstance(error, S3Error) and error.response.status in _BAD_REQUEST):
            answered = False
        logger.warning("The file store gave no usable answer: %s", _kind(error))
        raise StoreTrouble(f"The file store gave no usable answer: {_kind(error)}", sending=sending) from error
    finally:
        # The owner is told once the place is free, as the notes and the message can take a while.
        answered = gate.leave(place, answered)
        if answered:
            _after_answer(gate)
        elif answered is False:
            _after_trouble(gate)


@contextmanager
def badge_store() -> Iterator[Minio]:
    """Ask the store for a badge. Raises StoreTrouble if it isn't to be asked, or gives no usable answer.

    An error that says there is no such file comes out as it is (``is_missing``).
    """
    with _ask(badge=True) as client:
        yield client


@contextmanager
def vault_store(*, sending: bool = False, clearing_up: bool = False) -> Iterator[Minio]:
    """Ask the store about a file of the vault. Raises as ``badge_store`` does.

    ``sending`` gives the store longer, for each piece of a file. ``clearing_up`` asks it even in the pause
    after trouble, to remove what a failed upload left behind.
    """
    with _ask(sending=sending, clearing_up=clearing_up) as client:
        yield client
