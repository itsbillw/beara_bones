"""Tests for data app: views, the serving reads, admin, commands and dashboard logic."""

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
from typing import Any, cast
from unittest.mock import patch

from django.core.management import BaseCommand, CommandError, call_command
from django.test import SimpleTestCase, TestCase, TransactionTestCase, override_settings
from django.urls import reverse

from data import publishing
from data.fixture_diff import FixtureDiff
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
    """A fixtures-table row (every column, as read_under_test gives them) that passes the quality checks."""
    from datetime import datetime

    from football.fixtures_table import COLUMNS

    when = datetime(2025, 8, 16, 15, tzinfo=UTC)
    row: dict[str, Any] = dict.fromkeys(COLUMNS)
    row.update(
        fixture_id=fixture_id,
        date=when,
        timestamp=int(when.timestamp()),
        league_id=39,
        league_season=2025,
        league_round="Regular Season - 1",
        home_team_name="Arsenal",
        away_team_name="Chelsea",
    )
    row.update(overrides)
    return row


def _publish(cls: Any, pages: dict[tuple[int, int], dict | list[dict]], *, run_id: str) -> Path:
    """Build the marts from `pages` and publish them into the test database's serving schema, where they
    stay until the next publish (the serving tables are the pipeline's, outside the test transaction).
    Returns the DuckDB path, in a temp directory removed after the class."""
    import shutil

    from data.publishing import serving_conninfo
    from football.testing import publish_pages

    tmp = Path(tempfile.mkdtemp())
    cls.addClassCleanup(shutil.rmtree, tmp, ignore_errors=True)
    return publish_pages(tmp, pages, serving_conninfo(), run_id=run_id)


def _unpublish() -> None:
    """Drop the serving schema: the test database as before any publish."""
    from data.publishing import serving_conninfo
    from football.testing import drop_serving

    drop_serving(serving_conninfo())


def _page(league: int, season: int, rows: list[dict]) -> dict:
    from football.testing import api_page

    return api_page(league, season, rows)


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


# The real publish, kept before the command tests' setUp replaces it, for the tests about what it does.
_REAL_PUBLISH = publishing.publish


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
        self.assertLess(html.index("data/js/football_models.js"), html.index("data/js/season.js"))
        self.assertNotIn("season_facts.js", html)  # the facts come precomputed in the payload
        self.assertIn(f'data-tables-url="{reverse("data:season_tables_api")}"', html)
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


class RunFootballPipelineCommandTests(TestCase):
    """Management command run_football_pipeline."""

    @classmethod
    def setUpTestData(cls) -> None:
        _unpublish()  # the check-only diffs below compare with an empty site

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
    def test_runs_of_one_invocation_share_a_batch_id(self, _stage) -> None:
        League.objects.create(id=140, name="La Liga", order=1)
        call_command("run_football_pipeline", stdout=StringIO())
        first = set(PipelineRun.objects.values_list("batch_id", flat=True))
        self.assertEqual(len(first), 1)
        self.assertIsNotNone(next(iter(first)))
        self.assertEqual(PipelineRun.objects.count(), 2)
        call_command("run_football_pipeline", stdout=StringIO())
        self.assertEqual(len(set(PipelineRun.objects.values_list("batch_id", flat=True))), 2)

    @patch("football.stages.run_or_raise")
    def test_publish_uses_the_batch_id(self, _stage) -> None:
        call_command("run_football_pipeline", stdout=StringIO())
        self.publish.assert_called_once_with(str(PipelineRun.objects.get().batch_id))

    @patch("football.stages.run_or_raise")
    def test_runs_record_rows_from_the_stage(self, mock_stage) -> None:
        from dataclasses import replace

        mock_stage.return_value = replace(_stage_result(), rows=380, pull_id="p1")
        call_command("run_football_pipeline", stdout=StringIO())
        run = PipelineRun.objects.get()
        self.assertEqual((run.rows, run.pull_id), (380, "p1"))

    @patch("football.stages.run_or_raise")
    def test_lock_info_carries_the_batch_id(self, mock_stage) -> None:
        from football.locking import lock_info

        seen: list[str] = []

        def stage(*args, **kwargs):
            seen.append((lock_info() or {}).get("batch_id"))
            return _stage_result()

        mock_stage.side_effect = stage
        call_command("run_football_pipeline", stdout=StringIO())
        self.assertEqual(seen, [str(PipelineRun.objects.get().batch_id)])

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
    def test_each_league_season_goes_through_the_stage_function(
        self,
        mock_stage: unittest.mock.Mock,
    ) -> None:
        call_command("run_football_pipeline", stdout=StringIO())
        run = PipelineRun.objects.get()
        mock_stage.assert_called_once_with(39, 2025, source=Source.API, run_id=str(run.pk))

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
        self.assertIs(mock_check.call_args.kwargs["check_only"], True)
        self.assertIn("soda: no_rows: 0 fixtures", out.getvalue())

    @patch("football.stages.run_league_season")
    def test_check_only_reports_ok(self, mock_check: unittest.mock.Mock) -> None:
        mock_check.return_value = _stage_result()
        out = StringIO()
        call_command("run_football_pipeline", check_only=True, verbosity=2, stdout=out)
        self.assertIn("league=39 season=2025: ok db=0 new=0 added=0 removed=0 changed=0", out.getvalue())
        self.assertFalse(PipelineRun.objects.exists())

    @patch("football.stages.run_or_raise")
    def test_from_storage_uses_raw_source(self, mock_stage: unittest.mock.Mock) -> None:
        call_command("run_football_pipeline", from_storage=True, stdout=StringIO())
        self.assertEqual(mock_stage.call_args.kwargs["source"], Source.RAW)

    @patch("football.stages.run_or_raise")
    def test_source_label_recorded(self, _mock_stage: unittest.mock.Mock) -> None:
        call_command("run_football_pipeline", source="web", stdout=StringIO())
        self.assertEqual(PipelineRun.objects.get().source, "web")

    @patch("data.cache_utils.invalidate_football_dashboard_cache")
    @patch("data.publishing.publish_marts", return_value=_published())
    @patch("football.stages.run_or_raise")
    def test_cache_invalidated_once_by_the_publish(
        self,
        _mock_stage: unittest.mock.Mock,
        _mock_publish: unittest.mock.Mock,
        mock_invalidate: unittest.mock.Mock,
    ) -> None:
        """The site reads the serving marts, so only a good publish changes what it shows."""
        self.publish.side_effect = _REAL_PUBLISH  # setUp mocks publish; only publish_marts is stubbed here
        call_command("run_football_pipeline", stdout=StringIO())
        mock_invalidate.assert_called_once()

    @patch("data.cache_utils.invalidate_football_dashboard_cache")
    @patch("data.publishing.publish_marts", side_effect=RuntimeError("Postgres down"))
    @patch("football.stages.run_or_raise")
    def test_cache_kept_when_the_publish_fails(
        self,
        _mock_stage: unittest.mock.Mock,
        _mock_publish: unittest.mock.Mock,
        mock_invalidate: unittest.mock.Mock,
    ) -> None:
        self.publish.side_effect = _REAL_PUBLISH  # setUp mocks publish; only publish_marts is stubbed here
        with self.assertRaises(CommandError):
            call_command("run_football_pipeline", stdout=StringIO())
        mock_invalidate.assert_not_called()


