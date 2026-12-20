"""Tests for data app: views, loading, admin, dashboard logic."""

import json
import logging
import os
import tempfile
import unittest
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC
from io import StringIO
from pathlib import Path
from typing import Any
from unittest.mock import patch

from django.core.management import BaseCommand, CommandError, call_command
from django.test import SimpleTestCase, TestCase, TransactionTestCase, override_settings
from django.urls import reverse

from data.fixture_diff import FixtureDiff
from data.loading import load_fixtures
from data.models import Fixture, League, PipelineRun, Season
from football.gates import GateFailure
from football.locking import DEFAULT_LOCK_FILE, LOCK_FILE_ENV, PipelineLock, get_pipeline_lock_file
from football.stages import Source


@contextmanager
def _pipeline_running(**info) -> Iterator[PipelineLock]:
    """Hold the pipeline lock, as a run in another process would.

    flock treats each open of the file as a separate holder, so the code under test is
    refused just as it would be by another process. The test runner keeps the lock in a
    temp directory (beara_bones.runner), away from real runs.
    """
    with PipelineLock() as lock:
        if info:
            lock.update_info(**info)
        yield lock


def _row(fixture_id: int, **overrides) -> dict:
    """A fixture row that passes the quality checks."""
    from datetime import datetime

    row = {
        "fixture_id": fixture_id,
        "date": datetime(2025, 8, 16, 15, tzinfo=UTC),
        "league_id": 39,
        "league_season": 2025,
        "league_round": "Regular Season - 1",
        "home_team_name": "Arsenal",
        "away_team_name": "Chelsea",
    }
    row.update(overrides)
    return row


def _stage_result(
    *failures: str, league: int = 39, season: int = 2025, rows_under_test: list | None = None, empty: bool = False
):
    """A StageResult whose failures are 'tool: check: detail' strings."""
    from football.stages import Source, StageResult

    parsed = [GateFailure(*text.split(": ", 2)) for text in failures]
    return StageResult(
        league,
        season,
        Source.API,
        rows=0 if empty else 1,
        loaded=not parsed and not empty,
        failures=parsed,
        rows_under_test=rows_under_test or [],
        empty=empty,
    )


def _gates_failed(*failures: str):
    from football.stages import GatesFailed

    return GatesFailed(_stage_result(*failures))


def _published(failures=()):
    """A PublishResult for tests: published unless failures are given."""
    from football.serving import PublishResult

    return PublishResult(
        rows={"fct_matches": 3}, seconds=0.1, failures=list(failures), dbt_seconds=0.06, copy_seconds=0.04
    )


def _leave_lock_file_behind() -> None:
    """Put a lock file on disk with no run holding it, as a crashed run leaves."""
    path = get_pipeline_lock_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('{"total_pairs": 99}')


def _assert_refused_when_lock_moves_after_import(test: SimpleTestCase, command: BaseCommand) -> None:
    """``command`` is already imported; it must still take the lock at the path set now."""
    with tempfile.TemporaryDirectory() as tmp:
        moved = Path(tmp) / "moved.lock"
        with (
            patch.dict(os.environ, {LOCK_FILE_ENV: str(moved)}),
            PipelineLock(moved),
            test.assertRaises(CommandError),
        ):
            call_command(command, stdout=StringIO())


class PipelineLockPathTests(SimpleTestCase):
    """Tests take the pipeline lock in a temp directory, never the one real runs use."""

    def test_tests_never_use_the_real_lock_file(self) -> None:
        path = get_pipeline_lock_file()
        self.assertNotEqual(path, DEFAULT_LOCK_FILE)
        self.assertFalse(path.is_relative_to(DEFAULT_LOCK_FILE.parent))


