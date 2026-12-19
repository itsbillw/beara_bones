"""Tests for the learning vault app."""

import io
import json
import tempfile
import uuid
import zipfile
from datetime import timedelta
from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, connection, transaction
from django.test import TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from learning.forms import InviteSignupForm
from learning.models import (
    LearningActivity,
    LearningDirectory,
    LearningDocument,
    LearningInvite,
    LearningStarred,
    LearningTag,
)
from learning.tree_utils import active_directory_path, build_directory_tree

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


class LearningTreeUtilsTests(TestCase):
    def setUp(self) -> None:
        self.user = User.objects.create_user("treeuser", "t@example.com", "pass")
        self.root = LearningDirectory.objects.create(
            owner=self.user,
            name="Root",
            slug="root",
        )
        self.child = LearningDirectory.objects.create(
            owner=self.user,
            name="Child",
            slug="child",
            parent=self.root,
        )

    def test_build_directory_tree_nests_children(self) -> None:
        dirs = list(LearningDirectory.objects.filter(owner=self.user))
        tree = build_directory_tree(dirs)
        self.assertEqual(len(tree), 1)
        self.assertEqual(tree[0].directory.id, self.root.id)
        self.assertEqual(len(tree[0].children), 1)
        self.assertEqual(tree[0].children[0].directory.id, self.child.id)

    def test_active_directory_path_includes_ancestors(self) -> None:
        path = active_directory_path(self.child)
        self.assertEqual(path, {self.root.id, self.child.id})


class LearningSearchTests(TransactionTestCase):
    """search on committed rows, as the site sees them"""

    def setUp(self) -> None:
        self.user = User.objects.create_user("vaultuser", "v@example.com", "pass")
        self.client.force_login(self.user)
        cache.clear()
        self.bob = User.objects.create_user("bob", "b@example.com", "pass")
        self._doc(self.user, "Python Basics", "python-basics.md")
        self._doc(self.user, "SQL Joins Explained", "joins.pdf")
        self._doc(self.bob, "Python Advanced", "advanced.md")

    def _doc(self, owner, title: str, filename: str) -> LearningDocument:
        directory, _ = LearningDirectory.objects.get_or_create(
            owner=owner,
            name="Docs",
            slug="docs",
        )
        document: LearningDocument = LearningDocument.objects.create(
            owner=owner,
            directory=directory,
            title=title,
            original_filename=filename,
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key=f"{owner.pk}-{filename}",
            size_bytes=10,
        )
        return document

    def _titles(self, query: str, **kwargs) -> list[str]:
        from learning.search_utils import search_documents

        return [d.title for d in search_documents(self.user, query, **kwargs)]

    def test_whole_word_match(self) -> None:
        self.assertEqual(self._titles("python"), ["Python Basics"])

    def test_prefix_match(self) -> None:
        self.assertEqual(self._titles("pyth"), ["Python Basics"])

    def test_filename_match(self) -> None:
        self.assertEqual(self._titles("joins.pdf"), ["SQL Joins Explained"])
        self._doc(self.user, "Week One", "lecture-notes_2024.md")
        for query in ("notes", "2024", "lecture-notes", "lecture_notes", "lect"):
            with self.subTest(query=query):
                self.assertEqual(self._titles(query), ["Week One"])

    def test_never_returns_other_users_documents(self) -> None:
        self.assertEqual(self._titles("advanced"), [])

    def test_empty_and_punctuation_queries_return_nothing(self) -> None:
        from learning.search_utils import search_documents

        for query in ("", "   ", "!!!"):
            with self.subTest(query=query):
                self.assertEqual(list(search_documents(self.user, query)), [])

    def test_punctuation_queries_do_not_error(self) -> None:
        for query in ('"', "-", "c++", "'; drop table x", '"python'):
            with self.subTest(query=query):
                self.assertIsInstance(self._titles(query), list)

    def test_results_ordered_by_title(self) -> None:
        self._doc(self.user, "Another Python", "another.md")
        self.assertEqual(self._titles("python"), ["Another Python", "Python Basics"])

    def test_limit_respected(self) -> None:
        self._doc(self.user, "Another Python", "another.md")
        self.assertEqual(len(self._titles("python", limit=1)), 1)

    def test_search_uses_index(self) -> None:
        from learning.search_utils import search_documents

        # The owner filter is selective on a tiny table, so give the planner a realistic one.
        directory = LearningDirectory.objects.get(owner=self.user, slug="docs")
        LearningDocument.objects.bulk_create(
            LearningDocument(
                owner=self.user,
                directory=directory,
                title=f"Filler {n}",
                original_filename=f"filler-{n}.md",
                content_type=LearningDocument.ContentType.MARKDOWN,
                storage_key=f"filler-{n}",
                size_bytes=10,
            )
            for n in range(500)
        )
        with connection.cursor() as cursor:
            cursor.execute("ANALYZE learning_learningdocument")
        sql, params = search_documents(self.user, "python").query.sql_with_params()
        with transaction.atomic(), connection.cursor() as cursor:
            cursor.execute("SET LOCAL enable_seqscan = off")
            cursor.execute("EXPLAIN " + sql, params)
            plan = "\n".join(row[0] for row in cursor.fetchall())
        self.assertIn("learning_document_search", plan)

    def test_search_finds_document(self) -> None:
        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Docs",
            slug="docs",
        )
        LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Unique Title XYZ",
            original_filename="unique.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="key",
            size_bytes=10,
        )
        response = self.client.get(reverse("learning:search"), {"q": "Unique"})
        self.assertContains(response, "Unique Title XYZ")