class ScheduledRunTests(TestCase):
    """run_football_pipeline --scheduled: the nightly timer's run pings Uptime Kuma and checks freshness."""

    def setUp(self) -> None:
        from football.gates import Freshness

        League.objects.get_or_create(id=39, defaults={"name": "Premier League", "order": 0})
        Season.objects.get_or_create(api_year=2025, defaults={"display": "2025/26", "order": 0})
        patchers = {
            "client": patch("football.object_store.get_s3_client"),
            "prune": patch("football.retention.prune_raw", return_value=[]),
            "publish": patch("data.publishing.publish", return_value=_published()),
            "push": patch("football.heartbeat.push"),
            "freshness": patch(
                "football.gates.run_freshness", return_value=Freshness("pass", "newest passed pull 2h old")
            ),
            "notify": patch("football.notify.notify"),
            "stage": patch("football.stages.run_or_raise"),
        }
        for name, patcher in patchers.items():
            setattr(self, name, patcher.start())
            self.addCleanup(patcher.stop)

    def _run(self, *args: str) -> str:
        out = StringIO()
        call_command("run_football_pipeline", "--scheduled", *args, stdout=out)
        return out.getvalue()

    def _pushed(self) -> tuple[str, str]:
        self.push.assert_called_once()
        status, msg = self.push.call_args.args
        return status, msg

    def test_scheduled_success_pushes_up_with_the_summary(self) -> None:
        out = self._run()
        status, msg = self._pushed()
        self.assertEqual(status, "up")
        self.assertIn("freshness ok (newest passed pull 2h old)", msg)
        self.assertIn("freshness ok", out)
        self.notify.assert_not_called()

    def test_unscheduled_run_never_pushes_or_checks_freshness(self) -> None:
        call_command("run_football_pipeline", stdout=StringIO())
        self.push.assert_not_called()
        self.freshness.assert_not_called()

    def test_scheduled_with_check_only_is_refused(self) -> None:
        with self.assertRaises(CommandError):
            self._run("--check-only")
        self.push.assert_not_called()

    def test_scheduled_failed_pair_pushes_down(self) -> None:
        self.stage.side_effect = _gates_failed("soda: no_rows: 0 fixtures")
        with self.assertRaises(CommandError):
            self._run()
        status, msg = self._pushed()
        self.assertEqual(status, "down")
        self.assertIn("1 league-season(s) failed", msg)

    def test_scheduled_failed_publish_pushes_down(self) -> None:
        self.publish.return_value = _published(failures=["dbt: fct_matches: boom"])
        with self.assertRaises(CommandError):
            self._run()
        self.assertEqual(self._pushed()[0], "down")

    def test_scheduled_run_refused_by_the_lock_pushes_down(self) -> None:
        with _pipeline_running(), self.assertRaises(CommandError):
            self._run()
        status, msg = self._pushed()
        self.assertEqual(status, "down")
        self.assertIn("Another pipeline run", msg)

    def test_scheduled_unexpected_error_pushes_down_and_reraises(self) -> None:
        with (
            patch(
                "data.management.commands.run_football_pipeline.fail_interrupted_runs",
                side_effect=RuntimeError("Postgres down"),
            ),
            self.assertRaisesMessage(RuntimeError, "Postgres down"),
        ):
            self._run()
        status, msg = self._pushed()
        self.assertEqual(status, "down")
        self.assertIn("Postgres down", msg)

    def test_stale_freshness_alerts_once_and_still_pushes_up(self) -> None:
        from football.gates import Freshness

        self.freshness.return_value = Freshness("warn", "newest passed pull 40h old")
        out = self._run()
        self.notify.assert_called_once()
        self.assertIn("freshness warn: newest passed pull 40h old", self.notify.call_args.args[0])
        self.assertIn("freshness warn", out)
        self.assertEqual(self._pushed()[0], "up")

    def test_scheduled_run_with_nothing_to_refresh_pushes_down(self) -> None:
        League.objects.all().delete()
        with self.assertRaises(CommandError):
            self._run()
        self.assertEqual(self._pushed()[0], "down")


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
    """data.fixture_diff.diff_against_db compares a pull's rows with serving.fct_matches."""

    @classmethod
    def setUpTestData(cls) -> None:
        _publish(
            cls,
            {(39, 2025): _page(39, 2025, [_row(1), _row(2)]), (40, 2025): _page(40, 2025, [_row(9, league_id=40)])},
            run_id="fixture-diff-tests",
        )
        League.objects.get_or_create(id=39, defaults={"name": "Premier League", "order": 0})
        Season.objects.get_or_create(api_year=2025, defaults={"display": "2025/26", "order": 0})

    def _diff(self, rows: list) -> str:
        from data.fixture_diff import diff_against_db

        return str(diff_against_db(rows, 39, 2025))

    def test_identical_rows_change_nothing(self) -> None:
        self.assertEqual(self._diff([_row(1), _row(2)]), "db=2 new=2 added=0 removed=0 changed=0")

    def test_score_change_is_changed(self) -> None:
        self.assertEqual(self._diff([_row(1), _row(2, goals_home=2)]), "db=2 new=2 added=0 removed=0 changed=1")

    def test_any_column_change_is_changed(self) -> None:
        self.assertEqual(self._diff([_row(1, referee="Someone"), _row(2)]), "db=2 new=2 added=0 removed=0 changed=1")

    def test_extra_row_is_added(self) -> None:
        self.assertEqual(self._diff([_row(1), _row(2), _row(3)]), "db=2 new=3 added=1 removed=0 changed=0")

    def test_missing_row_is_removed(self) -> None:
        self.assertEqual(self._diff([_row(1)]), "db=2 new=1 added=0 removed=1 changed=0")

    def test_other_leagues_rows_are_ignored(self) -> None:
        from data.fixture_diff import diff_against_db

        self.assertEqual(self._diff([_row(1), _row(2)]), "db=2 new=2 added=0 removed=0 changed=0")
        self.assertEqual(
            str(diff_against_db([_row(9, league_id=40)], 40, 2025)), "db=1 new=1 added=0 removed=0 changed=0"
        )

    def _command(self, name: str, rows: list) -> str:
        out = StringIO()
        with (
            patch("football.stages.run_league_season", return_value=_stage_result(rows_under_test=rows)) as check,
            patch("data.management.commands.rebuild_football_from_storage._has_passed_pull", return_value=True),
            patch("football.notify.notify") as notify,
        ):
            call_command(name, check_only=True, stdout=out)
        self.assertIs(check.call_args.kwargs["check_only"], True)
        notify.assert_not_called()
        self.assertFalse(PipelineRun.objects.exists())
        return out.getvalue()

    def test_pipeline_check_only_prints_the_diff_against_the_site(self) -> None:
        text = self._command("run_football_pipeline", [_row(1), _row(2, goals_home=3), _row(3)])
        self.assertIn("league=39 season=2025: ok db=2 new=3 added=1 removed=0 changed=1", text)

    def test_rebuild_check_only_prints_the_diff_against_the_site(self) -> None:
        text = self._command("rebuild_football_from_storage", [_row(1)])
        self.assertIn("league=39 season=2025: ok db=2 new=1 added=0 removed=1 changed=0", text)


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
        League.objects.get_or_create(
            id=39,
            defaults={"name": "Premier League", "order": 0},
        )
        Season.objects.get_or_create(
            api_year=2025,
            defaults={"display": "2025/26", "order": 0},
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

    def _run(self, execute, **kwargs) -> PipelineRun:
        from data.pipeline_runner import run_with_pipeline_run

        return run_with_pipeline_run(league_id=39, season_year=2025, source="test", execute=execute, **kwargs)

    def _failed_run(self, error: Exception) -> PipelineRun:
        def boom(run_id: int):
            raise error

        with self.assertRaises(type(error)):
            self._run(boom)
        return cast(PipelineRun, PipelineRun.objects.latest("id"))

    def test_records_the_stage_result(self) -> None:
        import uuid

        from football.stages import Source, StageResult

        batch = uuid.uuid4()
        result = StageResult(
            39, 2025, Source.API, rows=380, loaded=True, pull_id="p1", timings={"pull": 1.234, "dbt": 2.0}
        )
        run = self._run(lambda run_id: result, batch_id=batch)
        run.refresh_from_db()
        self.assertEqual(run.status, PipelineRun.Status.SUCCESS)
        self.assertEqual(run.rows, 380)
        self.assertEqual(run.pull_id, "p1")
        self.assertEqual(run.timings, {"pull": 1.23, "dbt": 2.0})
        self.assertEqual(run.failures, [])
        self.assertEqual(run.batch_id, batch)

    def test_records_gate_failures(self) -> None:
        from dataclasses import replace

        from football.stages import GatesFailed

        result = replace(
            _stage_result("soda: no_rows: 0 fixtures", "dbt: unique_fixture_id: 2 dupes"),
            pull_id="p2",
            timings={"pull": 0.5},
        )
        run = self._failed_run(GatesFailed(result))
        self.assertEqual(run.status, PipelineRun.Status.FAILED)
        self.assertEqual(run.pull_id, "p2")
        self.assertEqual(run.rows, 1)
        self.assertEqual(run.timings, {"pull": 0.5})
        self.assertEqual(
            run.failures,
            [
                {"tool": "soda", "check": "no_rows", "detail": "0 fixtures"},
                {"tool": "dbt", "check": "unique_fixture_id", "detail": "2 dupes"},
            ],
        )
        self.assertIn("no_rows", run.error_summary)

    def test_records_a_failed_current_build(self) -> None:
        from football.stages import CurrentBuildFailed

        run = self._failed_run(CurrentBuildFailed("p3", [GateFailure("dbt", "fct_fixtures", "boom")]))
        self.assertEqual(run.status, PipelineRun.Status.FAILED)
        self.assertEqual(run.pull_id, "p3")
        self.assertEqual(run.failures, [{"tool": "dbt", "check": "fct_fixtures", "detail": "boom"}])

    def test_other_errors_record_only_the_message(self) -> None:
        run = self._failed_run(RuntimeError("s3 down"))
        self.assertEqual(run.error_summary, "s3 down")
        self.assertIsNone(run.rows)
        self.assertEqual(run.pull_id, "")
        self.assertEqual(run.timings, {})
        self.assertEqual(run.failures, [])
        self.assertIsNone(run.batch_id)

    def test_empty_result_records_zero_rows(self) -> None:
        run = self._run(lambda run_id: _stage_result(empty=True))
        run.refresh_from_db()
        self.assertEqual(run.status, PipelineRun.Status.SUCCESS)
        self.assertEqual(run.rows, 0)
        self.assertEqual(run.pull_id, "")

    def test_code_from_before_the_metadata_can_still_insert_runs(self) -> None:
        """During a deploy the worker runs old code against the new schema, which must give the new columns
        database defaults: old code's INSERT names only the columns it knows."""
        from django.db import connection

        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO data_pipelinerun (league_id, season_year, source, status, error_summary, started_at)"
                " VALUES (39, 2025, 'old', 'RUNNING', '', now()) RETURNING id"
            )
            run_id = cursor.fetchone()[0]
        run = PipelineRun.objects.get(pk=run_id)
        self.assertEqual((run.pull_id, run.timings, run.failures, run.rows, run.batch_id), ("", {}, [], None, None))

    def test_partial_success_is_gone(self) -> None:
        self.assertNotIn("PARTIAL_SUCCESS", PipelineRun.Status.values)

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

    def test_the_tasks_flush_the_run_summary_to_the_worker_log(self) -> None:
        """Under systemd the worker's stdout is a pipe, so block-buffered: without a flush the run's
        summary line ("...; published 12 tables, ...") sits in the buffer instead of reaching
        journalctl -u beara-worker. It is flushed even when the command fails."""
        from data.tasks import rebuild_football_task, run_football_pipeline_task

        for task, error in ((run_football_pipeline_task, None), (rebuild_football_task, CommandError("boom"))):
            with (
                self.subTest(task=task.name),
                patch("django.core.management.call_command", side_effect=error),
                patch("sys.stdout") as stdout,
            ):
                if error is None:
                    task.call()
                else:
                    with self.assertRaises(CommandError):
                        task.call()
                stdout.flush.assert_called_once_with()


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

    def _status(self) -> dict:
        self.client.force_login(self.staff)
        return cast(dict, self.client.get(reverse("data:pipeline_status")).json())

    def _done(self, **fields) -> PipelineRun:
        from django.utils import timezone

        run = PipelineRun.objects.create(
            league_id=39,
            season_year=2025,
            source="test",
            status=PipelineRun.Status.SUCCESS,
            finished_at=timezone.now(),
            **fields,
        )
        return cast(PipelineRun, run)

    def test_runs_carry_their_metadata(self) -> None:
        import uuid

        batch = uuid.uuid4()
        self._done(batch_id=batch, pull_id="p1", rows=380, timings={"pull": 1.2})
        run = self._status()["recent_runs"][0]
        self.assertEqual(run["batch_id"], str(batch))
        self.assertEqual(run["pull_id"], "p1")
        self.assertEqual(run["rows"], 380)
        self.assertEqual(run["timings"], {"pull": 1.2})

    def test_batch_is_the_lock_batch_id(self) -> None:
        import uuid

        batch = uuid.uuid4()
        with _pipeline_running(batch_id=str(batch), total_pairs=2):
            self._done(batch_id=batch)
            self._done(batch_id=uuid.uuid4())  # started after the lock too, but another batch's
            data = self._status()
        self.assertEqual(data["completed"], 1)
        self.assertEqual(len(data["batch_items"]), 1)

    def test_batch_without_a_batch_id_in_the_lock_uses_timestamps(self) -> None:
        import uuid

        with _pipeline_running(total_pairs=2):
            self._done(batch_id=uuid.uuid4())
            self._done()
            data = self._status()
        self.assertEqual(data["completed"], 2)

    def test_panel_labels_runs_by_their_league_calendar(self) -> None:
        League.objects.create(id=357, name="League of Ireland", order=1, calendar=League.Calendar.CALENDAR)
        PipelineRun.objects.create(league_id=357, season_year=2025, source="test", status=PipelineRun.Status.SUCCESS)
        self.client.force_login(self.staff)
        html = self.client.get(reverse("data:pipeline_activity")).content.decode()
        self.assertIn("League of Ireland", html)
        self.assertNotIn("2025/26", html)
        self.assertIn(" 2025", html)
        self.assertEqual(self._status()["recent_runs"][0]["season_label"], "2025")

    def test_chip_names_the_running_season_in_its_league_calendar(self) -> None:
        League.objects.create(id=357, name="League of Ireland", order=1, calendar=League.Calendar.CALENDAR)
        with _pipeline_running():
            PipelineRun.objects.create(
                league_id=357, season_year=2025, source="test", status=PipelineRun.Status.RUNNING
            )
            data = self._status()
            self.client.force_login(self.staff)
            html = self.client.get(reverse("data:pipeline_activity")).content.decode()
        self.assertEqual(data["current"]["season_label"], "2025")
        self.assertNotIn("2025/26", html)

    def test_panel_labels_a_deleted_league_august_may(self) -> None:
        PipelineRun.objects.create(league_id=4242, season_year=2025, source="test", status=PipelineRun.Status.SUCCESS)
        self.assertEqual(self._status()["recent_runs"][0]["season_label"], "2025/26")

    def test_recent_runs_show_rows_and_step_timings(self) -> None:
        self._done(rows=380, timings={"dbt": 2.04, "pull": 1.23, "dlt": 0.4})
        self.client.force_login(self.staff)
        html = self.client.get(reverse("data:pipeline_activity")).content.decode()
        self.assertIn("380 rows", html)
        self.assertIn('title="pull 1.2s · dlt 0.4s · dbt 2.0s"', html)

    def test_old_runs_render_without_rows(self) -> None:
        self._done()
        self.client.force_login(self.staff)
        html = self.client.get(reverse("data:pipeline_activity")).content.decode()
        self.assertNotIn("rows", html)
        self.assertNotIn("None", html)
        self.assertNotIn('title=""', html)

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