class DataViewTests(TestCase):
    """Data page, crests and refresh endpoint behave correctly."""

    def setUp(self) -> None:
        from django.core.cache import cache

        cache.clear()

    def test_data_page_returns_200(self) -> None:
        response = self.client.get(reverse("data:data"))
        self.assertEqual(response.status_code, 200)

    def test_data_page_renders_season_app(self) -> None:
        response = self.client.get(reverse("data:data"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="fd-season-data"')
        self.assertContains(response, 'id="fd-race-chart"')
        self.assertContains(response, "data/js/season.js")
        html = response.content.decode()
        self.assertLess(html.index("data/js/season_facts.js"), html.index("data/js/season.js"))
        self.assertNotContains(response, "plotly")

    def test_data_page_opens_on_overview_tab(self) -> None:
        html = self.client.get(reverse("data:data")).content.decode()
        self.assertIn('aria-controls="fd-panel-overview" aria-selected="true"', html)
        self.assertIn('id="fd-panel-team" aria-labelledby="fd-tab-team" hidden', html)

    def test_data_page_opens_on_team_tab_from_url(self) -> None:
        html = self.client.get(reverse("data:data"), {"view": "team"}).content.decode()
        self.assertIn('aria-controls="fd-panel-team" aria-selected="true"', html)
        self.assertIn('id="fd-panel-overview" aria-labelledby="fd-tab-overview" hidden', html)
        self.assertNotIn('id="fd-panel-team" aria-labelledby="fd-tab-team" hidden', html)

    def test_data_refresh_post_returns_403_when_not_staff(self) -> None:
        """POST to refresh when not staff returns 403."""
        response = self.client.post(reverse("data:data_refresh"))
        self.assertEqual(response.status_code, 403)

    @patch("data.views.enqueue_pipeline_refresh")
    def test_data_refresh_post_staff_returns_202_or_409(
        self,
        mock_enqueue: unittest.mock.Mock,
    ) -> None:
        """POST to refresh as staff returns 202 or 409."""
        from django.contrib.auth import get_user_model

        mock_enqueue.return_value = {"status": "started", "message": "Refresh started"}
        User = get_user_model()
        user = User.objects.create_superuser("admin", "a@b.com", "pass")
        self.client.force_login(user)
        response = self.client.post(reverse("data:data_refresh"))
        self.assertIn(response.status_code, (202, 409, 500))

    def test_data_refresh_get_not_allowed(self) -> None:
        response = self.client.get(reverse("data:data_refresh"))
        self.assertEqual(response.status_code, 405)

    def test_crest_serve_falls_back_to_monogram(self) -> None:
        """A missing crest becomes a generated SVG badge, never a 404."""
        Fixture.objects.create(
            fixture_id=1,
            league_id=39,
            league_season=2025,
            status_short="NS",
            home_team_id=999,
            home_team_name="Queens <Park>",
            away_team_id=998,
            away_team_name="Other",
        )
        with patch("data.views.get_client") as mock_get_client:
            mock_get_client.return_value.get_object.side_effect = Exception("Not found")
            response = self.client.get(reverse("data:crest", kwargs={"team_id": 999}))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/svg+xml")
        self.assertIn("max-age", response["Cache-Control"])
        body = response.content.decode()
        self.assertIn(">QPA<", body)
        self.assertNotIn("<Park>", body)

    @patch("data.views.get_sized_crest", return_value=b"RIFF-small-webp")
    def test_crest_serve_returns_small_webp_by_default(self, mock_sized: unittest.mock.MagicMock) -> None:
        """Crests are shown at 20-36 px, so the default is the 64 px WebP copy."""
        with patch("data.views.get_client"):
            response = self.client.get(reverse("data:crest", kwargs={"team_id": 42}))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/webp")
        self.assertEqual(response.content, b"RIFF-small-webp")
        self.assertEqual(mock_sized.call_args.args[2:], (42, 64))

    @patch("data.views.get_sized_crest", return_value=b"RIFF-large-webp")
    def test_crest_serve_large_size_for_spotlight(self, mock_sized: unittest.mock.MagicMock) -> None:
        with patch("data.views.get_client"):
            response = self.client.get(reverse("data:crest", kwargs={"team_id": 42}), {"s": "lg"})
        self.assertEqual(response["Content-Type"], "image/webp")
        self.assertEqual(mock_sized.call_args.args[2:], (42, 160))

    @patch("data.views.get_sized_crest", side_effect=OSError("cannot identify image file"))
    def test_crest_serve_falls_back_to_original_png(self, _mock_sized: unittest.mock.MagicMock) -> None:
        """If the stored crest can't be resized, serve the original as it is."""
        fake_png = b"\x89PNG\r\n\x1a\n"
        with patch("data.views.get_client") as mock_get_client:
            mock_get_client.return_value.get_object.return_value.read.return_value = fake_png
            response = self.client.get(reverse("data:crest", kwargs={"team_id": 42}))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/png")
        self.assertEqual(response.content, fake_png)


class RunFootballPipelineCommandTests(TestCase):
    """Management command run_football_pipeline."""

    def setUp(self) -> None:
        League.objects.get_or_create(
            id=39,
            defaults={"name": "Premier League", "order": 0},
        )
        Season.objects.get_or_create(
            api_year=2025,
            defaults={"display": "2025/26", "order": 0},
        )
        # Retention runs after every real run; keep it away from S3 unless a test looks at it.
        client_patcher = patch("football.object_store.get_s3_client")
        prune_patcher = patch("football.retention.prune_raw", return_value=[])
        client_patcher.start()
        self.prune = prune_patcher.start()
        self.addCleanup(client_patcher.stop)
        self.addCleanup(prune_patcher.stop)
        # Publishing runs after every loading run; keep it away from dbt and Postgres unless a test looks at it.
        publish_patcher = patch("data.publishing.publish", return_value=_published())
        self.publish = publish_patcher.start()
        self.addCleanup(publish_patcher.stop)

    @patch("football.stages.run_or_raise")
    def test_refuses_while_another_run_holds_the_lock(self, mock_stage: unittest.mock.Mock) -> None:
        with _pipeline_running(), self.assertRaises(CommandError):
            call_command("run_football_pipeline", stdout=StringIO())
        mock_stage.assert_not_called()
        self.assertFalse(PipelineRun.objects.exists())

    @patch("football.stages.run_or_raise")
    def test_looks_up_the_lock_path_when_run(self, mock_stage: unittest.mock.Mock) -> None:
        from data.management.commands.run_football_pipeline import Command

        _assert_refused_when_lock_moves_after_import(self, Command())
        mock_stage.assert_not_called()

    @patch("football.stages.run_or_raise")
    def test_runs_despite_a_lock_file_left_by_a_dead_run(self, mock_stage: unittest.mock.Mock) -> None:
        _leave_lock_file_behind()
        call_command("run_football_pipeline", stdout=StringIO())
        mock_stage.assert_called_once()

    @patch("football.stages.run_or_raise")
    def test_marks_runs_left_running_by_a_dead_run_as_failed(self, *_mocks) -> None:
        from data.pipeline_runner import INTERRUPTED_SUMMARY

        orphan = PipelineRun.objects.create(
            league_id=39,
            season_year=2025,
            source="web",
            status=PipelineRun.Status.RUNNING,
        )
        call_command("run_football_pipeline", stdout=StringIO())
        orphan.refresh_from_db()
        self.assertEqual(orphan.status, PipelineRun.Status.FAILED)
        self.assertEqual(orphan.error_summary, INTERRUPTED_SUMMARY)
        self.assertTrue(PipelineRun.objects.filter(status=PipelineRun.Status.SUCCESS).exists())

    @patch("football.stages.run_or_raise")
    def test_each_league_season_goes_through_the_stage_function_with_the_loader(
        self,
        mock_stage: unittest.mock.Mock,
    ) -> None:
        call_command("run_football_pipeline", stdout=StringIO())
        run = PipelineRun.objects.get()
        mock_stage.assert_called_once_with(39, 2025, source=Source.API, load=load_fixtures, run_id=str(run.pk))

    @patch("football.stages.run_or_raise")
    def test_prunes_raw_once_after_a_successful_run(self, _stage) -> None:
        call_command("run_football_pipeline", stdout=StringIO())
        self.prune.assert_called_once()

    @patch("data.fixture_diff.diff_against_db", return_value=FixtureDiff(0, 0, 0, 0, 0))
    @patch("football.stages.run_league_season")
    def test_check_only_never_prunes(self, mock_stage, _diff) -> None:
        mock_stage.return_value = unittest.mock.Mock(failures=[], rows_under_test=[])
        call_command("run_football_pipeline", "--check-only", stdout=StringIO())
        self.prune.assert_not_called()

    @patch("football.notify.notify")
    @patch("football.stages.run_or_raise")
    def test_prune_failure_alerts_once_and_the_command_still_succeeds(self, _stage, mock_notify) -> None:
        self.prune.side_effect = RuntimeError("s3 down")
        with self.assertLogs("data.management.commands.run_football_pipeline", level="ERROR"):
            call_command("run_football_pipeline", stdout=StringIO())
        mock_notify.assert_called_once()
        self.assertIn("s3 down", mock_notify.call_args.args[0])

    @patch("football.notify.notify")
    @patch("football.stages.run_or_raise")
    def test_prunes_even_when_a_pair_failed(self, mock_stage, _notify) -> None:
        mock_stage.side_effect = _gates_failed("soda: no_rows: 0 fixtures")
        with self.assertRaises(CommandError):
            call_command("run_football_pipeline", stdout=StringIO())
        self.prune.assert_called_once()

    @patch("football.notify.notify")
    @patch("football.stages.run_or_raise")
    def test_gate_failure_records_failed_run_with_summary(
        self,
        mock_stage: unittest.mock.Mock,
        _notify: unittest.mock.Mock,
    ) -> None:
        mock_stage.side_effect = _gates_failed("soda: no_rows: 0 fixtures", "dbt: not_null_x: 2 rows")
        with self.assertRaises(CommandError):
            call_command("run_football_pipeline", stdout=StringIO())
        run = PipelineRun.objects.get()
        self.assertEqual(run.status, PipelineRun.Status.FAILED)
        self.assertIn("soda: ", run.error_summary)
        self.assertIn("dbt: ", run.error_summary)

    @patch("football.notify.notify")
    @patch("football.stages.run_or_raise")
    def test_other_pairs_still_load_after_a_failure(
        self,
        mock_stage: unittest.mock.Mock,
        _notify: unittest.mock.Mock,
    ) -> None:
        League.objects.get_or_create(id=140, defaults={"name": "La Liga", "order": 1})
        seen: list[int] = []

        def stage(league: int, season: int, **_kwargs):
            seen.append(league)
            if league == 39:
                raise _gates_failed("soda: no_rows: 0 fixtures")

        mock_stage.side_effect = stage
        with self.assertRaises(CommandError):
            call_command("run_football_pipeline", stdout=StringIO())
        self.assertEqual(sorted(seen), [39, 140])
        self.assertEqual(PipelineRun.objects.get(league_id=140).status, PipelineRun.Status.SUCCESS)

    @patch("football.notify.notify")
    @patch("football.stages.run_or_raise")
    def test_any_failure_raises_command_error_and_notifies_once(
        self,
        mock_stage: unittest.mock.Mock,
        mock_notify: unittest.mock.Mock,
    ) -> None:
        League.objects.get_or_create(id=140, defaults={"name": "La Liga", "order": 1})
        mock_stage.side_effect = [
            _gates_failed("soda: a: 1", "soda: b: 2", "dbt: c: 3", "dbt: d: 4"),
            RuntimeError("API quota exceeded"),
        ]
        with self.assertRaisesMessage(CommandError, "2 league-season(s) failed"):
            call_command("run_football_pipeline", source="web", stdout=StringIO())
        mock_notify.assert_called_once()
        text = mock_notify.call_args.args[0]
        self.assertEqual(text.splitlines()[0], "Football pipeline failed (web): 2 of 2 league-seasons")
        self.assertIn("soda: a: 1", text)
        self.assertIn("dbt: c: 3", text)
        self.assertNotIn("dbt: d: 4", text)  # at most 3 lines per pair
        self.assertIn("API quota exceeded", text)

    @patch("football.notify.notify")
    @patch("football.stages.run_or_raise")
    def test_no_alert_when_everything_loads(
        self,
        _mock_stage: unittest.mock.Mock,
        mock_notify: unittest.mock.Mock,
    ) -> None:
        call_command("run_football_pipeline", stdout=StringIO())
        mock_notify.assert_not_called()

    @patch("football.notify.notify")
    @patch("football.stages.run_or_raise")
    @patch("football.stages.run_league_season")
    def test_check_only_writes_no_runs_and_no_alert(
        self,
        mock_check: unittest.mock.Mock,
        mock_stage: unittest.mock.Mock,
        mock_notify: unittest.mock.Mock,
    ) -> None:
        mock_check.return_value = _stage_result("soda: no_rows: 0 fixtures")
        out = StringIO()
        with self.assertRaises(CommandError):
            call_command("run_football_pipeline", check_only=True, stdout=out)
        self.assertFalse(PipelineRun.objects.exists())
        mock_stage.assert_not_called()
        mock_notify.assert_not_called()
        self.assertEqual(mock_check.call_args.kwargs["load"], None)
        self.assertIn("soda: no_rows: 0 fixtures", out.getvalue())

    @patch("football.stages.run_league_season")
    def test_check_only_reports_ok(self, mock_check: unittest.mock.Mock) -> None:
        mock_check.return_value = _stage_result()
        out = StringIO()
        call_command("run_football_pipeline", check_only=True, verbosity=2, stdout=out)
        self.assertIn("league=39 season=2025: ok db=0 new=0 added=0 removed=0 changed=0", out.getvalue())
        self.assertFalse(PipelineRun.objects.exists())

    @patch("football.notify.notify")
    @patch("football.stages.run_league_season")
    def test_check_only_prints_the_diff_against_the_database(
        self, mock_check: unittest.mock.Mock, mock_notify: unittest.mock.Mock
    ) -> None:
        load_fixtures([_row(1), _row(2)], 39, 2025)
        mock_check.return_value = _stage_result(rows_under_test=[_row(1), _row(2, goals_home=3), _row(3)])
        out = StringIO()
        call_command("run_football_pipeline", check_only=True, stdout=out)
        self.assertIn("league=39 season=2025: ok db=2 new=3 added=1 removed=0 changed=1", out.getvalue())
        self.assertEqual(Fixture.objects.count(), 2)
        self.assertFalse(PipelineRun.objects.exists())
        mock_notify.assert_not_called()

    @patch("football.stages.run_or_raise")
    def test_from_storage_uses_raw_source(self, mock_stage: unittest.mock.Mock) -> None:
        call_command("run_football_pipeline", from_storage=True, stdout=StringIO())
        self.assertEqual(mock_stage.call_args.kwargs["source"], Source.RAW)

    @patch("football.stages.run_or_raise")
    def test_source_label_recorded(self, _mock_stage: unittest.mock.Mock) -> None:
        call_command("run_football_pipeline", source="web", stdout=StringIO())
        self.assertEqual(PipelineRun.objects.get().source, "web")

    @patch("data.cache_utils.invalidate_football_dashboard_cache")
    @patch("football.stages.run_or_raise")
    def test_cache_invalidated_once_when_any_pair_loaded(
        self,
        _mock_stage: unittest.mock.Mock,
        mock_invalidate: unittest.mock.Mock,
    ) -> None:
        call_command("run_football_pipeline", stdout=StringIO())
        mock_invalidate.assert_called_once()


class RebuildFootballFromStorageCommandTests(TestCase):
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
        mock_stage.assert_called_once_with(39, 2025, source=Source.RAW, load=load_fixtures, run_id=str(run.pk))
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
        self.assertEqual(mock_check.call_args.kwargs["load"], None)
        self.assertEqual(mock_check.call_args.kwargs["source"], Source.RAW)
        self.assertFalse(PipelineRun.objects.exists())
        mock_notify.assert_not_called()
        self.assertIn("league=39 season=2025: ok db=0 new=0 added=0 removed=0 changed=0", out.getvalue())

    @patch("football.stages.run_league_season")
    def test_rebuild_check_only_prints_the_diff(self, mock_check: unittest.mock.Mock) -> None:
        load_fixtures([_row(1)], 39, 2025)
        mock_check.return_value = _stage_result(rows_under_test=[_row(1), _row(2)])
        out = StringIO()
        call_command("rebuild_football_from_storage", check_only=True, stdout=out)
        self.assertIn("league=39 season=2025: ok db=1 new=2 added=1 removed=0 changed=0", out.getvalue())

    def test_from_raw_option_is_gone(self) -> None:
        with self.assertRaises(CommandError):
            call_command("rebuild_football_from_storage", "--from-raw", stdout=StringIO())

    @patch("data.cache_utils.invalidate_football_dashboard_cache")
    @patch("football.stages.run_or_raise")
    def test_cache_invalidated_when_any_pair_loaded(
        self,
        _mock_stage: unittest.mock.Mock,
        mock_invalidate: unittest.mock.Mock,
    ) -> None:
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


class IngestFootballCommandTests(TestCase):
    """Management command ingest_football (data app)."""

    @patch("data.management.commands.ingest_football.run_ingest")
    def test_handle_success_writes_key(self, mock_run_data: unittest.mock.Mock) -> None:
        from io import StringIO

        from django.core.management import call_command

        mock_run_data.return_value = "league=39/season=2025/pulled_at=20261219T060000Z"
        out = StringIO()
        call_command("ingest_football", league=39, season=2025, stdout=out)
        self.assertIn("league=39/season=2025/pulled_at=20261219T060000Z", out.getvalue())
        mock_run_data.assert_called_once_with(league=39, season=2025)

    @patch("data.management.commands.ingest_football.run_ingest")
    def test_data_command_handle_success(self, mock_run: unittest.mock.Mock) -> None:
        """Run data app's ingest_football handle directly to cover its code path."""
        from io import StringIO

        from data.management.commands.ingest_football import Command

        mock_run.return_value = "league=40/season=2024/pulled_at=20261219T060000Z"
        out = StringIO()
        cmd = Command()
        cmd.stdout = out
        cmd.handle(league=40, season=2024)
        self.assertIn("league=40/season=2024/pulled_at=20261219T060000Z", out.getvalue())
        mock_run.assert_called_once_with(league=40, season=2024)

    def test_data_command_add_arguments(self) -> None:
        from argparse import ArgumentParser

        from data.management.commands.ingest_football import Command

        parser = ArgumentParser()
        cmd = Command()
        cmd.add_arguments(parser)
        args = parser.parse_args(["--league", "42", "--season", "2023"])
        self.assertEqual(args.league, 42)
        self.assertEqual(args.season, 2023)
        args_default = parser.parse_args([])
        self.assertEqual(args_default.league, 39)
        # No fixed default: run_ingest resolves None to the current season.
        self.assertIsNone(args_default.season)

    @patch("data.management.commands.ingest_football.run_ingest")
    def test_handle_exception_exits_with_error(self, mock_run_data: unittest.mock.Mock) -> None:
        from io import StringIO

        from django.core.management import call_command

        mock_run_data.side_effect = ValueError("RAPIDAPI_KEY not set")
        out = StringIO()
        with self.assertRaises(SystemExit):
            call_command("ingest_football", stdout=out)
        self.assertIn("RAPIDAPI_KEY", out.getvalue())

    @patch("football.ingest.pull_fixtures")
    def test_refuses_while_another_run_holds_the_lock(self, mock_pull: unittest.mock.Mock) -> None:
        out = StringIO()
        with _pipeline_running(), self.assertRaises(SystemExit):
            call_command("ingest_football", league=39, season=2025, stdout=out)
        mock_pull.assert_not_called()
        self.assertIn("Another pipeline run is in progress", out.getvalue())


class FixtureDiffTests(TestCase):
    """data.fixture_diff.diff_against_db compares pull rows with the database."""

    def setUp(self) -> None:
        load_fixtures([_row(1), _row(2)], 39, 2025)

    def _diff(self, rows: list) -> str:
        from data.fixture_diff import diff_against_db

        return str(diff_against_db(rows, 39, 2025))

    def test_identical_rows_change_nothing(self) -> None:
        self.assertEqual(self._diff([_row(1), _row(2)]), "db=2 new=2 added=0 removed=0 changed=0")

    def test_score_change_is_changed(self) -> None:
        self.assertEqual(self._diff([_row(1), _row(2, goals_home=2)]), "db=2 new=2 added=0 removed=0 changed=1")

    def test_extra_row_is_added(self) -> None:
        self.assertEqual(self._diff([_row(1), _row(2), _row(3)]), "db=2 new=3 added=1 removed=0 changed=0")

    def test_missing_row_is_removed(self) -> None:
        self.assertEqual(self._diff([_row(1)]), "db=2 new=1 added=0 removed=1 changed=0")

    def test_none_referee_against_stored_blank_is_not_a_change(self) -> None:
        self.assertEqual(self._diff([_row(1, referee=None), _row(2)]), "db=2 new=2 added=0 removed=0 changed=0")

    def test_other_leagues_rows_are_ignored(self) -> None:
        load_fixtures([_row(9, league_id=40)], 40, 2025)
        self.assertEqual(self._diff([_row(1), _row(2)]), "db=2 new=2 added=0 removed=0 changed=0")


class LoadingTests(TestCase):
    """load_fixtures loads fixture rows into the Fixture model."""

    def setUp(self) -> None:
        League.objects.get_or_create(
            id=39,
            defaults={"name": "Premier League", "order": 0},
        )
        Season.objects.get_or_create(
            api_year=2025,
            defaults={"display": "2025/26", "order": 0},
        )

    def _fixture_ids(self) -> list[int]:
        return sorted(Fixture.objects.filter(league_id=39, league_season=2025).values_list("fixture_id", flat=True))

    def test_load_fixtures_refuses_empty_rows(self) -> None:
        load_fixtures([_row(1), _row(2)], league_id=39, season=2025)
        with self.assertRaisesMessage(ValueError, "Refusing to replace fixtures with no rows"):
            load_fixtures([], league_id=39, season=2025)
        self.assertEqual(self._fixture_ids(), [1, 2])

    def test_failed_insert_keeps_the_fixtures_already_loaded(self) -> None:
        load_fixtures([_row(1), _row(2)], league_id=39, season=2025)
        with self.assertRaises(Exception):  # noqa: B017 - the database's own error, which varies by backend
            load_fixtures([_row(3), _row(4, goals_home=2**70)], league_id=39, season=2025)
        self.assertEqual(self._fixture_ids(), [1, 2])

    def test_load_fixtures_replaces_existing(self) -> None:
        from django.utils import timezone

        rows = [
            {
                "fixture_id": 1,
                "date": timezone.now(),
                "timestamp": 1736953200,
                "league_id": 39,
                "league_season": 2025,
                "home_team_name": "TeamA",
                "away_team_name": "TeamB",
                "goals_home": 2,
                "goals_away": 1,
            },
        ]
        count = load_fixtures(rows, league_id=39, season=2025)
        self.assertEqual(count, 1)
        fixture = Fixture.objects.get(fixture_id=1, league_id=39, league_season=2025)
        self.assertEqual(fixture.home_team_name, "TeamA")
        self.assertEqual(fixture.goals_home, 2)

    def test_load_replaces_same_league_season(self) -> None:
        load_fixtures([_row(1)], league_id=39, season=2025)
        load_fixtures([_row(2)], league_id=39, season=2025)
        self.assertEqual(
            Fixture.objects.filter(league_id=39, league_season=2025).count(),
            1,
        )
        self.assertEqual(
            Fixture.objects.get(league_id=39, league_season=2025).fixture_id,
            2,
        )


class AdminViewsTests(TestCase):
    """Admin pipeline control views: pipeline_control, pipeline_refresh, pipeline_rebuild."""

    def test_pipeline_control_requires_staff(self) -> None:
        response = self.client.get(reverse("data:admin_pipeline"))
        self.assertEqual(response.status_code, 302)

    def test_pipeline_control_staff_sees_page(self) -> None:
        from django.contrib.auth import get_user_model

        User = get_user_model()
        User.objects.create_superuser("admin", "a@b.com", "pass")
        self.client.force_login(User.objects.get(username="admin"))
        response = self.client.get(reverse("data:admin_pipeline"))
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"pipeline", response.content.lower() or b"")

    def test_pipeline_refresh_post_requires_staff(self) -> None:
        response = self.client.post(reverse("data:admin_pipeline_refresh"))
        self.assertEqual(response.status_code, 302)

    def test_pipeline_rebuild_post_requires_staff(self) -> None:
        response = self.client.post(reverse("data:admin_pipeline_rebuild"))
        self.assertEqual(response.status_code, 302)

    def test_pipeline_refresh_get_redirects(self) -> None:
        from django.contrib.auth import get_user_model

        User = get_user_model()
        User.objects.create_superuser("admin_get", "get@b.com", "pass")
        self.client.force_login(User.objects.get(username="admin_get"))
        response = self.client.get(reverse("data:admin_pipeline_refresh"))
        self.assertEqual(response.status_code, 302)

    def test_pipeline_rebuild_get_redirects(self) -> None:
        from django.contrib.auth import get_user_model

        User = get_user_model()
        User.objects.create_superuser("admin_rebuild_get", "rb@b.com", "pass")
        self.client.force_login(User.objects.get(username="admin_rebuild_get"))
        response = self.client.get(reverse("data:admin_pipeline_rebuild"))
        self.assertEqual(response.status_code, 302)

    def _login_admin(self) -> None:
        from django.contrib.auth import get_user_model

        self.client.force_login(get_user_model().objects.create_superuser("admin2", "b@c.com", "pass"))

    @override_settings(TASK_WORKER=False)
    @patch("data.pipeline_service.subprocess.Popen")
    def test_pipeline_refresh_post_while_running_says_so(self, mock_popen: unittest.mock.Mock) -> None:
        self._login_admin()
        with _pipeline_running():
            response = self.client.post(reverse("data:admin_pipeline_refresh"), follow=True)
        self.assertContains(response, "already in progress")
        self.assertNotContains(response, "remove the lock file")
        mock_popen.assert_not_called()

    @override_settings(TASK_WORKER=False)
    @patch("data.pipeline_service.subprocess.Popen")
    def test_pipeline_rebuild_post_while_running_says_so(self, mock_popen: unittest.mock.Mock) -> None:
        self._login_admin()
        with _pipeline_running():
            response = self.client.post(reverse("data:admin_pipeline_rebuild"), follow=True)
        self.assertContains(response, "already in progress")
        mock_popen.assert_not_called()

    @patch("data.admin_views.enqueue_football_rebuild")
    def test_pipeline_rebuild_post_runs_despite_a_lock_file_left_by_a_dead_run(
        self,
        mock_enqueue: unittest.mock.Mock,
    ) -> None:
        mock_enqueue.return_value = {"status": "started", "message": "Rebuild queued"}
        self._login_admin()
        _leave_lock_file_behind()
        response = self.client.post(reverse("data:admin_pipeline_rebuild"), follow=True)
        mock_enqueue.assert_called_once_with(source="admin_button")
        self.assertContains(response, "Rebuild queued")

    @patch("data.admin_views.enqueue_football_rebuild")
    def test_pipeline_rebuild_post_enqueues_and_never_runs_the_command_in_request(
        self,
        mock_enqueue: unittest.mock.Mock,
    ) -> None:
        mock_enqueue.return_value = {"status": "started", "message": "Rebuild queued"}
        self._login_admin()
        with patch("django.core.management.call_command") as mock_call:
            response = self.client.post(reverse("data:admin_pipeline_rebuild"))
        self.assertEqual(response.status_code, 302)
        mock_enqueue.assert_called_once()
        mock_call.assert_not_called()

    @patch("data.admin_views.enqueue_pipeline_refresh")
    def test_pipeline_refresh_post_starts_pipeline(
        self,
        mock_enqueue: unittest.mock.Mock,
    ) -> None:
        from django.contrib.auth import get_user_model

        mock_enqueue.return_value = {"status": "started", "message": "Refresh started"}
        User = get_user_model()
        User.objects.create_superuser("admin3", "c@d.com", "pass")
        self.client.force_login(User.objects.get(username="admin3"))
        response = self.client.post(reverse("data:admin_pipeline_refresh"))
        self.assertEqual(response.status_code, 302)
        mock_enqueue.assert_called_once()


class DataViewsExtendedTests(TestCase):
    """Theme support and refresh lock behaviour."""

    def setUp(self) -> None:
        from django.utils import timezone

        from data.models import Fixture

        League.objects.get_or_create(
            id=39,
            defaults={"name": "Premier League", "order": 0},
        )
        Season.objects.get_or_create(
            api_year=2025,
            defaults={"display": "2025/26", "order": 0},
        )
        Fixture.objects.create(
            fixture_id=100,
            date=timezone.now(),
            timestamp=1736953200,
            status_short="FT",
            league_id=39,
            league_season=2025,
            home_team_id=1,
            home_team_name="TeamA",
            away_team_id=2,
            away_team_name="TeamB",
            goals_home=2,
            goals_away=1,
        )

    def test_data_page_has_theme_support(self) -> None:
        response = self.client.get(reverse("data:data"))
        self.assertContains(response, "itsbillw-theme")

    def test_data_refresh_post_returns_409_while_a_run_holds_the_lock(self) -> None:
        from django.contrib.auth import get_user_model

        User = get_user_model()
        user = User.objects.create_superuser("lockadmin", "lock@b.com", "pass")
        self.client.force_login(user)
        with _pipeline_running():
            response = self.client.post(reverse("data:data_refresh"))
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["status"], "already_running")