class DirectoryNameCaseTests(TestCase):
    """The database refuses folder names that differ only by case, as the old database did."""

    def setUp(self) -> None:
        self.user = User.objects.create_user("casey", "case@example.com", "pass")

    def _make(self, name: str, parent: LearningDirectory | None = None) -> LearningDirectory:
        folder: LearningDirectory = LearningDirectory.objects.create(
            owner=self.user, name=name, slug=name.lower(), parent=parent
        )
        return folder

    def test_directory_names_unique_ignoring_case(self) -> None:
        parent = self._make("Docs")
        self._make("Notes", parent)
        with self.assertRaises(IntegrityError), transaction.atomic():
            self._make("notes", parent)

    def test_same_name_different_case_allowed_in_other_parent(self) -> None:
        first = self._make("Docs")
        second = self._make("More")
        self._make("Notes", first)
        self._make("notes", second)
        self.assertEqual(LearningDirectory.objects.filter(name__iexact="notes").count(), 2)

    def test_name_taken_compares_lowered_names_like_the_constraint(self) -> None:
        # The Kelvin sign lower-cases to "k": the constraint, name_taken and zip imports must agree.
        self._make("Kilo")
        self.assertTrue(LearningDirectory.name_taken(self.user, None, "KILO"))
        self.assertTrue(LearningDirectory.name_taken(self.user, None, "\u212ailo"))

    def test_signup_refuses_username_differing_only_by_case(self) -> None:
        User.objects.create_user("bill", "b@example.com", "pass")
        form = InviteSignupForm(
            {
                "username": "Bill",
                "email": "x@example.com",
                "password1": "a-long-Pass-phrase-93",  # pragma: allowlist secret
                "password2": "a-long-Pass-phrase-93",  # pragma: allowlist secret
            }
        )
        self.assertFalse(form.is_valid())
        self.assertIn("username", form.errors)


