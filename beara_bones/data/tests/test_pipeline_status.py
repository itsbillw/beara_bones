"""Tests of the data app: pipeline status."""

import json
import unittest
import uuid
from datetime import UTC, datetime
from io import StringIO
from typing import cast
from unittest.mock import patch

from django.core.management import CommandError, call_command
from django.db import connection
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from data.fixture_diff import FixtureDiff
from data.models import League, PipelineRun, Season

from .helpers import (
    _leave_lock_file_behind,
    _page,
    _pipeline_running,
    _publish,
    _row,
    _stage_result,
)
from .test_run_message import _create_publish_log, _log_publish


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


REASON = "The new download has 12 games, and ours has 380."
NOT_PUT_BACK_DETAIL = "The Pi's football data file has no copy of this league."


class SiteStillShowsOursTests(TestCase):
    """Whether the status may say, of a refused league-season, that the site still shows our copy of it."""

    @classmethod
    def setUpTestData(cls) -> None:
        _publish(cls, {(39, 2025): _page(39, 2025, [_row(1), _row(2)])}, run_id="shows-ours-tests")

    def setUp(self) -> None:
        from django.contrib.auth import get_user_model

        self.client.force_login(get_user_model().objects.create_superuser("staff", "s@b.com", "pass"))

    def _shows_ours(self, season: int, *failures: dict[str, str]) -> bool:
        refusal = {"tool": "comparison", "check": "Fewer games than before", "detail": REASON}
        PipelineRun.objects.create(
            batch_id=uuid.uuid4(),
            league_id=39,
            season_year=season,
            source="test",
            status=PipelineRun.Status.FAILED,
            failures=[refusal, *failures],
        )
        status = self.client.get(reverse("data:pipeline_status")).json()
        return cast(bool, status["last_batch"]["refused"][0]["shows_ours"])

    def test_the_season_is_on_the_site(self) -> None:
        self.assertIs(self._shows_ours(2025), True)

    def test_the_season_is_not_on_the_site(self) -> None:
        self.assertIs(self._shows_ours(2026), False)

    def test_our_copy_could_not_be_put_back(self) -> None:
        missing = {"tool": "comparison", "check": "Our copy couldn't be put back", "detail": NOT_PUT_BACK_DETAIL}
        self.assertIs(self._shows_ours(2025, missing), False)


