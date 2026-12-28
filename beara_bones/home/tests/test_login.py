"""Tests of the home app: login."""

from typing import Any
from unittest import mock

from asgiref.sync import async_to_sync
from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.db import IntegrityError, connection, transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from django.views.decorators.debug import coroutine_functions_to_sensitive_variables

from home.auth_backends import CaseInsensitiveModelBackend


def _authenticate(**credentials: Any) -> Any:
    """authenticate() as a sign-in form calls it: with the request, which the lockout backend needs."""
    from django.test import RequestFactory

    return authenticate(RequestFactory().post("/admin/login/"), **credentials)


class LoginThrottleTests(TestCase):
    """django-axes: five failed sign-ins for one username from one address lock the sign-in page."""

    password = "s3cret-pass"  # pragma: allowlist secret
    wrong_password = "wrong"  # pragma: allowlist secret

    def setUp(self) -> None:
        self.user = get_user_model().objects.create_user("bill", "b@example.com", self.password, is_staff=True)
        self.login_url = reverse("admin:login")

    def _fail(self, username: str = "bill", times: int = 1, **headers: Any) -> Any:
        response = None
        for _ in range(times):
            response = self.client.post(
                self.login_url,
                {"username": username, "password": self.wrong_password},
                **headers,
            )
        return response

    def _sign_in(self, username: str = "bill", **headers: Any) -> Any:
        return self.client.post(self.login_url, {"username": username, "password": self.password}, **headers)

    def test_four_failures_still_allow_the_right_password(self) -> None:
        self.assertEqual(self._fail(times=4).status_code, 200)
        self.assertEqual(self._sign_in().status_code, 302)

    def test_the_fifth_failure_locks_even_the_right_password(self) -> None:
        response = self._fail(times=5)
        self.assertEqual(response.status_code, 429)
        self.assertContains(response, "Too many failed sign-ins", status_code=429)
        self.assertEqual(self._sign_in().status_code, 429)

    def test_username_case_does_not_dodge_the_lock(self) -> None:
        for name in ("bill", "Bill", "BILL", "bIll", "biLL"):
            self._fail(name)
        self.assertEqual(self._sign_in("Bill").status_code, 429)

    def test_other_users_are_not_locked(self) -> None:
        get_user_model().objects.create_user("ann", "a@example.com", self.password, is_staff=True)
        self._fail(times=5)
        self.assertEqual(self._sign_in("ann").status_code, 302)

    def test_a_success_clears_earlier_failures(self) -> None:
        self._fail(times=4)
        self.assertEqual(self._sign_in().status_code, 302)
        self.client.logout()
        self._fail(times=4)
        self.assertEqual(self._sign_in().status_code, 302)

    @override_settings(TRUST_X_REAL_IP=True)
    def test_behind_nginx_the_lock_is_per_client_address(self) -> None:
        self._fail(times=5, HTTP_X_REAL_IP="203.0.113.7")
        self.assertEqual(self._sign_in(HTTP_X_REAL_IP="203.0.113.7").status_code, 429)
        self.assertEqual(self._sign_in(HTTP_X_REAL_IP="198.51.100.2").status_code, 302)

    def test_the_header_is_ignored_unless_trusted(self) -> None:
        from django.test import RequestFactory

        from home.throttle import client_ip

        request = RequestFactory().post("/", HTTP_X_REAL_IP="203.0.113.7", REMOTE_ADDR="10.0.0.1")
        self.assertEqual(client_ip(request), "10.0.0.1")
        with self.settings(TRUST_X_REAL_IP=True):
            self.assertEqual(client_ip(request), "203.0.113.7")

    def _age_attempts(self, minutes: int) -> None:
        from datetime import timedelta

        from axes.models import AccessAttempt
        from django.db.models import F

        AccessAttempt.objects.update(attempt_time=F("attempt_time") - timedelta(minutes=minutes))

    def test_the_lock_lifts_after_fifteen_minutes(self) -> None:
        self._fail(times=5)
        self._age_attempts(14)
        self.assertEqual(self._sign_in().status_code, 429)
        self._age_attempts(2)
        self.assertEqual(self._sign_in().status_code, 302)

    def test_trying_again_while_locked_does_not_restart_the_fifteen_minutes(self) -> None:
        self._fail(times=5)
        self._age_attempts(10)
        self._fail()  # still locked out
        self._age_attempts(6)
        self.assertEqual(self._sign_in().status_code, 302)