class LearningVaultTests(TestCase):
    def setUp(self) -> None:
        self.user = User.objects.create_user("vaultuser", "v@example.com", "pass")
        self.client.force_login(self.user)
        cache.clear()

    def test_vault_renders_view_toggle_and_search(self) -> None:
        response = self.client.get(reverse("learning:vault"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "learning-view-toggle")
        self.assertContains(response, "learning-search-input")
        self.assertContains(response, "learning-tree")

    def test_vault_shows_recent_section(self) -> None:
        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Docs",
            slug="docs",
        )
        doc = LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Recent Doc",
            original_filename="recent.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="key",
            size_bytes=10,
        )
        LearningActivity.objects.create(user=self.user, document=doc)
        response = self.client.get(reverse("learning:vault"))
        self.assertContains(response, "Recent")
        self.assertContains(response, "Recent Doc")

    def test_vault_shows_starred_section(self) -> None:
        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Docs",
            slug="docs",
        )
        doc = LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Starred Doc",
            original_filename="star.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="key",
            size_bytes=10,
        )
        LearningStarred.objects.create(user=self.user, document=doc)
        response = self.client.get(reverse("learning:vault"))
        self.assertContains(response, "Starred")
        self.assertContains(response, "Starred Doc")

    def test_mkdir_creates_directory(self) -> None:
        response = self.client.post(reverse("learning:mkdir"), {"name": "Courses"})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            LearningDirectory.objects.filter(owner=self.user, name="Courses").exists(),
        )

    @patch("learning.views._helpers.save_file", return_value="users/1/dir/doc_test.md")
    def test_upload_markdown(self, _mock_save: object) -> None:
        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Docs",
            slug="docs",
        )
        content = b"# My note\n\nHello world."
        upload = SimpleUploadedFile("my-note.md", content, content_type="text/markdown")
        response = self.client.post(
            reverse("learning:upload"),
            {"directory_id": str(directory.id), "file": upload},
        )
        self.assertEqual(response.status_code, 302)
        doc = LearningDocument.objects.get(owner=self.user)
        self.assertTrue(doc.content_hash)

    @patch("learning.views._helpers.save_file", return_value="users/1/dir/doc_test.md")
    def test_upload_ajax_returns_json(self, _mock_save: object) -> None:
        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Docs",
            slug="docs",
        )
        upload = SimpleUploadedFile("note.md", b"# One", content_type="text/markdown")
        response = self.client.post(
            reverse("learning:upload"),
            {"directory_id": str(directory.id), "file": upload},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content)
        self.assertEqual(data["count"], 1)
        self.assertIn("results", data)
        self.assertEqual(data["results"][0]["status"], "ok")

    @patch("learning.views.uploads._save_uploaded_document")
    def test_upload_ajax_returns_duplicate_in_results(
        self,
        mock_save: MagicMock,
    ) -> None:
        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Docs",
            slug="docs-dup",
        )
        doc = LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Dup",
            original_filename="dup.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="dup-key",
            size_bytes=10,
        )
        mock_save.return_value = (doc, '"dup.md" looks like a duplicate.')
        upload = SimpleUploadedFile("dup.md", b"# Dup", content_type="text/markdown")
        response = self.client.post(
            reverse("learning:upload"),
            {"directory_id": str(directory.id), "file": upload},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content)
        self.assertEqual(data["results"][0]["status"], "duplicate")
        self.assertTrue(data["warnings"])

    @patch("learning.views.uploads._save_uploaded_document")
    def test_upload_hx_request_returns_file_rows(
        self,
        mock_save: MagicMock,
    ) -> None:
        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Uploads",
            slug="uploads",
        )
        doc = LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Uploaded",
            original_filename="new.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="upload-key",
            size_bytes=12,
        )
        mock_save.return_value = (doc, None)
        upload = SimpleUploadedFile("new.md", b"# New", content_type="text/markdown")
        response = self.client.post(
            reverse("learning:upload"),
            {"directory_id": str(directory.id), "file": upload},
            HTTP_HX_REQUEST="true",
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Uploaded")
        self.assertContains(response, f"doc-row-{doc.id}")
        self.assertContains(response, "upload-results-meta")

    @patch("learning.views.documents.open_file")
    def test_markdown_viewer_renders(self, mock_open: MagicMock) -> None:
        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Docs",
            slug="docs",
        )
        doc = LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Note",
            original_filename="note.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="key",
            size_bytes=20,
        )
        mock_open.return_value = b"# Title\n\nSome content."
        response = self.client.get(
            reverse("learning:document", kwargs={"doc_id": doc.id}),
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Title")
        self.assertTrue(
            LearningActivity.objects.filter(user=self.user, document=doc).exists(),
        )

    @patch("learning.storage.open_file")
    @patch("learning.views.documents.open_file")
    def test_wikilink_resolves(
        self,
        mock_views_open: MagicMock,
        mock_storage_open: MagicMock,
    ) -> None:
        cache.clear()
        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Docs",
            slug="docs",
        )
        target = LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Target Note",
            original_filename="target.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="target-key",
            size_bytes=10,
        )
        source = LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Source",
            original_filename="source.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="source-key",
            size_bytes=10,
        )

        def side_effect(key: str) -> bytes:
            return {
                "source-key": b"See [[Target Note]] for details.",
                "target-key": b"# Target",
            }[key]

        mock_views_open.side_effect = side_effect
        mock_storage_open.side_effect = side_effect
        response = self.client.get(
            reverse("learning:document", kwargs={"doc_id": source.id}),
        )
        self.assertEqual(response.status_code, 200)
        expected_url = reverse("learning:document", kwargs={"doc_id": target.id})
        self.assertContains(response, expected_url)

    @patch("learning.storage.open_file")
    @patch("learning.views.documents.open_file")
    def test_backlinks_shown(
        self,
        mock_views_open: MagicMock,
        mock_storage_open: MagicMock,
    ) -> None:
        cache.clear()
        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Docs",
            slug="docs",
        )
        target = LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Target Note",
            original_filename="target.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="target-key",
            size_bytes=10,
        )
        source = LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Source",
            original_filename="source.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="source-key",
            size_bytes=10,
        )

        def side_effect(key: str) -> bytes:
            return {
                "source-key": b"See [[Target Note]] for details.",
                "target-key": b"# Target body",
            }[key]

        mock_views_open.side_effect = side_effect
        mock_storage_open.side_effect = side_effect
        response = self.client.get(
            reverse("learning:document", kwargs={"doc_id": target.id}),
        )
        self.assertContains(response, "Linked from")
        self.assertContains(response, source.title)

    @patch("learning.views.documents.open_file", return_value=b"%PDF-1.4 fake")
    def test_pdf_viewer_page(self, _mock_open: object) -> None:
        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Papers",
            slug="papers",
        )
        doc = LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Paper",
            original_filename="paper.pdf",
            content_type=LearningDocument.ContentType.PDF,
            storage_key="pdf-key",
            size_bytes=100,
        )
        response = self.client.get(
            reverse("learning:document", kwargs={"doc_id": doc.id}),
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "pdf-viewer")
        self.assertContains(response, "pdf-toolbar")

    def _pdf_and_note(self) -> tuple[LearningDocument, LearningDocument]:
        directory = LearningDirectory.objects.create(owner=self.user, name="Papers", slug="papers")
        pdf = LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Paper",
            original_filename="paper.pdf",
            content_type=LearningDocument.ContentType.PDF,
            storage_key="pdf-key",
            size_bytes=100,
        )
        note = LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Reading notes",
            original_filename="notes.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="note-key",
            size_bytes=30,
        )
        return pdf, note

    @patch("learning.storage.open_file", return_value=b"# Notes\n\nSplit **beside** the PDF.")
    @patch("learning.views.documents.open_file", return_value=b"# Notes\n\nSplit **beside** the PDF.")
    def test_pdf_split_note_is_rendered_inline(self, *_mocks: object) -> None:
        """The note is rendered into the page: the site's CSP blocks iframes of itself."""
        pdf, note = self._pdf_and_note()
        response = self.client.get(
            reverse("learning:document", kwargs={"doc_id": pdf.id}),
            {"note": str(note.id)},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "learning-split-view")
        self.assertContains(response, "<strong>beside</strong>", html=True)
        self.assertNotContains(response, "<iframe")

    def test_pdf_split_note_ignores_bad_note_ids(self) -> None:
        """Garbage, unknown and non-markdown note ids show the PDF without a note."""
        pdf, _note = self._pdf_and_note()
        url = reverse("learning:document", kwargs={"doc_id": pdf.id})
        for note_id in ["not-a-uuid", str(uuid.uuid4()), str(pdf.id)]:
            with self.subTest(note_id=note_id):
                response = self.client.get(url, {"note": note_id})
                self.assertEqual(response.status_code, 200)
                self.assertNotContains(response, "learning-split-view")

    def test_pdf_progress_saved(self) -> None:
        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Papers",
            slug="papers",
        )
        doc = LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Paper",
            original_filename="paper.pdf",
            content_type=LearningDocument.ContentType.PDF,
            storage_key="pdf-key",
            size_bytes=100,
        )
        url = reverse("learning:document_progress", kwargs={"doc_id": doc.id})
        response = self.client.post(
            url,
            data=json.dumps({"page": 5}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        activity = LearningActivity.objects.get(user=self.user, document=doc)
        self.assertEqual(activity.last_page, 5)

    def test_pdf_progress_saved_from_viewer_form_post(self) -> None:
        """The viewer sends FormData with an X-CSRFToken header, under real CSRF checks."""
        from django.middleware.csrf import _get_new_csrf_string
        from django.test import Client

        directory = LearningDirectory.objects.create(owner=self.user, name="Papers", slug="papers")
        doc = LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Paper",
            original_filename="paper.pdf",
            content_type=LearningDocument.ContentType.PDF,
            storage_key="pdf-key",
            size_bytes=100,
        )
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        token = _get_new_csrf_string()
        client.cookies["csrftoken"] = token
        response = client.post(
            reverse("learning:document_progress", kwargs={"doc_id": doc.id}),
            data={"page": "7"},
            headers={"X-CSRFToken": token},
        )
        self.assertEqual(response.status_code, 200)
        activity = LearningActivity.objects.get(user=self.user, document=doc)
        self.assertEqual(activity.last_page, 7)

    def test_type_filter_pdf_only(self) -> None:
        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Docs",
            slug="docs",
        )
        LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="PDF Doc",
            original_filename="doc.pdf",
            content_type=LearningDocument.ContentType.PDF,
            storage_key="pdf",
            size_bytes=10,
        )
        LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="MD Doc",
            original_filename="doc.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="md",
            size_bytes=10,
        )
        response = self.client.get(
            reverse("learning:directory", kwargs={"dir_id": directory.id}),
            {"type": "pdf"},
        )
        self.assertContains(response, "PDF Doc")
        self.assertNotContains(response, "MD Doc")

    def test_tag_filter(self) -> None:
        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Docs",
            slug="docs",
        )
        tag = LearningTag.objects.create(owner=self.user, name="verbs", slug="verbs")
        tagged = LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Tagged",
            original_filename="tagged.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="tagged",
            size_bytes=10,
        )
        tagged.tags.add(tag)
        LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Untagged",
            original_filename="plain.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="plain",
            size_bytes=10,
        )
        response = self.client.get(
            reverse("learning:directory", kwargs={"dir_id": directory.id}),
            {"tag": "verbs"},
        )
        self.assertContains(response, "Tagged")
        self.assertNotContains(response, "Untagged")

    def test_document_meta_update(self) -> None:
        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Docs",
            slug="docs",
        )
        doc = LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Old Title",
            original_filename="note.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="key",
            size_bytes=10,
        )
        response = self.client.post(
            reverse("learning:document_meta", kwargs={"doc_id": doc.id}),
            {
                "title": "New Title",
                "language": "es",
                "topic": "verbs",
                "author": "Author",
                "difficulty": "beginner",
                "tag_names": "grammar, verbs",
            },
        )
        self.assertEqual(response.status_code, 302)
        doc.refresh_from_db()
        self.assertEqual(doc.title, "New Title")
        self.assertEqual(doc.language, "es")
        self.assertEqual(doc.tags.count(), 2)

    def test_star_toggle(self) -> None:
        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Docs",
            slug="docs",
        )
        doc = LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Doc",
            original_filename="doc.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="key",
            size_bytes=10,
        )
        url = reverse("learning:document_star", kwargs={"doc_id": doc.id})
        response = self.client.post(url, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(json.loads(response.content)["starred"])
        response = self.client.post(url, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertFalse(json.loads(response.content)["starred"])

    def test_document_star_htmx_returns_partial(self) -> None:
        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Docs",
            slug="docs",
        )
        doc = LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Doc",
            original_filename="doc.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="key",
            size_bytes=10,
        )
        url = reverse("learning:document_star", kwargs={"doc_id": doc.id})
        response = self.client.post(url, HTTP_HX_REQUEST="true")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, f"doc-row-{doc.id}")
        self.assertContains(response, "bi-star-fill")

    def test_document_meta_htmx_returns_204(self) -> None:
        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Docs",
            slug="docs-meta",
        )
        doc = LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Old Title",
            original_filename="note.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="key",
            size_bytes=10,
        )
        response = self.client.post(
            reverse("learning:document_meta", kwargs={"doc_id": doc.id}),
            {
                "title": "HTMX Title",
                "language": "en",
                "topic": "topic",
                "author": "Author",
                "difficulty": "beginner",
                "tag_names": "one",
            },
            HTTP_HX_REQUEST="true",
        )
        self.assertEqual(response.status_code, 204)
        doc.refresh_from_db()
        self.assertEqual(doc.title, "HTMX Title")

    @patch("learning.views.documents.overwrite_file", return_value=12)
    def test_markdown_edit_saves(self, _mock_overwrite: object) -> None:
        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Docs",
            slug="docs",
        )
        doc = LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Note",
            original_filename="note.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="key",
            size_bytes=10,
        )
        response = self.client.post(
            reverse("learning:document_edit", kwargs={"doc_id": doc.id}),
            {"content": "# Updated\n\nNew body."},
        )
        self.assertEqual(response.status_code, 302)
        doc.refresh_from_db()
        self.assertEqual(doc.size_bytes, 12)

    @patch("learning.views.documents.open_file", return_value=b"---\ntitle: Test\n---\n\n# Body")
    def test_frontmatter_displayed(self, _mock_open: object) -> None:
        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Docs",
            slug="docs",
        )
        doc = LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Note",
            original_filename="note.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="key",
            size_bytes=10,
        )
        response = self.client.get(
            reverse("learning:document", kwargs={"doc_id": doc.id}),
        )
        self.assertContains(response, "learning-frontmatter")

    def test_move_document(self) -> None:
        src = LearningDirectory.objects.create(owner=self.user, name="Src", slug="src")
        dst = LearningDirectory.objects.create(owner=self.user, name="Dst", slug="dst")
        doc = LearningDocument.objects.create(
            owner=self.user,
            directory=src,
            title="Doc",
            original_filename="doc.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="stable-key",
            size_bytes=10,
        )
        response = self.client.post(
            reverse("learning:document_move", kwargs={"doc_id": doc.id}),
            {"directory_id": str(dst.id)},
        )
        self.assertEqual(response.status_code, 302)
        doc.refresh_from_db()
        self.assertEqual(doc.directory_id, dst.id)
        self.assertEqual(doc.storage_key, "stable-key")

    def test_rename_directory(self) -> None:
        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Old",
            slug="old",
        )
        response = self.client.post(
            reverse("learning:directory_rename", kwargs={"dir_id": directory.id}),
            {"name": "New Name"},
        )
        self.assertEqual(response.status_code, 302)
        directory.refresh_from_db()
        self.assertEqual(directory.name, "New Name")

    def test_move_directory_into_descendant_blocked(self) -> None:
        parent = LearningDirectory.objects.create(
            owner=self.user,
            name="Parent",
            slug="parent",
        )
        child = LearningDirectory.objects.create(
            owner=self.user,
            name="Child",
            slug="child",
            parent=parent,
        )
        response = self.client.post(
            reverse("learning:directory_move", kwargs={"dir_id": parent.id}),
            {"directory_id": str(child.id)},
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        parent.refresh_from_db()
        self.assertIsNone(parent.parent_id)
        self.assertContains(response, "subfolder")

    @patch("learning.views._helpers.save_file", return_value="users/1/dir/doc_test.md")
    def test_duplicate_hash_warning(self, _mock_save: object) -> None:
        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Docs",
            slug="docs",
        )
        content = b"same content"
        upload1 = SimpleUploadedFile("one.md", content, content_type="text/markdown")
        self.client.post(
            reverse("learning:upload"),
            {"directory_id": str(directory.id), "file": upload1},
        )
        upload2 = SimpleUploadedFile("two.md", content, content_type="text/markdown")
        response = self.client.post(
            reverse("learning:upload"),
            {"directory_id": str(directory.id), "file": upload2},
            follow=True,
        )
        self.assertContains(response, "duplicate")

    @patch("learning.views._helpers.save_file", return_value="users/1/dir/imported.md")
    @patch("learning.views._helpers._maybe_generate_thumbnail")
    def test_zip_import(self, _thumb: object, _save: object) -> None:
        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Docs",
            slug="docs",
        )
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as zf:
            zf.writestr("sub/note.md", b"# Imported")
        buffer.seek(0)
        upload = SimpleUploadedFile(
            "vault.zip",
            buffer.read(),
            content_type="application/zip",
        )
        response = self.client.post(
            reverse("learning:directory_import_zip", kwargs={"dir_id": directory.id}),
            {"file": upload},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(LearningDocument.objects.filter(owner=self.user).count(), 1)
        self.assertTrue(
            LearningDirectory.objects.filter(owner=self.user, name="sub").exists(),
        )

    @patch("learning.storage.open_file", return_value=b"# Exported")
    def test_zip_export(self, _mock_open: object) -> None:
        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Export",
            slug="export",
        )
        LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Note",
            original_filename="note.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="key",
            size_bytes=10,
        )
        response = self.client.get(
            reverse("learning:directory_export_zip", kwargs={"dir_id": directory.id}),
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/zip")

    def test_cached_render_markdown_caches(self) -> None:
        from learning.markdown_utils import cached_render_markdown

        cache.clear()
        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Docs",
            slug="docs",
        )
        doc = LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Note",
            original_filename="note.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="key",
            size_bytes=20,
        )
        with patch(
            "learning.markdown_utils.md_lib.markdown",
            return_value="<p>Cached</p>",
        ) as mock_md:
            cached_render_markdown(doc, "# Body", [], {})
            cached_render_markdown(doc, "# Body", [], {})
            self.assertEqual(mock_md.call_count, 1)

    @patch("learning.views.documents.open_file", return_value=b"%PDF-1.4 fake")
    def test_split_view_note_param(self, _mock_open: object) -> None:
        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Papers",
            slug="papers",
        )
        pdf = LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Paper",
            original_filename="paper.pdf",
            content_type=LearningDocument.ContentType.PDF,
            storage_key="pdf-key",
            size_bytes=100,
        )
        note = LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Notes",
            original_filename="notes.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="note-key",
            size_bytes=10,
        )
        response = self.client.get(
            reverse("learning:document", kwargs={"doc_id": pdf.id}),
            {"note": str(note.id)},
        )
        self.assertContains(response, "learning-split-view")


