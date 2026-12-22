"""Tests of the data app: rebuild command."""

import unittest
from io import StringIO
from unittest.mock import patch

from django.core.management import CommandError, call_command
from django.test import SimpleTestCase, TestCase

from data.models import League, PipelineRun, Season
from football.stages import Source

from .helpers import (
    _REAL_PUBLISH,
    _assert_refused_when_lock_moves_after_import,
    _gates_failed,
    _leave_lock_file_behind,
    _pipeline_running,
    _published,
    _stage_result,
    _unpublish,
)


class RebuildFootballFromStorageCommandTests(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        _unpublish()  # the check-only diffs below compare with an empty site

    """Management command rebuild_football_from_storage: the latest passed raw pull of each pair."""

    def setUp(self) -> None:
        patcher = patch(
            "data.management.commands.rebuild_football_from_storage._has_passed_pull",
            return_value=True,
        )
        self.has_passed_pull = patcher.start()
        self.addCleanup(patcher.stop)
        # Publishing runs after every loading run; keep it away from dbt and Postgres unless a test looks at it.
        publish_patcher = patch("data.publishing.publish", return_value=_published())
        self.publish = publish_patcher.start()
        self.addCleanup(publish_patcher.stop)
        League.objects.get_or_create(
            id=39,
            defaults={"name": "Premier League", "order": 0},
        )
        Season.objects.get_or_create(
            api_year=2025,
            defaults={"display": "2025/26", "order": 0},
        )

    @patch("football.stages.run_or_raise")
    def test_rebuild_runs_share_a_batch_id_with_the_publish(self, mock_stage) -> None:
        from dataclasses import replace

        League.objects.create(id=140, name="La Liga", order=1)
        mock_stage.return_value = replace(_stage_result(), rows=12)
        call_command("rebuild_football_from_storage", stdout=StringIO())
        batches = set(PipelineRun.objects.values_list("batch_id", flat=True))
        self.assertEqual(len(batches), 1)
        self.publish.assert_called_once_with(str(next(iter(batches))))
        self.assertEqual(set(PipelineRun.objects.values_list("rows", flat=True)), {12})

    @patch("football.stages.run_or_raise")
    def test_refuses_while_another_run_holds_the_lock(self, mock_stage: unittest.mock.Mock) -> None:
        with _pipeline_running(), self.assertRaises(CommandError):
            call_command("rebuild_football_from_storage", stdout=StringIO())
        mock_stage.assert_not_called()

    @patch("football.stages.run_or_raise")
    def test_looks_up_the_lock_path_when_run(self, mock_stage: unittest.mock.Mock) -> None:
        from data.management.commands.rebuild_football_from_storage import Command

        _assert_refused_when_lock_moves_after_import(self, Command())
        mock_stage.assert_not_called()

    @patch("football.stages.run_or_raise")
    def test_marks_runs_left_running_by_a_dead_run_as_failed(self, *_mocks) -> None:
        orphan = PipelineRun.objects.create(league_id=39, season_year=2025, status=PipelineRun.Status.RUNNING)
        _leave_lock_file_behind()
        call_command("rebuild_football_from_storage", stdout=StringIO())
        orphan.refresh_from_db()
        self.assertEqual(orphan.status, PipelineRun.Status.FAILED)

    @patch("football.stages.run_or_raise")
    def test_loads_from_raw_with_the_run_id(self, mock_stage: unittest.mock.Mock) -> None:
        call_command("rebuild_football_from_storage", stdout=StringIO())
        run = PipelineRun.objects.get()
        mock_stage.assert_called_once_with(39, 2025, source=Source.RAW, run_id=str(run.pk))
        self.assertEqual((run.source, run.status), ("mgmt_cmd_rebuild_raw", PipelineRun.Status.SUCCESS))

    def test_handle_no_leagues_or_seasons_returns_early(self) -> None:
        League.objects.all().delete()
        Season.objects.all().delete()
        out = StringIO()
        call_command("rebuild_football_from_storage", stdout=out)
        self.assertIn("League", out.getvalue())

    @patch("football.notify.notify")
    @patch("football.stages.run_or_raise")
    def test_rebuild_fails_and_alerts_when_gates_fail(
        self,
        mock_stage: unittest.mock.Mock,
        mock_notify: unittest.mock.Mock,
    ) -> None:
        mock_stage.side_effect = _gates_failed("dbt: not_null_x: 2 rows")
        with self.assertRaisesMessage(CommandError, "1 league-season(s) failed"):
            call_command("rebuild_football_from_storage", stdout=StringIO())
        mock_notify.assert_called_once()
        self.assertIn("dbt: not_null_x: 2 rows", mock_notify.call_args.args[0])
        self.assertEqual(PipelineRun.objects.get().status, PipelineRun.Status.FAILED)

    @patch("football.notify.notify")
    @patch("football.stages.run_or_raise")
    def test_rebuild_skips_a_pair_with_no_passed_pull_without_alerting(
        self,
        mock_stage: unittest.mock.Mock,
        mock_notify: unittest.mock.Mock,
    ) -> None:
        self.has_passed_pull.return_value = False
        out = StringIO()
        call_command("rebuild_football_from_storage", stdout=out)
        self.assertIn("No passed raw pull", out.getvalue())
        mock_stage.assert_not_called()
        self.assertFalse(PipelineRun.objects.exists())
        mock_notify.assert_not_called()

    @patch("football.notify.notify")
    @patch("football.stages.run_or_raise")
    def test_rebuild_says_what_failed_out_of_everything_it_was_asked_for(
        self,
        mock_stage: unittest.mock.Mock,
        mock_notify: unittest.mock.Mock,
    ) -> None:
        League.objects.create(id=140, name="La Liga", order=1)
        self.has_passed_pull.side_effect = lambda league, _season: league == 39  # so La Liga is skipped
        mock_stage.side_effect = _gates_failed("dbt: not_null_x: 2 rows")
        out = StringIO()
        with self.assertRaisesMessage(CommandError, "1 league-season(s) failed"):
            call_command("rebuild_football_from_storage", stdout=out)
        self.assertIn("Rebuild failed for league=39 season=2025:", out.getvalue())
        self.assertIn("(mgmt_cmd_rebuild): 1 of 2 league-seasons", mock_notify.call_args.args[0])

    @patch("football.notify.notify")
    @patch("football.stages.run_or_raise")
    def test_rebuild_skips_when_the_stage_finds_no_passed_pull(
        self,
        mock_stage: unittest.mock.Mock,
        mock_notify: unittest.mock.Mock,
    ) -> None:
        mock_stage.side_effect = FileNotFoundError("No passed raw pull for league=39 season=2025")
        out = StringIO()
        call_command("rebuild_football_from_storage", stdout=out)
        self.assertIn("No passed raw pull", out.getvalue())
        mock_notify.assert_not_called()

    @patch("football.stages.run_league_season")
    def test_rebuild_check_only_skips_a_pair_with_no_passed_pull(self, mock_check: unittest.mock.Mock) -> None:
        mock_check.side_effect = FileNotFoundError("No passed raw pull for league=39 season=2025")
        out = StringIO()
        call_command("rebuild_football_from_storage", check_only=True, stdout=out)
        self.assertIn("No passed raw pull", out.getvalue())

    @patch("football.notify.notify")
    @patch("football.stages.run_or_raise")
    @patch("football.stages.run_league_season")
    def test_rebuild_check_only_loads_nothing(
        self,
        mock_check: unittest.mock.Mock,
        mock_stage: unittest.mock.Mock,
        mock_notify: unittest.mock.Mock,
    ) -> None:
        mock_check.return_value = _stage_result()
        out = StringIO()
        call_command("rebuild_football_from_storage", check_only=True, verbosity=2, stdout=out)
        mock_stage.assert_not_called()
        self.assertIs(mock_check.call_args.kwargs["check_only"], True)
        self.assertEqual(mock_check.call_args.kwargs["source"], Source.RAW)
        self.assertFalse(PipelineRun.objects.exists())
        mock_notify.assert_not_called()
        self.assertIn("league=39 season=2025: ok db=0 new=0 added=0 removed=0 changed=0", out.getvalue())

    def test_from_raw_option_is_gone(self) -> None:
        with self.assertRaises(CommandError):
            call_command("rebuild_football_from_storage", "--from-raw", stdout=StringIO())

    @patch("data.cache_utils.invalidate_football_dashboard_cache")
    @patch("data.publishing.publish_marts", return_value=_published())
    @patch("football.stages.run_or_raise")
    def test_cache_invalidated_once_by_the_publish(
        self,
        _mock_stage: unittest.mock.Mock,
        _mock_publish: unittest.mock.Mock,
        mock_invalidate: unittest.mock.Mock,
    ) -> None:
        self.publish.side_effect = _REAL_PUBLISH  # setUp mocks publish; only publish_marts is stubbed here
        call_command("rebuild_football_from_storage", stdout=StringIO())
        mock_invalidate.assert_called_once()


class RebuildHasPassedPullTests(SimpleTestCase):
    """rebuild_football_from_storage._has_passed_pull asks the raw store."""

    def test_has_passed_pull_reads_the_raw_store(self) -> None:
        from data.management.commands.rebuild_football_from_storage import _has_passed_pull

        with (
            patch("football.object_store.get_s3_client", return_value="client"),
            patch("football.object_store.football_bucket", return_value="bucket"),
            patch("football.raw_store.latest_passed_pull", return_value=None) as latest,
        ):
            self.assertFalse(_has_passed_pull(39, 2025))
        latest.assert_called_once_with("client", "bucket", 39, 2025)
