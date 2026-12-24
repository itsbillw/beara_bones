"""The site's only way to the file store: it gives up quickly, and leaves a store in trouble alone (ADR-0026).

A page has one of the few threads that answer visitors. If each waited for a store that is stuck, the
whole site would stop. So a request waits for seconds at most, only two at once may ask the store, and
after trouble nobody asks for a minute. Then one request tries again. Vault pages are still refused until the
store has answered it. Badges wait a moment for the outcome, as the store is often back by then, and a page
would otherwise show initials. But once one has waited in vain, the others don't wait for that try.

Use ``badge_store`` or ``vault_store`` around everything that is asked of the store, and nothing else: slow
work would keep others from their turn, and any file or network error inside counts as the store's. Each
process of the web server remembers trouble for itself.

The owner gets a message when trouble lasts, and one when it is over. For that the processes share notes,
so that each is sent once.
"""

import fcntl
import logging
import math
import os
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import NamedTuple
from xml.etree.ElementTree import ParseError  # nosec B405 - only the error's name; nothing is parsed here
from zoneinfo import ZoneInfo

import certifi
import urllib3
from django.conf import settings
from django.core.cache import caches
from django.core.cache.backends.base import BaseCache
from minio import Minio
from minio.error import InvalidResponseError, MinioException, S3Error, ServerError
from urllib3.exceptions import HTTPError, MaxRetryError, ProtocolError

from football import object_store
from football.object_store import StoreTrouble
from home import error_alerts

logger = logging.getLogger(__name__)

CONNECT_SECONDS = 1
ANSWER_SECONDS = 3
SENDING_SECONDS = 30  # to connect and to answer, for each piece of a file

AT_ONCE = 2  # places at the store, in each process
BADGE_WAIT = 0.5  # a badge gives up when no place has come free, or a try hasn't ended, for this long
QUEUE_SECONDS = 4  # or when badges have been queuing for this long on end
BUSY_SECONDS = 5  # after one gave up, how long other badges don't wait at all
VAULT_WAIT = 3.0  # how long a vault page waits for a place, in all

PAUSE_SECONDS = 60
LASTING_SECONDS = 60  # the owner is told of trouble that is at least this old
GAP_SECONDS = 60 * 60  # after more than this without a failure, the next one is new trouble
TELLING_SECONDS = 60  # how long the site leaves a message to the request that began to send it

# The notes that the processes share, in a cache of their own on the disk. They outlive a restart.
_NOTES = "file_store_notes"
_SINCE = "file-store-since"  # when the trouble began, by the calendar; lasts for the gap after each failure
_TOLD = "file-store-told"  # the owner was told of it, and not yet that it is over
_TELLING = "file-store-telling"  # the owner is being told of it now
_TELLING_BACK = "file-store-telling-back"  # or that it is over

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
    waited_in_vain: bool = False  # a badge gave up waiting for that try


class _Place(NamedTuple):
    """What a request that was let in needs to remember."""

    trouble: _Trouble | None  # as it was noted when the request got its place
    turn: _Trouble | None  # the trouble in which this request has the turn to try again


