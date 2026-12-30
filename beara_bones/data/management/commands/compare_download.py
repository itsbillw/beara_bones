"""
Show what a refused download lacks, before the owner accepts it (ADR-0031, docs/pipeline.md).

Usage: python manage.py compare_download --league 357 --season 2026   (make compare-download LEAGUE=357 SEASON=2026)

"Our copy" is the newest passed pull in the file store. "The refused download" is the newest failed one, newer than
our copy, that football.comparison still refuses: a later one may have failed another check, and a check-only one
has no outcome. Everything is counted from the stored pages.

It only reads: it asks the supplier nothing, writes nothing and takes no lock.
"""

import logging
import os
from collections.abc import Callable
from typing import Any

import certifi
import urllib3
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.utils import timezone

from data.models import League, season_label_for
from football import object_store
from football.comparison import Contents, contents, missing_by_club, refuse, unreadable
from football.gates import GateFailure
from football.raw_store import PullInfo, decided_pulls_newest_first, stored_contents, stored_pages

logger = logging.getLogger(__name__)

ONE_EACH = (
    "To look at a refused download, type both the league and the season: make compare-download LEAGUE=357 SEASON=2026"
)
# Somebody is waiting at a keyboard. Reading is safe to try again.
CONNECT_SECONDS = 10
ANSWER_SECONDS = 30
RETRIES = 2


def _client() -> Any:
    pool = urllib3.PoolManager(
        timeout=urllib3.Timeout(connect=CONNECT_SECONDS, read=ANSWER_SECONDS),
        retries=urllib3.Retry(total=RETRIES, backoff_factor=0.5),
        cert_reqs="CERT_REQUIRED",
        ca_certs=os.environ.get("SSL_CERT_FILE") or certifi.where(),
    )
    return object_store.get_s3_client(http_client=pool)


def _one_line(error: Exception) -> str:
    first = next(iter(str(error).strip().splitlines()), "")
    return f"{type(error).__name__}: {first}"[:200] if first else type(error).__name__


def _store_failed(why: str) -> CommandError:
    return CommandError(f"The file store couldn't be read, so nothing can be compared ({why}). Try again in a few minutes.")


def _name(league: int, season: int) -> str:
    """As the site names them; the league's number if it isn't in Admin."""
    name = League.objects.filter(id=league).values_list("name", flat=True).first() or f"League {league}"
    return f"{name} {season_label_for(league, season)}"


def _downloaded(pull: PullInfo) -> str:
    when = timezone.localtime(pull.pulled_at)  # Spain time, the site's
    return f"  downloaded {when.day} {when:%B %Y, %H:%M} Spain time"


def _held(found: Contents) -> str:
    games = "1 game" if len(found.games) == 1 else f"{len(found.games)} games"
    return f"  {games}, {len(found.results)} with a result"


def _missing(
    held: Contents, our_pages: list[dict[str, Any]], new: Contents, pages: list[dict[str, Any]]
) -> list[str]:
    """Our games that the refused download doesn't have, by club, and the results that it has lost."""
    clubs = missing_by_club(pages, our_pages)
    if clubs:
        lines = ["Games of ours that the refused download doesn't have, by club:"]
        lines += [f"  {club}: {missing} of {total} missing" for club, missing, total in clubs]
    else:
        lines = ["Every game of ours is in the refused download."]
    lines.append("")
    if lost := len(held.results - new.results):
        lines += [f"Games with a result in our copy that have none in the refused download: {lost}", ""]
    return lines


def _ending(league: int, season: int, new: Contents) -> list[str]:
    """The line to type comes last, so that it is what the screen shows."""
    if not new.games:
        return ["Nothing has been changed.", "An empty answer can't be accepted."]
    return [
        "Nothing has been changed.",
        "To accept a download of this size, type the line below. It downloads again,",
        "and takes the new answer only if it has at least these numbers:",
        "",
        f"make pipeline LEAGUE={league} SEASON={season} "
        f"ACCEPT_GAMES={len(new.games)} ACCEPT_RESULTS={len(new.results)}",
    ]


class Command(BaseCommand):
    help = "Show what a refused download lacks, and the line that accepts it (only reads)"

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--league", type=int, action="append", dest="leagues", metavar="ID", help="League id.")
        parser.add_argument(
            "--season", type=int, action="append", dest="seasons", metavar="YEAR", help="The year the season starts in."
        )

    def handle(self, *args: Any, **options: Any) -> None:
        leagues, seasons = options["leagues"] or [], options["seasons"] or []
        if len(leagues) != 1 or len(seasons) != 1:
            raise CommandError(ONE_EACH)
        league, season = leagues[0], seasons[0]
        try:
            client = _client()
            bucket = object_store.football_bucket()
            pulls = decided_pulls_newest_first(client, bucket, league, season)
        except Exception as exc:
            logger.warning("Could not list the pulls of league=%s season=%s: %s", league, season, _one_line(exc))
            raise _store_failed(_one_line(exc)) from None

        ours, newer, why = self._since_our_copy(pulls)
        held: Contents | None = None
        our_pages: list[dict[str, Any]] = []
        if ours is not None:
            try:
                held = stored_contents(client, bucket, ours)
                our_pages = stored_pages(client, bucket, ours)
            except Exception as exc:  # whatever went wrong, we can't tell what a download would lose
                held, why = None, _one_line(exc)
        if why is not None:
            logger.warning("Could not read our copy of league=%s season=%s: %s", league, season, why)
            if ours is None and not newer:
                raise _store_failed(why)

        answer = [_name(league, season), ""]
        if ours is None and why is None:
            answer.append("We have no copy of this season yet, so there is nothing to compare with.")
            self.stdout.write("\n".join(answer))
            return

        found: tuple[PullInfo, list[dict[str, Any]], Contents, GateFailure] | None = None
        for pull in newer:
            try:
                pages = stored_pages(client, bucket, pull)
                new = contents(pages)
            except Exception as exc:
                logger.warning("Could not read pull %s: %s", pull.pull_id, _one_line(exc))
                raise _store_failed(_one_line(exc)) from None
            failure = unreadable(new, why) if why is not None else refuse(new, held)
            if failure is not None:
                found = pull, pages, new, failure
                break

        if found is None:
            if why is not None:
                answer += [f"Our copy couldn't be read ({why}).", ""]
            if newer:
                answer.append("Nothing to accept: a newer download failed, but not for having lost games or results.")
            else:
                answer.append("Nothing was refused: our copy is the newest download.")
        else:
            pull, pages, new, failure = found
            if ours is not None:
                what = _held(held) if held is not None else "  it can't be read"
                answer += ["Our copy, the one in use:", _downloaded(ours), what, ""]
            answer += ["The refused download:", _downloaded(pull), _held(new), ""]
            answer += [f"Why it was refused: {failure.detail}", ""]
            if held is not None and new.games:
                answer += _missing(held, our_pages, new, pages)
            answer += _ending(league, season, new)
        self.stdout.write("\n".join(answer))

    def _since_our_copy(
        self, pulls: list[Callable[[], PullInfo]]
    ) -> tuple[PullInfo | None, list[PullInfo], str | None]:
        """
        Our copy (the newest passed pull); the failed downloads newer than it, newest first; and why the looking
        stopped short, if a pull's records couldn't be read.
        """
        newer: list[PullInfo] = []
        for read in pulls:
            try:
                pull = read()
            except Exception as exc:
                return None, newer, _one_line(exc)
            if pull.state == "passed":
                return pull, newer, None
            if pull.state == "failed":
                newer.append(pull)
        return None, newer, None
