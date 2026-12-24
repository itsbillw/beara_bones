"""Tests of the learning vault: views."""

import io
import tempfile
import time
import uuid
import zipfile
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils.html import escape
from home import error_alerts, file_store
from home.tests.fake_store import fake_store, s3_error
from urllib3.exceptions import MaxRetryError

from football.object_store import StoreTrouble
from learning import storage
from learning.models import (
    LearningDirectory,
    LearningDocument,
    LearningInvite,
)
from learning.views._helpers import _save_uploaded_document

User = get_user_model()

HIDDEN_CHARACTER = "File name has a hidden character that can't be used. Rename that file and try again."

_real_save = LearningDocument.save


def _fail_when_saving_the_preview(document: LearningDocument, *args: Any, **kwargs: Any) -> None:
    if kwargs.get("update_fields") == ["thumbnail_key"]:
        raise OSError("connection lost")
    _real_save(document, *args, **kwargs)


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
        with (
            self.assertLogs("learning.views.directories", level="ERROR") as logs,
            patch("learning.views.directories.page_failed") as alert,
        ):
            response = self.client.post(
                reverse("learning:directory_import_zip", kwargs={"dir_id": self.docs.id}),
                {"file": self._zip("verbs.md")},
                follow=True,
            )
        self.assertContains(response, "Could not import zip file.")
        self.assertIn("OSError: No space left on device", "\n".join(logs.output))
        alert.assert_called_once()

    def _import(self, upload: SimpleUploadedFile) -> Any:
        return self.client.post(
            reverse("learning:directory_import_zip", kwargs={"dir_id": self.docs.id}), {"file": upload}, follow=True
        )

    def _stored(self, media: str) -> list[str]:
        return sorted(path.name for path in Path(media).rglob("*") if path.is_file())

    def test_a_zip_import_that_fails_halfway_leaves_nothing_behind(self) -> None:
        kept = self._folder("Kept", parent=self.docs)
        real_save = storage.save_file

        def fail_on_third(*args: Any) -> str:
            if args[3] == "three.md":
                raise OSError("No space left on device")
            return real_save(*args)

        with (
            tempfile.TemporaryDirectory() as media,
            override_settings(MEDIA_ROOT=media),
            patch("learning.storage._object_store_available", return_value=False),
        ):
            self._import(self._zip("Kept/before.md"))
            before = self._stored(media)
            self.assertEqual(len(before), 1)
            with (
                patch("learning.views._helpers.save_file", side_effect=fail_on_third),
                self.assertLogs("learning.views.directories", level="ERROR"),
            ):
                response = self._import(self._zip("New/one.md", "Kept/two.md", "New/three.md", "four.md"))
            self.assertContains(response, "Could not import zip file.")
            self.assertEqual(self._stored(media), before)

        self.assertEqual(self._names(self.docs), ["Kept"])
        self.assertEqual([d.original_filename for d in LearningDocument.objects.all()], ["before.md"])
        self.assertEqual(LearningDocument.objects.get().directory, kept)

    def test_a_refused_file_in_a_zip_leaves_nothing_behind(self) -> None:
        with (
            tempfile.TemporaryDirectory() as media,
            override_settings(MEDIA_ROOT=media),
            patch("learning.storage._object_store_available", return_value=False),
            patch("learning.zip_utils.validate_upload_file", side_effect=[None, ValidationError("Too big.")]),
        ):
            self.assertContains(self._import(self._zip("New/one.md", "New/two.md")), "Too big.")
            self.assertEqual(self._stored(media), [])
        self.assertEqual(self._names(self.docs), [])
        self.assertFalse(LearningDocument.objects.exists())

    def _refusal(self, shown: str, reason: str) -> str:
        return f'Nothing was imported. The file "{shown}" in the zip was refused: {reason}'

    def _assert_import_refused(self, name: str, message: str) -> None:
        with (
            tempfile.TemporaryDirectory() as media,
            override_settings(MEDIA_ROOT=media),
            patch("learning.storage._object_store_available", return_value=False),
        ):
            response = self._import(self._zip("New/one.md", f"New/{name}"))
            self.assertEqual([(m.level_tag, m.message) for m in response.context["messages"]], [("error", message)])
            self.assertEqual(self._stored(media), [])
        self.assertEqual(self._names(self.docs), [])
        self.assertFalse(LearningDocument.objects.exists())

    def test_a_file_in_a_zip_with_too_long_a_name_is_refused(self) -> None:
        for letter in ("a", "漢"):
            with self.subTest(letter=letter):
                message = self._refusal(letter * 39 + "…", "File name too long. Maximum length is 255 characters.")
                self._assert_import_refused(letter * 252 + ".pdf", message)

    def test_a_file_in_a_zip_with_a_hidden_character_in_its_name_is_refused(self) -> None:
        for character in ("\x01", "\n", "\x7f", "\x85", "\ufffe", "\uffff"):
            with self.subTest(character=ascii(character)):
                self._assert_import_refused(f"one{character}two.md", self._refusal("one?two.md", HIDDEN_CHARACTER))

    def test_a_refusal_of_a_file_in_a_zip_shows_at_most_40_characters_of_its_name(self) -> None:
        fits = "\x01" + "a" * 36 + ".md"
        self._assert_import_refused(fits, self._refusal("?" + "a" * 36 + ".md", HIDDEN_CHARACTER))
        self._assert_import_refused("a" + fits, self._refusal("a?" + "a" * 36 + ".…", HIDDEN_CHARACTER))

    def test_every_refusal_of_a_file_in_a_zip_names_the_file(self) -> None:
        self._assert_import_refused("notes..md", self._refusal("notes..md", "Invalid filename."))

    def test_html_in_the_name_of_a_refused_file_is_shown_as_text(self) -> None:
        """The message of a page without JavaScript. The browser tests have the one with it."""
        response = self._import(self._zip("<b>one<b>\x01two.md"))
        self.assertContains(response, escape(self._refusal("<b>one<b>?two.md", HIDDEN_CHARACTER)))
        self.assertNotContains(response, "<b>one")

    def test_a_script_gets_the_refusal_as_json(self) -> None:
        response = self.client.post(
            reverse("learning:directory_import_zip", kwargs={"dir_id": self.docs.id}),
            {"file": self._zip("<b>one<b>\x01two.md")},
            headers={"X-Requested-With": "XMLHttpRequest"},
        )
        self.assertEqual((response.status_code, response["Content-Type"]), (400, "application/json"))
        message = self._refusal("<b>one<b>?two.md", HIDDEN_CHARACTER)
        self.assertEqual(response.json(), {"status": "error", "message": message})

    def test_a_file_in_a_zip_may_have_a_long_or_a_japanese_name(self) -> None:
        # The first has 255 characters, but 759 bytes. The second has a wide space, which isn't a control character.
        names = ["漢" * 252 + ".md", "読書\u3000ノート.md"]
        with fake_store() as asked:
            response = self._import(self._zip(*names))
        self.assertContains(response, "Imported 2 file(s) and 0 folder(s).")
        kept = LearningDocument.objects.values_list("original_filename", flat=True)
        self.assertCountEqual(kept, names)
        self.assertEqual(len([question for question in asked if question.startswith("PUT")]), 2)

    def test_a_file_cut_off_while_it_is_written_is_removed(self) -> None:
        def cut_off(path: Path, data: bytes) -> int:
            with path.open("wb") as file:
                file.write(data[:3])
            raise OSError("No space left on device")

        with (
            tempfile.TemporaryDirectory() as media,
            override_settings(MEDIA_ROOT=media),
            patch("learning.storage._object_store_available", return_value=False),
            patch.object(Path, "write_bytes", cut_off),
        ):
            with self.assertRaisesMessage(OSError, "No space left on device"):
                _save_uploaded_document(self.user, self.docs, ContentFile(b"# Note", name="note.md"))
            self.assertEqual(self._stored(media), [])

    def test_undoing_an_import_gives_up_when_the_store_is_down(self) -> None:
        """Each try against a store that is down takes seconds, and an import can hold 500 files."""
        client = MagicMock()
        client.put_object.side_effect = [None, None, None, OSError("connection refused")]
        client.remove_object.side_effect = OSError("connection refused")
        with (
            patch("learning.storage._object_store_available", return_value=True),
            patch("football.object_store.get_s3_client", return_value=client),
            self.assertLogs("learning", level="ERROR") as logs,
        ):
            response = self._import(self._zip("one.md", "two.md", "three.md", "four.md"))
        self.assertContains(response, "Could not import zip file.")
        # One try for the file that failed, and one for the three before it.
        self.assertEqual(client.remove_object.call_count, 2)
        log = "\n".join(logs.output)
        for name in ("one.md", "two.md", "three.md", "four.md"):
            self.assertIn(f"_{name}", log)
        self.assertFalse(LearningDocument.objects.exists())

    def test_an_upload_whose_preview_cannot_be_stored_leaves_nothing_behind(self) -> None:
        with (
            tempfile.TemporaryDirectory() as media,
            override_settings(MEDIA_ROOT=media),
            patch("learning.storage._object_store_available", return_value=False),
            patch("learning.views._helpers.generate_pdf_thumbnail", return_value=b"png"),
            patch.object(LearningDocument, "save", autospec=True, side_effect=_fail_when_saving_the_preview),
        ):
            with self.assertRaisesMessage(OSError, "connection lost"):
                _save_uploaded_document(self.user, self.docs, ContentFile(b"%PDF-1.4", name="paper.pdf"))
            self.assertEqual(self._stored(media), [])
        self.assertFalse(LearningDocument.objects.exists())