class PipelineRunnerTests(TestCase):
    """pipeline_runner helpers track PipelineRun rows."""

    def test_run_with_pipeline_run_success(self) -> None:
        from data.models import PipelineRun
        from data.pipeline_runner import latest_successful_run, run_with_pipeline_run

        run = run_with_pipeline_run(
            league_id=39,
            season_year=2025,
            source="test",
            execute=lambda run_id: None,
        )
        self.assertEqual(run.status, PipelineRun.Status.SUCCESS)
        self.assertIsNotNone(run.finished_at)
        latest = latest_successful_run(league_id=39, season_year=2025)
        self.assertIsNotNone(latest)
        assert latest is not None
        self.assertEqual(latest.id, run.id)

    def test_run_with_pipeline_run_records_failure(self) -> None:
        from data.models import PipelineRun
        from data.pipeline_runner import run_with_pipeline_run

        def boom(run_id: int) -> None:
            raise ValueError("pipeline broke")

        with self.assertRaises(ValueError):
            run_with_pipeline_run(
                league_id=39,
                season_year=2025,
                source="test",
                execute=boom,
            )
        failed = PipelineRun.objects.filter(status=PipelineRun.Status.FAILED).latest(
            "id",
        )
        self.assertIn("pipeline broke", failed.error_summary or "")

    def test_run_with_pipeline_run_passes_the_run_id(self) -> None:
        from data.pipeline_runner import run_with_pipeline_run

        seen: list[int] = []
        run = run_with_pipeline_run(league_id=39, season_year=2025, source="test", execute=seen.append)
        self.assertEqual(seen, [run.pk])

    def test_fail_interrupted_runs_fails_only_running_rows(self) -> None:
        from data.pipeline_runner import INTERRUPTED_SUMMARY, fail_interrupted_runs

        orphan = PipelineRun.objects.create(league_id=39, season_year=2025, status=PipelineRun.Status.RUNNING)
        done = PipelineRun.objects.create(league_id=39, season_year=2024, status=PipelineRun.Status.SUCCESS)
        self.assertEqual(fail_interrupted_runs(), 1)
        orphan.refresh_from_db()
        done.refresh_from_db()
        self.assertEqual(orphan.status, PipelineRun.Status.FAILED)
        self.assertEqual(orphan.error_summary, INTERRUPTED_SUMMARY)
        self.assertEqual(done.status, PipelineRun.Status.SUCCESS)

    def test_latest_successful_run_unscoped(self) -> None:
        from data.models import PipelineRun
        from data.pipeline_runner import latest_successful_run, run_with_pipeline_run

        run_with_pipeline_run(
            league_id=None,
            season_year=None,
            source="global",
            execute=lambda run_id: None,
        )
        latest = latest_successful_run()
        self.assertIsNotNone(latest)
        assert latest is not None
        self.assertEqual(latest.status, PipelineRun.Status.SUCCESS)


class PipelineServiceTests(TestCase):
    """Unit tests for enqueue_pipeline_refresh and background task."""

    @override_settings(TASK_WORKER=False)
    @patch("data.pipeline_service.subprocess.Popen")
    def test_enqueue_starts_subprocess_without_task_worker(
        self,
        mock_popen: unittest.mock.Mock,
    ) -> None:
        from data.pipeline_service import enqueue_pipeline_refresh

        result = enqueue_pipeline_refresh(source="test")
        self.assertEqual(result["status"], "started")
        mock_popen.assert_called_once()

    @override_settings(TASK_WORKER=False)
    @patch("data.pipeline_service.subprocess.Popen")
    def test_enqueue_returns_already_running_while_a_run_holds_the_lock(self, mock_popen: unittest.mock.Mock) -> None:
        from data.pipeline_service import enqueue_pipeline_refresh

        with _pipeline_running():
            result = enqueue_pipeline_refresh()
        self.assertEqual(result["status"], "already_running")
        mock_popen.assert_not_called()

    @override_settings(TASK_WORKER=False)
    @patch("data.pipeline_service.subprocess.Popen")
    def test_enqueue_starts_despite_a_lock_file_left_by_a_dead_run(self, mock_popen: unittest.mock.Mock) -> None:
        from data.pipeline_service import enqueue_pipeline_refresh

        _leave_lock_file_behind()
        self.assertEqual(enqueue_pipeline_refresh()["status"], "started")
        mock_popen.assert_called_once()

    @override_settings(
        TASK_WORKER=True,
        TASKS={"default": {"BACKEND": "django.tasks.backends.dummy.DummyBackend"}},
    )
    def test_enqueue_task_returns_already_running_while_a_run_holds_the_lock(self) -> None:
        from django.tasks import default_task_backend

        from data.pipeline_service import enqueue_pipeline_refresh

        default_task_backend.clear()
        with _pipeline_running():
            result = enqueue_pipeline_refresh()
        self.assertEqual(result["status"], "already_running")
        self.assertEqual(default_task_backend.results, [])

    @override_settings(
        TASK_WORKER=True,
        TASKS={"default": {"BACKEND": "django.tasks.backends.dummy.DummyBackend"}},
    )
    @patch("data.pipeline_service.subprocess.Popen")
    def test_enqueue_queues_task_when_worker_enabled(
        self,
        mock_popen: unittest.mock.Mock,
    ) -> None:
        from django.tasks import default_task_backend

        from data.pipeline_service import enqueue_pipeline_refresh

        default_task_backend.clear()
        result = enqueue_pipeline_refresh(source="test")
        self.assertEqual(result["status"], "started")
        self.assertEqual(result["message"], "Refresh queued")
        mock_popen.assert_not_called()
        (queued,) = default_task_backend.results
        self.assertEqual(queued.id, result["task_id"])
        self.assertEqual(queued.task.name, "run_football_pipeline_task")
        self.assertEqual(queued.args, ["test"])

    @override_settings(
        TASK_WORKER=True,
        TASKS={"default": {"BACKEND": "django.tasks.backends.dummy.DummyBackend"}},
    )
    @patch("data.pipeline_service.subprocess.Popen")
    @patch("django.tasks.backends.dummy.DummyBackend.enqueue")
    def test_enqueue_falls_back_to_subprocess_when_enqueue_fails(
        self,
        mock_enqueue: unittest.mock.Mock,
        mock_popen: unittest.mock.Mock,
    ) -> None:
        from data.pipeline_service import enqueue_pipeline_refresh

        mock_enqueue.side_effect = RuntimeError("database unavailable")
        result = enqueue_pipeline_refresh(source="test")
        self.assertEqual(result["status"], "started")
        mock_popen.assert_called_once()

    @override_settings(TASK_WORKER=False)
    @patch("data.pipeline_service.subprocess.Popen")
    def test_rebuild_starts_subprocess_without_task_worker(self, mock_popen: unittest.mock.Mock) -> None:
        from data.pipeline_service import enqueue_football_rebuild

        result = enqueue_football_rebuild(source="test")
        self.assertEqual(result["status"], "started")
        (cmd,), _ = mock_popen.call_args
        self.assertIn("rebuild_football_from_storage", cmd)

    @override_settings(TASK_WORKER=False)
    @patch("data.pipeline_service.subprocess.Popen")
    def test_rebuild_returns_already_running_while_a_run_holds_the_lock(self, mock_popen: unittest.mock.Mock) -> None:
        from data.pipeline_service import enqueue_football_rebuild

        with _pipeline_running():
            result = enqueue_football_rebuild()
        self.assertEqual(result["status"], "already_running")
        mock_popen.assert_not_called()

    @override_settings(
        TASK_WORKER=True,
        TASKS={"default": {"BACKEND": "django.tasks.backends.dummy.DummyBackend"}},
    )
    def test_rebuild_task_returns_already_running_while_a_run_holds_the_lock(self) -> None:
        from django.tasks import default_task_backend

        from data.pipeline_service import enqueue_football_rebuild

        default_task_backend.clear()
        with _pipeline_running():
            result = enqueue_football_rebuild()
        self.assertEqual(result["status"], "already_running")
        self.assertEqual(default_task_backend.results, [])

    @override_settings(
        TASK_WORKER=True,
        TASKS={"default": {"BACKEND": "django.tasks.backends.dummy.DummyBackend"}},
    )
    @patch("data.pipeline_service.subprocess.Popen")
    def test_rebuild_queues_task_when_worker_enabled(self, mock_popen: unittest.mock.Mock) -> None:
        from django.tasks import default_task_backend

        from data.pipeline_service import enqueue_football_rebuild

        default_task_backend.clear()
        result = enqueue_football_rebuild(source="test")
        self.assertEqual(result["message"], "Rebuild queued")
        mock_popen.assert_not_called()
        (queued,) = default_task_backend.results
        self.assertEqual(queued.task.name, "rebuild_football_task")

    @override_settings(
        TASK_WORKER=True,
        TASKS={"default": {"BACKEND": "django.tasks.backends.dummy.DummyBackend"}},
    )
    @patch("data.pipeline_service.subprocess.Popen")
    @patch("django.tasks.backends.dummy.DummyBackend.enqueue")
    def test_rebuild_falls_back_to_subprocess_when_enqueue_fails(
        self,
        mock_enqueue: unittest.mock.Mock,
        mock_popen: unittest.mock.Mock,
    ) -> None:
        from data.pipeline_service import enqueue_football_rebuild

        mock_enqueue.side_effect = RuntimeError("database unavailable")
        self.assertEqual(enqueue_football_rebuild()["status"], "started")
        mock_popen.assert_called_once()

    @patch("django.core.management.call_command")
    def test_rebuild_football_task_runs_the_command(self, mock_cmd: unittest.mock.Mock) -> None:
        from data.tasks import rebuild_football_task

        rebuild_football_task.call()
        mock_cmd.assert_called_once_with("rebuild_football_from_storage")

    @patch("django.core.management.call_command")
    def test_run_football_pipeline_task(self, mock_cmd: unittest.mock.Mock) -> None:
        from data.tasks import run_football_pipeline_task

        run_football_pipeline_task.call("test")
        mock_cmd.assert_called_once_with("run_football_pipeline", source="test")


class PipelineWorkerTests(TransactionTestCase):
    """The real db_worker, which needs committed rows and its own connection handling.

    A TestCase transaction breaks it (close_old_connections() closes a
    non-autocommit connection), so this runs as a TransactionTestCase.
    """

    @override_settings(TASK_WORKER=True)
    def test_db_worker_runs_queued_pipeline_task(self) -> None:
        """End to end: enqueue on the database backend, then a db_worker batch runs it."""
        from django.core.management import call_command
        from django.tasks import TaskResultStatus

        from data.pipeline_service import enqueue_pipeline_refresh
        from data.tasks import run_football_pipeline_task

        result = enqueue_pipeline_refresh(source="test")
        with patch("django.core.management.call_command") as mock_cmd:
            call_command("db_worker", batch=True, verbosity=0)
        mock_cmd.assert_called_once_with("run_football_pipeline", source="test")
        finished = run_football_pipeline_task.get_result(result["task_id"])
        self.assertEqual(finished.status, TaskResultStatus.SUCCESSFUL)


class DataViewParamTests(TestCase):
    """Query param parsing for the season API."""

    def setUp(self) -> None:
        from django.core.cache import cache

        cache.clear()
        League.objects.get_or_create(
            id=39,
            defaults={"name": "Premier League", "order": 0},
        )
        Season.objects.get_or_create(
            api_year=2025,
            defaults={"display": "2025/26", "order": 0},
        )

    def test_season_api_invalid_params_use_defaults(self) -> None:
        response = self.client.get(reverse("data:season_api"), {"league": "bad", "season": "nope"})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["league"]["id"], 39)
        self.assertEqual(data["season"]["year"], 2025)

    @patch("data.views.enqueue_pipeline_refresh")
    def test_data_refresh_returns_409_when_already_running(
        self,
        mock_enqueue: unittest.mock.Mock,
    ) -> None:
        from django.contrib.auth import get_user_model

        mock_enqueue.return_value = {
            "status": "already_running",
            "message": "Pipeline already in progress",
        }
        User = get_user_model()
        user = User.objects.create_superuser("admin409", "a@b.com", "pass")
        self.client.force_login(user)
        response = self.client.post(reverse("data:data_refresh"))
        self.assertEqual(response.status_code, 409)


