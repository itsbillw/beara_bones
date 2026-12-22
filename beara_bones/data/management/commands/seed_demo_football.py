"""Seed a fictional league with two seasons of realistic fixtures, for local development.

    uv run python beara_bones/manage.py seed_demo_football

The current season is part-played: results up to last weekend, fixtures to come after that,
with a couple of postponed games played late. Earlier seasons are complete, so head-to-head
and the Elo ratings have history. Everything is generated from a fixed seed; nothing touches
the network.

Each season goes into the warehouse as a passed pull (API-shaped pages, as a real pull would
be), then the marts are published, so the site shows the demo league like any other. Running
it again adds newer pulls, which replace the older ones. It takes the pipeline lock.

It refuses unless settings.DEBUG is on or --force is given: the pulls can't be taken back out of a
warehouse, so on the Pi it would leave a permanent "Demo League" in every later publish.
"""

import math
import random
import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.utils import timezone

from data.models import League, Season
from football.locking import PipelineLock
from football.seasons import current_season, season_label

DEMO_LEAGUE_ID = 990000
DEMO_LEAGUE_NAME = "Demo League"
TEAM_ID_BASE = 990000

# Fictional clubs with a rough strength (attack, defence), so the table has a shape.
TEAMS = [
    ("Ashford Rovers", 1.55, 0.70),
    ("Brightwater United", 1.50, 0.75),
    ("Castleford City", 1.40, 0.80),
    ("Dunmore Athletic", 1.35, 0.85),
    ("Eastgate Wanderers", 1.25, 0.90),
    ("Fenwick Town", 1.20, 0.95),
    ("Greyhaven Albion", 1.15, 0.95),
    ("Harbour Lane", 1.10, 1.00),
    ("Ironbridge", 1.05, 1.00),
    ("Kingsmere", 1.05, 1.05),
    ("Larkfield Park", 1.00, 1.05),
    ("Millbrook Forest", 1.00, 1.10),
    ("Northcliffe", 0.95, 1.10),
    ("Oakridge County", 0.95, 1.15),
    ("Penwith Harriers", 0.90, 1.15),
    ("Queensport", 0.90, 1.20),
    ("Redcastle", 0.85, 1.25),
    ("Stonehill Vale", 0.85, 1.30),
    ("Thornbury", 0.80, 1.30),
    ("Westmarsh", 0.75, 1.40),
]
VENUE_SUFFIX = ["Park", "Road", "Lane", "Ground", "Stadium"]
HOME_ADVANTAGE = 1.18
BASE_GOALS = 1.12
FIRST_HALF_SHARE = 0.45  # a little under half of goals come before the break


def _poisson(rng: random.Random, lam: float) -> int:
    threshold, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= threshold:
            return k
        k += 1


def _first_half(rng: random.Random, goals: int) -> int:
    """How many of a side's goals came before half time."""
    return sum(rng.random() < FIRST_HALF_SHARE for _ in range(goals))