NOT_DELETED = "Not deleted. The vault can't reach its files right now. Try again in a few minutes."


def _no_answer() -> MaxRetryError:
    return MaxRetryError(MagicMock(), "/")


class VaultStoreTroubleTests(TestCase):
    """The vault when the file store is stuck, or fails to answer."""

    def setUp(self) -> None:
        self.user = User.objects.create_user("storeuser", "store@example.com", "pass")
        self.client.force_login(self.user)
        self.folder = LearningDirectory.objects.create(owner=self.user, name="Docs", slug="docs")
        self.now = 1000.0
        self.enterContext(patch("home.file_store._now", side_effect=lambda: self.now))

    def mock_store(self) -> MagicMock:
        self.enterContext(patch("learning.storage._object_store_available", return_value=True))
        mock: MagicMock = self.enterContext(patch("football.object_store.get_s3_client"))
        client: MagicMock = mock.return_value
        return client

    def document(self, kind: str = "pdf", **fields: Any) -> LearningDocument:
        values: dict[str, Any] = {
            "owner": self.user,
            "directory": self.folder,
            "title": "Secret paper",
            "original_filename": f"paper.{kind}",
            "content_type": kind,
            "storage_key": f"users/1/dir/paper.{kind}",
            "size_bytes": 1,
        }
        return LearningDocument.objects.create(**(values | fields))

    def delete(self, document: LearningDocument) -> Any:
        return self.client.post(reverse("learning:document_delete", kwargs={"doc_id": document.id}), follow=True)

    def assert_refused(self, response: Any, document: LearningDocument) -> None:
        self.assertEqual([(m.level_tag, m.message) for m in response.context["messages"]], [("error", NOT_DELETED)])
        self.assertNotContains(response, "Document deleted.")
        self.assertRedirects(response, reverse("learning:directory", kwargs={"dir_id": self.folder.id}))
        self.assertContains(response, document.title)
        self.assertTrue(LearningDocument.objects.filter(id=document.id).exists())

    def test_a_document_is_not_deleted_when_the_store_does_not_answer(self) -> None:
        client = self.mock_store()
        for error in (_no_answer(), s3_error("NoSuchBucket", 404)):
            with self.subTest(error=type(error).__name__):
                self.now += 61
                document = self.document()
                client.remove_object.side_effect = error
                self.assert_refused(self.delete(document), document)

                self.now += 61
                client.remove_object.side_effect = None
                self.assertContains(self.delete(document), "Document deleted.")
                self.assertFalse(LearningDocument.objects.filter(id=document.id).exists())

    def test_a_document_whose_file_is_already_gone_is_deleted(self) -> None:
        self.mock_store().remove_object.side_effect = s3_error("NoSuchKey", 404)
        document = self.document()
        self.assertContains(self.delete(document), "Document deleted.")
        self.assertFalse(LearningDocument.objects.filter(id=document.id).exists())

    def test_a_refused_delete_leaves_no_broken_picture(self) -> None:
        client = self.mock_store()
        client.remove_object.side_effect = [None, _no_answer()]
        document = self.document(thumbnail_key="thumbnails/paper.png")
        response = self.delete(document)
        self.assert_refused(response, document)
        document.refresh_from_db()
        self.assertEqual(document.thumbnail_key, "")
        address = reverse("learning:document_thumbnail", kwargs={"doc_id": document.id})
        self.assertNotContains(response, address)

        self.now += 61
        with (
            patch("football.object_store.get_bytes_object", return_value=b"%PDF-1.4"),
            patch("learning.views._helpers.generate_pdf_thumbnail", return_value=b"png"),
        ):
            self.assertEqual(self.client.get(address).status_code, 200)

    def test_a_document_is_kept_when_its_picture_cannot_be_removed(self) -> None:
        self.mock_store().remove_object.side_effect = _no_answer()
        document = self.document(thumbnail_key="thumbnails/paper.png")
        self.assert_refused(self.delete(document), document)
        document.refresh_from_db()
        self.assertEqual(document.thumbnail_key, "thumbnails/paper.png")

    def test_the_same_delete_twice_at_once_is_no_error(self) -> None:
        document = self.document(thumbnail_key="thumbnails/paper.png")

        def the_other_request_finishes_first(*args: Any) -> None:
            LearningDocument.objects.filter(id=document.id).delete()

        self.mock_store().remove_object.side_effect = the_other_request_finishes_first
        self.assertContains(self.delete(document), "Document deleted.")

    def test_another_member_cannot_delete_the_document(self) -> None:
        client = self.mock_store()
        document = self.document()
        self.client.force_login(User.objects.create_user("other", "other@example.com", "pass"))
        self.assertEqual(self.delete(document).status_code, 404)
        client.remove_object.assert_not_called()
        self.assertTrue(LearningDocument.objects.filter(id=document.id).exists())

    def test_an_upload_that_fails_at_the_preview_leaves_no_file(self) -> None:
        client = self.mock_store()
        client.put_object.side_effect = [None, _no_answer()]
        paused: list[bool] = []

        def note_whether_others_are_refused(*args: Any) -> None:
            try:
                with file_store.vault_store():
                    paused.append(False)
            except StoreTrouble:
                paused.append(True)

        client.remove_object.side_effect = note_whether_others_are_refused
        with (
            patch("learning.views._helpers.generate_pdf_thumbnail", return_value=b"png"),
            self.assertRaises(StoreTrouble),
        ):
            _save_uploaded_document(self.user, self.folder, ContentFile(b"%PDF-1.4", name="paper.pdf"))
        saved_key = client.put_object.call_args_list[0].args[1]
        self.assertIn(saved_key, [call.args[1] for call in client.remove_object.call_args_list])
        self.assertFalse(LearningDocument.objects.exists())
        self.assertEqual(paused[:1], [True])  # the first removal was made in the pause

    def test_a_file_that_the_store_refuses_pauses_the_store_for_nobody(self) -> None:
        """Neither does the clean-up after it, which is refused as well."""
        with (
            fake_store(refusal=414) as asked,
            self.assertLogs("learning.storage", "ERROR"),
            self.assertRaises(StoreTrouble) as caught,
        ):
            _save_uploaded_document(self.user, self.folder, ContentFile(b"# Note", name="note.md"))
        self.assertTrue(caught.exception.untold)
        self.assertEqual([question.split()[0] for question in asked], ["HEAD", "PUT", "DELETE"])
        self.assertFalse(LearningDocument.objects.exists())
        with fake_store():
            self.assertTrue(storage.open_file("users/2/dir/another-member.md"))

    def test_a_note_that_cannot_be_reached_fails_quickly(self) -> None:
        self.client.raise_request_exception = False
        document = self.document("md")
        address = reverse("learning:document", kwargs={"doc_id": document.id})
        with fake_store(None):
            began = time.monotonic()
            self.assertEqual(self.client.get(address).status_code, 500)
            self.assertLess(time.monotonic() - began, 5)

    @override_settings(ERROR_ALERTS=True)
    def test_the_owner_is_told_when_the_store_calls_the_question_for_a_note_bad(self) -> None:
        """As with a wrong S3_REGION. The gate starts no pause then, and has no message of its own for it."""
        self.client.raise_request_exception = False
        self.mock_store().get_object.side_effect = s3_error("AuthorizationHeaderMalformed", 400)
        self.assertIn("a page of the site failed\nStoreTrouble in ", self.message_of_a_note_that_fails())

    @override_settings(ERROR_ALERTS=True)
    def test_the_owner_is_told_when_the_bucket_of_a_note_is_missing(self) -> None:
        self.client.raise_request_exception = False
        self.mock_store().get_object.side_effect = s3_error("NoSuchBucket", 404)
        self.assertIn("a page of the site failed\n", self.message_of_a_note_that_fails())

    @override_settings(ERROR_ALERTS=True)
    def test_a_damaged_note_does_not_affect_another_member_and_is_told_once(self) -> None:
        self.client.raise_request_exception = False
        markdown = LearningDocument.ContentType.MARKDOWN
        damaged = self.document("md", content_type=markdown, storage_key="users/1/dir/damaged.md")
        other = User.objects.create_user("other", "other@example.com", "pass")
        folder = LearningDirectory.objects.create(owner=other, name="Docs", slug="docs")
        sound = self.document(
            "md", content_type=markdown, owner=other, directory=folder, storage_key="users/2/dir/a.md"
        )
        other_member = Client()
        other_member.force_login(other)

        def status(client: Client, note: LearningDocument) -> int:
            cache.clear()  # so that the store is asked each time
            return client.get(reverse("learning:document", kwargs={"doc_id": note.id})).status_code

        error_alerts._recent.clear()
        with (
            fake_store(damaged={damaged.storage_key: "closed"}),
            patch("home.error_alerts.notify", return_value=True) as notify,
        ):
            for _ in range(3):
                self.assertEqual(status(self.client, damaged), 500)
                self.assertEqual(status(other_member, sound), 200)
            error_alerts.wait()
        notify.assert_called_once()
        text = notify.call_args.args[0]
        self.assertIn("a page of the site failed\nStoreTrouble in ", text)
        self.assertNotIn("Secret paper", text)

    def notes(self) -> dict[str, LearningDocument]:
        """Three notes of one member. The first links to the damaged one, and the damaged one to the first."""
        return {
            title: self.document(
                "md",
                content_type=LearningDocument.ContentType.MARKDOWN,
                title=title,
                original_filename=f"{title}.md",
                storage_key=f"users/1/dir/{title}.md",
            )
            for title in ("sound", "damaged", "third")
        }

    NOTE_FILES = {
        "users/1/dir/sound.md": b"See [[damaged]] and [[third]].",
        "users/1/dir/damaged.md": b"Text of the damaged one. See [[sound]].",
        "users/1/dir/third.md": b"Text of the third. See [[sound]].",
        "users/1/dir/paper.pdf": b"%PDF-1.4",
    }

    def test_a_damaged_note_leaves_the_other_notes_of_the_member_alone(self) -> None:
        cache.clear()
        notes = self.notes()
        note = reverse("learning:document", kwargs={"doc_id": notes["sound"].id})
        beside_a_pdf = f"{reverse('learning:document', kwargs={'doc_id': self.document().id})}?note={notes['sound'].id}"
        with fake_store(files=self.NOTE_FILES, damaged={"users/1/dir/damaged.md": "closed"}):
            for address in (note, beside_a_pdf, note):
                with self.subTest(address=address):
                    page = self.client.get(address)
                    self.assertContains(page, 'data-preview="Text of the third.')
                    self.assertNotContains(page, "Text of the damaged one")
            self.assertEqual(page.context["backlinks"], [notes["third"]])

        with fake_store(files=self.NOTE_FILES):  # the file is back, and nothing was kept from before
            for address in (beside_a_pdf, note):
                with self.subTest(repaired=address):
                    page = self.client.get(address)
                    self.assertContains(page, 'data-preview="Text of the third.')
                    self.assertContains(page, 'data-preview="Text of the damaged one.')
            self.assertCountEqual(page.context["backlinks"], [notes["damaged"], notes["third"]])

    @override_settings(ERROR_ALERTS=True)
    def test_what_needs_the_damaged_note_itself_fails_and_is_told(self) -> None:
        self.client.raise_request_exception = False
        note = {"doc_id": self.notes()["damaged"].id}
        with fake_store(files=self.NOTE_FILES, damaged={"users/1/dir/damaged.md": "closed"}):
            for address in (
                reverse("learning:document", kwargs=note),
                reverse("learning:document_edit", kwargs=note),
                reverse("learning:document_raw", kwargs=note),
                reverse("learning:directory_export_zip", kwargs={"dir_id": self.folder.id}),
            ):
                cache.clear()
                error_alerts._recent.clear()
                with (
                    self.subTest(address=address),
                    patch("home.error_alerts.notify", return_value=True) as notify,
                ):
                    for _ in range(3):
                        self.assertEqual(self.client.get(address).status_code, 500)
                    error_alerts.wait()
                    notify.assert_called_once()

    def test_a_store_that_breaks_off_every_answer_fails_every_note(self) -> None:
        self.client.raise_request_exception = False
        cache.clear()
        with fake_store(damaged=dict.fromkeys(self.NOTE_FILES, "closed")):
            for title, note in self.notes().items():
                with self.subTest(note=title):
                    address = reverse("learning:document", kwargs={"doc_id": note.id})
                    self.assertEqual(self.client.get(address).status_code, 500)

    def message_of_a_note_that_fails(self) -> str:
        """The one message about a note that is opened four times, a minute apart, and gives the error page."""
        address = reverse("learning:document", kwargs={"doc_id": self.document("md").id})
        cache.clear()
        error_alerts._recent.clear()
        with patch("home.error_alerts.notify", return_value=True) as notify:
            for _ in range(4):
                self.assertEqual(self.client.get(address).status_code, 500)
                self.now += 61
            error_alerts.wait()
        notify.assert_called_once()
        text: str = notify.call_args.args[0]
        self.assertNotIn("Secret paper", text)
        return text


