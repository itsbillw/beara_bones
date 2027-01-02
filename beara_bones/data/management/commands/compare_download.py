"""
Show what a refused download lacks, before the owner accepts it (ADR-0033, docs/pipeline.md).

Usage: python manage.py compare_download --league 357 --season 2026   (make compare-download LEAGUE=357 SEASON=2026)

"Our copy" is the newest passed pull in the file store. "The refused download" is the newest failed one, newer than
our copy, that football.comparison still refuses: a later one may have failed another check, and a check-only one
has no outcome. Everything is counted from the stored pages.

It only reads: it asks the supplier nothing, writes nothing and takes no lock.
"""

import logging
import os
from typing import Any

import certifi
import urllib3
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.utils import timezone

from data.refusals import is_past, season_name
from football import object_store
from football.comparison import Contents, contents, missing_by_club, refuse, unreadable
from football.gates import GateFailure
from football.object_store import DAMAGED, NO_ANSWER, error_kind, plain_reason
from football.raw_store import PullInfo, contents_of, decided_pulls_newest_first, stored_pages

logger = logging.getLogger(__name__)

ONE_EACH = (
    "To look at a refused download, type both the league and the season: make compare-download LEAGUE=357 SEASON=2026"
)
REFUSED_DAMAGED = (
    f"The refused download can't be read ({DAMAGED}), so there is nothing to accept. "
    "Download it again, or wait for the next update. If that is refused too, ask Claude."
)
SURE = (
    "Only if you're sure the drop is real, type the line below. "
    "It downloads again, and takes no fewer games or results than this:"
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


def _store_failed(why: str) -> CommandError:
    advice = "Try again in a few minutes." if why == NO_ANSWER else "Ask Claude."
    return CommandError(f"The file store couldn't be read, so nothing can be compared ({why}). {advice}")


def _failed(what: str, error: Exception) -> str:
    """Log the error's kind; the plain reason for it."""
    logger.warning("Could not read %s: %s", what, error_kind(error))
    return plain_reason(error)


def _downloaded(pull: PullInfo) -> str:
    when = timezone.localtime(pull.pulled_at)  # Spain time, the site's
    return f"  downloaded {when.day} {when:%B %Y, %H:%M} Spain time"


def _held(found: Contents) -> str:
    games = "1 game" if len(found.games) == 1 else f"{len(found.games)} games"
    return f"  {games}, {len(found.results)} with a result"


def _missing(clubs: list[tuple[str, int, int]], held: Contents, new: Contents) -> list[str]:
    """Our games that the refused download doesn't have, by club; and the results gone from those that it has."""
    if not clubs:
        return ["Every game of ours is in the refused download.", ""]
    lines = ["Games of ours that the refused download doesn't have, by club:"]
    lines += [f"  {club}: {missing} of {total} missing" for club, missing, total in clubs]
    lines.append("")
    still = len((held.results - new.results) & new.games)
    if still == 1:
        lines += ["1 more game is still there, but without its result.", ""]
    elif still:
        lines += [f"{still} more games are still there, but without their results.", ""]
    return lines


def _advice(why: str | None, past: bool, clubs: list[tuple[str, int, int]], gone: int, our_clubs: int) -> str:
    """
    What the answer looks like, so that the owner needn't have the guide open. `past` says that a routine
    refresh leaves this season alone, and `gone` counts our missing games.
    """
    if why == DAMAGED:
        return "We couldn't compare, so don't accept this yet. Ask Claude."
    if why is not None and past:
        return (
            "We couldn't compare, so don't accept this yet. A past season isn't tried again by itself: "
            "download it again, without the ACCEPT_ words. If it still says so, ask Claude."
        )
    if why is not None:
        return (
            "We couldn't compare, so don't accept this yet. Wait up to three nights: the nightly update tries again. "
            "If it still says so, ask Claude."
        )
    in_every_one = [club for club, missing, _ in clubs if missing == gone]
    if len(in_every_one) == 1:
        return (
            f"Every missing game is one of {in_every_one[0]}'s. The club may have left. "
            "Check the league's own site first."
        )
    if clubs and len(clubs) == our_clubs:
        return "DON'T ACCEPT THIS. Every club has lost games, so this is probably a cut-short answer."
    return "Check the league's own site first: are these games or results really gone?"


def _ending(league: int, season: int, new: Contents, why: str | None, past: bool, advice: str) -> list[str]:
    """
    The line to type comes last, so that it is what the screen shows. If our copy couldn't be read (`why`),
    nothing was compared, so no line that accepts is given.
    """
    if not new.games:
        return ["Nothing has been changed.", "An empty answer can't be accepted."]
    if why is not None:
        lines = ["Nothing has been changed.", advice]
        # Every download is refused while our copy is damaged, so downloading again wouldn't help.
        if past and why != DAMAGED:
            lines += ["", f"make pipeline LEAGUE={league} SEASON={season}"]
        return lines
    return [
        "Nothing has been changed.",
        advice,
        SURE,
        "",
        f"make pipeline LEAGUE={league} SEASON={season} "
        f"ACCEPT_GAMES={len(new.games)} ACCEPT_RESULTS={len(new.results)}",
    ]


class Command(BaseCommand):
    help = "Show what a refused download lacks and, if it can be compared, the line that accepts it (only reads)"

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
        ours: PullInfo | None = None
        newer: list[PullInfo] = []  # the failed downloads newer than our copy, newest first
        why: str | None = None  # why our copy couldn't be read
        try:
            client = _client()
            bucket = object_store.football_bucket()
            for pull in decided_pulls_newest_first(client, bucket, league, season):
                if pull.state == "passed":
                    ours = pull
                    break
                if pull.state == "failed":
                    newer.append(pull)
        except Exception as exc:
            why = _failed(f"the pulls of league={league} season={season}", exc)
            if not newer:
                raise _store_failed(why) from None

        held: Contents | None = None
        our_pages: list[dict[str, Any]] = []
        if ours is not None:
            try:
                our_pages = stored_pages(client, bucket, ours)
                held = contents_of(ours, our_pages)
            except Exception as exc:  # whatever went wrong, we can't tell what a download would lose
                why = _failed(f"our copy of league={league} season={season}", exc)

        answer = [season_name(league, season), ""]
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
                reason = _failed(f"pull {pull.pull_id}", exc)
                raise (CommandError(REFUSED_DAMAGED) if reason == DAMAGED else _store_failed(reason)) from None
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
            clubs: list[tuple[str, int, int]] = []
            gone = our_clubs = 0
            if held is not None and new.games:
                clubs = missing_by_club(pages, our_pages)
                gone, our_clubs = len(held.games - new.games), len(missing_by_club([], our_pages))
                answer += _missing(clubs, held, new)
            past = is_past(league, season)
            answer += _ending(league, season, new, why, past, _advice(why, past, clubs, gone, our_clubs))
        self.stdout.write("\n".join(answer))
