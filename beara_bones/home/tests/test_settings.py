"""Tests of the home app: settings."""

import io
import os
import secrets
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import mock

import manage
from django.test import TestCase, override_settings
from django.urls import path as url_path
from django.urls import reverse


class DatabaseSettingsTests(TestCase):
    """The site runs on Postgres everywhere, and production refuses to start without credentials."""

    def test_the_test_database_is_named_after_the_database(self) -> None:
        """Two copies with a DB_NAME of their own can run their tests at the same time."""
        environment = {**os.environ, "DB_NAME": "mine", "DJANGO_SETTINGS_MODULE": "beara_bones.settings.dev"}
        code = (
            "import django; django.setup(); from django.db import connection; "
            "print(connection.creation._get_test_db_name())"
        )
        result = subprocess.run(
            [sys.executable, "-c", code],
            cwd=Path(__file__).resolve().parents[2],
            env=environment,
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertEqual(result.stdout.strip(), "test_mine")

    def test_each_test_run_has_databases_of_its_own(self) -> None:
        """Two runs at once on one computer don't touch each other's data, and a run's workers agree on the name."""

        def name_in(run: str) -> str:
            result = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    "import django; django.setup(); from django.db import connection; "
                    "print(connection.creation._get_test_db_name())",
                ],
                cwd=Path(__file__).resolve().parents[2],
                env={
                    **os.environ,
                    "DB_NAME": "mine",
                    "DJANGO_SETTINGS_MODULE": "beara_bones.settings.test",
                    "PYTEST_XDIST_TESTRUNUID": run,
                },
                capture_output=True,
                text=True,
                check=True,
            )
            return result.stdout.strip()

        self.assertTrue(name_in("first").startswith("test_mine_"))
        self.assertEqual(name_in("first"), name_in("first"))
        self.assertNotEqual(name_in("first"), name_in("second"))
        # Without xdist there is no run to name it after: two processes differ.
        self.assertNotEqual(name_in(""), name_in(""))

    def test_prod_refuses_missing_db_credentials(self) -> None:
        project_dir = Path(__file__).resolve().parents[2]
        credentials = {
            "DB_NAME": "beara",
            "DB_USER": "beara",
            "DB_PASSWORD": "not-a-real-password",  # pragma: allowlist secret
        }
        for name in credentials:
            with self.subTest(name):
                env = {
                    **os.environ,
                    **credentials,
                    "DJANGO_SETTINGS_MODULE": "beara_bones.settings.prod",
                    "DJANGO_SECRET_KEY": secrets.token_urlsafe(50),
                    "ALLOWED_HOSTS": "example.com",
                    name: "",
                }
                result = subprocess.run(
                    [sys.executable, "-c", "import beara_bones.settings.prod"],
                    cwd=project_dir,
                    env=env,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(name, result.stderr)


class ContentSecurityPolicyTests(TestCase):
    """The browser runs the site's own scripts only, so that one smuggled into a page does nothing."""

    def test_only_the_sites_own_scripts_may_run(self) -> None:
        for name in ("home:index", "data:data", "admin:login"):
            with self.subTest(name):
                headers = self.client.get(reverse(name)).headers
                self.assertNotIn("Content-Security-Policy-Report-Only", headers)
                policy = dict(
                    rule.strip().split(" ", 1) for rule in headers["Content-Security-Policy"].split(";") if rule.strip()
                )
                scripts = [source for source in policy["script-src"].split() if not source.startswith("'nonce-")]
                self.assertEqual(scripts, ["'self'"])
                self.assertEqual(policy["default-src"], "'self'")
                self.assertEqual(policy["object-src"], "'none'")
                self.assertEqual(policy["base-uri"], "'self'")
                self.assertEqual(policy["form-action"], "'self'")
                self.assertEqual(policy["frame-ancestors"], "'none'")

    def test_pictures_are_the_sites_own_or_inline_and_background_scripts_have_no_rule(self) -> None:
        """Pictures load from this site or a `data:` address, never one made in the browser (blob:).

        With no worker-src rule, background scripts are held to the rule for scripts.
        """
        header = self.client.get(reverse("home:index")).headers["Content-Security-Policy"]
        policy = dict(rule.strip().split(" ", 1) for rule in header.split(";") if rule.strip())
        self.assertEqual(policy["img-src"].split(), ["'self'", "data:"])
        self.assertNotIn("worker-src", policy)
        self.assertNotIn("blob:", header)


class SecretKeyTests(TestCase):
    def _import(self, module: str) -> subprocess.CompletedProcess[str]:
        """Import the settings as `.env.example` leaves them: with an empty DJANGO_SECRET_KEY."""
        env = {
            **os.environ,
            "DJANGO_SECRET_KEY": "",
            "ALLOWED_HOSTS": "example.com",
            "DB_NAME": "beara",
            "DB_USER": "beara",
            "DB_PASSWORD": "not-a-real-password",  # pragma: allowlist secret
        }
        return subprocess.run(
            [sys.executable, "-c", f"from beara_bones.settings import {module}; assert {module}.SECRET_KEY"],
            cwd=Path(__file__).resolve().parents[2],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_a_new_copy_needs_no_secret_key(self) -> None:
        self.assertEqual(self._import("dev").returncode, 0)

    def test_production_still_does(self) -> None:
        result = self._import("prod")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("DJANGO_SECRET_KEY", result.stderr)


class LegacySettingsModuleTests(TestCase):
    """The old single-file settings path must fail with a clear message."""

    def test_bare_settings_package_raises_clear_error(self) -> None:
        project_dir = Path(__file__).resolve().parents[2]
        env = {**os.environ, "DJANGO_SETTINGS_MODULE": "beara_bones.settings"}
        result = subprocess.run(
            [sys.executable, "-c", "import django; django.setup()"],
            cwd=project_dir,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("ImproperlyConfigured", result.stderr)
        self.assertIn("beara_bones.settings.prod", result.stderr)


class DeployCheckTests(TestCase):
    """`make deploy` runs `check --deploy` on the production settings; it should report nothing."""

    def test_production_settings_pass_the_deploy_checks(self) -> None:
        from django.core.checks.registry import registry

        project_dir = Path(__file__).resolve().parents[2]
        env = {
            **os.environ,
            "DJANGO_SETTINGS_MODULE": "beara_bones.settings.prod",
            "DJANGO_SECRET_KEY": secrets.token_urlsafe(50),
            "ALLOWED_HOSTS": "example.com",
            "DB_NAME": "beara",
            "DB_USER": "beara",
            "DB_PASSWORD": "not-a-real-password",  # pragma: allowlist secret
        }
        # The models and database checks connect to the database; the deploy warnings are in the others.
        tags = sorted(registry.tags_available(deployment_checks=True) - {"models", "database"})
        result = subprocess.run(
            [
                sys.executable,
                "manage.py",
                "check",
                "--deploy",
                "--fail-level",
                "WARNING",
                *(arg for tag in tags for arg in ("--tag", tag)),
            ],
            cwd=project_dir,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("System check identified no issues", result.stdout)


class ManagePySettingsSelectionTests(TestCase):
    """manage.py picks DJANGO_SETTINGS_MODULE from .env unless the environment sets it."""

    def _write_env(self, directory: str) -> Path:
        env_file = Path(directory) / ".env"
        env_file.write_text("DJANGO_SETTINGS_MODULE=beara_bones.settings.prod\n")
        return env_file

    def test_env_file_sets_settings_module_when_unset(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, clear=False):
            os.environ.pop("DJANGO_SETTINGS_MODULE", None)
            manage.load_env_file(self._write_env(tmp))
            self.assertEqual(os.environ["DJANGO_SETTINGS_MODULE"], "beara_bones.settings.prod")

    def test_explicit_environment_wins_over_env_file(self) -> None:
        with (
            tempfile.TemporaryDirectory() as tmp,
            mock.patch.dict(os.environ, {"DJANGO_SETTINGS_MODULE": "beara_bones.settings.dev"}),
        ):
            manage.load_env_file(self._write_env(tmp))
            self.assertEqual(os.environ["DJANGO_SETTINGS_MODULE"], "beara_bones.settings.dev")


def _broken_view(request):
    raise RuntimeError("boom from a broken view")


urlpatterns = [url_path("broken/", _broken_view)]


class LoggingTests(TestCase):
    """Production logging: errors reach stderr (journald) with DEBUG off."""

    def _capture(self, logger_name: str) -> io.StringIO:
        """Point the stream handlers that serve ``logger_name`` at a buffer for this test."""
        import logging

        out = io.StringIO()
        logger: logging.Logger | None = logging.getLogger(logger_name)
        handlers = []
        while logger is not None:
            handlers += [h for h in logger.handlers if isinstance(h, logging.StreamHandler)]
            logger = logger.parent if logger.propagate else None
        for handler in handlers:
            old = handler.setStream(out)
            self.addCleanup(handler.setStream, old)
        return out

    @override_settings(DEBUG=False, ROOT_URLCONF="home.tests.test_settings")
    def test_server_error_is_logged_with_its_traceback(self) -> None:
        out = self._capture("django.request")
        self.client.raise_request_exception = False
        response = self.client.get("/broken/")
        self.assertEqual(response.status_code, 500)
        self.assertIn("Internal Server Error: /broken/", out.getvalue())
        self.assertIn("RuntimeError: boom from a broken view", out.getvalue())
        self.assertIn("Traceback", out.getvalue())

    def test_app_info_messages_are_logged(self) -> None:
        import logging

        out = self._capture("data.tasks")
        logging.getLogger("data.tasks").info("Starting football pipeline task")
        self.assertIn("Starting football pipeline task", out.getvalue())


class ContactSettingsTests(TestCase):
    """The owner's contact details are read from the environment, which .env fills."""

    def test_each_comes_from_the_environment(self) -> None:
        values = {
            "CONTACT_EMAIL": "me@example.org",
            "MASTODON_URL": "https://mastodon.example/@me",
            "INSTAGRAM_URL": "https://instagram.example/me",
        }
        code = f"from beara_bones.settings import base; print(*(getattr(base, name) for name in {list(values)}))"
        for environment, expected in ((values, " ".join(values.values())), (dict.fromkeys(values, ""), "")):
            with self.subTest(environment=environment):
                result = subprocess.run(
                    [sys.executable, "-c", code],
                    cwd=Path(__file__).resolve().parents[2],
                    env={**os.environ, **environment},
                    capture_output=True,
                    text=True,
                    check=True,
                )
                self.assertEqual(result.stdout.strip(), expected)