@dataclass
class _OwnNotes:
    """What this process notes for itself about telling the owner. The gate's lock doesn't guard it."""

    # These count instead of the shared notes when those couldn't be changed. Else they are None.
    since: float | None = None
    last_failure: float = -math.inf  # goes with ``since``
    told: bool | None = None
    # Until when each message is left to the request that began to send it, by its shared note.
    telling: dict[str, float] = field(default_factory=dict)
    lock: threading.Lock = field(default_factory=threading.Lock)  # for ``since`` and ``telling``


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
        self.own = _OwnNotes()

    def enter(self, *, badge: bool, clearing_up: bool) -> _Place:
        """Take a place, or raise StoreTrouble if the store isn't to be asked."""
        with self.changed:
            turn = None if clearing_up else self._take_turn(may_wait=badge)
            try:
                if badge:
                    self._wait_as_badge()
                else:
                    self._wait_as_vault_page()
                if not clearing_up:
                    turn = self._look_again(turn)
            except BaseException:
                self._give_back(turn)
                self.changed.notify_all()  # a waiting badge can take the turn
                raise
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

    def _take_turn(self, *, may_wait: bool = False) -> _Trouble | None:
        """Refuse the request if there is trouble, unless the pause is over and nobody is trying yet.

        Then this request is the one that tries again. The turn it gets must be given back. With ``may_wait``,
        a request that finds another one trying waits for the outcome.
        """
        give_up_at = time.monotonic() + BADGE_WAIT
        while (trouble := self.trouble) is not None:
            wait_for_it = may_wait and not trouble.waited_in_vain
            if _now() < trouble.paused_until or (trouble.trying and not wait_for_it):
                raise StoreTrouble("Not asked: the file store is in trouble")
            if not trouble.trying:
                trouble.trying = True
                return trouble
            if (left := give_up_at - time.monotonic()) > 0:
                self.changed.wait(left)
            else:
                trouble.waited_in_vain = True
                self.changed.notify_all()  # the badges already waiting for this try give up too
        return None

    def _look_again(self, turn: _Trouble | None) -> _Trouble | None:
        """The turn, after waiting for a place: trouble may have come, gone or grown longer in the meantime.

        It doesn't wait, as somebody else could then take the place.
        """
        if turn is self.trouble and (turn is None or _now() >= turn.paused_until):
            return turn
        self._give_back(turn)
        return self._take_turn()

    @staticmethod
    def _give_back(turn: _Trouble | None) -> None:
        # A newer trouble has an object of its own, so an old turn can't end the new one's.
        if turn is not None:
            turn.trying = turn.waited_in_vain = False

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


def _status(error: Exception) -> int | None:
    """The status of the store's answer, or None if there was no answer or it isn't known."""
    if isinstance(error, S3Error):
        return error.response.status
    if isinstance(error, ServerError):
        return error.status_code
    if isinstance(error, InvalidResponseError):  # an answer without a reason, such as an empty one
        # The client has no public name for it. If a new version moves it, this is None, which counts as trouble.
        status: int | None = getattr(error, "_code", None)
        return status
    return None


def _kind(error: Exception) -> str:
    """What may be logged of an error: its text can hold an address, a file's name or a member's number."""
    kind = type(error).__name__
    if isinstance(error, S3Error):
        return f"{kind} {error.code}"
    if isinstance(error, (ServerError, InvalidResponseError)):  # these have no code, only the status
        return f"{kind} {_status(error)}"
    if isinstance(error, MaxRetryError):  # says only that it gave up; the reason tells stuck from switched off
        return f"{kind} {type(error.reason).__name__}"
    return kind


def _shared() -> BaseCache:
    return caches[_NOTES]


def _ask_cache[T](question: Callable[[], T], otherwise: T) -> T:
    """The answer of the cache, which has the shared notes, or ``otherwise`` if it can't be used."""
    try:
        return question()
    except Exception as error:
        # No traceback: it would show the store's error as well, and that can name the file.
        logger.warning("Could not use the notes on the file store: %s", _kind(error))
        return otherwise


def _note_told(gate: _Gate, told: bool) -> None:
    try:
        if told:
            _shared().set(_TOLD, True, timeout=None)
        else:
            _shared().delete(_TOLD)
        gate.own.told = None
    except Exception as error:
        logger.warning("Could not note what the owner was told: %s", _kind(error))
        gate.own.told = told


def _is_told(gate: _Gate) -> bool:
    own = gate.own.told
    return _ask_cache(lambda: bool(_shared().get(_TOLD)), False) if own is None else own