class SeasonHelperTests(SimpleTestCase):
    """The pure helper the crest monogram uses."""

    def test_short_name(self) -> None:
        from data.serving_payload import short_name

        self.assertEqual(short_name("Manchester City"), "MCI")
        self.assertEqual(short_name("Arsenal"), "ARS")
        self.assertEqual(short_name("AC Milan"), "AMI")


class SeedDemoFootballTests(TransactionTestCase):
    """seed_demo_football loads demo pulls into the warehouse and publishes them (no network)."""

    def test_seeds_two_seasons(self) -> None:
        from data.management.commands.seed_demo_football import DEMO_LEAGUE_ID
        from data.serving_payload import season_payload, season_tables
        from football.seasons import current_season

        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"FOOTBALL_DUCKDB_PATH": f"{tmp}/f.duckdb"}):
            out = StringIO()
            call_command("seed_demo_football", played=10, force=True, stdout=out)
            self.assertIn("Seeded 760 fixtures for Demo League", out.getvalue())
            this = season_payload(DEMO_LEAGUE_ID, current_season())
            self.assertEqual(len(this["teams"]), 20)
            self.assertEqual(len(this["matches"]), 380)
            played = [m for m in this["matches"] if m["state"] == "played"]
            self.assertTrue(90 <= len(played) <= 100)
            last = season_payload(DEMO_LEAGUE_ID, current_season() - 1)
            self.assertTrue(all(m["state"] == "played" for m in last["matches"]))
            self.assertEqual(
                sum(row[1] for row in season_tables(DEMO_LEAGUE_ID, current_season() - 1)["overall"][-1]), 760
            )
            with override_settings(DEBUG=True):  # DEBUG alone is enough; no --force needed
                call_command("seed_demo_football", played=10, stdout=StringIO())  # idempotent: the newer pull wins
            self.assertEqual(Fixture.objects.filter(league_id=DEMO_LEAGUE_ID).count(), 760)
            self.assertIn(DEMO_LEAGUE_ID, League.objects.values_list("id", flat=True))

    def test_refuses_without_debug_or_force(self) -> None:
        """Run on the Pi by mistake, it would put a permanent demo league into the production warehouse."""
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"FOOTBALL_DUCKDB_PATH": f"{tmp}/f.duckdb"}):
            with override_settings(DEBUG=False), self.assertRaisesMessage(CommandError, "--force"):
                call_command("seed_demo_football", played=10, stdout=StringIO())
            self.assertFalse(os.path.exists(f"{tmp}/f.duckdb"))
        self.assertFalse(League.objects.filter(name="Demo League").exists())

    def test_builds_its_pages_without_test_helpers(self) -> None:
        import inspect

        from data.management.commands import seed_demo_football

        self.assertNotIn("football.testing", inspect.getsource(seed_demo_football))


