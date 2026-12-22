"""Tests of the Telegram alert for an error on the live site."""

import os
import subprocess
import sys
import threading
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

import psycopg
from django.conf import settings
from django.core.cache import cache
from django.db.utils import OperationalError
from django.http import HttpRequest, HttpResponse
from django.test import Client, SimpleTestCase, override_settings
from django.urls import path

from home import error_alerts


def broken(request: HttpRequest, token: str) -> HttpResponse:
    raise KeyError(f"secret detail about {token}")


def broken_elsewhere(request: HttpRequest) -> HttpResponse:
    raise KeyError("another line")


def broken_in_a_library(request: HttpRequest) -> HttpResponse:
    return HttpResponse(str(datetime.fromisoformat("not a date")) + Path("/nowhere/at/all").read_text())


def answers(request: HttpRequest, status: int) -> HttpResponse:
    return HttpResponse(status=status)


def _database_error(cause: Exception) -> OperationalError:
    error = OperationalError("server detail")
    error.__cause__ = cause
    return error


def database_down(request: HttpRequest) -> HttpResponse:
    raise _database_error(psycopg.OperationalError("connection refused"))


def database_stopping(request: HttpRequest) -> HttpResponse:
    raise _database_error(psycopg.errors.AdminShutdown("terminating connection due to administrator command"))


def database_too_slow(request: HttpRequest) -> HttpResponse:
    raise _database_error(psycopg.errors.LockNotAvailable("lock timeout"))


urlpatterns = [
    path("broken/<str:token>/", broken),
    path("broken-elsewhere/", broken_elsewhere),
    path("library/", broken_in_a_library),
    path("answers/<int:status>/", answers),
    path("database-down/", database_down),
    path("database-stopping/", database_stopping),
    path("database-too-slow/", database_too_slow),
]