def _claim(telling: str) -> bool:
    """Note that this message is being sent. False if another request has done so, or is doing it.

    Adding a note to a cache of files takes two steps: it looks, and then it writes. The processes often get
    here at the same moment, as one page of badges makes them all try the store again. So the two steps are
    done under a lock, which the system drops if the process stops. Nobody waits for it: whoever finds it
    taken can leave the message to the one who has it.
    """
    with open(Path(str(settings.CACHES[_NOTES]["LOCATION"]), f"{telling}.lock"), "a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return False
        return _shared().add(telling, True, TELLING_SECONDS)


def _may_send(gate: _Gate, telling: str) -> bool:
    """True for one of the requests that would send this message, until a minute later."""
    now = time.time()
    if not _ask_cache(lambda: _claim(telling), True):
        return False
    # On a full disk nothing can be claimed. The requests of this process then settle it here, and the other
    # processes may send the message too.
    with gate.own.lock:
        if now < gate.own.telling.get(telling, now):
            return False
        gate.own.telling[telling] = now + TELLING_SECONDS
        return True


def _note_trouble(gate: _Gate, now: float) -> float:
    """Note a failure, and return when the trouble began that it belongs to.

    Two single failures days apart are no outage. The site can't know what the store did in between, so after an
    hour without a failure the trouble begins anew.
    """
    own = gate.own
    with own.lock:
        since = now if own.since is None or now - own.last_failure > GAP_SECONDS else own.since
        # Not after asking the cache: an answer in between would be undone.
        own.since, own.last_failure = since, now
    shared: float | None = _ask_cache(lambda: _shared().get_or_set(_SINCE, since, timeout=GAP_SECONDS), None)
    if shared is None:
        return since
    # Not written anew: that could bring back a note that an answer in another process has just deleted. A note
    # that is gone is no failure to note it, so whether there was one to touch doesn't matter.
    noted = _ask_cache(lambda: _shared().touch(_SINCE, GAP_SECONDS) or True, False)
    with own.lock:
        if own.since is not None:
            own.since = None if noted else shared
    return shared


def _after_trouble(gate: _Gate) -> None:
    """Tell the owner if the trouble has lasted, unless they know."""
    now = time.time()
    since = _note_trouble(gate, now)
    if now - since >= LASTING_SECONDS and not _is_told(gate) and _may_send(gate, _TELLING):
        error_alerts.tell(_outage_text(since, now), lambda taken: _after_telling(gate) if taken else None)


def _after_telling(gate: _Gate) -> None:
    _note_told(gate, True)
    # An answer that came while the message was on its way found nothing to take back, and the next one may be
    # hours away. It has deleted the note of when the trouble began.
    if gate.own.since is None and _ask_cache(lambda: _shared().get(_SINCE), True) is None:
        _tell_it_is_back(gate)


def _after_answer(gate: _Gate) -> None:
    """Forget the trouble, and tell the owner that it is over if they were told of it."""
    # This comes first: from here on, a failure in another process is new trouble.
    with gate.own.lock:
        gate.own.since = None
    _ask_cache(lambda: _shared().delete(_SINCE), False)
    _tell_it_is_back(gate)


def _tell_it_is_back(gate: _Gate) -> None:
    # A restart can stop the message on its way. So the note stays until Telegram has taken it, and until then
    # a later answer sends it again.
    if _is_told(gate) and _may_send(gate, _TELLING_BACK):
        error_alerts.tell(
            "The file store is answering again.", lambda taken: _note_told(gate, False) if taken else None
        )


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
        code = error.code if isinstance(error, S3Error) else None
        if code == "NoSuchKey":  # there is no such file
            answered = True
            raise
        # With a wrong name in the settings, or a bucket that was lost, every file would seem to be missing.
        bad_request = code == "NoSuchBucket" or _status(error) in _BAD_REQUEST
        # The answer began and then broke off, as when the store has lost part of the file. With no answer at all,
        # the client raises this error only while a big file is being sent, and then no file is being read.
        broke_off = isinstance(error, ProtocolError) and not sending
        if not (bad_request or broke_off):
            answered = False
        logger.warning("The file store gave no usable answer: %s", _kind(error))
        # Those two are no trouble to the gate, so it tells nobody. Nor does it if only saving fails, as with a
        # full disk: each answer to a reader ends the trouble before it has lasted.
        untold = bad_request or broke_off or sending
        text = f"The file store gave no usable answer: {_kind(error)}"
        raise StoreTrouble(text, untold=untold, broke_off=broke_off) from error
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