class MonogramTests(TestCase):
    """A team without a crest gets a badge with its initials: today's rule, now over serving.fct_matches.

    The name is the first home_team_name for the id, else the first away_team_name, in Fixture's
    ordering (league_id, league_season, date)."""

    @classmethod
    def setUpTestData(cls) -> None:
        from datetime import datetime

        def game(fixture_id, season, home, away, day=16):
            (home_id, home_name), (away_id, away_name) = home, away
            when = datetime(season, 8, day, 15, tzinfo=UTC)
            return _row(
                fixture_id,
                date=when,
                timestamp=int(when.timestamp()),
                league_season=season,
                home_team_id=home_id,
                home_team_name=home_name,
                away_team_id=away_id,
                away_team_name=away_name,
            )

        _publish(
            cls,
            {
                (39, 2024): _page(
                    39,
                    2024,
                    [
                        game(1, 2024, (998, "Other"), (997, "Old Name")),
                        game(2, 2024, (998, "Other"), (996, "Away Old")),
                    ],
                ),
                (39, 2025): _page(
                    39,
                    2025,
                    [
                        game(3, 2025, (999, "Queens <Park>"), (998, "Other")),
                        game(4, 2025, (997, "New Name"), (998, "Other"), day=17),
                        game(5, 2025, (998, "Other"), (996, "Away New"), day=18),
                    ],
                ),
            },
            run_id="monogram-tests",
        )

    def setUp(self) -> None:
        from django.core.cache import cache, caches

        cache.clear()
        caches["crests"].clear()

    def _badge(self, team_id: int) -> str:
        with patch("data.views.get_s3_client") as mock_get_client:
            mock_get_client.return_value.get_object.side_effect = Exception("Not found")
            response = self.client.get(reverse("data:crest", kwargs={"team_id": team_id}))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/svg+xml")
        self.assertIn("max-age", response["Cache-Control"])
        body: str = response.content.decode()
        return body

    def test_crest_serve_falls_back_to_monogram(self) -> None:
        """A known team's missing crest becomes a generated SVG badge."""
        body = self._badge(999)
        self.assertIn(">QPA<", body)
        self.assertNotIn("<Park>", body)

    @patch("data.views.get_sized_crest", return_value=b"RIFF-small-webp")
    def test_crest_serve_returns_small_webp_by_default(self, mock_sized: unittest.mock.MagicMock) -> None:
        """Crests are shown at 20-36 px, so the default is the 64 px WebP copy."""
        with patch("data.views.get_s3_client"):
            response = self.client.get(reverse("data:crest", kwargs={"team_id": 999}))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/webp")
        self.assertEqual(response.content, b"RIFF-small-webp")
        self.assertEqual(mock_sized.call_args.args[2:], (999, 64))

    @patch("data.views.get_sized_crest", return_value=b"RIFF-large-webp")
    def test_crest_serve_large_size_for_spotlight(self, mock_sized: unittest.mock.MagicMock) -> None:
        with patch("data.views.get_s3_client"):
            response = self.client.get(reverse("data:crest", kwargs={"team_id": 999}), {"s": "lg"})
        self.assertEqual(response["Content-Type"], "image/webp")
        self.assertEqual(mock_sized.call_args.args[2:], (999, 160))

    @patch("data.views.get_sized_crest", side_effect=OSError("cannot identify image file"))
    def test_crest_serve_falls_back_to_original_png(self, _mock_sized: unittest.mock.MagicMock) -> None:
        """If the stored crest can't be resized, serve the original as it is."""
        fake_png = b"\x89PNG\r\n\x1a\n"
        with patch("data.views.get_s3_client") as mock_get_client:
            mock_get_client.return_value.get_object.return_value.read.return_value = fake_png
            response = self.client.get(reverse("data:crest", kwargs={"team_id": 999}))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/png")
        self.assertEqual(response.content, fake_png)

    def test_an_unknown_team_is_not_found_and_caches_nothing(self) -> None:
        """Ids not in serving.dim_team 404 without touching the store or writing a cache entry."""
        from django.core.cache import caches

        with patch("data.views.get_s3_client") as mock_get_client:
            response = self.client.get(reverse("data:crest", kwargs={"team_id": 12345}))
        self.assertEqual(response.status_code, 404)
        mock_get_client.assert_not_called()
        self.assertIsNone(caches["crests"].get("football:crest:12345:sm"))

    def test_crests_live_in_their_own_cache(self) -> None:
        """A loop over crest ids can't evict the season payloads from the default cache."""
        from django.core.cache import cache, caches

        self._badge(999)
        self.assertIsNotNone(caches["crests"].get("football:crest:999:sm"))
        self.assertIsNone(cache.get("football:crest:999:sm"))

    def test_the_first_home_name_wins_over_an_earlier_away_name(self) -> None:
        self.assertIn(">NNA<", self._badge(997))

    def test_a_team_never_at_home_takes_its_first_away_name(self) -> None:
        self.assertIn(">AOL<", self._badge(996))


