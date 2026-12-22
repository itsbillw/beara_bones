"""Tests of the learning vault: accounts."""

import threading
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import Client, TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from learning.forms import InviteSignupForm
from learning.models import (
    LearningDirectory,
    LearningDocument,
    LearningInvite,
)

User = get_user_model()


class LearningAuthTests(TestCase):
    def test_vault_redirects_when_anonymous(self) -> None:
        response = self.client.get(reverse("learning:vault"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/learning/login/", response.url)

    def test_login_page_accessible(self) -> None:
        response = self.client.get(reverse("learning:login"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Remember me")

    def test_remember_me_extends_session(self) -> None:
        User.objects.create_user("remember", "r@example.com", "pass")
        response = self.client.post(
            reverse("learning:login"),
            {
                "username": "remember",
                "password": "pass",  # pragma: allowlist secret
                "remember_me": True,
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertGreater(self.client.session.get_expiry_age(), 86400)

    def test_logout_get_not_allowed(self) -> None:
        response = self.client.get(reverse("learning:logout"))
        self.assertEqual(response.status_code, 405)

    def test_logout_post_redirects_to_vault_then_login(self) -> None:
        user = User.objects.create_user("logoutuser", "l@example.com", "pass")
        self.client.force_login(user)
        response = self.client.post(reverse("learning:logout"))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("learning:vault"))
        follow = self.client.get(reverse("learning:vault"))
        self.assertEqual(follow.status_code, 302)
        self.assertIn("/learning/login/", follow.url)


class LearningInviteTests(TestCase):
    def setUp(self) -> None:
        self.staff = User.objects.create_superuser("staff", "staff@example.com", "pass")
        self.invite = LearningInvite.objects.create(
            email="learner@example.com",
            created_by=self.staff,
        )

    def test_valid_invite_signup(self) -> None:
        url = reverse("learning:join", kwargs={"token": self.invite.token})
        response = self.client.post(
            url,
            {
                "username": "learner",
                "email": "learner@example.com",
                "password1": "complex-pass-123",  # pragma: allowlist secret
                "password2": "complex-pass-123",  # pragma: allowlist secret
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("learning:vault"))
        self.assertTrue(User.objects.filter(username="learner").exists())
        self.invite.refresh_from_db()
        self.assertIsNotNone(self.invite.used_at)

    def test_used_invite_rejected(self) -> None:
        self.invite.used_at = timezone.now()
        self.invite.save()
        response = self.client.get(
            reverse("learning:join", kwargs={"token": self.invite.token}),
        )
        self.assertEqual(response.status_code, 400)

    def test_expired_invite_rejected(self) -> None:
        self.invite.expires_at = timezone.now() - timedelta(days=1)
        self.invite.save()
        response = self.client.get(
            reverse("learning:join", kwargs={"token": self.invite.token}),
        )
        self.assertEqual(response.status_code, 400)


class LearningIsolationTests(TestCase):
    def setUp(self) -> None:
        self.user_a = User.objects.create_user("alice", "a@example.com", "pass")
        self.user_b = User.objects.create_user("bob", "b@example.com", "pass")
        self.dir_a = LearningDirectory.objects.create(
            owner=self.user_a,
            name="Notes",
            slug="notes",
        )
        self.doc_a = LearningDocument.objects.create(
            owner=self.user_a,
            directory=self.dir_a,
            title="Alice Note",
            original_filename="alice.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="users/1/x/y_alice.md",
            size_bytes=10,
        )

    @patch("learning.views.documents.open_file", return_value=b"# Hello")
    def test_user_b_cannot_view_user_a_document(self, _mock_open: object) -> None:
        self.client.force_login(self.user_b)
        response = self.client.get(
            reverse("learning:document", kwargs={"doc_id": self.doc_a.id}),
        )
        self.assertEqual(response.status_code, 404)

    @patch("learning.views.documents.open_file", return_value=b"%PDF-1.4")
    def test_user_b_cannot_access_raw_file(self, _mock_open: object) -> None:
        self.doc_a.content_type = LearningDocument.ContentType.PDF
        self.doc_a.save()
        self.client.force_login(self.user_b)
        response = self.client.get(
            reverse("learning:document_raw", kwargs={"doc_id": self.doc_a.id}),
        )
        self.assertEqual(response.status_code, 404)

    def test_search_returns_only_owned_documents(self) -> None:
        self.client.force_login(self.user_b)
        response = self.client.get(reverse("learning:search"), {"q": "Alice"})
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Alice Note")


class InviteRaceTests(TransactionTestCase):
    """Two people signing up at once, on two connections: needs committed rows."""

    def test_two_signups_at_once_make_one_account(self) -> None:
        invite = LearningInvite.objects.create(email="new@example.com")
        url = reverse("learning:join", kwargs={"token": invite.token})
        both_checking = threading.Barrier(2)
        real_is_valid = InviteSignupForm.is_valid
        statuses: dict[str, int] = {}

        def is_valid(form: InviteSignupForm) -> bool:
            # Hold the first signup here until the second arrives. If the second is kept out, stop waiting.
            try:
                both_checking.wait(timeout=1)
            except threading.BrokenBarrierError:
                pass
            return real_is_valid(form)

        def sign_up(username: str) -> None:
            password = "a-long-Pass-phrase-93"  # pragma: allowlist secret
            data = {"username": username, "email": invite.email, "password1": password, "password2": password}
            try:
                statuses[username] = Client().post(url, data).status_code
            finally:
                connection.close()

        with patch.object(InviteSignupForm, "is_valid", is_valid):
            threads = [threading.Thread(target=sign_up, args=(name,)) for name in ("first", "second")]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(timeout=20)

        self.assertEqual(sorted(statuses.values()), [302, 400])
        (user,) = User.objects.all()
        self.assertEqual(statuses[user.get_username()], 302)
        invite.refresh_from_db()
        self.assertEqual(invite.used_by, user)
