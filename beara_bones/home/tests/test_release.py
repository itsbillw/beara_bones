"""Tests of the running version: /healthz and the footer."""

from unittest.mock import patch

from django.db import OperationalError
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from beara_bones import release

COMMIT = "0123456789ab"


class ReleaseIdTests(SimpleTestCase):
    def setUp(self) -> None:
        release.release_id.cache_clear()
        self.addCleanup(release.release_id.cache_clear)

    def test_it_is_the_checked_out_commit(self) -> None:
        self.assertRegex(release.release_id(), r"^([0-9a-f]{12,}|dev)$")

    def test_it_stays_what_it_was_when_the_process_started(self) -> None:
        """A deploy moves the checkout first and restarts the site last."""
        with patch.object(release.subprocess, "run") as run:
            run.return_value.stdout = f"{COMMIT}\n"
            self.assertEqual(release.release_id(), COMMIT)
            run.return_value.stdout = "another\n"
            self.assertEqual(release.release_id(), COMMIT)

    def test_the_web_server_reads_it_as_it_starts(self) -> None:
        import importlib

        import beara_bones.wsgi

        with patch.object(release, "release_id") as release_id:
            importlib.reload(beara_bones.wsgi)
        release_id.assert_called_once_with()

    @override_settings(RELEASE_ID="v2")
    def test_the_setting_wins(self) -> None:
        self.assertEqual(release.release_id(), "v2")

    def test_without_git_it_is_dev(self) -> None:
        with patch.object(release.subprocess, "run", side_effect=FileNotFoundError):
            self.assertEqual(release.release_id(), "dev")


class HealthzTests(TestCase):
    def test_it_reports_the_version_and_the_database(self) -> None:
        with patch("home.views.release_id", return_value=COMMIT):
            response = self.client.get("/healthz")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok", "version": COMMIT, "database": "ok"})
        self.assertIn("no-store", response["Cache-Control"])

    def test_without_the_database_it_is_unavailable_and_keeps_the_reason_to_itself(self) -> None:
        with (
            patch("home.views.release_id", return_value=COMMIT),
            patch("home.views.connection.cursor", side_effect=OperationalError("secret-host refused")),
            self.assertLogs("home.views", "ERROR"),
        ):
            response = self.client.get("/healthz")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"status": "error", "version": COMMIT, "database": "error"})

    def test_it_only_reads(self) -> None:
        self.assertEqual(self.client.post("/healthz").status_code, 405)


class FooterVersionTests(TestCase):
    def test_the_footer_links_to_the_running_commit(self) -> None:
        with patch("home.context_processors.release_id", return_value=COMMIT):
            response = self.client.get(reverse("home:about"))
        self.assertContains(response, f'href="https://github.com/itsbillw/beara_bones/commit/{COMMIT}"')
        self.assertContains(response, COMMIT[:7])

    def test_a_version_that_is_no_commit_has_no_link(self) -> None:
        with patch("home.context_processors.release_id", return_value="dev"):
            response = self.client.get(reverse("home:about"))
        self.assertNotContains(response, "/commit/")