@override_settings(ROOT_URLCONF=__name__, MIDDLEWARE=[], ERROR_ALERTS=True)
class ErrorAlertTests(SimpleTestCase):
    def setUp(self) -> None:
        cache.clear()
        self.client = Client(raise_request_exception=False)
        patcher = patch("home.error_alerts.notify", return_value=True)
        self.notify = patcher.start()
        self.addCleanup(patcher.stop)
        error_alerts._recent.clear()

    def _texts(self) -> list[str]:
        error_alerts.wait()
        return [call.args[0] for call in self.notify.call_args_list]

    def test_an_error_sends_what_is_needed_to_find_it(self) -> None:
        before = datetime.now(UTC).replace(microsecond=0)
        with patch("home.error_alerts.release_id", return_value="the-commit"):
            self.assertEqual(self.client.get("/broken/invite-token/?q=private").status_code, 500)
        (text,) = self._texts()
        self.assertIn("KeyError in beara_bones/home/tests/test_error_alerts.py, line ", text)
        self.assertIn("(broken)", text)
        self.assertIn("GET /broken/<str:token>/", text)
        self.assertIn("Version: the-commit", text)
        since = text.split('--since "')[1].split(' UTC"')[0]
        self.assertLess(abs((datetime.fromisoformat(since + "+00:00") - before).total_seconds()), 5)

    def test_nothing_private_is_sent(self) -> None:
        """Telegram is somebody else's server: no address (an invite's holds its token), query or error text."""
        self.client.get("/broken/invite-token/?q=private")
        (text,) = self._texts()
        for private in ("invite-token", "private", "secret detail"):
            self.assertNotIn(private, text)

    def test_the_same_fault_is_sent_once_an_hour(self) -> None:
        for token in ("one", "two", "three"):
            self.client.get(f"/broken/{token}/")
        self.assertEqual(len(self._texts()), 1)
        for minutes, sent in ((59, 1), (61, 2)):
            with patch("time.time", return_value=datetime.now(UTC).timestamp() + minutes * 60):
                self.client.get("/broken/four/")
            self.assertEqual(len(self._texts()), sent)

    def test_another_process_does_not_send_it_again(self) -> None:
        self.client.get("/broken/one/")
        error_alerts.wait()
        error_alerts._recent.clear()  # another process has a memory of its own; the cache is shared
        self.client.get("/broken/two/")
        self.assertEqual(len(self._texts()), 1)

    def test_failures_at_the_same_moment_send_one_message(self) -> None:
        requests = [threading.Thread(target=self.client.get, args=(f"/broken/{n}/",)) for n in range(8)]
        for request in requests:
            request.start()
        for request in requests:
            request.join()
        self.assertEqual(len(self._texts()), 1)

    def test_a_new_version_reports_the_fault_again(self) -> None:
        for version in ("before", "after"):
            with patch("home.error_alerts.release_id", return_value=version):
                self.client.get("/broken/one/")
        self.assertEqual(len(self._texts()), 2)

    def test_a_cache_that_cannot_be_used_does_not_stop_or_repeat_the_alert(self) -> None:
        """A full disk is when pages are likely to fail, and when nothing can be written down."""
        error = OSError("No space left on device")
        with (
            patch("home.error_alerts.cache.get", side_effect=error),
            patch("home.error_alerts.cache.set", side_effect=error),
            self.assertLogs("home.error_alerts", level="WARNING"),
        ):
            for token in ("one", "two", "three"):
                self.assertEqual(self.client.get(f"/broken/{token}/").status_code, 500)
                error_alerts.wait()
        self.assertEqual(len(self._texts()), 1)

    def test_a_flood_of_different_faults_is_cut_off(self) -> None:
        for number in range(error_alerts.MOST_FAULTS + 5):
            with patch("home.error_alerts._place", return_value=f"line {number}"):
                self.client.get("/broken/one/")
        self.assertEqual(len(self._texts()), error_alerts.MOST_FAULTS)

    def test_another_fault_is_sent_too(self) -> None:
        self.client.get("/broken/one/")
        self.client.get("/broken-elsewhere/")
        self.assertEqual(len(self._texts()), 2)

    def test_a_fault_raised_in_a_library_names_our_line(self) -> None:
        self.client.get("/library/")
        (text,) = self._texts()
        self.assertIn("ValueError in beara_bones/home/tests/test_error_alerts.py", text)

    def test_a_page_that_answers_is_not_sent(self) -> None:
        for status in (400, 404, 429, 500, 503):
            self.client.get(f"/answers/{status}/")
        self.assertEqual(self._texts(), [])

    def test_a_stopped_database_is_not_sent(self) -> None:
        """A nightly backup can stop it, and Uptime Kuma already watches it through /healthz."""
        self.client.get("/database-down/")
        self.client.get("/database-stopping/")
        self.assertEqual(self._texts(), [])

    def test_an_error_page_that_needs_the_stopped_database_is_not_sent(self) -> None:
        """Django then turns the failed 404 page into a 500."""
        down = _database_error(psycopg.OperationalError("connection refused"))
        with patch("django.conf.urls.handler404", side_effect=down):
            self.assertEqual(self.client.get("/nowhere/").status_code, 500)
        self.assertEqual(self._texts(), [])

    def test_a_broken_error_page_sends_one_message_and_logs_the_error(self) -> None:
        """Django logs only "Internal Server Error" for this one, and the message says the log has more."""
        with (
            patch("django.conf.urls.handler404", side_effect=ValueError("bad template")),
            self.assertLogs("home.error_alerts", level="ERROR") as logs,
        ):
            self.assertEqual(self.client.get("/nowhere/").status_code, 500)
        (text,) = self._texts()
        self.assertIn("ValueError in ", text)
        self.assertIn("Page: GET, address not known", text)
        self.assertNotIn("nowhere", text)
        self.assertIn("ValueError: bad template", "\n".join(logs.output))

    def test_which_database_errors_mean_it_cannot_be_reached(self) -> None:
        for error, unreachable in (
            (psycopg.OperationalError("connection refused"), True),
            (psycopg.errors.ConnectionFailure(), True),
            (psycopg.errors.AdminShutdown(), True),
            (psycopg.errors.CannotConnectNow(), True),
            (psycopg.errors.QueryCanceled(), False),
            (psycopg.errors.UndefinedTable(), False),
            (KeyError("x"), False),
        ):
            with self.subTest(error=type(error).__name__):
                self.assertIs(error_alerts._database_unreachable(error), unreachable)
                self.assertIs(error_alerts._database_unreachable(_database_error(error)), unreachable)
                while_handling = KeyError("raised while handling it")
                while_handling.__context__ = error
                self.assertIs(error_alerts._database_unreachable(while_handling), unreachable)

    def test_errors_that_point_at_each_other_do_not_hang_the_page(self) -> None:
        first, second = KeyError("a"), KeyError("b")
        first.__cause__, second.__context__ = second, first
        self.assertFalse(error_alerts._database_unreachable(first))

    def test_a_database_that_answers_with_an_error_is_sent(self) -> None:
        self.client.get("/database-too-slow/")
        self.assertEqual(len(self._texts()), 1)

    def test_the_page_does_not_wait_for_telegram(self) -> None:
        answered = threading.Event()
        self.notify.side_effect = lambda text: answered.wait(timeout=10)
        self.client.get("/broken/one/")  # returns although the message is still being sent
        self.assertFalse(answered.is_set())
        answered.set()
        self.assertEqual(len(self._texts()), 1)

    def test_an_alert_that_was_not_sent_is_tried_again(self) -> None:
        self.notify.return_value = False
        self.client.get("/broken/one/")
        error_alerts.wait()
        self.client.get("/broken/two/")
        self.assertEqual(len(self._texts()), 2)

    def test_a_fault_in_the_alert_itself_never_reaches_the_page(self) -> None:
        with (
            patch("home.error_alerts.release_id", side_effect=RuntimeError("boom")),
            self.assertLogs("home.error_alerts", level="ERROR") as logs,
        ):
            self.assertEqual(self.client.get("/broken/one/").status_code, 500)
        self.assertIn("boom", "\n".join(logs.output))

    def test_an_error_is_sent_even_if_the_error_page_fails_too(self) -> None:
        with patch("django.conf.urls.handler500", side_effect=ValueError("no such file")):
            with self.assertRaises(ValueError):
                self.client.get("/broken/one/")
        texts = self._texts()
        self.assertTrue(any("KeyError in " in text and "(broken)" in text for text in texts), texts)


class ErrorAlertSettingsTests(SimpleTestCase):
    def test_only_production_sends_alerts(self) -> None:
        self.assertFalse(settings.ERROR_ALERTS)
        with patch("home.error_alerts.notify") as notify, override_settings(ROOT_URLCONF=__name__, MIDDLEWARE=[]):
            Client(raise_request_exception=False).get("/broken/one/")
            error_alerts.wait()
        notify.assert_not_called()
        code = "from django.conf import settings; print(settings.ERROR_ALERTS)"
        env = os.environ | {
            "DJANGO_SECRET_KEY": "x" * 60,
            "ALLOWED_HOSTS": "example.com",
            "DB_NAME": "beara",
            "DB_USER": "beara",
            "DB_PASSWORD": "beara",  # pragma: allowlist secret
        }
        out = subprocess.run(
            [sys.executable, "-c", code],
            env=env | {"DJANGO_SETTINGS_MODULE": "beara_bones.settings.prod"},
            cwd=settings.BASE_DIR,
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertEqual(out.stdout.strip(), "True")
