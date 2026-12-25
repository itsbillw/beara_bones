"""What may be put into the vault: PDF and Markdown files, of a limited size, singly or in a zip."""

import tempfile
import zipfile
from io import BytesIO
from pathlib import Path
from typing import Any
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from learning.models import LearningDirectory, LearningDocument

User = get_user_model()


class LimitTests(TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.media = Path(folder.name)
        self.enterContext(override_settings(MEDIA_ROOT=folder.name, LEARNING_MAX_UPLOAD_MB=1))
        self.enterContext(patch("learning.storage._object_store_available", return_value=False))
        user = User.objects.create_user("member", password="pass")
        self.folder = LearningDirectory.objects.create(owner=user, name="Docs", slug="docs")
        self.client.force_login(user)

    def _upload(self, name: str, data: bytes, **headers: str) -> Any:
        file = SimpleUploadedFile(name, data)
        return self.client.post(
            reverse("learning:upload"), {"file": file, "directory_id": self.folder.id}, follow=True, headers=headers
        )

    def _import(self, files: dict[str, bytes]) -> Any:
        buffer = BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            for name, data in files.items():
                archive.writestr(name, data)
        url = reverse("learning:directory_import_zip", kwargs={"dir_id": self.folder.id})
        return self.client.post(url, {"file": SimpleUploadedFile("notes.zip", buffer.getvalue())}, follow=True)

    def assertNothingStored(self) -> None:
        self.assertEqual(LearningDocument.objects.count(), 0)
        self.assertEqual([path for path in self.media.rglob("*") if path.is_file()], [])

    def _names(self) -> list[str]:
        return sorted(LearningDocument.objects.values_list("original_filename", flat=True))

    def test_only_pdf_and_markdown_files_are_taken(self) -> None:
        for name in ("page.html", "picture.svg", "script.js", "run.exe", "note.md.html", "none", ".md.exe"):
            with self.subTest(name):
                self.assertContains(self._upload(name, b"x"), "Only PDF and Markdown files are allowed.")
                refused = self._upload(name, b"x", X_Requested_With="XMLHttpRequest")
                self.assertEqual(refused.status_code, 400)
                self.assertNothingStored()

    def test_a_file_over_the_limit_is_refused_and_one_at_the_limit_is_taken(self) -> None:
        megabyte = b"x" * 1024 * 1024
        self.assertContains(self._upload("big.md", megabyte + b"x"), "File too large. Maximum size is 1 MB.")
        self.assertNothingStored()
        self._upload("fits.md", megabyte)
        self.assertEqual(self._names(), ["fits.md"])

    def test_a_zip_with_too_many_files_is_refused_whole(self) -> None:
        with patch("learning.zip_utils.MAX_ZIP_MEMBERS", 2):
            response = self._import({"one.md": b"1", "two.md": b"2", "three.md": b"3"})
            self.assertContains(response, "Zip contains more than 2 files.")
            self.assertNothingStored()
            self._import({"one.md": b"1", "two.md": b"2"})
        self.assertEqual(self._names(), ["one.md", "two.md"])

    def test_a_small_zip_that_unpacks_to_a_lot_is_refused_whole(self) -> None:
        """A few kilobytes can unpack to gigabytes, and fill the memory or the disk."""
        with patch("learning.zip_utils.MAX_ZIP_UNCOMPRESSED_BYTES", 300_000):
            response = self._import({"one.md": b"1" * 200_000, "two.md": b"2" * 100_001})
            self.assertContains(response, "Zip uncompressed size exceeds limit.")
            self.assertNothingStored()
            self._import({"one.md": b"1" * 200_000, "two.md": b"2" * 100_000})
        self.assertEqual(self._names(), ["one.md", "two.md"])

    def test_the_limits_of_a_zip_are_the_ones_we_chose(self) -> None:
        from learning import zip_utils

        self.assertEqual(zip_utils.MAX_ZIP_MEMBERS, 500)
        self.assertEqual(zip_utils.MAX_ZIP_UNCOMPRESSED_BYTES, 100 * 1024 * 1024)

    def test_a_large_file_in_a_zip_is_refused_too(self) -> None:
        response = self._import({"small.md": b"x", "big.md": b"x" * (1024 * 1024 + 1)})
        self.assertContains(response, "File too large. Maximum size is 1 MB.")
        self.assertNothingStored()

    def test_other_files_in_a_zip_and_paths_out_of_it_are_left_out(self) -> None:
        self._import({"page.html": b"x", "../up.md": b"x", "/top.md": b"x", "a/../../b.md": b"x", "in/good.md": b"x"})
        self.assertEqual(self._names(), ["good.md"])
        self.assertEqual(len([path for path in self.media.rglob("*") if path.is_file()]), 1)
        self.assertFalse(list(self.media.parent.glob("up.md")))