class LearningStorageTests(TestCase):
    @override_settings(MEDIA_ROOT=tempfile.mkdtemp())  # nosec B108
    def test_local_save_and_open(self) -> None:
        from learning.storage import open_file, save_file

        with patch("learning.storage._object_store_available", return_value=False):
            key = save_file(
                1,
                str(uuid.uuid4()),
                str(uuid.uuid4()),
                "test.md",
                io.BytesIO(b"hello"),
            )
            data = open_file(key)
        self.assertEqual(data, b"hello")

    @override_settings(MEDIA_ROOT=tempfile.mkdtemp())  # nosec B108
    def test_thumbnail_save(self) -> None:
        from learning.storage import open_file, save_thumbnail

        with patch("learning.storage._object_store_available", return_value=False):
            key = save_thumbnail(str(uuid.uuid4()), b"\x89PNG")
            data = open_file(key)
        self.assertEqual(data, b"\x89PNG")


class LearningMarkdownUtilsTests(TestCase):
    """Unit tests for markdown rendering helpers."""

    def setUp(self) -> None:
        self.user = User.objects.create_user("mduser", "md@example.com", "pass")

    def test_split_and_strip_frontmatter(self) -> None:
        from learning.markdown_utils import split_frontmatter, strip_frontmatter

        meta, body = split_frontmatter("---\ntitle: Hi\n---\n\n# Body")
        self.assertEqual(meta["title"], "Hi")
        self.assertIn("# Body", body)
        self.assertEqual(strip_frontmatter("---\nx: 1\n---\nText"), "Text")

    def test_resolve_wikilinks_resolves_and_marks_missing(self) -> None:
        from learning.markdown_utils import resolve_wikilinks

        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Docs",
            slug="docs",
        )
        doc = LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Target",
            original_filename="target.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="k",
            size_bytes=1,
        )
        url = reverse("learning:document", kwargs={"doc_id": doc.id})
        html = resolve_wikilinks(
            "See [[Target]] and [[Missing]]",
            {"target": url},
            {"target": "Preview text"},
        )
        self.assertIn(f'href="{url}"', html)
        self.assertIn("wikilink-missing", html)
        self.assertIn('data-preview="Preview text"', html)

    def test_preview_snippet_truncates_long_text(self) -> None:
        from learning.markdown_utils import _preview_snippet

        long_text = "word " * 80
        snippet = _preview_snippet(long_text, limit=40)
        self.assertLessEqual(len(snippet), 40)
        self.assertTrue(snippet.endswith("…"))

    def test_render_markdown_sanitizes_output(self) -> None:
        from learning.markdown_utils import render_markdown

        html = render_markdown("<script>x</script>\n\n**bold**", [])
        self.assertNotIn("<script>", html)
        self.assertIn("<strong>bold</strong>", html)

    def test_render_markdown_cached_uses_cache(self) -> None:
        from learning.markdown_utils import render_markdown_cached

        cache.clear()
        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Docs",
            slug="docs",
        )
        doc = LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Note",
            original_filename="note.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="k",
            size_bytes=1,
        )
        with patch(
            "learning.markdown_utils.render_markdown",
            return_value="<p>Cached</p>",
        ) as mock_render:
            render_markdown_cached(doc, [], "# Body")
            render_markdown_cached(doc, [], "# Body")
            mock_render.assert_called_once()

    def test_build_preview_index_from_raw_contents(self) -> None:
        from learning.markdown_utils import build_preview_index

        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Docs",
            slug="docs",
        )
        doc = LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Note",
            original_filename="note.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="k",
            size_bytes=1,
        )
        previews = build_preview_index([doc], {str(doc.id): "# Hello world"})
        self.assertIn("note", previews)

    @patch("learning.storage.open_file", return_value=b"Link [[Target]]")
    def test_find_backlinks(self, _mock_open: object) -> None:
        from learning.markdown_utils import find_backlinks

        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Docs",
            slug="docs",
        )
        target = LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Target",
            original_filename="target.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="target",
            size_bytes=1,
        )
        source = LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Source",
            original_filename="source.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="source",
            size_bytes=1,
        )
        backlinks = find_backlinks(target, [source, target])
        self.assertEqual(backlinks, [source])

    def test_find_backlinks_with_contents(self) -> None:
        from learning.markdown_utils import find_backlinks_with_contents

        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Docs",
            slug="docs",
        )
        target = LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Target",
            original_filename="target.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="target",
            size_bytes=1,
        )
        source = LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Source",
            original_filename="source.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="source",
            size_bytes=1,
        )
        raw = {str(source.id): "See [[Target]]"}
        backlinks = find_backlinks_with_contents(target, [source, target], raw)
        self.assertEqual(backlinks, [source])

    @patch("learning.storage.open_file", side_effect=FileNotFoundError)
    def test_get_user_markdown_raw_contents_skips_missing(
        self,
        _mock_open: object,
    ) -> None:
        from learning.markdown_utils import get_user_markdown_raw_contents

        cache.clear()
        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Docs",
            slug="docs",
        )
        doc = LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Note",
            original_filename="note.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="missing",
            size_bytes=1,
            content_hash="abc",
        )
        raw = get_user_markdown_raw_contents(self.user.id, [doc])
        self.assertEqual(raw, {})