class PictureOfADeletedPdfTests(TestCase):
    """The picture of a PDF's first page is made when a browser asks for it, which can be during a delete."""

    def setUp(self) -> None:
        self.user = User.objects.create_user("pictureuser", "picture@example.com", "pass")
        self.client.force_login(self.user)
        self.other_tab = Client()
        self.other_tab.force_login(self.user)
        self.folder = LearningDirectory.objects.create(owner=self.user, name="Docs", slug="docs")
        self.make_picture = self.enterContext(patch("learning.views._helpers.generate_pdf_thumbnail"))
        self.make_picture.return_value = b"png"

    def store_locally(self) -> Path:
        media = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(override_settings(MEDIA_ROOT=media))
        self.enterContext(patch("learning.storage._object_store_available", return_value=False))
        return Path(media)

    def upload(self, name: str = "paper.pdf") -> LearningDocument:
        return _save_uploaded_document(self.user, self.folder, ContentFile(b"%PDF-1.4", name=name))[0]

    def ask_for_picture(self, client: Client, document_id: uuid.UUID) -> int:
        return client.get(reverse("learning:document_thumbnail", kwargs={"doc_id": document_id})).status_code

    def assert_deletes(self, client: Client, document_id: uuid.UUID) -> None:
        response = client.post(reverse("learning:document_delete", kwargs={"doc_id": document_id}), follow=True)
        self.assertEqual([m.message for m in response.context["messages"]], ["Document deleted."])
        self.assertFalse(LearningDocument.objects.filter(id=document_id).exists())

    def test_a_picture_asked_for_between_the_steps_of_a_delete_goes_too(self) -> None:
        media = self.store_locally()
        document = self.upload()
        answers: list[int] = []

        def ask_before_the_document_goes(key: str) -> None:
            if key == document.storage_key:
                answers.append(self.ask_for_picture(self.other_tab, document.id))
            storage.delete_file(key)

        with patch("learning.views.documents.delete_file", side_effect=ask_before_the_document_goes):
            self.assert_deletes(self.client, document.id)
        self.assertEqual(answers, [200])  # so a new picture was made and stored
        self.assertEqual([path.name for path in media.rglob("*") if path.is_file()], [])

    def test_a_picture_that_is_ready_after_its_document_has_gone_is_removed(self) -> None:
        media = self.store_locally()
        self.make_picture.return_value = None
        document = self.upload()

        def delete_in_the_meantime(data: bytes) -> bytes:
            self.assert_deletes(self.other_tab, document.id)
            return b"png"

        self.make_picture.side_effect = delete_in_the_meantime
        self.assertEqual(self.ask_for_picture(self.client, document.id), 404)
        self.assertEqual([path.name for path in media.rglob("*") if path.is_file()], [])

    def test_trouble_with_a_late_picture_does_not_change_the_answer(self) -> None:
        self.enterContext(patch("learning.storage._object_store_available", return_value=True))
        client = self.enterContext(patch("football.object_store.get_s3_client")).return_value
        for error, kind in ((_no_answer(), "StoreTrouble"), (ValueError("private"), "ValueError")):
            with self.subTest(kind=kind):
                file_store.reset()
                document = self.upload()
                client.remove_object.side_effect = [None, None, error]
                with self.assertLogs("learning", "WARNING") as logs:
                    self.assert_deletes(self.client, document.id)
                self.assertIn(kind, logs.output[0])
                self.assertIn(str(document.id), logs.output[0])  # so that the owner can find the picture
                for private in ("paper", "private"):
                    self.assertNotIn(private, "\n".join(logs.output))

    def test_only_a_pdf_has_a_picture_to_remove(self) -> None:
        self.enterContext(patch("learning.storage._object_store_available", return_value=True))
        client = self.enterContext(patch("football.object_store.get_s3_client")).return_value
        note = self.upload("note.md")
        self.assert_deletes(self.client, note.id)
        self.assertEqual([call.args[1] for call in client.remove_object.call_args_list], [note.storage_key])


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
