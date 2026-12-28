"""Tests of the data app: admin."""

import unittest
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from data.models import Season

from .helpers import _leave_lock_file_behind, _pipeline_running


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