class LearningTemplateTagTests(TestCase):
    def test_filesizeformat_bytes(self) -> None:
        from learning.templatetags.learning_tags import filesizeformat_bytes

        self.assertEqual(filesizeformat_bytes(0), "0 B")
        self.assertEqual(filesizeformat_bytes(512), "512 B")
        self.assertEqual(filesizeformat_bytes(2048), "2.0 KB")
        self.assertEqual(filesizeformat_bytes(5 * 1024 * 1024), "5.0 MB")
        self.assertEqual(filesizeformat_bytes(True), "—")
        self.assertEqual(filesizeformat_bytes("nope"), "—")
        self.assertEqual(filesizeformat_bytes(-1), "—")


class LearningThumbnailTests(TestCase):
    def test_generate_pdf_thumbnail_success(self) -> None:
        import sys

        from learning.thumbnail_utils import generate_pdf_thumbnail

        mock_pdfium = MagicMock()
        mock_page = MagicMock()
        mock_bitmap = MagicMock()
        mock_pil = MagicMock()
        mock_pdf = MagicMock()
        mock_pdf.__len__.return_value = 1
        mock_pdf.__getitem__.return_value = mock_page
        mock_pdfium.PdfDocument.return_value = mock_pdf
        mock_page.render.return_value = mock_bitmap
        mock_bitmap.to_pil.return_value = mock_pil

        def save_png(buffer, format="PNG"):
            buffer.write(b"\x89PNG")

        mock_pil.save.side_effect = save_png
        with patch.dict(sys.modules, {"pypdfium2": mock_pdfium}):
            png = generate_pdf_thumbnail(b"%PDF-1.4")
        self.assertEqual(png, b"\x89PNG")

    def test_generate_pdf_thumbnail_empty_pdf(self) -> None:
        import sys

        from learning.thumbnail_utils import generate_pdf_thumbnail

        mock_pdfium = MagicMock()
        mock_pdf = MagicMock()
        mock_pdf.__len__.return_value = 0
        mock_pdfium.PdfDocument.return_value = mock_pdf
        with patch.dict(sys.modules, {"pypdfium2": mock_pdfium}):
            self.assertIsNone(generate_pdf_thumbnail(b"%PDF-1.4"))

    def test_generate_pdf_thumbnail_handles_render_error(self) -> None:
        import sys

        from learning.thumbnail_utils import generate_pdf_thumbnail

        mock_pdfium = MagicMock()
        mock_pdfium.PdfDocument.side_effect = RuntimeError("bad pdf")
        with (
            patch.dict(sys.modules, {"pypdfium2": mock_pdfium}),
            patch("learning.thumbnail_utils.logger.warning") as mock_warning,
        ):
            self.assertIsNone(generate_pdf_thumbnail(b"not-a-pdf"))
        mock_warning.assert_called_once()


