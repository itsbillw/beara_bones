"""Keeps the pictures that apps show with a link to the football page, and holds back a rush for them (ADR-0032).

A post in a busy place makes many apps ask for its picture within seconds, and a page has one of the few threads
that answer visitors. So each process draws one picture at a time, only two requests at once may draw or wait
for that, and whoever waits gives up after seconds. Everybody else gets None at once: the view then sends the
site's own picture as a stand-in. A stand-in is never stored, so the next request tries again.

A new card that borrows the table's picture goes in ``_BORROW_THE_TABLE``. One with a picture of its own needs
nothing here, unless it is a chart on the Team tab: ``kind_of`` gives "club" for every link to a club.
"""

import ipaddress
import logging
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import replace

from beara_bones.release import release_id
from django.core.cache import caches

from .cache_utils import football_dashboard_cache_version
from .share_link import ShareLink

logger = logging.getLogger(__name__)

AT_ONCE = 2  # requests in each process that may draw or wait
WAIT_SECONDS = 3  # how long the second waits
DRAWINGS_A_MINUTE = 20  # for one visitor's address, in each process. Stored pictures never count

# These show the league table's picture (data/preview_facts.py), so they share the stored one.
_BORROW_THE_TABLE = ("projection", "game-state", "records", "grid")

# The clock of the visitors' allowances, which tests move.
_now = time.monotonic


class _Limits:
    """Who may draw, in this process."""

    def __init__(self) -> None:
        self.places = threading.BoundedSemaphore(AT_ONCE)
        self.drawing = threading.Lock()
        self.drawn: deque[tuple[float, str]] = deque()  # the last minute's drawings: when, and for whom
        self.noting = threading.Lock()  # for ``drawn``; nothing slow happens while it is held


_limits = _Limits()


def reset() -> None:
    """Forget who drew, for tests. A request that is still inside leaves by the old limits."""
    global _limits
    _limits = _Limits()


def stamp(version: int | None) -> str:
    """What a picture was made from: the code, the publish with the number ``version``, and the leagues' settings.

    Read the number and the stamp before any figures. If a publish lands in between, the new figures are kept under
    the older stamp and drawn once more, where old figures under the new stamp would stay until the next publish.
    """
    return f"{release_id()}:{version}:{football_dashboard_cache_version()}"


def kind_of(link: ShareLink) -> str:
    """Which picture the link has. It is in the log too, so never anything that a visitor typed."""
    if link.team is not None:
        return "club"  # also for its three charts
    if link.show is None:
        return "race"
    return "table" if link.show in _BORROW_THE_TABLE else link.show


def _key(link: ShareLink) -> str:
    """The words that change the picture, in their usual order."""
    return replace(link, show=kind_of(link), against=None, v=None).query()


def _stored(key: str, stamp: str) -> bytes | None:
    try:
        stored: tuple[str, bytes] | None = caches["previews"].get(key)
    except Exception as error:  # a damaged file can raise nearly anything
        # As if it weren't there: the new drawing takes its place. Raising would leave it there for good.
        logger.warning("Link preview: could not read a stored picture (%r)", error)
        return None
    return stored[1] if stored is not None and stored[0] == stamp else None


def _visitor(address: str | None) -> str:
    """Whose allowance a request uses. All those without an address share one."""
    try:
        ip = ipaddress.ip_address(address or "")
    except ValueError:
        return ""
    if isinstance(ip, ipaddress.IPv6Address):
        if ip.ipv4_mapped is None:
            return f"{int(ip) >> 64:x}"  # a household or a server usually has all the addresses that begin so
        ip = ip.ipv4_mapped
    return str(ip)


def _has_used_up(limits: _Limits, visitor: str) -> bool:
    with limits.noting:
        # Drawings older than a minute go, and with them the addresses.
        while limits.drawn and _now() - limits.drawn[0][0] >= 60:
            limits.drawn.popleft()
        return sum(who == visitor for _, who in limits.drawn) >= DRAWINGS_A_MINUTE


def log_stand_in(kind: str, why: str) -> None:
    """One line for each stand-in: preview() writes it when it gives None, and the view when something failed."""
    logger.info("Link preview: stand-in for %s (%s)", kind, why)


def preview(link: ShareLink, stamp: str, address: str | None, make: Callable[[], bytes]) -> bytes | None:
    """The link's picture, stored or drawn by ``make``, or None for the stand-in.

    ``stamp`` is what stamp() gave before the link was read, and ``address`` the visitor's. What ``make`` raises
    comes out, and nothing is stored.
    """
    limits, kind, key = _limits, kind_of(link), _key(link)
    if (picture := _stored(key, stamp)) is not None:
        return picture
    visitor = _visitor(address)
    # Before taking a place, so that one who asks too much doesn't keep others from theirs. Two requests at once
    # can therefore make it one drawing more.
    if _has_used_up(limits, visitor):
        log_stand_in(kind, "limit")
        return None
    if not limits.places.acquire(blocking=False):
        log_stand_in(kind, "busy")
        return None
    try:
        if not limits.drawing.acquire(timeout=WAIT_SECONDS):
            log_stand_in(kind, "slow")
            return None
        try:
            if (picture := _stored(key, stamp)) is not None:  # the one before drew it
                return picture
            with limits.noting:
                limits.drawn.append((_now(), visitor))  # before drawing: one that fails costs as much
            return _draw(kind, key, stamp, make)
        finally:
            limits.drawing.release()
    finally:
        limits.places.release()


def _draw(kind: str, key: str, stamp: str, make: Callable[[], bytes]) -> bytes:
    began = time.monotonic()
    picture = make()
    logger.info("Link preview: drew %s in %.1f s", kind, time.monotonic() - began)
    caches["previews"].set(key, (stamp, picture))
    return picture