class ApiCachingTests(TestCase):
    """The JSON APIs send an ETag tied to the publish, so a returning browser gets a 304."""

    @classmethod
    def setUpTestData(cls) -> None:
        League.objects.get_or_create(id=39, defaults={"name": "Premier League", "order": 0})
        _publish(cls, {(39, 2025): _page(39, 2025, [_row(1)])}, run_id="api-caching-tests")

    def setUp(self) -> None:
        from django.core.cache import cache

        cache.clear()

    def _urls(self) -> list[tuple[str, dict]]:
        return [
            (reverse("data:season_api"), {"league": 39, "season": 2025}),
            (reverse("data:season_tables_api"), {"league": 39, "season": 2025}),
            (reverse("data:h2h_api"), {"a": 1, "b": 2}),
            (reverse("data:elo_api"), {"league": 39}),
        ]

    def test_every_api_sends_an_etag_and_asks_browsers_to_revalidate(self) -> None:
        """no-cache: a browser may keep the body but must ask (a cheap 304) before reusing it, so a publish,
        a league save or a deploy shows at once, and the page's embedded payload and prefetched tables agree."""
        for url, params in self._urls():
            response = self.client.get(url, params)
            self.assertEqual(response.status_code, 200, url)
            self.assertTrue(response.get("ETag"), url)
            self.assertEqual(response["Cache-Control"], "public, no-cache", url)

    def test_a_matching_etag_gets_a_304_without_building_the_payload(self) -> None:
        url, params = self._urls()[0]
        etag = self.client.get(url, params)["ETag"]
        with patch("data.views.season_payload") as build:
            response = self.client.get(url, params, HTTP_IF_NONE_MATCH=etag)
        self.assertEqual(response.status_code, 304)
        build.assert_not_called()

    def test_the_etag_differs_by_query(self) -> None:
        url = reverse("data:elo_api")
        self.assertNotEqual(self.client.get(url, {"league": 39})["ETag"], self.client.get(url, {"league": 40})["ETag"])

    def test_saving_a_league_changes_the_etag(self) -> None:
        url, params = self._urls()[0]
        before = self.client.get(url, params)["ETag"]
        League.objects.get(id=39).save()
        self.assertNotEqual(self.client.get(url, params)["ETag"], before)

    def test_a_new_publish_changes_the_etag(self) -> None:
        url, params = self._urls()[0]
        before = self.client.get(url, params)["ETag"]
        with patch("data.http_cache.published_version", return_value=10**9):
            self.assertNotEqual(self.client.get(url, params)["ETag"], before)

    def test_a_deploy_changes_the_etag(self) -> None:
        url, params = self._urls()[0]
        before = self.client.get(url, params)["ETag"]
        with patch("data.http_cache.release_id", return_value="another-commit"):
            self.assertNotEqual(self.client.get(url, params)["ETag"], before)

    def test_bad_requests_are_not_cached(self) -> None:
        response = self.client.get(reverse("data:elo_api"))
        self.assertEqual(response.status_code, 400)
        self.assertNotIn("public", response.get("Cache-Control", ""))
        self.assertFalse(response.has_header("ETag"))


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
        self.assertEqual(self.client.get(reverse("data:elo_api"), {"league": 39}).json()["teams"], {})
        self.assertEqual(self.client.get(reverse("data:crest", kwargs={"team_id": 5})).status_code, 404)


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

    def test_calendar_current_falls_back_to_newest_when_none_flagged(self) -> None:
        self.assertEqual(Season.objects.current("calendar"), self.now)

    def test_each_calendar_has_its_own_current_season(self) -> None:
        self.last.is_current = True
        self.last.save()
        self.old.is_current_calendar = True
        self.old.save()
        self.assertEqual(Season.objects.current(), self.last)
        self.assertEqual(Season.objects.current("split"), self.last)
        self.assertEqual(Season.objects.current("calendar"), self.old)

    def test_flagging_a_calendar_season_leaves_the_august_may_flag_alone(self) -> None:
        self.last.is_current = True
        self.last.save()
        self.now.is_current_calendar = True
        self.now.save()
        self.last.is_current_calendar = True
        self.last.save()
        self.assertEqual(list(Season.objects.filter(is_current_calendar=True)), [self.last])
        self.assertEqual(list(Season.objects.filter(is_current=True)), [self.last])
        self.now.refresh_from_db()  # its calendar flag was cleared in the database
        self.now.is_current = True
        self.now.save()
        self.assertEqual(list(Season.objects.filter(is_current_calendar=True)), [self.last])

    def test_migration_starts_the_calendar_flag_on_todays_current_season(self) -> None:
        import importlib

        from django.apps import apps

        migration = importlib.import_module("data.migrations.0011_league_calendar")
        self.last.is_current = True
        self.last.save()
        migration.copy_current_to_calendar(apps, None)
        self.assertEqual(list(Season.objects.filter(is_current_calendar=True)), [self.last])

    def test_league_labels_follow_its_calendar(self) -> None:
        from data.models import season_label_for

        ireland = League.objects.create(id=357, name="League of Ireland", order=1, calendar=League.Calendar.CALENDAR)
        self.assertEqual(ireland.season_label(2026), "2026")
        self.assertEqual(League.objects.get(id=39).season_label(2026), "2026/27")
        self.assertEqual(League.objects.get(id=39).calendar, "split")
        self.assertEqual(season_label_for(357, 2026), "2026")
        self.assertEqual(season_label_for(39, 2026), "2026/27")
        self.assertEqual(season_label_for(4242, 2026), "2026/27")
        self.assertEqual(season_label_for(None, 2026), "2026/27")

    def _run(self, **options) -> list[int]:
        from io import StringIO

        from django.core.management import call_command

        seen: list[int] = []
        with patch("football.stages.run_or_raise", side_effect=lambda league, season, **_kw: seen.append(season)):
            call_command("run_football_pipeline", stdout=StringIO(), **options)
        return seen

    def _pairs(self, **options) -> list[tuple[int, int]]:
        from io import StringIO

        from django.core.management import call_command

        seen: list[tuple[int, int]] = []
        with patch(
            "football.stages.run_or_raise", side_effect=lambda league, season, **_kw: seen.append((league, season))
        ):
            call_command("run_football_pipeline", stdout=StringIO(), **options)
        return seen

    def _ireland(self) -> League:
        return cast(
            League, League.objects.create(id=357, name="League of Ireland", order=1, calendar=League.Calendar.CALENDAR)
        )

    def test_pipeline_refreshes_each_league_for_its_calendar(self) -> None:
        self._ireland()
        self.now.is_current = True
        self.now.save()
        self.last.is_current_calendar = True
        self.last.save()
        self.assertEqual(self._pairs(), [(39, 2026), (357, 2025)])

    def test_named_seasons_cover_every_league_whatever_its_calendar(self) -> None:
        self._ireland()
        self.last.is_current_calendar = True
        self.last.save()
        self.assertEqual(sorted(self._pairs(seasons=[2024])), [(39, 2024), (357, 2024)])

    def test_status_batch_size_counts_each_league_once(self) -> None:
        from data.pipeline_status import get_pipeline_status

        self._ireland()
        self.assertEqual(get_pipeline_status()["total_pairs"], 2)

    def _header(self) -> str:
        from django.contrib.auth import get_user_model

        self.client.force_login(get_user_model().objects.create_superuser("staff", "s@b.com", "pass"))
        return cast(str, self.client.get(reverse("data:data")).content.decode())

    def test_season_dropdown_follows_the_selected_league_calendar(self) -> None:
        self._ireland()
        html = self.client.get(reverse("data:data") + "?league=357").content.decode()
        self.assertIn('data-calendar="calendar"', html)
        self.assertRegex(
            html, r'<option value="2026"[^>]*data-split="2026/27"[^>]*data-calendar="2026"[^>]*>2026</option>'
        )
        html = self.client.get(reverse("data:data") + "?league=39").content.decode()
        self.assertRegex(html, r'<option value="2026"[^>]*>2026/27</option>')

    def test_header_names_the_august_may_current_season(self) -> None:
        self.now.is_current = True
        self.now.save()
        self.assertIn("· 2026/27 only", self._header())

    def test_header_names_both_current_seasons_when_a_calendar_league_differs(self) -> None:
        self._ireland()
        self.last.is_current = True
        self.last.save()
        self.now.is_current_calendar = True
        self.now.save()
        self.assertIn("· 2025/26 and 2026 only", self._header())

    def test_header_leaves_out_a_calendar_with_no_leagues(self) -> None:
        from data.models import current_seasons_label

        League.objects.exclude(id=357).delete()
        self._ireland()
        self.last.is_current = True
        self.last.save()
        self.assertEqual(current_seasons_label(), "2026")

    def test_changing_a_league_calendar_clears_cached_labels(self) -> None:
        from data.cache_utils import football_dashboard_cache_version

        before = football_dashboard_cache_version()
        league = League.objects.get(id=39)
        league.calendar = League.Calendar.CALENDAR
        league.save()
        self.assertGreater(football_dashboard_cache_version(), before)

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

    def test_make_current_for_calendar_year_leagues(self) -> None:
        response = self.client.post(
            self.url, {"action": "make_current_calendar", "_selected_action": [self.a.pk]}, follow=True
        )
        self.assertEqual(Season.objects.current("calendar"), self.a)
        self.b.refresh_from_db()
        self.assertTrue(self.b.is_current)  # the August–May current is untouched
        message = str(list(response.context["messages"])[0])
        self.assertIn("for calendar-year leagues", message)

    def test_make_current_actions_need_exactly_one_season(self) -> None:
        for action in ("make_current", "make_current_calendar"):
            response = self.client.post(
                self.url, {"action": action, "_selected_action": [self.a.pk, self.b.pk]}, follow=True
            )
            self.assertContains(response, "Select exactly one season")
        self.assertEqual(list(Season.objects.filter(is_current=True)), [self.b])
        self.assertFalse(Season.objects.filter(is_current_calendar=True).exists())

    def test_league_calendar_is_editable_in_the_list(self) -> None:
        response = self.client.get(reverse("admin:data_league_changelist"))
        self.assertContains(response, "calendar")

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

    def test_duration(self) -> None:
        from data.templatetags.pipeline_time import duration

        run = {"started_at": "2026-12-14T16:39:08+00:00", "finished_at": "2026-12-14T16:39:08.300000+00:00"}
        self.assertEqual(duration(run), "0.3s")
        self.assertEqual(duration({**run, "finished_at": "2026-12-14T16:42:08+00:00"}), "3m")
        self.assertEqual(duration({**run, "finished_at": None}), "")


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

    @classmethod
    def setUpTestData(cls) -> None:
        _unpublish()  # the check-only diffs below compare with an empty site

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

    def _check(self, league, season, *, source, check_only=False, run_id=None):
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
GOLDEN = MARTS_FIXTURES / "golden"
UPDATE_GOLDEN_ENV = "UPDATE_MARTS_GOLDEN"


