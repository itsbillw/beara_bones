"""
List every headline that a link to a running site's football page would show, for a person to read through.

Usage: python manage.py list_headlines https://itsbillw.eu

A line for each league and season: the race, the bottom of the race, attack vs defence and the Elo ratings, or
"no games". It only reads the public page and the addresses it loads its figures from, one at a time, and writes
nothing. It reads no database, so it can be run from anywhere.
"""

import json
from collections.abc import Callable, Iterator
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urlsplit
from urllib.request import getproxies, proxy_bypass

import urllib3
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.utils import timezone
from urllib3.exceptions import HTTPError

from data.headlines import words_for
from data.share_link import ShareLink

CONNECT_SECONDS = 10
ANSWER_SECONDS = 30
# Reading is safe to ask for again.
RETRIES = urllib3.Retry(total=2, backoff_factor=1, status_forcelist=(429, 502, 503, 504), raise_on_status=False)

_ASKS: tuple[tuple[str | None, str | None], ...] = (  # (show, clubs)
    ("race", None),
    ("race", "bottom"),
    ("attack-defence", None),
    ("ratings", None),
)


class _Lists(HTMLParser):
    """The league and season dropdowns of /data."""

    def __init__(self) -> None:
        super().__init__()
        self.options: dict[str, list[tuple[int, str]]] = {"fd-league": [], "fd-season": []}
        self._list: str | None = None
        self._value: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        found = dict(attrs)
        if tag == "select":
            self._list = found.get("id") if found.get("id") in self.options else None
        elif tag == "option":
            self._value = found.get("value")

    def handle_data(self, data: str) -> None:
        if self._list and self._value and data.strip():
            self.options[self._list].append((int(self._value), data.strip()))
            self._value = None

    def handle_endtag(self, tag: str) -> None:
        if tag == "select":
            self._list = None


def headlines_of(fetch: Callable[[str], str]) -> Iterator[str]:
    """A line for each league and season of the site that `fetch` reads: it takes a path and gives the answer."""
    lists = _Lists()
    lists.feed(fetch("/data"))
    leagues, seasons = lists.options["fd-league"], lists.options["fd-season"]
    if not leagues or not seasons:
        raise ValueError("/data has no list of leagues and seasons")
    today = timezone.localdate()  # the date is on no line
    for league, name in leagues:
        ratings: dict[str, Any] | None = None
        for season, _label in seasons:
            payload = json.loads(fetch(f"/data/api/season?league={league}&season={season}"))
            label = payload["season"]["label"]  # a league that plays by the calendar year names it differently
            if not payload["matches"]:
                yield f"{name} {label} | no games"
                continue
            if ratings is None:
                ratings = json.loads(fetch(f"/data/api/elo?league={league}"))
            said = [
                words_for(ShareLink(league, season, show=show, clubs=clubs), payload, today, ratings).headline
                for show, clubs in _ASKS
            ]
            yield " | ".join([f"{name} {label}", *said])


def _fetcher(site: str) -> Callable[[str], str]:
    parts = urlsplit(site)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise CommandError(f"Give the site's address, starting http:// or https://, not {site!r}")
    options: dict[str, Any] = {
        "timeout": urllib3.Timeout(connect=CONNECT_SECONDS, read=ANSWER_SECONDS),
        "retries": RETRIES,
    }
    # urllib3 doesn't look for the computer's proxy by itself.
    proxy = None if proxy_bypass(parts.hostname) else getproxies().get(parts.scheme)
    http = urllib3.ProxyManager(proxy, **options) if proxy else urllib3.PoolManager(**options)
    base = site.rstrip("/")

    def fetch(path: str) -> str:
        url = f"{base}{path}"
        try:
            response = http.request("GET", url)
        except HTTPError as e:
            raise CommandError(f"Couldn't read {url}: {type(e).__name__}") from e
        if response.status != 200:
            raise CommandError(f"Couldn't read {url}: status {response.status}")
        return response.data.decode()

    return fetch


class Command(BaseCommand):
    help = "List the headlines that links to a running site's football page would show."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("site", help="the site's address, such as https://itsbillw.eu")

    def handle(self, *args: Any, site: str, **options: Any) -> None:
        for line in headlines_of(_fetcher(site)):
            self.stdout.write(line)
