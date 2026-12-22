"""Tests of the learning vault: views."""

import io
import uuid
import zipfile
from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from learning.models import (
    LearningDirectory,
    LearningDocument,
    LearningInvite,
)

User = get_user_model()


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