class PipelineStatusApiTests(TestCase):
    """GET /data/pipeline/status and activity partial."""

    def setUp(self) -> None:
        from django.contrib.auth import get_user_model
        from django.core.cache import cache

        cache.clear()
        League.objects.get_or_create(
            id=39,
            defaults={"name": "Premier League", "order": 0},
        )
        Season.objects.get_or_create(
            api_year=2025,
            defaults={"display": "2025/26", "order": 0},
        )
        User = get_user_model()
        self.staff = User.objects.create_superuser("staff", "s@b.com", "pass")
        self.user = User.objects.create_user("user", "u@b.com", "pass")

    def test_pipeline_status_requires_staff(self) -> None:
        self.client.force_login(self.user)
        response = self.client.get(reverse("data:pipeline_status"))
        self.assertEqual(response.status_code, 403)

    def test_pipeline_status_returns_expected_shape(self) -> None:
        from django.utils import timezone

        from data.models import PipelineRun
        from data.pipeline_runner import run_with_pipeline_run

        run_with_pipeline_run(
            league_id=39,
            season_year=2025,
            source="test",
            execute=lambda run_id: None,
        )
        PipelineRun.objects.filter(status=PipelineRun.Status.SUCCESS).update(
            finished_at=timezone.now(),
        )
        self.client.force_login(self.staff)
        response = self.client.get(reverse("data:pipeline_status"))
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content)
        self.assertIn("running", data)
        self.assertIn("total_pairs", data)
        self.assertEqual(data["total_pairs"], 1)
        self.assertIn("last_success_at", data)
        self.assertIn("recent_runs", data)

    def test_pipeline_status_shows_running(self) -> None:
        self.client.force_login(self.staff)
        with _pipeline_running():
            PipelineRun.objects.create(
                league_id=39,
                season_year=2025,
                source="test",
                status=PipelineRun.Status.RUNNING,
            )
            data = self.client.get(reverse("data:pipeline_status")).json()
        self.assertTrue(data["running"])
        self.assertEqual(data["in_progress"], 1)
        self.assertEqual(data["current"]["league_id"], 39)
        self.assertFalse(data["stale_lock"])

    def test_run_left_running_by_a_dead_run_shows_as_interrupted(self) -> None:
        from data.pipeline_runner import INTERRUPTED_SUMMARY

        PipelineRun.objects.create(league_id=39, season_year=2025, source="test", status=PipelineRun.Status.RUNNING)
        _leave_lock_file_behind()
        self.client.force_login(self.staff)
        data = self.client.get(reverse("data:pipeline_status")).json()
        self.assertFalse(data["running"])
        self.assertFalse(data["stale_lock"])
        self.assertEqual(data["in_progress"], 0)
        self.assertIsNone(data["current"])
        self.assertEqual(data["recent_runs"][0]["status"], PipelineRun.Status.FAILED)
        self.assertEqual(data["recent_runs"][0]["error_summary"], INTERRUPTED_SUMMARY)

    def test_stale_lock_flags_a_run_holding_the_lock_for_over_two_hours(self) -> None:
        from datetime import datetime, timedelta

        self.client.force_login(self.staff)
        started = (datetime.now(UTC) - timedelta(hours=3)).isoformat()
        with _pipeline_running(started_at=started):
            data = self.client.get(reverse("data:pipeline_status")).json()
        self.assertTrue(data["running"])
        self.assertTrue(data["stale_lock"])

    def test_pipeline_activity_partial_renders(self) -> None:
        self.client.force_login(self.staff)
        response = self.client.get(reverse("data:pipeline_activity"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "pipeline-activity")


def _fixture(fixture_id, round_no, home, away, hg=None, ag=None, *, days=0, status=None, season=2025, league=39):
    from datetime import datetime, timedelta

    names = {1: "Arsenal", 2: "Brighton", 3: "Chelsea", 4: "Fulham"}
    return Fixture.objects.create(
        fixture_id=fixture_id,
        date=datetime(2025, 8, 16, 15, tzinfo=UTC) + timedelta(days=days),
        status_short=status or ("FT" if hg is not None else "NS"),
        league_id=league,
        league_name="Premier League",
        league_season=season,
        league_round=f"Regular Season - {round_no}",
        venue_name="Ground",
        home_team_id=home,
        home_team_name=names[home],
        away_team_id=away,
        away_team_name=names[away],
        goals_home=hg,
        goals_away=ag,
    )


class SeasonPayloadTests(TestCase):
    """The season payload the football page is built from."""

    def setUp(self) -> None:
        from django.core.cache import cache

        cache.clear()
        League.objects.update_or_create(id=39, defaults={"name": "Premier League", "order": 0})
        Season.objects.get_or_create(api_year=2025, defaults={"display": "2025/26"})
        _fixture(1, 1, 1, 2, 2, 0)
        _fixture(2, 1, 3, 4, 1, 1)
        _fixture(3, 2, 2, 3, 0, 3, days=7)
        _fixture(4, 2, 4, 1, 2, 2, days=7)
        _fixture(5, 3, 1, 3, days=14)
        _fixture(6, 3, 2, 4, 1, 0, days=14, status="2H")

    def test_payload_shape(self) -> None:
        from data.season import season_payload

        payload = season_payload(39, 2025)
        self.assertEqual(payload["league"], {"id": 39, "name": "Premier League"})
        self.assertEqual(payload["season"], {"year": 2025, "label": "2025/26"})
        self.assertEqual([t["name"] for t in payload["teams"]], ["Arsenal", "Brighton", "Chelsea", "Fulham"])
        self.assertEqual(payload["teams"][0]["crest"], reverse("data:crest", args=[1]))
        self.assertEqual(payload["total_rounds"], 3)
        self.assertEqual(payload["zones"][0]["kind"], "ucl")
        states = {m["id"]: m["state"] for m in payload["matches"]}
        self.assertEqual(states, {1: "played", 2: "played", 3: "played", 4: "played", 5: "upcoming", 6: "live"})
        first = payload["matches"][0]
        self.assertEqual((first["home"], first["away"], first["hg"], first["ag"], first["round"]), (1, 2, 2, 0, 1))
        json.dumps(payload)  # JSON-safe for json_script

    def test_payload_is_cached_until_pipeline_invalidates(self) -> None:
        from data.cache_utils import invalidate_football_dashboard_cache
        from data.season import season_payload

        season_payload(39, 2025)
        _fixture(7, 3, 4, 2, 0, 0, days=15)
        self.assertEqual(len(season_payload(39, 2025)["matches"]), 6)
        invalidate_football_dashboard_cache()
        self.assertEqual(len(season_payload(39, 2025)["matches"]), 7)

    def test_empty_and_missing(self) -> None:
        from data.season import season_payload

        self.assertEqual(season_payload(39, 1999)["matches"], [])
        self.assertEqual(season_payload(None, None)["teams"], [])

    def test_standings_order_and_form(self) -> None:
        from data.season import season_payload, standings

        table = standings(season_payload(39, 2025))
        self.assertEqual([r.team for r in table], ["Chelsea", "Arsenal", "Fulham", "Brighton"])
        arsenal = table[1]
        self.assertEqual(
            (arsenal.played, arsenal.won, arsenal.drawn, arsenal.points, arsenal.goal_difference), (2, 1, 1, 4, 2)
        )
        self.assertEqual(arsenal.form, "WD")
        # The live game (Brighton 1-0 Fulham, 2nd half) doesn't count yet.
        self.assertEqual(table[3].points, 0)

    def test_defaults_pick_latest_season_with_fixtures(self) -> None:
        from data.season import league_season_defaults

        Season.objects.get_or_create(api_year=2026, defaults={"display": "2026/27"})
        self.assertEqual(league_season_defaults(), (39, 2025))

    def test_helpers(self) -> None:
        from data.season import default_zones, match_state, round_number, short_name

        self.assertEqual(round_number("Regular Season - 12"), 12)
        self.assertIsNone(round_number("Final"))
        self.assertEqual(short_name("Manchester City"), "MCI")
        self.assertEqual(short_name("Arsenal"), "ARS")
        self.assertEqual(short_name("AC Milan"), "AMI")
        self.assertEqual(match_state("FT", 1, 0), "played")
        self.assertEqual(match_state("HT", 1, 0), "live")
        self.assertEqual(match_state("PST", None, None), "upcoming")
        self.assertEqual(match_state("CANC", None, None), "cancelled")
        self.assertEqual(default_zones(18)[-1][:2], (16, 18))
        self.assertEqual(default_zones(4), [])


class HeadToHeadTests(TestCase):
    def setUp(self) -> None:
        from django.core.cache import cache

        cache.clear()
        _fixture(1, 1, 1, 2, 2, 0, season=2024)
        _fixture(2, 20, 2, 1, 1, 1, season=2024, days=150)
        _fixture(3, 1, 2, 1, 3, 1, season=2025, days=365)
        _fixture(4, 20, 1, 2, season=2025, days=500)  # not played yet
        _fixture(5, 1, 1, 3, 5, 0)

    def test_record_from_both_sides(self) -> None:
        from data.season import head_to_head

        a = head_to_head(1, 2)
        self.assertEqual((a["played"], a["a_wins"], a["draws"], a["b_wins"]), (3, 1, 1, 1))
        self.assertEqual((a["a_goals"], a["b_goals"]), (4, 4))
        self.assertEqual(a["meetings"][0]["season"], "2025/26")  # newest first
        self.assertEqual(a["meetings"][0]["winner"], "b")
        b = head_to_head(2, 1)  # served from the cache, flipped
        self.assertEqual((b["team_a"], b["a_wins"], b["b_wins"]), (2, 1, 1))
        self.assertEqual(b["meetings"][0]["winner"], "a")

    def test_api(self) -> None:
        response = self.client.get(reverse("data:h2h_api"), {"a": 1, "b": 2})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["played"], 3)
        for bad in ({"a": 1}, {"a": 1, "b": 1}, {"a": "x", "b": 2}):
            self.assertEqual(self.client.get(reverse("data:h2h_api"), bad).status_code, 400)


class SeedDemoFootballTests(TestCase):
    def test_seeds_two_seasons(self) -> None:
        from django.core.management import call_command

        from data.management.commands.seed_demo_football import DEMO_LEAGUE_ID
        from data.season import season_payload, standings
        from football.seasons import current_season

        call_command("seed_demo_football", played=10, stdout=open("/dev/null", "w"))
        this = season_payload(DEMO_LEAGUE_ID, current_season())
        self.assertEqual(len(this["teams"]), 20)
        self.assertEqual(len(this["matches"]), 380)
        played = [m for m in this["matches"] if m["state"] == "played"]
        self.assertTrue(90 <= len(played) <= 100)
        last = season_payload(DEMO_LEAGUE_ID, current_season() - 1)
        self.assertTrue(all(m["state"] == "played" for m in last["matches"]))
        self.assertEqual(sum(r.played for r in standings(last)), 760)
        call_command("seed_demo_football", played=10, stdout=open("/dev/null", "w"))  # idempotent
        self.assertEqual(Fixture.objects.filter(league_id=DEMO_LEAGUE_ID).count(), 760)


class HalfTimePayloadTests(TestCase):
    """Half-time scores in the season payload."""

    def setUp(self) -> None:
        from django.core.cache import cache

        cache.clear()
        League.objects.update_or_create(id=39, defaults={"name": "Premier League", "order": 0})

    def test_played_games_carry_the_half_time_score(self) -> None:
        from data.season import season_payload

        played = _fixture(1, 1, 1, 2, 3, 1)
        Fixture.objects.filter(pk=played.pk).update(halftime_home=1, halftime_away=1)
        _fixture(2, 2, 3, 4)  # not played yet
        matches = {m["id"]: m for m in season_payload(39, 2025)["matches"]}
        self.assertEqual((matches[1]["hth"], matches[1]["hta"]), (1, 1))
        self.assertEqual((matches[2]["hth"], matches[2]["hta"]), (None, None))


class EloTests(TestCase):
    """Elo ratings across a league's seasons."""

    def setUp(self) -> None:
        from django.core.cache import cache

        cache.clear()

    def test_update_moves_points_from_loser_to_winner(self) -> None:
        from data.elo import margin_multiplier, update

        home, away = update(1500, 1500, 2, 0)
        self.assertGreater(home, 1500)
        self.assertAlmostEqual(home + away, 3000)
        # A home draw between equals costs the home side (it was expected to win).
        self.assertLess(update(1500, 1500, 1, 1)[0], 1500)
        self.assertEqual([margin_multiplier(n) for n in (0, 1, 2, 3)], [1.0, 1.0, 1.5, 1.75])

    def test_history_covers_every_season_and_regresses_over_the_summer(self) -> None:
        from data.elo import START, elo_history

        _fixture(1, 1, 1, 2, 3, 0)
        _fixture(2, 1, 3, 4, 0, 0)
        _fixture(3, 1, 1, 2, 2, 0, season=2026, days=365)
        _fixture(4, 1, 3, 4, None, None, season=2026, days=372)  # not played: ignored
        history = elo_history(39)
        self.assertEqual([s["year"] for s in history["seasons"]], [2025, 2026])
        arsenal = history["teams"]["1"]["series"]
        # Start, after game 1, start of 2026 (pulled back toward 1500), after game 3.
        self.assertEqual([p[1] for p in arsenal], [2025, 2025, 2026, 2026])
        self.assertEqual(arsenal[0][2], START)
        self.assertLess(arsenal[2][2] - START, arsenal[1][2] - START)
        # Chelsea's only 2026 game isn't played yet, so 2026 has no rating for it.
        self.assertEqual([p[1] for p in history["teams"]["3"]["series"]], [2025, 2025])

    def test_a_newcomer_starts_from_the_leavers_average(self) -> None:
        from data.elo import elo_history

        _fixture(1, 1, 1, 2, 4, 0)
        _fixture(2, 1, 3, 2, 4, 0, days=7)
        _fixture(3, 1, 1, 4, 1, 1, season=2026, days=365)  # Brighton and Chelsea left, Fulham came up
        teams = elo_history(39)["teams"]
        leavers = [teams[t]["series"][-1][2] for t in ("2", "3")]
        expected = sum(1500 + 0.8 * (r - 1500) for r in leavers) / 2
        self.assertAlmostEqual(teams["4"]["series"][0][2], expected, delta=1)

    def test_api(self) -> None:
        _fixture(1, 1, 1, 2, 1, 0)
        response = self.client.get(reverse("data:elo_api"), {"league": 39})
        self.assertEqual(response.status_code, 200)
        self.assertIn("1", response.json()["teams"])
        self.assertEqual(self.client.get(reverse("data:elo_api")).status_code, 400)