def _golden(name: str) -> Any:
    return json.loads((GOLDEN / name).read_text())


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
    """data.serving_payload over published marts: today's JSON (golden files), plus the precomputed facts.

    One warehouse, published once into the test database's serving schema.
    """

    LEAGUE_SEASONS = sorted(_marts_pages())

    @classmethod
    def setUpTestData(cls) -> None:
        _publish(cls, _marts_pages(), run_id="serving-payload-tests")
        Season.objects.get_or_create(api_year=2024, defaults={"display": "2024/25"})
        League.objects.get_or_create(id=357, defaults={"name": "Empty League", "order": 9})
        Season.objects.get_or_create(api_year=2010, defaults={"display": "2010/11"})

    def setUp(self) -> None:
        from django.core.cache import cache

        cache.clear()

    def test_season_payload_has_todays_keys_plus_the_facts(self) -> None:
        from data import serving_payload

        cases = [*self.LEAGUE_SEASONS, (39, 1999), (None, None)]
        self.assertIn((357, 2010), cases)  # an empty league-season
        self.assertIn((994, 2025), cases)  # a cup: no regular season
        self.assertIn((992, 2025), cases)  # accented names in a full tie
        today = {"league", "season", "teams", "matches", "zones", "total_rounds", "h2h_url", "elo_url"}
        facts = {"snapshots", "table", "series", "team_stats", "records", "game_state"}
        for league, year in cases:
            with self.subTest(league=league, season=year):
                payload = serving_payload.season_payload(league, year)
                self.assertEqual(set(payload), today | facts)
                for m in payload["matches"]:
                    self.assertEqual(
                        set(m),
                        {
                            "id",
                            "date",
                            "round",
                            "home",
                            "away",
                            "hg",
                            "ag",
                            "hth",
                            "hta",
                            "state",
                            "status",
                            "venue",
                            "k",
                        },
                    )
                json.dumps(payload)  # JSON-safe for json_script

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

    def test_overall_table_at_the_last_matchweek_agrees_with_a_tally_of_the_matches(self) -> None:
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
                expected: dict[int, list[int]] = {t["id"]: [0] * 7 for t in payload["teams"]}
                for m in payload["matches"]:
                    if m["state"] != "played":
                        continue
                    for team, scored, conceded in ((m["home"], m["hg"], m["ag"]), (m["away"], m["ag"], m["hg"])):
                        row = expected[team]
                        row[0] += 1
                        row[1 if scored > conceded else 2 if scored == conceded else 3] += 1
                        row[4] += scored
                        row[5] += conceded
                        row[6] += 3 if scored > conceded else 1 if scored == conceded else 0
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

    def test_head_to_head_is_cached_and_flipped(self) -> None:
        from data.serving_payload import head_to_head

        first = head_to_head(1, 2)
        with self.assertNumQueries(0):
            flipped = head_to_head(2, 1)
        self.assertEqual((flipped["a_wins"], flipped["b_wins"]), (first["b_wins"], first["a_wins"]))

    def test_teaser_is_the_top_of_the_overall_table(self) -> None:
        from data import serving_payload

        for league, year in self.LEAGUE_SEASONS:
            with self.subTest(league=league, season=year):
                payload = serving_payload.season_payload(league, year)
                teams = {t["id"]: t for t in payload["teams"]}
                rows = serving_payload.teaser(league, year, 4)
                self.assertEqual([r["team_id"] for r in rows], [row[0] for row in payload["table"][:4]])
                for r, (team, p, w, d, l, gf, ga, pts, form) in zip(rows, payload["table"], strict=False):  # noqa: E741
                    self.assertEqual(
                        (r["team"], r["crest"], r["played"], r["won"], r["drawn"], r["lost"]),
                        (teams[team]["name"], teams[team]["crest"], p, w, d, l),
                    )
                    self.assertEqual((r["goals_for"], r["goals_against"], r["points"]), (gf, ga, pts))
                    self.assertEqual(r["goal_difference"], gf - ga)
                    self.assertEqual(len(r["form"]), len(form))
        # Review Focus 1: in a full tie the teaser now sorts names as the page does.
        self.assertEqual([r["team"] for r in serving_payload.teaser(992, 2025, 2)], ["Málaga", "Mallorca"])

    def test_payloads_are_cached(self) -> None:
        from data import serving_payload

        new = serving_payload.season_payload(39, 2025)
        serving_payload.season_tables(39, 2025)
        with self.assertNumQueries(0):
            self.assertEqual(serving_payload.season_payload(39, 2025), new)
            serving_payload.season_tables(39, 2025)

    def _calendar_league(self) -> int:
        """League 39, switched to a calendar-year league for this test (rolled back after it)."""
        League.objects.update_or_create(id=39, defaults={"name": "League 39", "calendar": League.Calendar.CALENDAR})
        return 39

    def test_season_label_follows_the_league_calendar(self) -> None:
        from data import serving_payload

        league = self._calendar_league()
        year = next(y for lg, y in self.LEAGUE_SEASONS if lg == league)
        self.assertEqual(serving_payload.season_payload(league, year)["season"]["label"], str(year))

    def test_season_label_of_a_league_not_in_admin_is_august_may(self) -> None:
        from data import serving_payload

        self.assertEqual(serving_payload.season_payload(4242, 2025)["season"]["label"], "2025/26")

    def test_head_to_head_meetings_are_labelled_by_their_league(self) -> None:
        from django.db.models import Q

        from data import serving_payload

        league = self._calendar_league()
        a, b = sorted(
            Fixture.objects.filter(league=league).values_list("home_team_id", "away_team_id").first() or (0, 0)
        )
        pair = Q(home_team_id=a, away_team_id=b) | Q(home_team_id=b, away_team_id=a)
        in_league = Fixture.objects.filter(pair, league=league, state="played").count()
        meetings = serving_payload.head_to_head(a, b)["meetings"]
        plain = [m for m in meetings if "/" not in m["season"]]
        self.assertGreater(in_league, 0)
        self.assertLess(in_league, len(meetings))  # the same teams also meet in August–May leagues
        self.assertEqual(len(plain), in_league)  # only league 39's meetings read "2025"

    def test_elo_seasons_are_labelled_by_the_league_calendar(self) -> None:
        from data import serving_payload

        league = self._calendar_league()
        seasons = serving_payload.elo_history(league)["seasons"]
        self.assertTrue(seasons)
        self.assertEqual([s["label"] for s in seasons], [str(s["year"]) for s in seasons])

    def test_golden_files(self) -> None:
        """Every fixture league-season's JSON equals the golden files D1 recorded from today's builders (proven
        equal by the parity check before they were deleted). Rewrite with UPDATE_MARTS_GOLDEN=1 only after a
        deliberate change."""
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
                self.assertEqual(value, _golden(name))

    # --- What the site serves -----------------------------------------------------------

    def _embedded(self, league: int, year: int) -> dict:
        """The season payload the page embeds (json_script #fd-season-data)."""
        import re
        from html import unescape

        response = self.client.get(reverse("data:data"), {"league": league, "season": year})
        self.assertEqual(response.status_code, 200)
        found = re.search(
            r'<script id="fd-season-data" type="application/json">(.*?)</script>', response.content.decode(), re.S
        )
        assert found is not None
        embedded: dict = json.loads(unescape(found.group(1)))
        return embedded

    def test_the_pages_embedded_payload_equals_the_golden_files(self) -> None:
        for league, year in self.LEAGUE_SEASONS:
            with self.subTest(league=league, season=year):
                golden = _golden(f"season_{league}_{year}.json")
                self.assertEqual(self._embedded(league, year), golden["season_payload"])
                response = self.client.get(reverse("data:season_api"), {"league": league, "season": year})
                self.assertEqual(response.json(), golden["season_payload"])

    # The payload budget (spec Global Constraint: under 2x the pre-marts payload, gzipped; ADR-0013
    # gates seasons of 100+ games). D1's parity check measured synthetic_380 (league 980, 2024) with the
    # old builder, data.season.season_payload, as 5,588 bytes gzipped (task-10 report), the ADR-0013 layout as
    # 1.80x. The embedded payload is 10,065 bytes today, pinned below (2% slack for zlib versions).
    OLD_PAYLOAD_GZIP_980_2024 = 5_588
    PAYLOAD_GZIP_980_2024 = 10_065
    MAX_PAYLOAD_RATIO = 2.0

    def test_the_embedded_payload_stays_within_the_budget(self) -> None:
        """After a deliberate payload change (UPDATE_MARTS_GOLDEN=1), re-measure and update the pin, and the
        ratio must still hold: the golden files alone would let the payload grow unseen."""
        import gzip

        embedded = self._embedded(980, 2024)
        self.assertGreaterEqual(len(embedded["matches"]), 100)
        size = len(gzip.compress(json.dumps(embedded, separators=(",", ":")).encode(), mtime=0))
        self.assertLessEqual(size / self.OLD_PAYLOAD_GZIP_980_2024, self.MAX_PAYLOAD_RATIO)
        self.assertAlmostEqual(size, self.PAYLOAD_GZIP_980_2024, delta=self.PAYLOAD_GZIP_980_2024 * 0.02)

    def test_a_season_with_no_games_played_has_a_start_table(self) -> None:
        """Every July: every fixture NS, no goals (all_upcoming.json). The page's Start table needs a k = 0
        row for every team, and season.js picks its first team from it."""
        from data import serving_payload

        payload = serving_payload.season_payload(981, 2025)
        self.assertEqual({m["state"] for m in payload["matches"]}, {"upcoming"})
        self.assertEqual([s[0] for s in payload["snapshots"]], ["Start"])
        zero = [0, 0, 0, 0, 0, 0, 0, []]
        self.assertEqual(payload["table"], [[t["id"], *zero] for t in payload["teams"]])
        tables = serving_payload.season_tables(981, 2025)
        for view, by_k in tables.items():
            with self.subTest(view=view):
                self.assertEqual(by_k, [payload["table"]])
        self.assertEqual(self._embedded(981, 2025), payload)

    def test_the_season_tables_endpoint_equals_the_golden_files(self) -> None:
        url = reverse("data:season_tables_api")
        self.assertEqual(url, "/data/api/season/tables")
        for league, year in self.LEAGUE_SEASONS:
            with self.subTest(league=league, season=year):
                response = self.client.get(url, {"league": league, "season": year})
                self.assertEqual(response.status_code, 200)
                body = response.json()
                self.assertEqual(list(body), ["overall", "home", "away", "form", "ht"])
                self.assertEqual(body, _golden(f"season_{league}_{year}.json")["season_tables"])
        # Without a season, the league's latest.
        self.assertEqual(self.client.get(url, {"league": 998}).json(), _golden("season_998_2025.json")["season_tables"])
        for bad in ({}, {"season": 2025}, {"league": "x"}):
            with self.subTest(params=bad):
                self.assertEqual(self.client.get(url, bad).status_code, 400)

    def test_the_h2h_and_elo_endpoints_equal_the_golden_files(self) -> None:
        from data.serving_payload import _flip

        for pair, record in _golden("h2h.json").items():
            a, b = map(int, pair.split("-"))
            with self.subTest(pair=pair):
                self.assertEqual(self.client.get(reverse("data:h2h_api"), {"a": a, "b": b}).json(), record)
                self.assertEqual(self.client.get(reverse("data:h2h_api"), {"a": b, "b": a}).json(), _flip(record))
        for bad in ({"a": 1}, {"a": 1, "b": 1}, {"a": "x", "b": 2}):
            self.assertEqual(self.client.get(reverse("data:h2h_api"), bad).status_code, 400)
        for league in sorted({league for league, _ in self.LEAGUE_SEASONS}):
            with self.subTest(league=league):
                response = self.client.get(reverse("data:elo_api"), {"league": league})
                self.assertEqual(response.json(), _golden(f"elo_{league}.json"))
        self.assertEqual(self.client.get(reverse("data:elo_api")).status_code, 400)

    def test_defaults_and_the_season_fallback_read_serving(self) -> None:
        from data.serving_payload import latest_season, league_season_defaults

        Season.objects.get_or_create(api_year=2026, defaults={"display": "2026/27"})  # no fixtures: not picked
        self.assertEqual(league_season_defaults(), (39, 2025))
        self.assertEqual(latest_season(998), 2025)
        self.assertIsNone(latest_season(12345))
        # The page falls back to the league's latest season when none is given.
        self.assertEqual(self._embedded_season(998), 2025)

    def test_the_fixture_admin_is_read_only_over_serving(self) -> None:
        from django.contrib.auth import get_user_model

        self.client.force_login(get_user_model().objects.create_superuser("fixtures", "f@b.com", "pass"))
        changelist = self.client.get(reverse("admin:data_fixture_changelist"), {"league_id": 992})
        self.assertEqual(changelist.status_code, 200)
        self.assertContains(changelist, "Málaga")
        self.assertNotContains(changelist, "Add fixture")
        # No unfiltered COUNT(*) over every league-season on each filtered page load.
        self.assertFalse(changelist.context["cl"].show_full_result_count)
        fixture = Fixture.objects.filter(league=992, season=2025).first()
        assert fixture is not None
        self.assertEqual(fixture.pk, f"992-2025-{fixture.fixture_id}")
        change = self.client.get(reverse("admin:data_fixture_change", args=[fixture.pk]))
        self.assertEqual(change.status_code, 200)
        self.assertNotContains(change, 'name="_save"')
        self.assertEqual(self.client.get(reverse("admin:data_fixture_add")).status_code, 403)
        self.assertEqual(self.client.get(reverse("admin:data_fixture_delete", args=[fixture.pk])).status_code, 403)

    def _embedded_season(self, league: int) -> int:
        import re

        response = self.client.get(reverse("data:data"), {"league": league})
        found = re.search(
            r'<script id="fd-season-data" type="application/json">(.*?)</script>', response.content.decode(), re.S
        )
        assert found is not None
        year: int = json.loads(found.group(1))["season"]["year"]
        return year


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
