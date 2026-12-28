"""Tests of the data app: pipeline status."""

import json
import unittest
from datetime import UTC
from typing import cast

from django.test import TestCase
from django.urls import reverse

from data.models import League, PipelineRun, Season

from .helpers import _leave_lock_file_behind, _pipeline_running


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
        return run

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
