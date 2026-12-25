"""Tests of the learning vault: vault."""

import io
import json
import uuid
import zipfile
from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from learning.models import (
    LearningActivity,
    LearningDirectory,
    LearningDocument,
    LearningStarred,
    LearningTag,
)

User = get_user_model()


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

    def test_starring_goes_back_only_to_a_page_of_this_site(self) -> None:
        directory = LearningDirectory.objects.create(owner=self.user, name="Docs", slug="docs")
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
        vault = reverse("learning:vault")
        here = f"http://testserver{reverse('learning:directory', kwargs={'dir_id': directory.id})}"
        for came_from, goes_to in ((here, here), ("https://elsewhere.example/", vault), ("//elsewhere.example", vault)):
            with self.subTest(came_from):
                response = self.client.post(url, HTTP_REFERER=came_from)
                self.assertRedirects(response, goes_to, fetch_redirect_response=False)
        self.assertRedirects(self.client.post(url), vault, fetch_redirect_response=False)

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