class CurrentSeasonTests(TestCase):
    """Season.is_current: one current season; the pipeline refreshes only it by default."""

    def setUp(self) -> None:
        League.objects.get_or_create(id=39, defaults={"name": "Premier League", "order": 0})
        Season.objects.all().delete()  # drop the season the migrations seed
        self.old = Season.objects.create(api_year=2024, display="2024/25")
        self.last = Season.objects.create(api_year=2025, display="2025/26")
        self.now = Season.objects.create(api_year=2026, display="2026/27")
        publish = patch("data.publishing.publish", return_value=_published())
        publish.start()
        self.addCleanup(publish.stop)

    def test_current_falls_back_to_newest_when_none_flagged(self) -> None:
        self.assertEqual(Season.objects.current(), self.now)

    def test_flagging_a_season_unflags_the_others(self) -> None:
        self.old.is_current = True
        self.old.save()
        self.now.is_current = True
        self.now.save()
        self.assertEqual(list(Season.objects.filter(is_current=True)), [self.now])
        self.assertEqual(Season.objects.current(), self.now)
        self.old.refresh_from_db()
        self.assertTrue(self.old.is_finished)

    def _run(self, **options) -> list[int]:
        from io import StringIO

        from django.core.management import call_command

        seen: list[int] = []
        with patch("football.stages.run_or_raise", side_effect=lambda league, season, **_kw: seen.append(season)):
            call_command("run_football_pipeline", stdout=StringIO(), **options)
        return seen

    def test_pipeline_refreshes_only_the_current_season(self) -> None:
        self.last.is_current = True
        self.last.save()
        self.assertEqual(self._run(), [2025])

    def test_pipeline_backfills_named_seasons(self) -> None:
        self.assertEqual(sorted(self._run(seasons=[2024, 2025])), [2024, 2025])

    def test_pipeline_all_seasons(self) -> None:
        self.assertEqual(sorted(self._run(all_seasons=True)), [2024, 2025, 2026])

    def test_pipeline_backfills_one_league_across_all_seasons(self) -> None:
        from io import StringIO

        from django.core.management import call_command

        League.objects.get_or_create(id=357, defaults={"name": "League of Ireland", "order": 1})
        seen: list[tuple[int, int]] = []
        out = StringIO()
        with patch(
            "football.stages.run_or_raise",
            side_effect=lambda league, season, **_kw: seen.append((league, season)),
        ):
            call_command("run_football_pipeline", leagues=[357, 4242], all_seasons=True, stdout=out)
        self.assertEqual(sorted(seen), [(357, 2024), (357, 2025), (357, 2026)])
        self.assertIn("Not in Admin, skipped: league 4242", out.getvalue())

    def test_ingest_failure_is_recorded_as_a_failed_run(self) -> None:
        from io import StringIO

        from django.core.management import call_command

        with (
            patch("football.stages.run_or_raise", side_effect=RuntimeError("API quota exceeded")),
            patch("football.notify.notify"),
            self.assertRaises(CommandError),
        ):
            call_command("run_football_pipeline", stdout=StringIO())
        run = PipelineRun.objects.get()
        self.assertEqual(run.status, PipelineRun.Status.FAILED)
        self.assertEqual(run.season_year, 2026)
        self.assertIn("API quota exceeded", run.error_summary)

    @patch("django.core.management.call_command")
    def test_task_passes_seasons_through(self, mock_cmd: unittest.mock.Mock) -> None:
        from data.tasks import run_football_pipeline_task

        run_football_pipeline_task.call("admin_backfill", [2024])
        mock_cmd.assert_called_once_with("run_football_pipeline", source="admin_backfill", seasons=[2024])

    @override_settings(TASK_WORKER=False)
    @patch("data.pipeline_service.subprocess.Popen")
    def test_subprocess_gets_season_args(self, mock_popen: unittest.mock.Mock) -> None:
        from data.pipeline_service import enqueue_pipeline_refresh

        enqueue_pipeline_refresh(source="test", seasons=[2024, 2025])
        args = mock_popen.call_args.args[0]
        self.assertEqual(args[-4:], ["--season", "2024", "--season", "2025"])

    def test_status_total_pairs_counts_only_the_current_season(self) -> None:
        from data.pipeline_status import get_pipeline_status

        self.assertEqual(get_pipeline_status()["total_pairs"], 1)

    def test_status_total_pairs_reads_the_running_batch_size(self) -> None:
        from data.pipeline_status import get_pipeline_status

        with _pipeline_running(total_pairs=3):
            self.assertEqual(get_pipeline_status()["total_pairs"], 3)

    def test_status_total_pairs_ignores_a_lock_file_left_by_a_dead_run(self) -> None:
        from data.pipeline_status import get_pipeline_status

        _leave_lock_file_behind()
        self.assertEqual(get_pipeline_status()["total_pairs"], 1)

    def test_running_pipeline_publishes_its_batch_size(self) -> None:
        from data.pipeline_status import get_pipeline_status

        seen: list[int | None] = []
        with patch(
            "football.stages.run_or_raise",
            side_effect=lambda league, season, **_kw: seen.append(get_pipeline_status()["total_pairs"]),
        ):
            call_command("run_football_pipeline", all_seasons=True, stdout=StringIO())
        self.assertEqual(seen, [3, 3, 3])


class SeasonAdminActionTests(TestCase):
    def setUp(self) -> None:
        from django.contrib.auth import get_user_model

        self.admin = get_user_model().objects.create_superuser("admin", "a@b.com", "pass")
        self.client.force_login(self.admin)
        Season.objects.all().delete()
        self.a = Season.objects.create(api_year=2024, display="2024/25")
        self.b = Season.objects.create(api_year=2025, display="2025/26", is_current=True)
        self.url = reverse("admin:data_season_changelist")

    def test_make_current(self) -> None:
        self.client.post(self.url, {"action": "make_current", "_selected_action": [self.a.pk]})
        self.assertEqual(Season.objects.current(), self.a)
        self.b.refresh_from_db()
        self.assertFalse(self.b.is_current)

    @patch("data.admin.enqueue_pipeline_refresh", return_value={"status": "started"})
    def test_backfill_enqueues_the_selected_seasons(self, mock_enqueue: unittest.mock.Mock) -> None:
        self.client.post(self.url, {"action": "refresh_seasons", "_selected_action": [self.a.pk, self.b.pk]})
        mock_enqueue.assert_called_once_with(source="admin_backfill", seasons=[2024, 2025])


class PipelineTimeFilterTests(unittest.TestCase):
    def test_relative_time(self) -> None:
        from datetime import datetime, timedelta

        from data.templatetags.pipeline_time import relative_time

        now = datetime(2026, 12, 16, 12, 0, tzinfo=UTC)
        self.assertEqual(relative_time(now - timedelta(seconds=20), now), "just now")
        self.assertEqual(relative_time(now - timedelta(minutes=5), now), "5m ago")
        self.assertEqual(relative_time(now - timedelta(hours=3), now), "3h ago")
        self.assertEqual(relative_time(now - timedelta(days=2), now), "2d ago")
        self.assertEqual(relative_time(now - timedelta(days=30), now), "16 Nov")
        self.assertEqual(relative_time(now - timedelta(days=400), now), "11 Nov 2025")

    def test_when_renders_time_element_and_passes_junk_through(self) -> None:
        from data.templatetags.pipeline_time import when

        html = when("2026-12-14T16:39:08.660720+00:00")
        self.assertIn('datetime="2026-12-14T16:39:08.660720+00:00"', html)
        self.assertIn('title="Mon 14 Dec 2026, 17:39"', html)
        self.assertEqual(when("not a date"), "not a date")

    def test_duration_and_season_label(self) -> None:
        from data.templatetags.pipeline_time import duration, season_label

        run = {"started_at": "2026-12-14T16:39:08+00:00", "finished_at": "2026-12-14T16:39:08.300000+00:00"}
        self.assertEqual(duration(run), "0.3s")
        self.assertEqual(duration({**run, "finished_at": "2026-12-14T16:42:08+00:00"}), "3m")
        self.assertEqual(duration({**run, "finished_at": None}), "")
        self.assertEqual(season_label(2017), "2017/18")


class PlayoffRoundTests(TestCase):
    """Playoff rounds are tagged on load and left out of the season view."""

    def setUp(self) -> None:
        from django.core.cache import cache

        cache.clear()
        League.objects.update_or_create(id=39, defaults={"name": "Premier League", "order": 0})

    def test_round_stage(self) -> None:
        from football.rounds import round_stage

        self.assertEqual(round_stage("Regular Season - 18"), "regular")
        self.assertEqual(round_stage("regular season - 3"), "regular")
        self.assertEqual(round_stage(""), "regular")
        self.assertEqual(round_stage(None), "regular")
        self.assertEqual(round_stage("Final"), "playoff")
        self.assertEqual(round_stage("Semi-finals"), "playoff")
        self.assertEqual(round_stage("Relegation Round - 2"), "playoff")

    def test_load_fixtures_tags_the_stage(self) -> None:
        rows = [_row(1, league_round="Regular Season - 38"), _row(2, league_round="Final")]
        load_fixtures(rows, league_id=39, season=2025)
        stages = dict(Fixture.objects.values_list("fixture_id", "stage"))
        self.assertEqual(stages, {1: "regular", 2: "playoff"})

    def test_load_fixtures_stores_halftime_and_referee(self) -> None:
        rows: list[dict[str, Any]] = [
            _row(1, halftime_home=2, halftime_away=0, referee="Thomas Bramall, England"),
            _row(2, halftime_home=float("nan"), halftime_away=None, referee=None),
        ]
        load_fixtures(rows, league_id=39, season=2025)
        stored = {f.fixture_id: (f.halftime_home, f.halftime_away, f.referee) for f in Fixture.objects.all()}
        self.assertEqual(stored, {1: (2, 0, "Thomas Bramall, England"), 2: (None, None, "")})

    def test_season_payload_leaves_out_playoff_fixtures(self) -> None:
        from data.season import season_payload, standings

        _fixture(1, 1, 1, 2, 2, 0)
        _fixture(2, 1, 3, 4, 1, 1)
        final = _fixture(3, 2, 1, 3, 0, 1, days=30)
        Fixture.objects.filter(pk=final.pk).update(league_round="Final", stage="playoff")

        payload = season_payload(39, 2025)
        self.assertEqual([m["id"] for m in payload["matches"]], [1, 2])
        self.assertEqual(payload["total_rounds"], 1)
        table = {row.team: row.points for row in standings(payload)}
        self.assertEqual(table["Chelsea"], 1)  # the final's win doesn't count

    def test_competition_without_a_regular_season_keeps_everything(self) -> None:
        from data.season import season_payload

        _fixture(1, 1, 1, 2, 2, 0)
        Fixture.objects.update(league_round="Final", stage="playoff")
        self.assertEqual(len(season_payload(39, 2025)["matches"]), 1)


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


class ViewMigrationTests(TransactionTestCase):
    def test_views_exist_with_expected_columns(self) -> None:
        self.assertEqual(_view_columns("data_fixture_result"), FIXTURE_RESULT_COLUMNS)
        self.assertEqual(_view_columns("data_team_game"), TEAM_GAME_COLUMNS)

    def test_team_game_view_gives_two_rows_per_finished_fixture(self) -> None:
        from datetime import datetime

        from django.db import connection

        for fixture_id, status, goals in ((1, "FT", (2, 1)), (2, "NS", (None, None))):
            Fixture.objects.create(
                fixture_id=fixture_id,
                date=datetime(2025, 8, 16, 15, tzinfo=UTC),
                status_short=status,
                league_id=39,
                league_season=2025,
                home_team_id=1,
                home_team_name="Home FC",
                away_team_id=2,
                away_team_name="Away FC",
                goals_home=goals[0],
                goals_away=goals[1],
            )
        with connection.cursor() as cursor:
            cursor.execute("SELECT venue, pts, result_letter FROM data_team_game ORDER BY venue DESC")
            rows = cursor.fetchall()
        self.assertEqual(rows, [("Home", 3, "W"), ("Away", 0, "L")])

    def test_views_survive_migrating_back_and_forth(self) -> None:
        try:
            call_command("migrate", "data", "0005", verbosity=0)
            call_command("migrate", "data", verbosity=0)
        finally:
            call_command("migrate", verbosity=0)
        self.assertEqual(_view_columns("data_fixture_result"), FIXTURE_RESULT_COLUMNS)
        self.assertEqual(_view_columns("data_team_game"), TEAM_GAME_COLUMNS)


class ImportLegacyRawCommandTests(TestCase):
    def _run(self, report):
        out = StringIO()
        with (
            patch("football.object_store.get_s3_client", return_value=object()),
            patch("football.object_store.football_bucket", return_value="football"),
            patch("data.management.commands.import_legacy_raw.import_legacy_raw", return_value=report),
        ):
            call_command("import_legacy_raw", stdout=out)
        return out.getvalue()

    def test_prints_lists(self):
        from football.legacy_import import ImportReport

        text = self._run(ImportReport(imported=["p1"], skipped=[(1, 2024)], processed_only=[(78, 2023)]))
        self.assertIn("Imported 1, skipped 1 (already imported), 1 with only processed Parquet, 0 errors", text)
        self.assertIn("league=78: 2023", text)

    def test_errors_exit_non_zero(self):
        from football.legacy_import import ImportReport

        with self.assertRaises(CommandError):
            self._run(ImportReport(errors=[(1, 2024, "bad")]))


@patch("football.object_store.get_s3_client")
class PruneRawCommandTests(SimpleTestCase):
    @patch("football.retention.prune_raw", return_value=["league=39/season=2025/pulled_at=20250101T000000Z"])
    def test_dry_run_passes_the_flag_and_prints_would_delete(self, mock_prune: unittest.mock.Mock, _client) -> None:
        out = StringIO()
        call_command("prune_raw", "--dry-run", verbosity=2, stdout=out)
        self.assertTrue(mock_prune.call_args.kwargs["dry_run"])
        self.assertIn("would delete league=39/season=2025/pulled_at=20250101T000000Z", out.getvalue())
        self.assertIn("would delete 1 pull(s)", out.getvalue())

    @patch("football.retention.prune_raw", return_value=["a"])
    def test_real_run_prints_deleted(self, mock_prune: unittest.mock.Mock, _client) -> None:
        out = StringIO()
        call_command("prune_raw", verbosity=2, stdout=out)
        self.assertFalse(mock_prune.call_args.kwargs["dry_run"])
        self.assertIn("deleted a", out.getvalue())

    @patch("football.retention.prune_raw")
    def test_refuses_while_another_run_holds_the_lock(self, mock_prune: unittest.mock.Mock, _client) -> None:
        with _pipeline_running(), self.assertRaises(CommandError):
            call_command("prune_raw", stdout=StringIO())
        mock_prune.assert_not_called()


