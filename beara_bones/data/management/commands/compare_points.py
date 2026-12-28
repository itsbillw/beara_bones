"""
Compare each club's points in our league tables with the supplier's own tables, and list the clubs that differ.

Usage: python manage.py compare_points [--league 40] [--season 2019 | --current]

A difference can mean that a points deduction is missing from data_modelling/seeds/points_deductions.csv
(docs/pipeline.md). It makes one request for each league and season with a table on the site, a second apart, and
writes nothing. It takes the pipeline lock, so nothing is published while it reads. It stops early rather than
use up the requests that the nightly update needs, and exits 1 if it stopped or a season failed.
"""

import time
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db.models import F, Max, Window

from data.models import League, Season
from data.serving_models import ServingStanding, ServingTeam
from data.serving_payload import published_version
from football.extract import ExtractError
from football.locking import PipelineLock
from football.official import OutOfRequests, official_points
from football.seasons import season_label

PAUSE = 1  # seconds between requests
SPARE_REQUESTS = 50  # left for the nightly update
MAX_FAILURES_IN_A_ROW = 3

Pair = tuple[int, int]  # league, season
Tables = dict[Pair, dict[int, int]]  # each club's points


def _count(number: int, noun: str) -> str:
    return f"{number} {noun}{'' if number == 1 else 's'}"


def _label(pair: Pair, leagues: dict[int, League]) -> str:
    league, season = pair
    known = leagues.get(league)
    name = f"{known.name} {known.season_label(season)}" if known else season_label(season)
    return f"{name} (league {league}, season {season})"


class Command(BaseCommand):
    help = "List the clubs whose points in our league tables differ from the supplier's (one request per season)"

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--league", type=int, help="Only this league id. Default: every league with a table.")
        scope = parser.add_mutually_exclusive_group()
        scope.add_argument("--season", type=int, metavar="YEAR", help="Only the season that starts in this year.")
        scope.add_argument("--current", action="store_true", help="Only each league's current season.")

    def handle(self, *args: Any, **options: Any) -> None:
        lock = PipelineLock()
        if not lock.acquire():
            raise CommandError("Another pipeline run is in progress; try again when it finishes.")
        with lock:
            self._compare(*self._our_tables(options))

    def _our_tables(self, options: dict[str, Any]) -> tuple[Tables, list[Pair]]:
        """The last overall table of each league-season asked for, and the current seasons that have none."""
        tables: Tables = {}
        if published_version() is not None:  # before the first publish there is no table to read
            rows = ServingStanding.objects.filter(view="overall")
            if options["league"] is not None:
                rows = rows.filter(league=options["league"])
            if options["season"] is not None:
                rows = rows.filter(season=options["season"])
            last = Window(Max("k"), partition_by=[F("league"), F("season")])
            for league, season, club, points in (
                rows.annotate(last_k=last)
                .filter(k=F("last_k"))
                .order_by("league", "season", "pos")
                .values_list("league", "season", "team_key", "pts")
            ):
                tables.setdefault((league, season), {})[club] = points
        missing: list[Pair] = []
        if options["current"]:
            current = [
                (known.id, now.api_year)
                for known in League.objects.all()
                if options["league"] in (None, known.id) and (now := Season.objects.current(known.calendar))
            ]
            missing = [pair for pair in current if pair not in tables]
            tables = {pair: table for pair, table in tables.items() if pair in current}
        return tables, missing

    def _compare(self, tables: Tables, missing: list[Pair]) -> None:
        leagues = {league.id: league for league in League.objects.all()}
        if tables:
            self.stdout.write(f"This will make {_count(len(tables), 'request')} to the supplier, a second apart.")
        for pair in missing:
            self.stdout.write(f"{_label(pair, leagues)}: not compared, the site has no table for it")
        if not tables:
            raise CommandError("The site has no league table for that, so there is nothing to compare.")

        clubs = dict(ServingTeam.objects.values_list("team_key", "name"))
        compared = differing = failed = in_a_row = 0
        waiting = len(tables)
        stopped = ""
        for pair, ours in tables.items():
            if waiting < len(tables):
                time.sleep(PAUSE)
            waiting -= 1
            label = _label(pair, leagues)
            try:
                theirs, left = official_points(*pair)
            except ExtractError as exc:
                self.stdout.write(f"{label}: not compared, {exc}")
                failed += 1
                in_a_row += 1
                if isinstance(exc, OutOfRequests):
                    stopped = str(exc)
                elif in_a_row == MAX_FAILURES_IN_A_ROW and waiting:
                    stopped = "there were three failures in a row"
            else:
                in_a_row = 0
                if theirs:
                    compared += 1
                    differing += self._list_differences(label, ours, theirs, clubs)
                else:
                    self.stdout.write(f"{label}: not compared, the supplier has no table")
                if left is not None and waiting and left < waiting + SPARE_REQUESTS:
                    stopped = f"the key has only {_count(left, 'request')} left, and {SPARE_REQUESTS} are kept spare"
            if stopped:
                break

        total = len(tables) + len(missing)
        self.stdout.write(
            f"Compared {compared} of {_count(total, 'season')}:"
            f" {differing} with differences, {total - compared} not compared."
        )
        if stopped:
            raise CommandError(f"Stopped early, because {stopped}. {_count(waiting, 'season')} not asked for.")
        if failed:
            raise CommandError(f"{_count(failed, 'season')} failed; each is named above.")

    def _list_differences(
        self, label: str, ours: dict[int, int], theirs: dict[int, int], names: dict[int, str]
    ) -> bool:
        """Print the clubs whose points differ, or that only one side has. Returns whether there were any."""
        lines = []
        for club in [*ours, *(club for club in theirs if club not in ours)]:
            our_points, their_points = ours.get(club), theirs.get(club)
            if our_points == their_points:
                continue
            here = "not in ours" if our_points is None else f"{our_points} points in ours"
            there = "not in the supplier's" if their_points is None else f"{their_points} points in the supplier's"
            if our_points is not None and their_points is not None:
                there = f"{their_points} in the supplier's"
            lines.append(f"  {names.get(club) or 'Unknown name'} (club {club}): {here}, {there}")
        if lines:
            self.stdout.write("\n".join([f"{label}: {_count(len(lines), 'difference')}", *lines]))
        return bool(lines)