class RefusedRunStatusTests(TestCase):
    """What the status and the panel say about the newest batch, and about refused downloads."""

    def setUp(self) -> None:
        from django.contrib.auth import get_user_model

        League.objects.get_or_create(id=39, defaults={"name": "Premier League", "order": 0})
        Season.objects.get_or_create(api_year=2025, defaults={"display": "2025/26", "order": 0})
        self.client.force_login(get_user_model().objects.create_superuser("staff", "s@b.com", "pass"))
        # As before the first publish, whatever another class left behind; undone with the test's transaction.
        with connection.cursor() as cursor:
            cursor.execute("DROP SCHEMA IF EXISTS serving CASCADE")

    def _run(self, batch: uuid.UUID | None, status: str = PipelineRun.Status.SUCCESS, **fields) -> PipelineRun:
        """A run, newer than the one before (the model stamps when it started)."""
        values = {"league_id": 39, "season_year": 2025, "source": "test", **fields}
        return PipelineRun.objects.create(batch_id=batch, status=status, **values)

    def _refused(self, batch: uuid.UUID | None, *, no_copy: bool = False, **fields) -> PipelineRun:
        failures = [{"tool": "comparison", "check": "Fewer games than before", "detail": REASON}]
        if no_copy:
            failures.append(
                {"tool": "comparison", "check": "Our copy couldn't be put back", "detail": NOT_PUT_BACK_DETAIL}
            )
        return self._run(
            batch, PipelineRun.Status.FAILED, failures=failures, error_summary=f"comparison: {REASON}", **fields
        )

    def _status(self) -> dict:
        return cast(dict, self.client.get(reverse("data:pipeline_status")).json())

    def _panel(self) -> str:
        return self.client.get(reverse("data:pipeline_activity")).content.decode()

    def test_no_last_batch_before_any_run(self) -> None:
        data = self._status()
        self.assertIsNone(data["last_batch"])
        self.assertNotIn("batch_outcome", data)

    def test_last_batch_of_a_run_without_trouble(self) -> None:
        self._refused(uuid.uuid4())  # an earlier night
        batch = uuid.uuid4()
        self._run(batch)
        self._run(batch)
        self.assertEqual(
            self._status()["last_batch"],
            {
                "id": str(batch),
                "outcome": "success",
                "refused": [],
                "failed": 0,
                "publish_failed": False,
                "nothing_new": 0,
            },
        )

    def test_last_batch_with_one_refusal_among_others(self) -> None:
        batch = uuid.uuid4()
        self._run(batch)
        self._refused(batch)
        self.assertEqual(
            self._status()["last_batch"],
            {
                "id": str(batch),
                "outcome": "partial",
                "refused": [
                    {"league_name": "Premier League", "season_label": "2025/26", "reason": REASON, "shows_ours": False}
                ],
                "failed": 0,
                "publish_failed": False,
                "nothing_new": 0,
            },
        )

    def test_last_batch_in_which_every_run_failed(self) -> None:
        batch = uuid.uuid4()
        self._run(batch, PipelineRun.Status.FAILED, error_summary="The supplier is down.")
        data = self._status()["last_batch"]
        self.assertEqual((data["outcome"], data["refused"]), ("failed", []))

    def test_the_reason_is_the_refusal_not_what_followed_it(self) -> None:
        self._refused(uuid.uuid4(), no_copy=True)
        data = self._status()
        self.assertEqual(data["last_batch"]["refused"][0]["reason"], REASON)
        self.assertEqual(data["recent_runs"][0]["refused"], REASON)
        self.assertEqual(data["recent_runs"][0]["not_put_back"], NOT_PUT_BACK_DETAIL)

    def test_a_site_not_yet_published_shows_no_copy_of_ours(self) -> None:
        self._refused(uuid.uuid4())
        self.assertIs(self._status()["last_batch"]["refused"][0]["shows_ours"], False)

    def test_other_runs_are_not_refused(self) -> None:
        self._run(uuid.uuid4(), PipelineRun.Status.FAILED, failures=[{"tool": "soda", "check": "c", "detail": "d"}])
        run = self._status()["recent_runs"][0]
        self.assertEqual((run["refused"], run["not_put_back"]), ("", ""))

    def test_no_last_batch_while_a_run_goes_on(self) -> None:
        self._refused(uuid.uuid4())
        with _pipeline_running():
            self.assertIsNone(self._status()["last_batch"])

    def test_a_run_that_takes_the_lock_while_the_status_is_read_has_no_result_yet(self) -> None:
        self._run(uuid.uuid4(), PipelineRun.Status.RUNNING)
        with patch("data.pipeline_status.lock_info", side_effect=[None, None, {"total_pairs": 1}]):
            data = self._status()
        self.assertTrue(data["running"])
        self.assertIsNone(data["last_batch"])

    def test_an_interrupted_run_counts_as_failed(self) -> None:
        batch = uuid.uuid4()
        self._run(batch)
        self._run(batch, PipelineRun.Status.RUNNING)
        _leave_lock_file_behind()
        self.assertEqual(
            self._status()["last_batch"],
            {
                "id": str(batch),
                "outcome": "partial",
                "refused": [],
                "failed": 1,
                "publish_failed": False,
                "nothing_new": 0,
            },
        )

    def test_a_run_without_a_batch_id_is_a_batch_of_its_own(self) -> None:
        self._refused(None)
        newest = self._run(None)
        self.assertEqual(
            self._status()["last_batch"],
            {
                "id": f"run-{newest.pk}",
                "outcome": "success",
                "refused": [],
                "failed": 0,
                "publish_failed": False,
                "nothing_new": 0,
            },
        )

    def test_a_refused_run_of_the_last_batch_comes_first(self) -> None:
        old = uuid.uuid4()
        self._run(old)
        batch = uuid.uuid4()
        refused = self._refused(batch)
        others = [self._run(batch) for _ in range(5)]
        recent = self._status()["recent_runs"]
        self.assertEqual([run["id"] for run in recent], [refused.pk, *[run.pk for run in others[::-1][:4]]])

    def test_every_refused_run_of_the_last_batch_is_listed(self) -> None:
        batch = uuid.uuid4()
        refused = [self._refused(batch) for _ in range(6)]
        self._run(batch)
        data = self._status()
        self.assertEqual([run["id"] for run in data["recent_runs"]], [run.pk for run in refused[::-1]])
        self.assertEqual(len(data["last_batch"]["refused"]), 6)

    def test_an_earlier_refusal_keeps_its_place(self) -> None:
        self._refused(uuid.uuid4())
        batch = uuid.uuid4()
        newest = [self._run(batch) for _ in range(5)]
        self.assertEqual([run["id"] for run in self._status()["recent_runs"]], [run.pk for run in newest[::-1]])

    def test_the_panel_says_not_updated_and_why(self) -> None:
        self._refused(uuid.uuid4())
        html = self._panel()
        self.assertIn("Not updated", html)
        self.assertIn("The new download has 12 games, and ours has 380.", html)
        self.assertNotIn("comparison:", html)
        self.assertNotIn(NOT_PUT_BACK_DETAIL.split("'")[0] + "&#x27;", html)

    def test_the_panel_adds_that_our_copy_could_not_be_put_back(self) -> None:
        self._refused(uuid.uuid4(), no_copy=True)
        html = self._panel()
        self.assertLess(html.index("ours has 380."), html.index("football data file has no copy of this league."))
        self.assertNotIn("still shows", html)

    def test_the_page_says_nothing_of_an_earlier_result_by_the_button(self) -> None:
        self._refused(uuid.uuid4())
        html = self.client.get(reverse("data:data")).content.decode()
        self.assertIn('id="pipeline-status-chip"', html)
        self.assertNotIn("pipeline-chip", html.split('id="pipeline-status-chip"')[1].split("</div>")[0])