class CommandSummaryOutputTests(TestCase):
    """Commands over every league-season print problems and a summary; `-v 2` prints every line."""

    def setUp(self) -> None:
        for lid in (39, 40):
            League.objects.get_or_create(id=lid, defaults={"name": f"L{lid}", "order": 0})
        for year in (2024, 2025):
            Season.objects.get_or_create(api_year=year, defaults={"display": str(year), "order": 0})
        patcher = patch("football.object_store.get_s3_client")
        patcher.start()
        self.addCleanup(patcher.stop)
        prune = patch("football.retention.prune_raw", return_value=[])
        prune.start()
        self.addCleanup(prune.stop)
        publish = patch("data.publishing.publish", return_value=_published())
        publish.start()
        self.addCleanup(publish.stop)

    def _check(self, league, season, *, source, load, run_id=None):
        # 39/2024 differs from the (empty) database; everything else is identical.
        rows = [_row(1)] if (league, season) == (39, 2024) else []
        return _stage_result(league=league, season=season, rows_under_test=rows)

    def _rebuild(self, *args, has_pull=lambda lid, say: say == 2025 or lid == 39, **kwargs) -> str:
        out = StringIO()
        with (
            patch("data.management.commands.rebuild_football_from_storage._has_passed_pull", side_effect=has_pull),
            patch("football.stages.run_league_season", side_effect=self._check),
            patch("football.stages.run_or_raise"),
        ):
            call_command("rebuild_football_from_storage", *args, stdout=out, **kwargs)
        return out.getvalue()

    def test_rebuild_check_only_prints_only_differences_and_a_summary(self) -> None:
        text = self._rebuild(check_only=True)
        self.assertIn("league=39 season=2024: ok db=0 new=1 added=1 removed=0 changed=0", text)
        self.assertNotIn("league=39 season=2025: ok", text)
        self.assertNotIn("Rebuilding from raw", text)
        self.assertIn("4 league-season(s): 2 identical, 1 differ, 0 empty, 1 skipped (no passed pull), 0 failed", text)
        self.assertIn("No passed raw pull:\n  league=40: 2024", text)
        self.assertLessEqual(len(text.strip().splitlines()), 5)

    def test_rebuild_verbose_prints_every_league_season(self) -> None:
        text = self._rebuild(check_only=True, verbosity=2)
        self.assertIn("league=39 season=2025: ok db=0 new=0 added=0 removed=0 changed=0", text)
        self.assertIn("league=40 season=2025: ok", text)

    def test_rebuild_load_prints_a_summary(self) -> None:
        text = self._rebuild()
        self.assertNotIn("loaded from raw", text)
        self.assertIn("4 league-season(s): 3 loaded, 0 empty, 1 skipped (no passed pull), 0 failed", text)

    def test_rebuild_failures_are_always_printed(self) -> None:
        def fail(league, season, **kwargs):
            if (league, season) == (40, 2025):
                return _stage_result("soda: dup: 2 rows", league=league, season=season)
            return self._check(league, season, **kwargs)

        out = StringIO()
        with (
            patch("data.management.commands.rebuild_football_from_storage._has_passed_pull", return_value=True),
            patch("football.stages.run_league_season", side_effect=fail),
            self.assertRaises(CommandError),
        ):
            call_command("rebuild_football_from_storage", check_only=True, stdout=out)
        self.assertIn("league=40 season=2025", out.getvalue())
        self.assertIn("soda: dup: 2 rows", out.getvalue())
        self.assertIn("1 failed", out.getvalue())

    def test_pipeline_check_only_prints_only_differences_and_a_summary(self) -> None:
        out = StringIO()
        with patch("football.stages.run_league_season", side_effect=self._check):
            call_command("run_football_pipeline", "--all-seasons", check_only=True, stdout=out)
        text = out.getvalue()
        self.assertNotIn("Processing league=", text)
        self.assertIn("league=39 season=2024: ok db=0 new=1", text)
        self.assertNotIn("league=40 season=2025: ok", text)
        self.assertIn("4 league-season(s): 3 identical, 1 differ, 0 empty, 0 skipped (no passed pull), 0 failed", text)

    def test_pipeline_load_prints_a_summary(self) -> None:
        out = StringIO()
        with patch("football.stages.run_or_raise"):
            call_command("run_football_pipeline", "--all-seasons", stdout=out)
        self.assertIn("4 league-season(s): 4 loaded, 0 empty, 0 skipped (no passed pull), 0 failed", out.getvalue())
        self.assertNotIn("Processing league=", out.getvalue())

    def _import(self, report, **kwargs) -> str:
        out = StringIO()
        with (
            patch("football.object_store.football_bucket", return_value="football"),
            patch("data.management.commands.import_legacy_raw.import_legacy_raw", return_value=report),
        ):
            call_command("import_legacy_raw", stdout=out, **kwargs)
        return out.getvalue()

    def test_import_prints_counts_not_every_pull(self) -> None:
        from football.legacy_import import ImportReport

        report = ImportReport(
            imported=[f"league=39/season={y}/pulled_at=20261219T060000Z" for y in range(2010, 2026)],
            skipped=[(40, 2024)],
            processed_only=[(78, 2023), (78, 2022)],
        )
        text = self._import(report)
        self.assertIn("Imported 16, skipped 1 (already imported), 2 with only processed Parquet, 0 errors", text)
        self.assertNotIn("pulled_at=", text)
        self.assertIn("Only processed Parquet, no raw file:\n  league=78: 2022, 2023", text)
        self.assertIn("pulled_at=20261219T060000Z", self._import(report, verbosity=2))

    def test_prune_prints_a_count_and_lists_only_when_verbose(self) -> None:
        ids = [f"league=39/season=2025/pulled_at=2025010{d}T000000Z" for d in range(1, 4)]
        with patch("football.retention.prune_raw", return_value=ids):
            out = StringIO()
            call_command("prune_raw", "--dry-run", stdout=out)
            self.assertEqual(out.getvalue().strip(), "would delete 3 pull(s)")
            out = StringIO()
            call_command("prune_raw", "--dry-run", verbosity=2, stdout=out)
            self.assertIn(f"would delete {ids[0]}", out.getvalue())


class _Collect(logging.Handler):
    def __init__(self) -> None:
        super().__init__(level=logging.DEBUG)
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


class CommandLogNoiseTests(TestCase):
    """Soda's per-check INFO logs and the pipeline's per-pair INFO logs stay out of a normal run."""

    def setUp(self) -> None:
        League.objects.get_or_create(id=39, defaults={"name": "PL", "order": 0})
        Season.objects.get_or_create(api_year=2025, defaults={"display": "2025", "order": 0})
        self.handler = _Collect()
        for name in ("soda", "football", "httpx"):
            logging.getLogger(name).addHandler(self.handler)
            self.addCleanup(logging.getLogger(name).removeHandler, self.handler)

    def _stage(self, league, season, **kwargs):
        logging.getLogger("soda").info("check passed")
        logging.getLogger("httpx").info("HTTP Request: GET ...")
        logging.getLogger("football.stages").info("Loaded 380 rows")
        logging.getLogger("football.stages").warning("something odd")
        return _stage_result(league=league, season=season)

    def _rebuild(self, **kwargs) -> list[str]:
        with (
            patch("data.management.commands.rebuild_football_from_storage._has_passed_pull", return_value=True),
            patch("football.stages.run_league_season", side_effect=self._stage),
        ):
            call_command("rebuild_football_from_storage", check_only=True, stdout=StringIO(), **kwargs)
        return [f"{r.levelname} {r.name}: {r.getMessage()}" for r in self.handler.records]

    def test_soda_and_httpx_info_are_never_logged(self) -> None:
        self.assertGreaterEqual(logging.getLogger("soda").getEffectiveLevel(), logging.WARNING)
        self.assertGreaterEqual(logging.getLogger("httpx").getEffectiveLevel(), logging.WARNING)

    def test_normal_run_logs_only_warnings(self) -> None:
        self.assertEqual(self._rebuild(), ["WARNING football.stages: something odd"])

    def test_verbose_run_logs_pipeline_info(self) -> None:
        self.assertIn("INFO football.stages: Loaded 380 rows", self._rebuild(verbosity=2))
        self.assertNotIn("INFO soda: check passed", self._rebuild(verbosity=2))

    def test_level_is_restored_after_the_command(self) -> None:
        before = logging.getLogger("football").level
        self._rebuild()
        self.assertEqual(logging.getLogger("football").level, before)

    def test_pipeline_command_is_quiet_too(self) -> None:
        with (
            patch("football.stages.run_league_season", side_effect=self._stage),
            patch("football.object_store.get_s3_client"),
        ):
            call_command("run_football_pipeline", check_only=True, stdout=StringIO())
        names = [f"{r.levelname} {r.name}" for r in self.handler.records]
        self.assertEqual(names, ["WARNING football.stages"])