class LearningStorageExtendedTests(TestCase):
    @override_settings(MEDIA_ROOT=tempfile.mkdtemp())  # nosec B108
    def test_overwrite_file_updates_bytes(self) -> None:
        from learning.storage import open_file, overwrite_file, save_file

        with patch("learning.storage._object_store_available", return_value=False):
            key = save_file(
                1,
                str(uuid.uuid4()),
                str(uuid.uuid4()),
                "a.md",
                io.BytesIO(b"v1"),
            )
            size = overwrite_file(key, io.BytesIO(b"updated"))
            self.assertEqual(size, 7)
            self.assertEqual(open_file(key), b"updated")

    @override_settings(MEDIA_ROOT=tempfile.mkdtemp())  # nosec B108
    def test_delete_file_removes_local_copy(self) -> None:
        from learning.storage import delete_file, open_file, save_file

        with patch("learning.storage._object_store_available", return_value=False):
            key = save_file(
                1,
                str(uuid.uuid4()),
                str(uuid.uuid4()),
                "del.md",
                io.BytesIO(b"x"),
            )
            delete_file(key)
            with self.assertRaises(FileNotFoundError):
                open_file(key)

    @patch("football.object_store.get_bytes_object", return_value=b"remote")
    @patch("football.object_store.get_s3_client")
    @patch("learning.storage._object_store_available", return_value=True)
    def test_open_file_reads_from_object_store(
        self,
        _mock_avail: MagicMock,
        mock_client_fn: MagicMock,
        _mock_get_bytes: MagicMock,
    ) -> None:
        from learning.storage import open_file

        mock_client_fn.return_value = MagicMock()
        data = open_file("users/1/x/y.md")
        self.assertEqual(data, b"remote")

    @patch("football.object_store.get_s3_client")
    @patch("learning.storage._object_store_available", return_value=True)
    def test_delete_file_removes_remote_object(
        self,
        _mock_avail: MagicMock,
        mock_client_fn: MagicMock,
    ) -> None:
        from learning.storage import delete_file

        mock_client = MagicMock()
        mock_client_fn.return_value = mock_client
        delete_file("users/1/x/y.md")
        mock_client.remove_object.assert_called_once()