class OwnerSessionTests(TestCase):
    password = "s3cret-pass"  # pragma: allowlist secret

    def test_signing_in_at_the_admin_lasts_two_weeks(self) -> None:
        get_user_model().objects.create_superuser("bill", "b@example.com", self.password)
        response = self.client.post(reverse("admin:login"), {"username": "bill", "password": self.password})
        self.assertEqual(response.status_code, 302)
        # A cookie with no max-age is dropped when the browser closes.
        self.assertEqual(response.cookies[settings.SESSION_COOKIE_NAME]["max-age"], 14 * 24 * 60 * 60)


class CaseInsensitiveLoginTests(TestCase):
    password = "s3cret-pass"  # pragma: allowlist secret

    def test_login_ignores_username_case(self) -> None:
        user = get_user_model().objects.create_user("bill", "b@example.com", self.password)
        self.assertEqual(_authenticate(username="Bill", password=self.password), user)
        self.assertEqual(_authenticate(username="bill", password=self.password), user)
        self.assertIsNone(_authenticate(username="Bill", password="wrong"))  # pragma: allowlist secret

    def test_login_refuses_ambiguous_case_duplicates(self) -> None:
        User = get_user_model()
        # The unique index makes such duplicates impossible; drop it (DDL rolls back with the test)
        # to check the backend's own refusal, kept as defence in depth.
        with connection.cursor() as cursor:
            cursor.execute("DROP INDEX auth_user_username_lower_uniq")
        User.objects.create_user("bill", "b@example.com", self.password)
        User.objects.create_user("BILL", "b2@example.com", self.password)
        with mock.patch("home.auth_backends.UserModel.set_password") as hasher:
            self.assertIsNone(_authenticate(username="Bill", password=self.password))
        hasher.assert_called_once()

    def test_usernames_unique_ignoring_case_in_database(self) -> None:
        User = get_user_model()
        User.objects.create_user("bill", "b@example.com", self.password)
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user("Bill", "b2@example.com", self.password)

    def test_backend_hides_password_from_error_reports(self) -> None:
        # Django's wrapper sets the marker when the method runs; coroutines are registered by code location.
        backend = CaseInsensitiveModelBackend()
        backend.authenticate(None, username="nobody", password=self.password)
        self.assertEqual(CaseInsensitiveModelBackend.authenticate.sensitive_variables, ("password",))
        code = CaseInsensitiveModelBackend.aauthenticate.__code__
        key = hash(f"{code.co_filename}:{code.co_firstlineno}")
        self.assertEqual(coroutine_functions_to_sensitive_variables.get(key), ("password",))

    def test_async_login_ignores_username_case(self) -> None:
        user = get_user_model().objects.create_user("bill", "b@example.com", self.password)
        found = async_to_sync(CaseInsensitiveModelBackend().aauthenticate)(
            None, username="Bill", password=self.password
        )
        self.assertEqual(found, user)

    def test_login_refuses_inactive_user(self) -> None:
        get_user_model().objects.create_user("gone", "g@example.com", self.password, is_active=False)
        self.assertIsNone(_authenticate(username="Gone", password=self.password))

    def test_unknown_user_still_runs_the_password_hasher(self) -> None:
        with mock.patch("home.auth_backends.UserModel.set_password") as hasher:
            self.assertIsNone(_authenticate(username="nobody", password=self.password))
        hasher.assert_called_once()