NOT_ON_SITE_LINE = (
    "The newest data isn't on the site: the last step failed. Press Refresh again. If it fails again, ask Claude."
)


class PublishedRunStatusTests(TestCase):
    """A run can succeed and its data still not reach the site: the publish comes after, and can fail."""

    def setUp(self) -> None:
        from django.contrib.auth import get_user_model

        League.objects.get_or_create(id=39, defaults={"name": "Premier League", "order": 0})
        Season.objects.get_or_create(api_year=2025, defaults={"display": "2025/26", "order": 0})
        self.client.force_login(get_user_model().objects.create_superuser("staff", "s@b.com", "pass"))
        _create_publish_log()

    def _run(self, batch: uuid.UUID | None, rows: int | None = 380, **fields) -> PipelineRun:
        values = {
            "league_id": 39,
            "season_year": 2025,
            "source": "test",
            "status": PipelineRun.Status.SUCCESS,
            "finished_at": timezone.now(),
            **fields,
        }
        return PipelineRun.objects.create(batch_id=batch, rows=rows, **values)

    def _published_batch(self, rows: int | None = 380) -> PipelineRun:
        batch = uuid.uuid4()
        run = self._run(batch, rows)
        _log_publish(str(batch))
        # now() stands still inside a test's transaction: say that the publish came after the run.
        with connection.cursor() as cursor:
            cursor.execute(
                "UPDATE serving.publish_log SET finished_at = %s WHERE run_id = %s", [timezone.now(), str(batch)]
            )
        return run

    def _status(self) -> dict:
        return cast(dict, self.client.get(reverse("data:pipeline_status")).json())

    def _flags(self) -> tuple[bool, int]:
        batch = self._status()["last_batch"]
        return batch["publish_failed"], batch["nothing_new"]

    def test_loaded_and_published(self) -> None:
        self._published_batch()
        self.assertEqual(self._flags(), (False, 0))

    def test_loaded_and_never_published(self) -> None:
        self._run(uuid.uuid4())
        self.assertEqual(self._flags(), (True, 0))

    def test_no_publish_log_yet(self) -> None:
        with connection.cursor() as cursor:
            cursor.execute("DROP SCHEMA serving CASCADE")  # undone with the test's transaction
        run = self._run(uuid.uuid4())
        self.assertEqual(self._flags(), (True, 0))
        self._assert_line(True)
        self.assertIsNone(self._status()["last_success_at"])
        self.assertEqual(self.client.get(reverse("data:data")).status_code, 200)
        self.assertEqual(self._status()["recent_runs"][0]["id"], run.pk)

    def test_nothing_loaded_so_nothing_to_publish(self) -> None:
        batch = uuid.uuid4()
        self._run(batch, rows=0)
        self._run(batch, rows=0)
        self.assertEqual(self._flags(), (False, 2))

    def test_some_loaded_and_some_empty_is_not_nothing_new(self) -> None:
        batch = uuid.uuid4()
        self._run(batch, rows=0)
        self._run(batch)
        _log_publish(str(batch))
        self.assertEqual(self._flags(), (False, 0))

    def test_unknown_rows_or_no_batch_id_are_neither(self) -> None:
        self._run(uuid.uuid4(), rows=None)
        self.assertEqual(self._flags(), (False, 0))
        self._run(None)
        self.assertEqual(self._flags(), (False, 0))

    def test_an_empty_answer_beside_a_failure_is_not_nothing_new(self) -> None:
        batch = uuid.uuid4()
        self._run(batch, rows=0)
        self._run(batch, rows=None, status=PipelineRun.Status.FAILED)
        data = self._status()["last_batch"]
        self.assertEqual((data["failed"], data["nothing_new"]), (1, 0))

    def test_failed_counts_the_runs_that_were_not_refused(self) -> None:
        batch = uuid.uuid4()
        refusal = {"tool": "comparison", "check": "Fewer games than before", "detail": REASON}
        self._run(batch, rows=None, status=PipelineRun.Status.FAILED, failures=[refusal])
        self._run(batch, rows=None, status=PipelineRun.Status.FAILED)
        self._run(batch, rows=None, status=PipelineRun.Status.FAILED)
        data = self._status()["last_batch"]
        self.assertEqual((len(data["refused"]), data["failed"]), (1, 2))

    def test_the_last_refresh_is_not_one_that_never_reached_the_site(self) -> None:
        published = self._published_batch()
        self._run(uuid.uuid4())
        shown = cast(datetime, published.finished_at).isoformat()
        self.assertEqual(self._status()["last_success_at"], shown)
        panel = self.client.get(reverse("data:pipeline_activity")).content.decode()
        self.assertIn(f'datetime="{shown}"', panel)

    def test_a_publish_made_since_counts(self) -> None:
        """As after `make publish-marts`, which logs an id that no run has."""
        run = self._run(uuid.uuid4())
        _log_publish("by-hand")
        with connection.cursor() as cursor:
            cursor.execute("UPDATE serving.publish_log SET finished_at = %s", [timezone.now()])
        self.assertEqual(self._status()["last_success_at"], cast(datetime, run.finished_at).isoformat())

    def _last_refresh(self) -> str | None:
        return cast("str | None", self._status()["last_success_at"])

    def test_the_last_refresh_is_the_newest_run_that_succeeded(self) -> None:
        self._published_batch(rows=None)
        newest = self._published_batch()
        self._run(uuid.uuid4(), rows=None, status=PipelineRun.Status.FAILED)
        self.assertEqual(self._last_refresh(), cast(datetime, newest.finished_at).isoformat())

    def test_there_is_no_last_refresh_before_a_run_succeeds(self) -> None:
        self.assertIsNone(self._last_refresh())
        self._run(uuid.uuid4(), rows=None, status=PipelineRun.Status.FAILED)
        self.assertIsNone(self._last_refresh())

    def test_a_run_of_no_one_league_counts_as_a_refresh(self) -> None:
        run = self._run(None, rows=None, league_id=None, season_year=None)
        self.assertEqual(self._last_refresh(), cast(datetime, run.finished_at).isoformat())

    def test_a_run_that_brought_no_games_is_not_a_refresh(self) -> None:
        brought = self._published_batch()
        self._run(uuid.uuid4(), rows=0)
        self.assertEqual(self._last_refresh(), cast(datetime, brought.finished_at).isoformat())

    def _panel(self) -> str:
        return self.client.get(reverse("data:pipeline_activity")).content.decode()

    def test_the_panel_says_when_the_newest_data_is_not_on_the_site(self) -> None:
        self._run(uuid.uuid4())
        for html in (self._panel(), self.client.get(reverse("data:data")).content.decode()):
            self.assertIn(NOT_ON_SITE_LINE, html)
            self.assertLess(html.index(NOT_ON_SITE_LINE), html.index("Recent runs"))
        self.assertIn("Success", self._panel())

    def test_the_panel_says_nothing_of_it_once_published(self) -> None:
        self._published_batch()
        self.assertNotIn(NOT_ON_SITE_LINE, self._panel())

    def test_a_publish_by_hand_takes_the_line_away(self) -> None:
        self._run(uuid.uuid4())
        _log_publish("by-hand")
        with connection.cursor() as cursor:
            cursor.execute("UPDATE serving.publish_log SET finished_at = %s", [timezone.now()])
        self.assertNotIn(NOT_ON_SITE_LINE, self._panel())
        self.assertEqual(self._flags(), (False, 0))

    def test_a_publish_from_before_the_run_leaves_the_line(self) -> None:
        _log_publish("earlier")
        self._run(uuid.uuid4())
        self.assertIn(NOT_ON_SITE_LINE, self._panel())

    def _assert_line(self, shown: bool) -> None:
        self.assertEqual(self._status()["data_not_on_site"], shown)
        self.assertEqual(NOT_ON_SITE_LINE in self._panel(), shown)

    def test_a_run_that_takes_the_lock_while_the_status_is_read_says_nothing_of_the_site(self) -> None:
        self._run(uuid.uuid4())
        self.assertTrue(self._status()["data_not_on_site"])
        with patch("data.pipeline_status.lock_info", side_effect=[None, None, {"total_pairs": 1}]):
            data = self._status()
        self.assertTrue(data["running"])
        self.assertFalse(data["data_not_on_site"])

    def test_the_line_stays_when_a_later_batch_brings_nothing(self) -> None:
        self._run(uuid.uuid4())
        self._run(uuid.uuid4(), rows=0)
        self.assertFalse(self._status()["last_batch"]["publish_failed"])
        self._assert_line(True)

    def test_the_line_stays_when_a_later_batch_is_refused(self) -> None:
        self._run(uuid.uuid4())
        refusal = {"tool": "comparison", "check": "Fewer games than before", "detail": REASON}
        self._run(uuid.uuid4(), rows=12, status=PipelineRun.Status.FAILED, failures=[refusal])
        self._assert_line(True)

    def test_a_good_publish_takes_the_line_away_after_later_batches(self) -> None:
        self._run(uuid.uuid4())
        self._run(uuid.uuid4(), rows=0)
        self._published_batch()
        self._assert_line(False)

    def test_no_line_while_a_run_goes_on(self) -> None:
        self._run(uuid.uuid4())
        with _pipeline_running():
            self._assert_line(False)

    def test_a_check_only_run_cannot_bring_the_line_up(self) -> None:
        """It leaves no run behind, whether the download passes or not."""
        checks = [_stage_result(rows_under_test=[]), _stage_result("soda: no_rows: 0 fixtures")]
        with (
            patch("football.stages.run_league_season", side_effect=checks),
            patch("data.fixture_diff.diff_against_db", return_value=FixtureDiff(0, 0, 0, 0, 0)),
        ):
            call_command("run_football_pipeline", "--check-only", "--league", "39", stdout=StringIO())
            with self.assertRaises(CommandError):
                call_command("run_football_pipeline", "--check-only", "--league", "39", stdout=StringIO())
        self.assertFalse(PipelineRun.objects.exists())
        self._assert_line(False)

    def test_while_a_run_goes_on_it_names_the_batch_before_it(self) -> None:
        before = uuid.uuid4()
        self._run(before)
        going = uuid.uuid4()
        with _pipeline_running(batch_id=str(going)):
            self._run(going)
            data = self._status()
        self.assertEqual((data["earlier_batch"], data["last_batch"]), (str(before), None))

    def test_a_lock_with_no_runs_of_its_own_leaves_the_newest_batch_earlier(self) -> None:
        """A deploy, a prune or a publish by hand holds the lock and writes no run."""
        newest = self._run(None)
        with _pipeline_running():
            self.assertEqual(self._status()["earlier_batch"], f"run-{newest.pk}")

    def test_no_earlier_batch_when_nothing_runs(self) -> None:
        self._run(uuid.uuid4())
        self.assertIsNone(self._status()["earlier_batch"])

    def test_the_page_drawn_during_a_run_carries_the_earlier_batch(self) -> None:
        before = uuid.uuid4()
        self._run(before)
        with _pipeline_running():
            html = self.client.get(reverse("data:data")).content.decode()
        self.assertIn(f'data-earlier-batch="{before}"', html)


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
