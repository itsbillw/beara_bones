"""Tests of the data app: publishing."""

import json
import os
import tempfile
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from django.core.management import CommandError, call_command
from django.test import SimpleTestCase, TestCase

from data.fixture_diff import FixtureDiff
from data.models import League, PipelineRun, Season
from football.gates import GateFailure
from football.locking import PipelineLock

from .helpers import _gates_failed, _pipeline_running, _published, _stage_result, _unpublish


class PublishingTests(SimpleTestCase):
    """data.publishing: the conninfo, and what happens after a publish."""

    def test_conninfo_comes_from_the_default_database(self) -> None:
        from django.db import connection

        from data.publishing import serving_conninfo

        conninfo = serving_conninfo()
        self.assertIn(f"dbname={connection.settings_dict['NAME']}", conninfo)
        self.assertIn("test_", conninfo)  # the test database, never the real one

    def test_conninfo_quotes_awkward_values(self) -> None:
        from data.publishing import serving_conninfo

        settings = {"NAME": "d b", "USER": "u", "PASSWORD": "it's", "HOST": "h", "PORT": 5433}
        with patch("django.db.connection.settings_dict", settings):
            from psycopg.conninfo import conninfo_to_dict

            parsed = conninfo_to_dict(serving_conninfo())
        self.assertEqual(
            parsed,
            {"dbname": "d b", "user": "u", "password": "it's", "host": "h", "port": "5433"},
        )

    @patch("football.notify.notify")
    @patch("data.cache_utils.invalidate_football_dashboard_cache")
    @patch("data.publishing.publish_marts")
    def test_success_bumps_the_cache_and_sends_no_alert(self, mock_publish, mock_bump, mock_notify) -> None:
        from data.publishing import publish

        mock_publish.return_value = _published()
        self.assertTrue(publish("run-1").published)
        mock_bump.assert_called_once_with()
        mock_notify.assert_not_called()
        self.assertEqual(mock_publish.call_args.kwargs["run_id"], "run-1")

    @patch("football.notify.notify")
    @patch("data.cache_utils.invalidate_football_dashboard_cache")
    @patch("data.publishing.publish_marts")
    def test_failure_alerts_once_and_bumps_nothing(self, mock_publish, mock_bump, mock_notify) -> None:
        from data.publishing import publish

        mock_publish.return_value = _published(
            [GateFailure("dbt", "not_null_x", "2 rows"), GateFailure("dbt", "y", "z")]
        )
        result = publish("run-2")
        self.assertFalse(result.published)
        mock_bump.assert_not_called()
        mock_notify.assert_called_once_with("Football publish failed: dbt: not_null_x: 2 rows")


class PublishMartsCommandTests(TestCase):
    """manage.py publish_marts, against a real warehouse and the test database."""

    def test_prints_one_summary_line(self) -> None:

        from football.testing import build_marts

        type(self).addClassCleanup(_unpublish)  # after the class's transaction, which the publish is outside

        page = json.loads(
            (Path(__file__).resolve().parents[3] / "tests/fixtures/marts/league39_six_teams.json").read_text()
        )
        with tempfile.TemporaryDirectory() as tmp:
            db = build_marts(Path(tmp), {(39, 2025): page})
            out = StringIO()
            with patch.dict(os.environ, {"FOOTBALL_DUCKDB_PATH": str(db)}):
                call_command("publish_marts", stdout=out)
        self.assertRegex(
            out.getvalue(), r"^published \d+ tables, [\d,]+ rows in [\d.]+s \(dbt [\d.]+s, copy [\d.]+s\)\n$"
        )

    @patch("football.notify.notify")
    @patch("data.publishing.publish_marts")
    def test_exits_non_zero_when_not_published(self, mock_publish, _notify) -> None:
        mock_publish.return_value = _published([GateFailure("dbt", "c", "d")])
        out = StringIO()
        with self.assertRaises(CommandError):
            call_command("publish_marts", stdout=out)
        self.assertEqual(out.getvalue(), "not published: 1 failure(s): dbt: c: d\n")

    @patch("data.publishing.publish_marts")
    def test_refuses_while_another_run_holds_the_lock(self, mock_publish) -> None:
        with _pipeline_running(), self.assertRaises(CommandError):
            call_command("publish_marts", stdout=StringIO())
        mock_publish.assert_not_called()


