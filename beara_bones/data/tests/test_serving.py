"""Tests of the data app: serving."""

import os
import tempfile
from datetime import UTC
from pathlib import Path
from unittest.mock import patch

from django.core.management import call_command
from django.test import SimpleTestCase, TestCase, TransactionTestCase
from django.urls import reverse

from data.models import Fixture, League

from .helpers import _earlier_season, _marts_page, _unpublish

FIXTURE_RESULT_COLUMNS = [
    "fixture_id",
    "date",
    "timestamp",
    "venue_id",
    "venue_name",
    "status_short",
    "status_long",
    "league_id",
    "league_name",
    "league_season",
    "league_round",
    "home_team_id",
    "home_team_name",
    "away_team_id",
    "away_team_name",
    "goals_home",
    "goals_away",
    "goal_diff_home",
    "result",
    "pts_home",
    "pts_away",
]


TEAM_GAME_COLUMNS = [
    "league_id",
    "league_season",
    "fixture_id",
    "fixture_date",
    "team_id",
    "team_name",
    "opponent_id",
    "opponent_name",
    "venue",
    "goals_for",
    "goals_against",
    "pts",
    "result_letter",
    "game_number",
    "cumulative_pts",
]


def _view_columns(view: str) -> list[str]:
    from django.db import connection

    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT column_name FROM information_schema.columns WHERE table_name = %s ORDER BY ordinal_position",
            [view],
        )
        return [row[0] for row in cursor.fetchall()]


def _relation_exists(name: str) -> bool:
    from django.db import connection

    with connection.cursor() as cursor:
        cursor.execute("SELECT to_regclass(%s) IS NOT NULL", [f"public.{name}"])
        return bool(cursor.fetchone()[0])


class ServingModelContractTests(SimpleTestCase):
    """Every serving read model matches its mart's dbt contract: names, order, types and nullability."""

    TYPES = {
        "BigIntegerField": "bigint",
        "IntegerField": "integer",
        "TextField": "varchar",
        "BooleanField": "boolean",
        "FloatField": "double",
        "DateTimeField": "timestamptz",
    }

    def test_models_match_the_contracts(self) -> None:
        import yaml

        from data.serving_models import SERVING_MODELS
        from football.gates import DBT_PROJECT_DIR, SERVING_MARTS

        schema = yaml.safe_load((DBT_PROJECT_DIR / "models" / "marts" / "schema.yml").read_text())
        contracts = {m["name"]: m for m in schema["models"]}
        self.assertEqual(sorted(SERVING_MODELS), sorted(SERVING_MARTS))
        for mart, model in SERVING_MODELS.items():
            with self.subTest(mart=mart):
                self.assertFalse(model._meta.managed)
                self.assertEqual(model._meta.db_table, f'serving"."{mart}')
                expected = [
                    (
                        c["name"],
                        c["data_type"],
                        not any(k.get("type") == "not_null" for k in c.get("constraints", [])),
                    )
                    for c in contracts[mart]["columns"]
                ]
                fields = [f for f in model._meta.concrete_fields]
                actual = [(f.column, self.TYPES[type(f).__name__], f.null) for f in fields]
                self.assertEqual(actual, expected)


class NothingPublishedTests(TestCase):
    """Before the first publish (a new database) the site shows its empty state; nothing raises."""

    @classmethod
    def setUpTestData(cls) -> None:
        _unpublish()

    def setUp(self) -> None:
        from django.core.cache import cache

        cache.clear()

    def test_pages_and_endpoints_are_empty(self) -> None:
        from data.serving_payload import league_season_defaults, season_payload, season_tables

        self.assertEqual(league_season_defaults(), (39, 2025))
        self.assertEqual(season_payload(39, 2025)["matches"], [])
        self.assertEqual(season_tables(39, 2025)["overall"], [])
        self.assertEqual(self.client.get(reverse("data:data")).status_code, 200)
        self.assertEqual(self.client.get(reverse("data:season_tables_api"), {"league": 39}).status_code, 200)
        self.assertEqual(self.client.get(reverse("data:h2h_api"), {"a": 1, "b": 2}).json()["played"], 0)
        ratings = self.client.get(reverse("data:elo_api"), {"league": 39}).json()
        self.assertEqual((ratings["teams"], ratings["shared"]), ({}, None))
        self.assertEqual(self.client.get(reverse("data:elo_club_api"), {"league": 39, "team": 1}).status_code, 404)
        self.assertEqual(self.client.get(reverse("data:crest", kwargs={"team_id": 5})).status_code, 404)


class FixtureMigrationTests(TransactionTestCase):
    """0009 drops data_fixture and the two views over it; Fixture now reads serving.fct_matches."""

    OLD = ("data_fixture", "data_fixture_result", "data_team_game")

    def test_data_fixture_and_its_views_are_gone(self) -> None:
        self.assertEqual([name for name in self.OLD if _relation_exists(name)], [])
        self.assertFalse(Fixture._meta.managed)
        self.assertEqual(Fixture._meta.db_table, 'serving"."fct_matches')

    def test_migrating_back_restores_them_and_forward_drops_them_again(self) -> None:
        try:
            call_command("migrate", "data", "0008", verbosity=0)
            self.assertEqual([name for name in self.OLD if _relation_exists(name)], list(self.OLD))
            self.assertEqual(_view_columns("data_fixture_result"), FIXTURE_RESULT_COLUMNS)
            self.assertEqual(_view_columns("data_team_game"), TEAM_GAME_COLUMNS)
            call_command("migrate", "data", verbosity=0)
            self.assertEqual([name for name in self.OLD if _relation_exists(name)], [])
        finally:
            call_command("migrate", verbosity=0)