def _round_robin(n: int) -> list[list[tuple[int, int]]]:
    """Double round robin by the circle method: 2(n-1) rounds of n/2 games."""
    teams = list(range(n))
    rounds = []
    for r in range(n - 1):
        pairs = []
        for i in range(n // 2):
            a, b = teams[i], teams[n - 1 - i]
            pairs.append((a, b) if (r + i) % 2 == 0 else (b, a))
        rounds.append(pairs)
        teams = [teams[0], teams[-1], *teams[1:-1]]
    return rounds + [[(b, a) for a, b in pairs] for pairs in rounds]


def _round_dates(year: int, played: int, last_played: date | None, rounds: int = 38) -> list[date]:
    """Matchday dates: from the second Saturday of August, with the played rounds squeezed (as
    midweek rounds do) so the last of them lands on `last_played`, then weekly after that."""
    start = date(year, 8, 8)
    start += timedelta(days=(5 - start.weekday()) % 7)
    if last_played is None or played < 2:
        first = start if last_played is None else last_played
        return [first + timedelta(weeks=r) for r in range(rounds)]
    span = (last_played - start).days
    if span < (played - 1) * 3:  # too early in the real calendar: just count back weekly
        start, span = last_played - timedelta(weeks=played - 1), (played - 1) * 7
    dates = [start + timedelta(days=round(span * r / (played - 1))) for r in range(played)]
    return dates + [last_played + timedelta(weeks=r) for r in range(1, rounds - played + 1)]


class Command(BaseCommand):
    help = "Seed a fictional 20-team league (two seasons by default) for local development."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--played", type=int, default=24, help="Rounds played this season (default 24 of 38)")
        parser.add_argument("--seed", type=int, default=7)
        parser.add_argument("--seasons", type=int, default=2, help="Seasons to seed, this one included (default 2)")
        parser.add_argument(
            "--force",
            action="store_true",
            help="Seed even with DEBUG off (the demo pulls stay in that warehouse for good)",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        if not (settings.DEBUG or options["force"]):
            raise CommandError(
                "seed_demo_football is for local development: DEBUG is off, so this looks like production. "
                "The demo pulls can't be removed from the warehouse afterwards; pass --force to seed anyway."
            )
        lock = PipelineLock()
        if not lock.acquire():
            raise CommandError("Another pipeline run is in progress; try again when it finishes.")
        with lock:
            self._seed(options)

    def _seed(self, options: dict[str, Any]) -> None:
        rng = random.Random(options["seed"])  # nosec B311 - demo data, not security
        this_season = current_season()
        played = max(0, min(38, options["played"]))
        League.objects.update_or_create(id=DEMO_LEAGUE_ID, defaults={"name": DEMO_LEAGUE_NAME, "order": 99})
        seasons = max(1, options["seasons"])
        for year in range(this_season - seasons + 1, this_season + 1):
            Season.objects.get_or_create(api_year=year, defaults={"display": season_label(year)})

        # The current season kicks off in August and round `played` finished last weekend;
        # last season ran weekly from August and is complete.
        today = timezone.localdate()
        last_saturday = today - timedelta(days=(today.weekday() - 5) % 7 or 7)
        by_season = {
            this_season: self._season(rng, this_season, _round_dates(this_season, played, last_saturday), played=played)
        }
        # Older seasons come after this one, so adding some leaves the newer ones unchanged.
        for year in range(this_season - 1, this_season - seasons, -1):
            by_season[year] = self._season(rng, year, _round_dates(year, 38, None), played=38)
        self._load_and_publish(by_season)
        total = sum(len(rows) for rows in by_season.values())
        self.stdout.write(
            self.style.SUCCESS(f"Seeded {total} fixtures for {DEMO_LEAGUE_NAME} (league id {DEMO_LEAGUE_ID}).")
        )

    def _load_and_publish(self, by_season: dict[int, list[dict[str, Any]]]) -> None:
        """Each season as a passed pull in the warehouse, fixtures_current rebuilt, then one publish."""
        from data import publishing
        from football.api_pages import api_page
        from football.gates import run_dbt
        from football.raw_store import make_pull_id
        from football.warehouse import duckdb_path, load_pull, record_outcome

        db = duckdb_path()
        pulled_at = datetime.now(UTC)
        for year, rows in sorted(by_season.items()):
            pull_id = make_pull_id(DEMO_LEAGUE_ID, year, pulled_at)
            failures = load_pull(db, pull_id, DEMO_LEAGUE_ID, year, pulled_at, [api_page(DEMO_LEAGUE_ID, year, rows)])
            if failures:
                raise CommandError(f"dlt refused the demo pull: {failures[0]}")
            record_outcome(db, pull_id, "passed")
        failures = run_dbt(db, None, select="+fixtures_current")
        if failures:
            raise CommandError(f"dbt failed building fixtures_current: {failures[0]}")
        result = publishing.publish(str(uuid.uuid4()))
        if not result.published:
            raise CommandError(str(result))
        self.stdout.write(str(result))

    def _season(self, rng: random.Random, year: int, round_dates: list[date], *, played: int) -> list[dict[str, Any]]:
        form = [rng.uniform(0.9, 1.1) for _ in TEAMS]  # each season plays out a little differently
        postponed = (
            {(rng.randrange(3, max(4, played - 4)), rng.randrange(10)) for _ in range(2)} if played > 8 else set()
        )
        # Half-time splits draw from their own stream, so the full-time results stay the same
        # as before half-time scores existed.
        ht_rng = random.Random(year)  # nosec B311 - demo data, not security
        fixtures = []
        for r, pairs in enumerate(_round_robin(len(TEAMS)), start=1):
            saturday = round_dates[r - 1]
            for i, (h, a) in enumerate(pairs):
                day = saturday + timedelta(days=1 if i >= 7 else 0)
                kickoff = datetime(day.year, day.month, day.day, 15 if i < 7 else 16, 30 if i % 3 else 0)
                is_played = r <= played
                if (r, i) in postponed:
                    # Rearranged to a midweek a few weeks later; still counted as played if that has passed.
                    kickoff += timedelta(weeks=3, days=-4)
                    is_played = r + 3 <= played
                home_name, h_att, h_def = TEAMS[h]
                away_name, a_att, a_def = TEAMS[a]
                hg = ag = hth = hta = None
                if is_played:
                    hg = _poisson(rng, BASE_GOALS * HOME_ADVANTAGE * h_att * a_def * form[h] / form[a])
                    ag = _poisson(rng, BASE_GOALS * a_att * h_def * form[a] / form[h])
                    hth, hta = _first_half(ht_rng, hg), _first_half(ht_rng, ag)
                fixtures.append(
                    {
                        "fixture_id": int(f"{year % 100}{r:02d}{i:02d}") + 99000000,
                        "date": timezone.make_aware(kickoff),
                        "venue_name": f"{home_name.split()[0]} {VENUE_SUFFIX[h % len(VENUE_SUFFIX)]}",
                        "status_short": "FT" if is_played else "NS",
                        "status_long": "Match Finished" if is_played else "Not Started",
                        "league_name": DEMO_LEAGUE_NAME,
                        "league_round": f"Regular Season - {r}",
                        "home_team_id": TEAM_ID_BASE + h + 1,
                        "home_team_name": home_name,
                        "away_team_id": TEAM_ID_BASE + a + 1,
                        "away_team_name": away_name,
                        "goals_home": hg,
                        "goals_away": ag,
                        "halftime_home": hth,
                        "halftime_away": hta,
                    }
                )
        return fixtures