class PublishAtEndOfRunTests(TestCase):
    """Both run commands publish once, last, only when something loaded."""

    def setUp(self) -> None:
        League.objects.get_or_create(id=39, defaults={"name": "Premier League", "order": 0})
        for order, year in enumerate((2023, 2024, 2025)):
            Season.objects.get_or_create(api_year=year, defaults={"display": str(year), "order": order})
        for target in ("football.object_store.get_s3_client",):
            patcher = patch(target)
            patcher.start()
            self.addCleanup(patcher.stop)
        prune = patch("football.retention.prune_raw", return_value=[])
        prune.start()
        self.addCleanup(prune.stop)
        has_pull = patch("data.management.commands.rebuild_football_from_storage._has_passed_pull", return_value=True)
        has_pull.start()
        self.addCleanup(has_pull.stop)
        publisher = patch("data.publishing.publish", return_value=_published())
        self.publish = publisher.start()
        self.addCleanup(publisher.stop)

    @patch("football.stages.run_or_raise")
    def test_a_rebuild_of_three_league_seasons_publishes_once(self, mock_stage) -> None:
        call_command("rebuild_football_from_storage", stdout=StringIO())
        self.assertEqual(mock_stage.call_count, 3)
        self.publish.assert_called_once()

    @patch("football.stages.run_or_raise")
    def test_the_pipeline_publishes_once_after_all_league_seasons(self, mock_stage) -> None:
        call_command("run_football_pipeline", "--all-seasons", stdout=StringIO())
        self.assertEqual(mock_stage.call_count, 3)
        self.publish.assert_called_once()

    @patch("football.stages.run_or_raise")
    def test_check_only_never_publishes(self, _stage) -> None:
        with patch("football.stages.run_league_season") as check:
            check.return_value = _stage_result(rows_under_test=[])
            with patch("data.fixture_diff.diff_against_db", return_value=FixtureDiff(0, 0, 0, 0, 0)):
                call_command("run_football_pipeline", "--check-only", stdout=StringIO())
                call_command("rebuild_football_from_storage", "--check-only", stdout=StringIO())
        self.publish.assert_not_called()

    def test_a_run_where_nothing_loaded_never_publishes(self) -> None:
        empty = _stage_result(empty=True)
        with patch("football.stages.run_or_raise", return_value=empty):
            call_command("run_football_pipeline", stdout=StringIO())
            call_command("rebuild_football_from_storage", stdout=StringIO())
        with patch("football.stages.run_or_raise", side_effect=_gates_failed("dbt: c: d")):
            with self.assertRaises(CommandError):
                call_command("run_football_pipeline", stdout=StringIO())
        self.publish.assert_not_called()

    @patch("football.stages.run_or_raise")
    def test_a_failed_publish_fails_the_command_but_not_the_league_seasons(self, _stage) -> None:
        self.publish.return_value = _published([GateFailure("dbt", "c", "d")])
        out = StringIO()
        with self.assertRaises(CommandError) as raised:
            call_command("run_football_pipeline", stdout=out)
        self.assertIn("Publish failed", str(raised.exception))
        self.assertTrue(PipelineRun.objects.filter(status=PipelineRun.Status.SUCCESS).exists())
        self.assertFalse(PipelineRun.objects.filter(status=PipelineRun.Status.FAILED).exists())
        with self.assertRaises(CommandError):
            call_command("rebuild_football_from_storage", stdout=StringIO())

    @patch("football.stages.run_or_raise")
    def test_a_good_publish_is_part_of_the_one_summary_line(self, _stage) -> None:
        for command in ("run_football_pipeline", "rebuild_football_from_storage"):
            with self.subTest(command=command):
                out = StringIO()
                call_command(command, stdout=out)
                lines = out.getvalue().splitlines()
                self.assertFalse([line for line in lines if line.startswith(("published", "not published"))])
                [summary] = [line for line in lines if "league-season(s):" in line]
                self.assertTrue(
                    summary.endswith(" 0 failed; published 1 tables, 3 rows in 0.1s (dbt 0.1s, copy 0.0s)"), summary
                )

    @patch("football.notify.notify")
    @patch("football.stages.run_or_raise")
    def test_a_failed_publish_prints_its_first_failure_on_its_own_line(self, _stage, _notify) -> None:
        self.publish.return_value = _published(
            [GateFailure("dbt", "not_null_x", "2 rows"), GateFailure("dbt", "y", "z")]
        )
        for command in ("run_football_pipeline", "rebuild_football_from_storage"):
            with self.subTest(command=command):
                out = StringIO()
                with self.assertRaises(CommandError):
                    call_command(command, stdout=out)
                lines = out.getvalue().splitlines()
                self.assertIn("not published: 2 failure(s): dbt: not_null_x: 2 rows", lines)
                [summary] = [line for line in lines if "league-season(s):" in line]
                self.assertNotIn("published", summary)

    @patch("football.stages.run_or_raise")
    def test_the_publish_runs_inside_the_lock(self, _stage) -> None:
        seen: list[bool] = []

        def publish(run_id: str):
            seen.append(PipelineLock().acquire())
            return _published()

        self.publish.side_effect = publish
        call_command("run_football_pipeline", stdout=StringIO())
        self.assertEqual(seen, [False])