class PublishWhileReadingTests(TransactionTestCase):
    """The site against publishes: a passed pull waits for the publish, and a read that straddles one re-reads.

    TransactionTestCase, so each query commits at once as in production (a TestCase transaction would hold
    the readers' locks and stall the swap)."""

    @classmethod
    def setUpClass(cls) -> None:
        import shutil

        super().setUpClass()
        page = _marts_page("league39_six_teams")
        renamed = _earlier_season(page, 39, 2025, id_offset=5000, rename={t: 60 + t for t in range(1, 7)})
        cls.tmp = Path(tempfile.mkdtemp())
        cls.addClassCleanup(shutil.rmtree, cls.tmp, ignore_errors=True)
        from football.testing import build_marts

        (cls.tmp / "a").mkdir()
        (cls.tmp / "b").mkdir()
        cls.old = build_marts(cls.tmp / "a", {(39, 2025): page})
        cls.new = build_marts(cls.tmp / "b", {(39, 2025): renamed})

    def setUp(self) -> None:
        from django.core.cache import cache

        cache.clear()
        League.objects.get_or_create(id=39, defaults={"name": "Premier League", "order": 0})
        self._publish(self.old, "old")

    def _publish(self, db: Path, run_id: str, *, rebuild: bool = False) -> None:
        from contextlib import nullcontext

        from data.publishing import serving_conninfo
        from football import serving

        with patch.object(serving, "run_dbt", return_value=[]) if not rebuild else nullcontext():
            assert serving.publish_marts(db, serving_conninfo(), run_id=run_id).published

    def _fresh(self, build, *args):
        from django.core.cache import cache

        cache.clear()
        return build(*args)

    def test_a_season_payload_read_across_a_publish_is_read_again(self) -> None:
        from data import serving_payload

        old = self._fresh(serving_payload.season_payload, 39, 2025)
        real = serving_payload._snapshots
        published: list[None] = []

        def publish_then_read(*args):
            if not published:  # matches and teams are read; the standings will come from the next publish
                published.append(self._publish(self.new, "new"))
            return real(*args)

        from django.core.cache import cache

        cache.clear()
        with patch("data.serving_payload._snapshots", side_effect=publish_then_read):
            straddled = serving_payload.season_payload(39, 2025)
        self.assertTrue(published)
        new = self._fresh(serving_payload.season_payload, 39, 2025)
        self.assertNotEqual(new["teams"], old["teams"])
        self.assertEqual(straddled, new)

    def test_season_tables_read_across_a_publish_are_read_again(self) -> None:
        from data import serving_payload

        real = serving_payload._tables
        published: list[None] = []

        def publish_then_read(*args):
            if not published:  # the fixture ids are read; the standings will come from the next publish
                published.append(self._publish(self.new, "new"))
            return real(*args)

        with patch("data.serving_payload._tables", side_effect=publish_then_read):
            straddled = serving_payload.season_tables(39, 2025)
        self.assertTrue(published)
        self.assertEqual(straddled, self._fresh(serving_payload.season_tables, 39, 2025))

    def test_a_key_error_with_no_publish_is_a_bug_and_propagates(self) -> None:
        from data import serving_payload

        calls: list[None] = []

        def broken(*args):
            calls.append(None)
            raise KeyError("no such team")

        with patch("data.serving_payload._snapshots", side_effect=broken), self.assertRaises(KeyError):
            serving_payload.season_payload(39, 2025)
        self.assertEqual(len(calls), 1)  # not retried, not served empty

    def test_a_passed_pull_is_not_on_the_site_until_the_publish(self) -> None:
        import shutil
        from copy import deepcopy
        from datetime import datetime

        from data.publishing import serving_conninfo
        from football import stages
        from football.raw_store import make_pull_id
        from football.serving import publish_marts

        (self.tmp / "c").mkdir(exist_ok=True)
        db = Path(shutil.copy(self.old, self.tmp / "c" / "football.duckdb"))
        page = deepcopy(_marts_page("league39_six_teams"))
        first = page["response"][0]
        first["goals"]["home"] += 5
        pulled_at = datetime(2025, 9, 1, 6, tzinfo=UTC)
        pull = stages._Pull(make_pull_id(39, 2025, pulled_at), pulled_at, [page], False)

        def score() -> int:
            match = next(
                m
                for m in self.client.get(reverse("data:season_api"), {"league": 39, "season": 2025}).json()["matches"]
                if m["id"] == first["fixture"]["id"]
            )
            hg: int = match["hg"]
            return hg

        before = score()
        with (
            patch.dict(os.environ, {"FOOTBALL_DUCKDB_PATH": str(db)}),
            patch("football.stages.get_s3_client"),
            patch("football.stages.football_bucket", return_value="football"),
            patch("football.stages._get_pull", return_value=pull),
            patch("football.stages.write_outcome"),
            patch("football.stages.sync_crests_from_response"),
        ):
            result = stages.run_league_season(39, 2025, source=stages.Source.API, run_id="r")
        self.assertTrue(result.passed and result.loaded, result.failures)
        from django.core.cache import cache

        cache.clear()
        self.assertEqual(score(), before)  # passed and current in the warehouse, but not on the site
        self.assertTrue(publish_marts(db, serving_conninfo(), run_id="after").published)
        cache.clear()
        self.assertEqual(score(), before + 5)
