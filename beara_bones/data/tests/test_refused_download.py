"""
A cut-short download through the real command: loading, dbt, Soda and publish (ADR-0031).

Only the supplier, the file store and Telegram are stand-ins. No run here is a nightly one, so nothing
is pushed to Uptime Kuma.
"""

import itertools
import json
import os
import shutil
import tempfile
from datetime import UTC, datetime, timedelta
from functools import partial
from io import StringIO
from pathlib import Path
from typing import Any
from unittest.mock import patch

import httpx
from django.core.management import CommandError, call_command
from django.test import TransactionTestCase

from data.models import League, Season
from data.serving_models import Fixture
from football import extract, raw_store
from football.api_pages import api_page
from tests.fakes import FakeMinio

from .helpers import _unpublish

BUCKET = "football"
SEASON = 2025
CLUBS = 20
PLAYED = 161
KICK_OFF = datetime(2025, 8, 16, 14, tzinfo=UTC)


def _pairings() -> list[tuple[int, int, int]]:
    """(matchweek, home, away) for a double round robin of the clubs: 380 games."""
    clubs = list(range(1, CLUBS + 1))
    first = []
    for week in range(1, CLUBS):
        first += [(week, clubs[i], clubs[-1 - i]) for i in range(CLUBS // 2)]
        clubs.insert(1, clubs.pop())
    return first + [(week + CLUBS - 1, away, home) for week, home, away in first]


def _season(league: int, played: int) -> list[dict[str, Any]]:
    """The supplier's items for a whole season, its first `played` games with a result."""
    rows = []
    for number, (week, home, away) in enumerate(_pairings(), start=1):
        done = number <= played
        rows.append(
            {
                "fixture_id": league * 1000 + number,
                "date": KICK_OFF + timedelta(weeks=week - 1),
                "status_short": "FT" if done else "NS",
                "league_name": f"League {league}",
                "league_round": f"Regular Season - {week}",
                "venue_name": "Ground",
                "home_team_id": league * 100 + home,
                "home_team_name": f"Club {home}",
                "away_team_id": league * 100 + away,
                "away_team_name": f"Club {away}",
                "goals_home": 1 if done else None,
                "goals_away": 0 if done else None,
            }
        )
    items: list[dict[str, Any]] = api_page(league, SEASON, rows)["response"]
    return items


class RefusedDownloadTests(TransactionTestCase):
    """A TransactionTestCase: in a TestCase the read holds a lock that the next publish waits for."""

    def setUp(self) -> None:
        League.objects.get_or_create(id=39, defaults={"name": "Premier League", "order": 0})
        League.objects.get_or_create(id=140, defaults={"name": "La Liga", "order": 1})
        Season.objects.get_or_create(api_year=SEASON, defaults={"display": "2025/26", "order": 0})
        _unpublish()
        self.addCleanup(_unpublish)

        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        self.db = tmp / "football.duckdb"
        self.store = FakeMinio()
        self.answers: dict[int, list[dict[str, Any]]] = {}
        self.sent: list[str] = []

        env = patch.dict(
            os.environ,
            {
                "FOOTBALL_DUCKDB_PATH": str(self.db),
                "RAPIDAPI_KEY": "made-up",  # pragma: allowlist secret
                "S3_FOOTBALL_BUCKET": BUCKET,
                "TELEGRAM_BOT_TOKEN": "made-up",
                "TELEGRAM_CHAT_ID": "made-up",
                "DAGSTER_HOME": "",
            },
        )
        env.start()
        self.addCleanup(env.stop)

        def supplier(request: httpx.Request) -> httpx.Response:
            items = self.answers[int(request.url.params["league"])]
            body = {"errors": [], "results": len(items), "paging": {"current": 1, "total": 1}, "response": items}
            return httpx.Response(200, content=json.dumps(body).encode())

        start = datetime.now(UTC) - timedelta(hours=1)
        clock = (start + timedelta(seconds=n) for n in itertools.count())
        pull = partial(
            extract.pull_fixtures,
            http=httpx.Client(transport=httpx.MockTransport(supplier)),
            now=partial(next, clock),
            sleep=lambda s: None,
        )

        def telegram(url: str, *, json: dict[str, str], timeout: int) -> Any:
            self.sent.append(json["text"])
            return type("Answer", (), {"ok": True})()

        for target, stand_in in (
            ("football.stages.pull_fixtures", pull),
            ("football.stages.get_s3_client", lambda: self.store),
            ("football.crests.get_s3_client", lambda: self.store),
            ("football.object_store.get_s3_client", lambda: self.store),
            ("football.notify.requests.post", telegram),
        ):
            patcher = patch(target, stand_in)
            patcher.start()
            self.addCleanup(patcher.stop)

    def full(self, league: int, *, one_more_result: bool = False) -> list[dict[str, Any]]:
        return _season(league, PLAYED + one_more_result)

    def download(self, answers: dict[int, list[dict[str, Any]]]) -> None:
        self.answers = answers
        call_command(
            "run_football_pipeline", "--league", "39", "--league", "140", "--season", str(SEASON), stdout=StringIO()
        )

    def served(self, league: int) -> tuple[int, int]:
        """(games, games with a result) that the site reads."""
        games = Fixture.objects.filter(league_id=league, league_season=SEASON)
        return games.count(), games.filter(goals_home__isnull=False).count()

    def copy_in_use(self, league: int) -> str:
        found = raw_store.latest_passed_pull(self.store, BUCKET, league, SEASON)
        assert found is not None
        return found.pull_id

    def newest_outcome(self, league: int) -> dict[str, Any]:
        outcome = raw_store.list_pulls(self.store, BUCKET, league, SEASON)[-1].outcome
        assert outcome is not None
        return outcome

    def lose_the_data_file(self) -> None:
        self.db.unlink()

    def test_twelve_games_do_not_replace_380(self) -> None:
        self.download({39: self.full(39), 140: self.full(140)})
        first_pull = self.copy_in_use(39)
        changed = self.full(140, one_more_result=True)
        with self.assertRaisesMessage(CommandError, "1 league-season(s) failed"):
            self.download({39: self.full(39)[:12], 140: changed})
        self.assertEqual(self.served(39), (380, 161))  # games and results that the site reads
        self.assertEqual(self.served(140), (380, 162))  # the other league went on
        self.assertEqual(self.copy_in_use(39), first_pull)
        self.assertEqual(self.newest_outcome(39)["status"], "failed")
        [message] = self.sent
        self.assertIn("comparison: Fewer games than before", message)

    def test_a_download_after_the_data_file_is_lost(self) -> None:
        self.download({39: self.full(39), 140: self.full(140)})
        self.lose_the_data_file()
        with self.assertRaisesMessage(CommandError, "1 league-season(s) failed"):
            self.download({39: self.full(39)[:12], 140: self.full(140)})
        self.assertEqual(self.served(39), (380, 161))  # refused, and still on the site: our copy was loaded again
        self.assertEqual(self.served(140), (380, 161))