class LearningThemeTests(TestCase):
    def test_login_page_has_theme_support(self) -> None:
        response = self.client.get(reverse("learning:login"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'data-theme-choice="light"')
        self.assertContains(response, 'data-theme-choice="dark"')

    def test_join_page_has_theme_support(self) -> None:
        staff = User.objects.create_superuser("staff2", "s2@example.com", "pass")
        invite = LearningInvite.objects.create(
            email="join@example.com",
            created_by=staff,
        )
        response = self.client.get(
            reverse("learning:join", kwargs={"token": invite.token}),
        )
        self.assertContains(response, 'data-theme-choice="light"')
        self.assertContains(response, 'data-theme-choice="dark"')


class LearningViewExtendedTests(TestCase):
    def setUp(self) -> None:
        self.user = User.objects.create_user("extuser", "ext@example.com", "pass")
        self.client.force_login(self.user)

    def test_note_titles_api(self) -> None:
        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Docs",
            slug="docs",
        )
        LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Alpha",
            original_filename="alpha.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="a",
            size_bytes=1,
        )
        response = self.client.get(reverse("learning:note_titles_api"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["titles"], ["Alpha"])

    @patch("learning.views._helpers.save_file", return_value="users/1/dir/new.md")
    def test_create_note_from_template(self, _mock_save: object) -> None:
        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Docs",
            slug="docs",
        )
        response = self.client.post(
            reverse("learning:create_note"),
            {
                "directory_id": str(directory.id),
                "title": "My Note",
                "template": "blank",
            },
        )
        self.assertEqual(response.status_code, 302)
        doc = LearningDocument.objects.get(owner=self.user, title="My Note")
        self.assertIn("/edit/", response.url)
        self.assertEqual(doc.content_type, LearningDocument.ContentType.MARKDOWN)

    @patch("learning.views.documents.delete_file")
    def test_document_delete(self, mock_delete: MagicMock) -> None:
        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Docs",
            slug="docs",
        )
        doc = LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Delete Me",
            original_filename="del.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="del-key",
            size_bytes=1,
        )
        response = self.client.post(
            reverse("learning:document_delete", kwargs={"doc_id": doc.id}),
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(LearningDocument.objects.filter(id=doc.id).exists())
        mock_delete.assert_called()

    def test_document_rename(self) -> None:
        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Docs",
            slug="docs",
        )
        doc = LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Old",
            original_filename="old.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="k",
            size_bytes=1,
        )
        response = self.client.post(
            reverse("learning:document_rename", kwargs={"doc_id": doc.id}),
            {"title": "Renamed"},
        )
        self.assertEqual(response.status_code, 302)
        doc.refresh_from_db()
        self.assertEqual(doc.title, "Renamed")

    @patch("learning.views.documents.open_file", return_value=b"# Raw")
    def test_document_edit_get(self, _mock_open: object) -> None:
        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Docs",
            slug="docs",
        )
        doc = LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Edit",
            original_filename="edit.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="k",
            size_bytes=1,
        )
        response = self.client.get(
            reverse("learning:document_edit", kwargs={"doc_id": doc.id}),
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "# Raw")

    @patch("learning.views.documents.open_file", return_value=b"%PDF-1.4")
    def test_document_raw_pdf(self, _mock_open: object) -> None:
        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Docs",
            slug="docs",
        )
        doc = LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Paper",
            original_filename="paper.pdf",
            content_type=LearningDocument.ContentType.PDF,
            storage_key="pdf",
            size_bytes=10,
        )
        response = self.client.get(
            reverse("learning:document_raw", kwargs={"doc_id": doc.id}),
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")

    @patch("learning.views.documents.open_file")
    @patch("learning.views._helpers.generate_pdf_thumbnail", return_value=b"\x89PNG")
    @patch("learning.views._helpers.save_thumbnail", return_value="thumbnails/x.png")
    def test_document_thumbnail_generates_on_demand(
        self,
        _mock_save: MagicMock,
        _mock_thumb: MagicMock,
        mock_open: MagicMock,
    ) -> None:
        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Docs",
            slug="docs",
        )
        doc = LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Paper",
            original_filename="paper.pdf",
            content_type=LearningDocument.ContentType.PDF,
            storage_key="pdf-key",
            size_bytes=10,
        )

        def side_effect(key: str) -> bytes:
            if key.startswith("thumbnails/"):
                return b"\x89PNG"
            return b"%PDF-1.4"

        mock_open.side_effect = side_effect
        response = self.client.get(
            reverse("learning:document_thumbnail", kwargs={"doc_id": doc.id}),
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/png")

    def test_directory_move_success(self) -> None:
        child = LearningDirectory.objects.create(
            owner=self.user,
            name="Child",
            slug="child",
        )
        target = LearningDirectory.objects.create(
            owner=self.user,
            name="Target",
            slug="target",
        )
        response = self.client.post(
            reverse("learning:directory_move", kwargs={"dir_id": child.id}),
            {"directory_id": str(target.id)},
        )
        self.assertEqual(response.status_code, 302)
        child.refresh_from_db()
        self.assertEqual(child.parent_id, target.id)

    def test_vault_sort_by_date(self) -> None:
        directory = LearningDirectory.objects.create(
            owner=self.user,
            name="Docs",
            slug="docs",
        )
        LearningDocument.objects.create(
            owner=self.user,
            directory=directory,
            title="Zebra",
            original_filename="z.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="z",
            size_bytes=1,
        )
        response = self.client.get(
            reverse("learning:directory", kwargs={"dir_id": directory.id}),
            {"sort": "date"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Zebra")


class SearchUtilsTests(TestCase):
    """Document search helpers."""

    def setUp(self) -> None:
        self.user = User.objects.create_user("searcher", "s@example.com", "pass")

    def test_search_empty_query_returns_none(self) -> None:
        from learning.search_utils import search_documents

        self.assertEqual(search_documents(self.user, "").count(), 0)
        self.assertEqual(search_documents(self.user, "   ").count(), 0)


class VaultBadInputTests(TestCase):
    """Bad ids and clashing folder names get a 404 or a message, never a 500."""

    def setUp(self) -> None:
        self.user = User.objects.create_user("clash", "c@example.com", "pass")
        self.client.force_login(self.user)
        self.docs = LearningDirectory.objects.create(owner=self.user, name="Docs", slug="docs")

    def _folder(self, name: str, parent: LearningDirectory | None = None) -> LearningDirectory:
        folder: LearningDirectory = LearningDirectory.objects.create(
            owner=self.user,
            name=name,
            slug=name.lower(),
            parent=parent,
        )
        return folder

    def _names(self, parent: LearningDirectory | None) -> list[str]:
        return sorted(LearningDirectory.objects.filter(owner=self.user, parent=parent).values_list("name", flat=True))

    def test_malformed_folder_ids_are_not_found(self) -> None:
        cases = {
            "learning:mkdir": {"name": "New", "parent_id": "not-a-uuid"},
            "learning:upload": {"directory_id": "not-a-uuid"},
            "learning:create_note": {"directory_id": "12345", "template": "blank", "title": "T"},
        }
        for url_name, data in cases.items():
            with self.subTest(url_name):
                self.assertEqual(self.client.post(reverse(url_name), data).status_code, 404)

    def test_mkdir_refuses_a_name_already_used_in_that_folder(self) -> None:
        self._folder("Spanish", parent=self.docs)
        response = self.client.post(
            reverse("learning:mkdir"),
            {"name": "spanish", "parent_id": str(self.docs.id)},
            follow=True,
        )
        self.assertContains(response, "A folder called “spanish” already exists here.")
        self.assertEqual(self._names(self.docs), ["Spanish"])

    def test_mkdir_refuses_a_name_already_used_at_the_top_level(self) -> None:
        response = self.client.post(reverse("learning:mkdir"), {"name": "Docs"}, follow=True)
        self.assertContains(response, "A folder called “Docs” already exists here.")
        self.assertEqual(self._names(None), ["Docs"])

    def test_mkdir_reports_a_clash_the_name_check_missed(self) -> None:
        # Another request creates the folder between the check and the save.
        self._folder("Spanish", parent=self.docs)
        with patch.object(LearningDirectory, "name_taken", return_value=False):
            response = self.client.post(
                reverse("learning:mkdir"),
                {"name": "Spanish", "parent_id": str(self.docs.id)},
                follow=True,
            )
        self.assertContains(response, "A folder called “Spanish” already exists here.")
        self.assertEqual(self._names(self.docs), ["Spanish"])

    def test_mkdir_allows_a_name_used_in_another_folder(self) -> None:
        self._folder("Spanish", parent=self.docs)
        self.client.post(reverse("learning:mkdir"), {"name": "Spanish"})
        self.assertEqual(self._names(None), ["Docs", "Spanish"])

    def test_rename_refuses_a_sibling_name(self) -> None:
        self._folder("Spanish", parent=self.docs)
        french = self._folder("French", parent=self.docs)
        response = self.client.post(
            reverse("learning:directory_rename", kwargs={"dir_id": french.id}),
            {"name": "Spanish"},
            follow=True,
        )
        self.assertContains(response, "A folder called “Spanish” already exists here.")
        self.assertEqual(self._names(self.docs), ["French", "Spanish"])

    def test_rename_allows_changing_only_the_case(self) -> None:
        french = self._folder("french", parent=self.docs)
        self.client.post(reverse("learning:directory_rename", kwargs={"dir_id": french.id}), {"name": "French"})
        self.assertEqual(self._names(self.docs), ["French"])

    def test_move_refuses_a_folder_holding_one_of_the_same_name(self) -> None:
        archive = self._folder("Archive")
        self._folder("Spanish", parent=archive)
        spanish = self._folder("Spanish", parent=self.docs)
        response = self.client.post(
            reverse("learning:directory_move", kwargs={"dir_id": spanish.id}),
            {"directory_id": str(archive.id)},
            follow=True,
        )
        self.assertContains(response, "A folder called “Spanish” already exists there.")
        spanish.refresh_from_db()
        self.assertEqual(spanish.parent_id, self.docs.id)

    def _zip(self, *names: str) -> SimpleUploadedFile:
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as zf:
            for name in names:
                zf.writestr(name, f"# {name}".encode())
        return SimpleUploadedFile("vault.zip", buffer.getvalue(), content_type="application/zip")

    @patch("learning.views._helpers.save_file", side_effect=lambda *args, **kwargs: f"key-{uuid.uuid4()}")
    @patch("learning.views._helpers._maybe_generate_thumbnail")
    def test_zip_import_puts_files_into_existing_folders(self, *_mocks: object) -> None:
        spanish = self._folder("Spanish", parent=self.docs)
        response = self.client.post(
            reverse("learning:directory_import_zip", kwargs={"dir_id": self.docs.id}),
            {"file": self._zip("spanish/verbs.md", "Spanish/Notes/nouns.md")},
            follow=True,
        )
        self.assertContains(response, "Imported 2 file(s) and 1 folder(s).")
        self.assertEqual(self._names(self.docs), ["Spanish"])
        self.assertEqual(self._names(spanish), ["Notes"])
        self.assertEqual(
            sorted(
                LearningDocument.objects.filter(directory__in=[spanish, *spanish.children.all()]).values_list(
                    "original_filename",
                    flat=True,
                )
            ),
            ["nouns.md", "verbs.md"],
        )

    @patch("learning.views._helpers.save_file", side_effect=OSError("No space left on device"))
    @patch("learning.views._helpers._maybe_generate_thumbnail")
    def test_zip_import_logs_an_unexpected_failure(self, *_mocks: object) -> None:
        with self.assertLogs("learning.views.directories", level="ERROR") as logs:
            response = self.client.post(
                reverse("learning:directory_import_zip", kwargs={"dir_id": self.docs.id}),
                {"file": self._zip("verbs.md")},
                follow=True,
            )
        self.assertContains(response, "Could not import zip file.")
        self.assertIn("OSError: No space left on device", "\n".join(logs.output))