class EmptyLeagueSeasonCommandTests(TestCase):
    """A league-season the API has no data for is counted as empty: not failed, no alert, nothing loaded."""

    def setUp(self) -> None:
        League.objects.exclude(id=357).delete()
        Season.objects.exclude(api_year__in=(2018, 2019)).delete()
        League.objects.get_or_create(id=357, defaults={"name": "L357", "order": 0})
        for year in (2018, 2019):
            Season.objects.get_or_create(api_year=year, defaults={"display": str(year), "order": 0})
        for target in ("football.object_store.get_s3_client",):
            patcher = patch(target)
            patcher.start()
            self.addCleanup(patcher.stop)
        prune = patch("football.retention.prune_raw", return_value=[])
        prune.start()
        self.addCleanup(prune.stop)
        publish = patch("data.publishing.publish", return_value=_published())
        publish.start()
        self.addCleanup(publish.stop)

    def _stage(self, league, season, **kwargs):
        if season == 2018:
            return _stage_result(league=league, season=season, empty=True)
        return _stage_result(league=league, season=season)

    def test_rebuild_check_only_counts_empty_and_succeeds(self) -> None:
        out = StringIO()
        with (
            patch("data.management.commands.rebuild_football_from_storage._has_passed_pull", return_value=True),
            patch("football.stages.run_league_season", side_effect=self._stage),
        ):
            call_command("rebuild_football_from_storage", check_only=True, stdout=out)
        text = out.getvalue()
        self.assertIn("No data from the API:\n  league=357: 2018", text)
        self.assertIn("2 league-season(s): 1 identical, 0 differ, 1 empty, 0 skipped (no passed pull), 0 failed", text)
        self.assertNotIn("failed for", text)

    @patch("football.notify.notify")
    def test_rebuild_load_counts_empty_and_sends_no_alert(self, mock_notify) -> None:
        out = StringIO()
        with (
            patch("data.management.commands.rebuild_football_from_storage._has_passed_pull", return_value=True),
            patch("football.stages.run_or_raise", side_effect=self._stage),
        ):
            call_command("rebuild_football_from_storage", stdout=out)
        self.assertIn("2 league-season(s): 1 loaded, 1 empty, 0 skipped (no passed pull), 0 failed", out.getvalue())
        mock_notify.assert_not_called()

    @patch("football.notify.notify")
    def test_pipeline_counts_empty_and_sends_no_alert(self, mock_notify) -> None:
        out = StringIO()
        with patch("football.stages.run_or_raise", side_effect=self._stage):
            call_command("run_football_pipeline", "--all-seasons", stdout=out)
        self.assertIn("2 league-season(s): 1 loaded, 1 empty, 0 skipped (no passed pull), 0 failed", out.getvalue())
        mock_notify.assert_not_called()

    def test_pipeline_check_only_counts_empty(self) -> None:
        out = StringIO()
        with patch("football.stages.run_league_season", side_effect=self._stage):
            call_command("run_football_pipeline", "--all-seasons", check_only=True, stdout=out)
        self.assertIn("1 identical, 0 differ, 1 empty", out.getvalue())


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
        import json

        from football.testing import build_marts

        page = json.loads(
            (Path(__file__).resolve().parents[2] / "tests/fixtures/marts/league39_six_teams.json").read_text()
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


# --- The serving marts read back (Task 9) ----------------------------------------------

MARTS_FIXTURES = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "marts"


def _marts_page(name: str) -> dict:
    page: dict = json.loads((MARTS_FIXTURES / f"{name}.json").read_text())
    return page


def _earlier_season(page: dict, league: int, season: int, *, id_offset: int, rename: dict[int, int]) -> dict:
    """The page moved a year back into (league, season), with new fixture ids and some teams swapped for others."""
    from copy import deepcopy
    from datetime import datetime, timedelta

    moved = deepcopy(page)
    moved["parameters"] = {"league": str(league), "season": str(season)}
    for item in moved["response"]:
        item["fixture"]["id"] += id_offset
        when = datetime.fromisoformat(item["fixture"]["date"]) - timedelta(days=365)
        item["fixture"]["date"] = when.isoformat()
        item["fixture"]["timestamp"] = int(when.timestamp())
        item["league"].update(id=league, season=season)
        for side in ("home", "away"):
            team = item["teams"][side]
            if team["id"] in rename:
                team["id"] = rename[team["id"]]
                team["name"] = f"Team {team['id']}"
    return moved


def _marts_pages() -> dict[tuple[int, int], dict | list[dict]]:
    """Every hand-made league-season, plus an earlier season of league 998 (so Elo carries over the summer:
    one team leaves, several come up)."""
    pages: dict[tuple[int, int], dict | list[dict]] = {}
    for path in sorted(MARTS_FIXTURES.glob("*.json")):
        page = json.loads(path.read_text())
        pages[(int(page["parameters"]["league"]), int(page["parameters"]["season"]))] = page
    pages[(998, 2024)] = _earlier_season(_marts_page("league39_six_teams"), 998, 2024, id_offset=2000, rename={6: 60})
    return pages


def _by_date(record: dict) -> list[dict]:
    """A head-to-head's meetings, newest first, same-date meetings in one fixed order."""
    meetings = sorted(record["meetings"], key=lambda m: json.dumps(m, sort_keys=True))
    return sorted(meetings, key=lambda m: m["date"] or "", reverse=True)


def _publish_and_load_marts_fixtures(cls: Any, run_id: str) -> Path:
    """Build the marts from every hand-made league-season, publish them into the test database's serving
    schema and load the same fixtures_current rows into data_fixture, so today's builders see the same data.
    Returns the DuckDB path (in a temp directory removed after the class)."""
    import shutil

    import duckdb

    from data.publishing import serving_conninfo
    from football.fixtures_table import COLUMNS
    from football.serving import publish_marts
    from football.testing import build_marts

    tmp = Path(tempfile.mkdtemp())
    cls.addClassCleanup(shutil.rmtree, tmp, ignore_errors=True)
    db = build_marts(tmp, _marts_pages())
    result = publish_marts(db, serving_conninfo(), run_id=run_id)
    assert result.published, result.failures
    con = duckdb.connect(str(db), read_only=True)
    try:
        con.execute("SET TimeZone = 'UTC'")
        for league, season in sorted(_marts_pages()):
            select = ", ".join(f'"{c}"' for c in COLUMNS)
            found = con.execute(
                f"SELECT {select} FROM main.fixtures_current WHERE league = ? AND season = ?",  # nosec B608
                [league, season],
            ).fetchall()
            rows = [dict(zip(COLUMNS, values, strict=True)) for values in found]
            if rows:
                load_fixtures(rows, league, season)
    finally:
        con.close()
    return db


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


class ServingPayloadTests(TestCase):
    """data.serving_payload over published marts gives today's JSON, plus the precomputed facts.

    One warehouse, published once into the test database's serving schema; the same rows are loaded
    into data_fixture so today's builders run on the same data.
    """

    LEAGUE_SEASONS = sorted(_marts_pages())

    @classmethod
    def setUpTestData(cls) -> None:
        _publish_and_load_marts_fixtures(cls, "serving-payload-tests")
        Season.objects.get_or_create(api_year=2024, defaults={"display": "2024/25"})

    def setUp(self) -> None:
        from django.core.cache import cache

        cache.clear()

    def _both(self, old, new, *args):
        """Today's result and the serving one, each built with a cold cache."""
        from django.core.cache import cache

        cache.clear()
        before = old(*args)
        cache.clear()
        after = new(*args)
        return before, after

    def test_season_payload_equals_todays_on_every_key(self) -> None:
        from data import season, serving_payload

        cases = [*self.LEAGUE_SEASONS, (39, 1999), (None, None)]
        self.assertIn((357, 2010), cases)  # an empty league-season
        self.assertIn((994, 2025), cases)  # a cup: no regular season
        self.assertIn((992, 2025), cases)  # accented names in a full tie
        for league, year in cases:
            with self.subTest(league=league, season=year):
                old, new = self._both(season.season_payload, serving_payload.season_payload, league, year)
                for key, value in old.items():
                    if key == "matches":
                        self.assertEqual([{k: v for k, v in m.items() if k != "k"} for m in new[key]], value)
                    else:
                        self.assertEqual(new[key], value, key)
                self.assertEqual(
                    set(new) - set(old), {"snapshots", "table", "series", "team_stats", "records", "game_state"}
                )
                json.dumps(new)

    def test_empty_league_season_has_empty_facts(self) -> None:
        from data.serving_payload import season_payload, season_tables, teaser

        for league, year in ((357, 2010), (None, None)):
            payload = season_payload(league, year)
            self.assertEqual([payload[k] for k in ("snapshots", "table", "series", "team_stats", "records")], [[]] * 5)
            self.assertEqual(payload["game_state"], {"teams": [], "league": None})
            self.assertEqual(season_tables(league, year), {"overall": [], "home": [], "away": [], "form": [], "ht": []})
            self.assertEqual(teaser(league, year, 5), [])

    def test_each_match_has_the_matchweek_that_first_counts_it(self) -> None:
        from datetime import datetime

        from data.serving_payload import season_payload

        for league, year in self.LEAGUE_SEASONS:
            payload = season_payload(league, year)
            cutoffs = [datetime.fromisoformat(s[3]) for s in payload["snapshots"]]
            for m in payload["matches"]:
                with self.subTest(league=league, match=m["id"]):
                    if m["state"] != "played" or m["date"] is None:
                        self.assertIsNone(m["k"])
                        continue
                    when = datetime.fromisoformat(m["date"])
                    self.assertGreaterEqual(m["k"], 1)
                    self.assertLessEqual(when, cutoffs[m["k"]])
                    self.assertGreater(when, cutoffs[m["k"] - 1])

    def test_snapshots(self) -> None:
        from data.serving_payload import season_payload

        snapshots = season_payload(39, 2025)["snapshots"]
        self.assertEqual(snapshots[0], ["Start", None, 0, "1970-01-01T00:00:00.000+00:00", 0])
        self.assertEqual(snapshots[1], ["Matchweek 1", "MW1", 1, "2025-08-17T22:59:59.999+00:00", 2])
        self.assertEqual(snapshots[-1][4], 15)  # every game counted by the last matchweek
        cup = season_payload(994, 2025)["snapshots"]
        self.assertEqual([s[:3] for s in cup], [["Start", None, 0], ["Week 1", "W1", 1]])

    def test_overall_table_at_the_last_matchweek_agrees_with_python_standings(self) -> None:
        from data.season import standings
        from data.serving_payload import season_payload, season_tables

        for league, year in self.LEAGUE_SEASONS:
            payload = season_payload(league, year)
            if not payload["matches"]:
                continue
            with self.subTest(league=league, season=year):
                tables = season_tables(league, year)["overall"]
                self.assertEqual(len(tables), len(payload["snapshots"]))
                self.assertTrue(all(len(rows) == len(payload["teams"]) for rows in tables))
                self.assertEqual(payload["table"], tables[-1])
                # The race series is the overall table at every k, by team.
                for team, pos, pts, gd in payload["series"]:
                    self.assertEqual(pos[0], None)
                    for k, rows in enumerate(tables):
                        at = [row[0] for row in rows].index(team)
                        row = rows[at]
                        self.assertEqual((pos[k] if k else at + 1, pts[k], gd[k]), (at + 1, row[7], row[5] - row[6]))
                self.assertEqual([s[0] for s in payload["series"]], [t["id"] for t in payload["teams"]])
                expected = {
                    r.team_id: [r.played, r.won, r.drawn, r.lost, r.goals_for, r.goals_against, r.points]
                    for r in standings(payload)
                }
                last = tables[-1]
                self.assertEqual({row[0]: row[1:8] for row in last}, expected)
                ranked = [(-row[7], -(row[5] - row[6]), -row[5]) for row in last]
                self.assertEqual(ranked, sorted(ranked))
                for row in last:
                    form = [payload["matches"][i] for i in row[8]]
                    self.assertLessEqual(len(form), 5)
                    self.assertTrue(all(row[0] in (m["home"], m["away"]) for m in form))
                    self.assertEqual(row[8], sorted(row[8]))  # oldest first: matches are in date, fixture_id order

    def test_accented_names_tied_sort_in_locale_order_in_every_view(self) -> None:
        """Review Focus 1: Málaga and Mallorca, both 1-0 winners at matchweek 1, then 1-1 with each other."""
        from data.serving_payload import season_payload, season_tables

        payload = season_payload(992, 2025)
        names = {t["id"]: t["name"] for t in payload["teams"]}
        tables = season_tables(992, 2025)
        tied = []
        for view, by_k in tables.items():
            for k in (1, 2):
                rows = {names[row[0]]: row for row in by_k[k]}
                totals = [(row[7], row[5] - row[6], row[5]) for row in (rows["Málaga"], rows["Mallorca"])]
                if totals[0] != totals[1]:  # points, goal difference, goals
                    continue
                tied.append((view, k))
                order = [names[row[0]] for row in by_k[k]]
                self.assertLess(order.index("Málaga"), order.index("Mallorca"), (view, k))
        self.assertEqual(
            tied,
            [("overall", 1), ("overall", 2), ("home", 1), ("away", 1), ("form", 1), ("form", 2), ("ht", 1), ("ht", 2)],
        )
        self.assertEqual([names[row[0]] for row in tables["overall"][1][:2]], ["Málaga", "Mallorca"])
        self.assertEqual([names[row[0]] for row in payload["table"][:2]], ["Málaga", "Mallorca"])

    def test_team_stats_agree_with_the_matches(self) -> None:
        from data.serving_payload import TEAM_STATS_COLUMNS, season_payload

        payload = season_payload(998, 2025)
        self.assertEqual([s[0] for s in payload["team_stats"]], [t["id"] for t in payload["teams"]])
        for stats in payload["team_stats"]:
            row = dict(zip(TEAM_STATS_COLUMNS, stats, strict=True))
            games = [m for m in payload["matches"] if m["state"] == "played" and row["team"] in (m["home"], m["away"])]
            scores = [(m["hg"], m["ag"]) if m["home"] == row["team"] else (m["ag"], m["hg"]) for m in games]
            points = [3 if f > a else 1 if f == a else 0 for f, a in scores]
            with self.subTest(team=row["team"]):
                self.assertEqual(row["played"], len(games))
                self.assertAlmostEqual(row["ppg"], sum(points) / len(points))
                self.assertAlmostEqual(row["form_ppg"], sum(points[-6:]) / len(points[-6:]))
                self.assertEqual((row["gf"], row["ga"]), (sum(f for f, _ in scores), sum(a for _, a in scores)))
                self.assertEqual(row["clean_sheets"], sum(1 for _, a in scores if a == 0))
                self.assertEqual(row["last_result"], "WDL"[[3, 1, 0].index(points[-1])])
                self.assertIn(row["streak_kind"], {"won_run", "unbeaten", "lost_run", "winless", "last_result"})

    def test_records_point_at_matches_and_teams(self) -> None:
        from data.serving_payload import season_payload

        payload = season_payload(39, 2025)
        records = payload["records"]
        self.assertEqual(
            [r[0] for r in records],
            [
                "biggest_win",
                "goal_fest",
                "longest_winning_run",
                "longest_unbeaten_run",
                "form_team",
                "most_goals",
                "meanest_defence",
                "most_clean_sheets",
                "fortress",
                "best_travellers",
            ],
        )
        biggest = payload["matches"][records[0][1]]
        self.assertEqual(abs(biggest["hg"] - biggest["ag"]), records[0][3])
        self.assertIsNone(records[0][2])
        teams = {t["id"] for t in payload["teams"]}
        for record in records[2:]:
            self.assertIsNone(record[1])
            self.assertIn(record[2], teams)

    def test_game_state_has_a_row_per_team_and_a_league_row(self) -> None:
        from data.serving_payload import GAME_STATE_LEAGUE_COLUMNS, GAME_STATE_TEAM_COLUMNS, season_payload

        payload = season_payload(39, 2025)
        state = payload["game_state"]
        self.assertEqual([r[0] for r in state["teams"]], [t["id"] for t in payload["teams"]])
        self.assertTrue(all(len(r) == len(GAME_STATE_TEAM_COLUMNS) for r in state["teams"]))
        league = dict(zip(GAME_STATE_LEAGUE_COLUMNS, state["league"], strict=True))
        with_ht = [m for m in payload["matches"] if m["hth"] is not None]
        self.assertEqual(league["games"], len(with_ht))
        self.assertEqual(league["first_half_goals"], sum(m["hth"] + m["hta"] for m in with_ht))

    def test_season_tables_give_every_view_in_the_same_layout(self) -> None:
        from data.serving_payload import season_payload, season_tables

        payload = season_payload(39, 2025)
        views = season_tables(39, 2025)
        self.assertEqual(list(views), ["overall", "home", "away", "form", "ht"])
        played = [m for m in payload["matches"] if m["state"] == "played"]
        for view, rows_by_k in views.items():
            with self.subTest(view=view):
                self.assertEqual(len(rows_by_k), len(payload["snapshots"]))
                self.assertTrue(all(len(rows) == len(payload["teams"]) for rows in rows_by_k))
        home = {row[0]: row[1] for row in views["home"][-1]}
        self.assertEqual(home, {t["id"]: sum(1 for m in played if m["home"] == t["id"]) for t in payload["teams"]})
        self.assertTrue(all(row[1] <= 6 for row in views["form"][-1]))

    def test_head_to_head_equals_todays_for_every_pair(self) -> None:
        from itertools import permutations

        from data import season, serving_payload

        ids = sorted(set(Fixture.objects.values_list("home_team_id", flat=True)) - {None})
        self.assertGreater(len(ids), 10)
        for a, b in permutations(ids, 2):
            with self.subTest(a=a, b=b):
                old, new = self._both(season.head_to_head, serving_payload.head_to_head, a, b)
                # Today's order of meetings on the same kick-off is whatever Postgres returns; the serving
                # one breaks the tie by fixture id. Compare with ties put in one order.
                self.assertEqual(new | {"meetings": _by_date(new)}, old | {"meetings": _by_date(old)})
                dates = [m["date"] for m in new["meetings"]]
                self.assertEqual(dates, sorted(dates, reverse=True))
        self.assertEqual(serving_payload.head_to_head(1, 2)["played"], season.head_to_head(1, 2)["played"])

    def test_head_to_head_is_cached_and_flipped(self) -> None:
        from data.serving_payload import head_to_head

        first = head_to_head(1, 2)
        with self.assertNumQueries(0):
            flipped = head_to_head(2, 1)
        self.assertEqual((flipped["a_wins"], flipped["b_wins"]), (first["b_wins"], first["a_wins"]))

    def test_elo_history_equals_todays_for_every_league(self) -> None:
        from data import elo, serving_payload

        leagues = sorted({league for league, _ in self.LEAGUE_SEASONS} | {12345})
        for league in leagues:
            with self.subTest(league=league):
                old, new = self._both(elo.elo_history, serving_payload.elo_history, league)
                self.assertEqual(new, old)
                self.assertEqual(list(new["teams"]), list(old["teams"]))
        self.assertEqual([s["year"] for s in serving_payload.elo_history(998)["seasons"]], [2024, 2025])

    def test_teaser_is_the_top_of_the_overall_table(self) -> None:
        from data import season, serving_payload

        fields = (
            *("team_id", "team", "crest", "played", "won", "drawn", "lost", "goals_for", "goals_against"),
            *("points", "goal_difference", "form"),
        )
        for league, year in self.LEAGUE_SEASONS:
            with self.subTest(league=league, season=year):
                old = [
                    {f: getattr(r, f) for f in fields} for r in season.standings(season.season_payload(league, year))
                ]
                new = [{f: r[f] for f in fields} for r in serving_payload.teaser(league, year, 4)]
                if league in (991, 992):
                    # A known disagreement (spec): in a full tie today's teaser sorts names in binary order,
                    # the page (and now the teaser) in locale order.
                    self.assertEqual([r["team"] for r in old[:2]], ["Mallorca", "Málaga"])
                    self.assertEqual([r["team"] for r in new[:2]], ["Málaga", "Mallorca"])
                    old[:2] = old[1::-1]
                self.assertEqual(new, old[:4])

    def test_payloads_are_cached_apart_from_todays(self) -> None:
        from data import season, serving_payload

        season.season_payload(39, 2025)
        new = serving_payload.season_payload(39, 2025)
        self.assertIn("table", new)
        serving_payload.season_tables(39, 2025)
        with self.assertNumQueries(0):
            self.assertEqual(serving_payload.season_payload(39, 2025), new)
            serving_payload.season_tables(39, 2025)
        self.assertNotIn("table", season.season_payload(39, 2025))


# --- The marts parity check (Task 10) --------------------------------------------------

GOLDEN = MARTS_FIXTURES / "golden"
UPDATE_GOLDEN_ENV = "UPDATE_MARTS_GOLDEN"
PARITY_SUMMARY = (
    r"^(\d+) league-season\(s\): (\d+) identical, (\d+) differ, (\d+) inputs differ, (\d+) empty; "
    r"Elo: .+; h2h: .+; payload: largest [\d.]+× today \(gzip, seasons ≥100 games\)$"
)


class MartsParityTests(TestCase):
    """manage.py check_marts_parity over the hand-made league-seasons: today's code against the marts."""

    LEAGUE_SEASONS = sorted(_marts_pages())

    @classmethod
    def setUpTestData(cls) -> None:
        cls.db = _publish_and_load_marts_fixtures(cls, "marts-parity-tests")
        # Admin's grid is League × Season: {39, 357} × {2010, 2025}. (357, 2010) is the empty pull's
        # league-season; (39, 2010) and (357, 2025) have no fixtures either. All three count as empty.
        League.objects.get_or_create(id=357, defaults={"name": "Empty League", "order": 9})
        Season.objects.get_or_create(api_year=2010, defaults={"display": "2010/11"})

    def setUp(self) -> None:
        from django.core.cache import cache

        cache.clear()
        env = patch.dict(os.environ, {"FOOTBALL_DUCKDB_PATH": str(self.db)})
        env.start()
        self.addCleanup(env.stop)

    def _run(self, *args: str, **options: Any) -> tuple[str, CommandError | None]:
        out = StringIO()
        try:
            call_command("check_marts_parity", *args, stdout=out, **options)
        except CommandError as exc:
            return out.getvalue(), exc
        return out.getvalue(), None

    def _summary(self, output: str) -> list[str]:
        import re

        return [line for line in output.splitlines() if re.match(PARITY_SUMMARY, line)]

    def test_clean_on_the_fixtures(self) -> None:
        output, error = self._run()
        self.assertIsNone(error, output)
        summary = self._summary(output)
        self.assertEqual(len(summary), 1, output)
        self.assertEqual(output.splitlines()[-1], summary[0])
        self.assertRegex(
            summary[0],
            r"^14 league-season\(s\): 11 identical, 0 differ, 0 inputs differ, 3 empty; "
            r"Elo: 11 leagues identical; h2h: [\d,]+ pairs identical; "
            r"payload: largest [\d.]+× today \(gzip, seasons ≥100 games\)$",
        )
        # Teaser differences are the spec's known disagreement (binary vs locale order in a full tie),
        # listed in their own group; nothing else is printed but the empty league-season's group.
        lines = output.splitlines()
        self.assertNotIn("league=39 season=2025", output)
        teaser = [line for line in lines if " teaser " in line]
        self.assertEqual(
            {line.strip().split(" teaser ")[0] for line in teaser}, {"league=991 season=2025", "league=992 season=2025"}
        )
        self.assertTrue(all("Mallorca" in line and "Málaga" in line for line in teaser), teaser)
        self.assertIn("  league=357: 2010, 2025", output)

    def test_verbose_prints_a_line_per_league_season(self) -> None:
        output, error = self._run(verbosity=2)
        self.assertIsNone(error, output)
        for league, year in self.LEAGUE_SEASONS:
            outcome = "empty" if league == 357 else "identical"
            self.assertRegex(output, rf"(?m)^league={league} season={year}: {outcome}")

    def test_a_changed_score_in_data_fixture_is_inputs_differ(self) -> None:
        fixture = Fixture.objects.filter(league_id=39, league_season=2025, goals_home__isnull=False).first()
        assert fixture is not None
        Fixture.objects.filter(pk=fixture.pk).update(goals_home=fixture.goals_home + 1)
        output, error = self._run()
        self.assertIsNotNone(error)
        self.assertIn("league=39 season=2025 inputs differ: ", output)
        self.assertRegex(self._summary(output)[0], r": 10 identical, 0 differ, 1 inputs differ, 3 empty;")
        self.assertNotIn("league=39 season=2025 table", output)  # not compared further

    def test_a_wrong_position_in_the_marts_is_one_difference_line(self) -> None:
        from django.db import connection

        with connection.cursor() as cursor:
            cursor.execute(
                "UPDATE serving.fct_standings_by_round SET pos = 99"
                " WHERE league = 39 AND season = 2025 AND view = 'home' AND k = 2 AND pos = 1"
            )
            self.assertEqual(cursor.rowcount, 1)
        output, error = self._run()
        self.assertIsNotNone(error)
        differences = [line for line in output.splitlines() if line.startswith("league=39 season=2025 ")]
        self.assertEqual(len(differences), 1, output)
        self.assertRegex(differences[0], r"^league=39 season=2025 table view=home k=2: pos 1 .+ vs .+$")
        self.assertRegex(self._summary(output)[0], r": 10 identical, 1 differ, 0 inputs differ, 3 empty;")

    def test_a_teaser_difference_other_than_name_order_is_a_difference(self) -> None:
        from data import serving_payload

        real = serving_payload.teaser

        def wrong_points(league, season, n):
            rows = real(league, season, n)
            if (league, season) == (39, 2025):
                rows[-1] = {**rows[-1], "points": rows[-1]["points"] + 1}
            return rows

        with patch("data.serving_payload.teaser", side_effect=wrong_points):
            output, error = self._run()
        self.assertIsNotNone(error)
        self.assertRegex(output, r"(?m)^league=39 season=2025 teaser ")
        self.assertRegex(self._summary(output)[0], r": 10 identical, 1 differ, 0 inputs differ, 3 empty;")
        self.assertNotRegex(output, r"(?m)^  league=39 season=2025 teaser")  # not in the expected group

    def test_a_wrong_elo_rating_is_a_difference(self) -> None:
        from django.db import connection

        with connection.cursor() as cursor:
            cursor.execute(
                "UPDATE serving.fct_elo_ratings SET rating = rating + 1 WHERE (league, team_key, seq) IN"
                " (SELECT league, team_key, seq FROM serving.fct_elo_ratings WHERE league = 39"
                " ORDER BY team_key, seq DESC LIMIT 1)"
            )
            self.assertEqual(cursor.rowcount, 1)
        output, error = self._run()
        self.assertIsNotNone(error)
        self.assertRegex(output, r"(?m)^league=39 elo teams\.\d+\.series\[\d+\]\[2\]: \d+ vs \d+$")
        self.assertIn("Elo: 10 leagues identical, 1 differ;", output)

    def _played_pair_with_two_kickoffs(self) -> tuple[int, int]:
        from collections import defaultdict

        dates: dict[tuple[int, int], set] = defaultdict(set)
        for home, away, when in Fixture.objects.filter(
            goals_home__isnull=False, home_team_id__isnull=False, away_team_id__isnull=False
        ).values_list("home_team_id", "away_team_id", "date"):
            dates[(min(home, away), max(home, away))].add(when)
        return next(pair for pair, found in sorted(dates.items()) if len(found) >= 2)

    def test_a_wrong_head_to_head_count_is_a_difference(self) -> None:
        from django.db import connection

        a, b = self._played_pair_with_two_kickoffs()
        with connection.cursor() as cursor:
            cursor.execute(
                "UPDATE serving.fct_head_to_head SET draws = draws + 1 WHERE team_a = %s AND team_b = %s", [a, b]
            )
            self.assertEqual(cursor.rowcount, 1)
        output, error = self._run()
        self.assertIsNotNone(error)
        self.assertIn(f"h2h {a} v {b}: draws: ", output)
        self.assertRegex(self._summary(output)[0], r"h2h: [\d,]+ pairs identical, 1 differ;")

    def test_meetings_in_another_order_across_kickoffs_are_a_difference(self) -> None:
        from data import serving_payload

        real = serving_payload.head_to_head
        pair = self._played_pair_with_two_kickoffs()

        def oldest_first(a, b):
            record = real(a, b)
            if tuple(sorted((a, b))) == pair:
                record = {**record, "meetings": record["meetings"][::-1]}
            return record

        with patch("data.serving_payload.head_to_head", side_effect=oldest_first):
            output, error = self._run()
        self.assertIsNotNone(error)
        self.assertRegex(output, rf"(?m)^h2h {pair[0]} v {pair[1]}: meetings\[0\]")

    def test_meetings_on_one_kickoff_compare_in_any_order(self) -> None:
        from data.parity import _by_kickoff

        def meeting(day: str, hg: int) -> dict:
            return {"date": day, "hg": hg}

        swapped = [meeting("2025-08-02", 1), meeting("2025-08-02", 0), meeting("2025-08-01", 3)]
        today = [meeting("2025-08-02", 0), meeting("2025-08-02", 1), meeting("2025-08-01", 3)]
        self.assertEqual(_by_kickoff({"meetings": swapped}), _by_kickoff({"meetings": today}))
        reordered = [today[2], today[0], today[1]]
        self.assertNotEqual(_by_kickoff({"meetings": reordered}), _by_kickoff({"meetings": today}))

    def test_a_real_sized_season_is_within_the_payload_budget(self) -> None:
        """Ruling R9: the 2× gzip budget holds for seasons of 100 or more page games. synthetic_380.json is a
        made-up 20-team, 380-game season (league 980) with half-time scores, venues and referees."""
        from data import parity, season, serving_payload

        new = serving_payload.season_payload(980, 2024)
        self.assertGreaterEqual(len(new["matches"]), parity.BUDGET_MIN_FIXTURES)
        ratio = parity._gzip_size(new) / parity._gzip_size(season.season_payload(980, 2024))
        self.assertLessEqual(ratio, parity.MAX_PAYLOAD_RATIO)
        output, error = self._run(verbosity=2)
        self.assertIsNone(error, output)
        self.assertIn(f"largest {ratio:.2f}× today (gzip, seasons ≥100 games)", output)

    def test_the_shell_locale_does_not_reach_node(self) -> None:
        """Node's localeCompare follows LANG/LC_ALL (sv_SE puts Zeta before Öster); the check pins en_GB."""
        import subprocess  # nosec B404

        envs: list[dict[str, str]] = []
        real_run = subprocess.run

        def spy(*args, **kwargs):
            envs.append(kwargs["env"])
            return real_run(*args, **kwargs)

        swedish = {"LANG": "sv_SE.UTF-8", "LC_ALL": "sv_SE.UTF-8", "LC_COLLATE": "sv_SE.UTF-8"}
        with patch.dict(os.environ, swedish), patch("data.parity.subprocess.run", side_effect=spy):
            output, error = self._run()
        self.assertIsNone(error, output)
        self.assertRegex(self._summary(output)[0], r": 11 identical, 0 differ, 0 inputs differ, 3 empty;")
        self.assertTrue(any("league=991 season=2025 teaser" in line for line in output.splitlines()))
        [env] = envs
        self.assertEqual((env["LC_ALL"], env["LANG"], env["TZ"]), ("en_GB.UTF-8", "en_GB.UTF-8", "Europe/London"))
        self.assertNotIn("LC_COLLATE", env)

    def test_a_node_failure_is_one_command_error_with_its_stderr(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "broken.js"
            script.write_text("process.stderr.write('compare.js: bad input\\n'); process.exit(3);\n")
            with patch("data.parity.COMPARE_JS", script):
                output, error = self._run()
        assert error is not None
        self.assertEqual(str(error), "node failed (exit 3): compare.js: bad input")
        self.assertEqual(output, "")

    def test_refuses_while_another_run_holds_the_lock(self) -> None:
        with _pipeline_running():
            output, error = self._run()
        assert error is not None
        self.assertEqual(str(error), "Another pipeline run is in progress; try again when it finishes.")
        self.assertEqual(output, "")

    def test_the_check_runs_inside_the_lock(self) -> None:
        from data import parity

        seen: list[bool] = []
        real = parity.run_parity

        def run_parity(*args, **kwargs):
            seen.append(PipelineLock().acquire())
            return real(*args, **kwargs)

        with patch("data.parity.run_parity", side_effect=run_parity):
            _, error = self._run()
        self.assertIsNone(error)
        self.assertEqual(seen, [False])

    def test_many_differences_are_capped_and_all_go_to_the_file(self) -> None:
        import re

        from django.db import connection

        from data import parity

        with connection.cursor() as cursor:  # every position wrong (node side) and one h2h count (Python side)
            cursor.execute("UPDATE serving.fct_standings_by_round SET pos = 99 - pos WHERE league = 39")
            a, b = self._played_pair_with_two_kickoffs()
            cursor.execute(
                "UPDATE serving.fct_head_to_head SET draws = draws + 1 WHERE team_a = %s AND team_b = %s", [a, b]
            )
        with patch.object(parity, "MAX_PRINTED_LINES", 2):
            output, error = self._run()
        self.assertIsNotNone(error)
        path = parity.parity_dir() / parity.DIFFERENCES_FILE
        lines = output.splitlines()
        differences = lines[: lines.index(next(line for line in lines if line.startswith("…")))]
        self.assertEqual(len(differences), 2, output)
        self.assertTrue(all(line.startswith("league=39 season=2025 ") for line in differences), differences)
        stored = json.loads(path.read_text())["differences"]
        more = [line for line in lines if line.startswith("…")]
        self.assertEqual(len(more), 1, output)
        self.assertRegex(more[0], rf"^… \d+ more \(all in {re.escape(parity.shown_path(path))}\)$")
        self.assertGreater(len(stored), parity.LINES_PER_FACT * 2)  # uncapped per fact as well
        self.assertIn(differences[0], stored)
        self.assertTrue(any(line.startswith(f"h2h {a} v {b}: draws: ") for line in stored), stored[-3:])
        self.assertTrue(any(" table view=home k=1: pos " in line for line in stored))

    def test_a_clean_check_leaves_no_files(self) -> None:
        from data import parity

        _, error = self._run()
        self.assertIsNone(error)
        self.assertEqual(list(parity.parity_dir().glob("*.json")), [])

    def test_without_node_it_stops_with_a_hint(self) -> None:
        with tempfile.TemporaryDirectory() as empty, patch.dict(os.environ, {"PATH": empty}):
            output, error = self._run()
        assert error is not None
        self.assertEqual(error.returncode, 2)
        self.assertEqual(
            str(error),
            "node not found: sudo apt install -y nodejs "
            "(remove after with: sudo apt purge -y nodejs && sudo apt autoremove -y)",
        )
        self.assertEqual(output, "")

    def test_golden_files(self) -> None:
        """The new JSON for every fixture league-season, kept for D2 (which deletes today's builders) to
        check against. Rewrite with UPDATE_MARTS_GOLDEN=1 after a deliberate change."""
        from data import serving_payload

        produced: dict[str, Any] = {}
        for league, year in self.LEAGUE_SEASONS:
            produced[f"season_{league}_{year}.json"] = {
                "season_payload": serving_payload.season_payload(league, year),
                "season_tables": serving_payload.season_tables(league, year),
            }
        for league in sorted({league for league, _ in self.LEAGUE_SEASONS}):
            produced[f"elo_{league}.json"] = serving_payload.elo_history(league)
        ids = sorted(set(Fixture.objects.values_list("home_team_id", flat=True)) - {None})
        produced["h2h.json"] = {f"{a}-{b}": serving_payload.head_to_head(a, b) for a in ids for b in ids if a < b}
        produced = json.loads(json.dumps(produced))
        if os.environ.get(UPDATE_GOLDEN_ENV):
            GOLDEN.mkdir(exist_ok=True)
            for name, value in produced.items():
                # Compact, one file per fact: large, machine-written, and kept out of prettier.
                (GOLDEN / name).write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n")
        self.assertEqual(sorted(p.name for p in GOLDEN.glob("*.json")), sorted(produced))
        for name, value in produced.items():
            with self.subTest(name=name):
                self.assertEqual(value, json.loads((GOLDEN / name).read_text()))
