"""Tests of the learning vault: storage."""

import io
import tempfile
import time
import uuid
from pathlib import Path
from unittest.mock import MagicMock, patch

from django.core.exceptions import SuspiciousFileOperation
from django.test import TestCase, override_settings
from home.tests.fake_store import fake_store, s3_error
from urllib3.exceptions import MaxRetryError

from football.object_store import StoreTrouble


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

    def test_a_key_that_points_outside_the_folder_is_refused(self) -> None:
        from learning.storage import delete_file, open_file, overwrite_file

        with tempfile.TemporaryDirectory() as media:
            beside = Path(media) / "learning-other" / "note.md"  # its path begins like the folder's own
            above = Path(media) / "note.md"
            beside.parent.mkdir()
            for outside in (above, beside):
                outside.write_bytes(b"not the vault's")
            keys = ("../note.md", "users/1/../../../note.md", "../learning-other/note.md", str(above))
            with (
                override_settings(MEDIA_ROOT=media),
                patch("learning.storage._object_store_available", return_value=False),
            ):
                for key in keys:
                    with self.subTest(key=key, does="open"), self.assertRaises(SuspiciousFileOperation):
                        open_file(key)
                    with self.subTest(key=key, does="save"), self.assertRaises(SuspiciousFileOperation):
                        overwrite_file(key, io.BytesIO(b"changed"))
                    with self.subTest(key=key, does="delete"), self.assertRaises(SuspiciousFileOperation):
                        delete_file(key)
            for outside in (above, beside):
                self.assertEqual(outside.read_bytes(), b"not the vault's")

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


@patch("learning.storage._object_store_available", return_value=True)
@patch("football.object_store.get_s3_client")
class DeleteFromTheObjectStoreTests(TestCase):
    def test_no_answer_is_not_taken_for_a_delete(self, client_fn: MagicMock, _available: MagicMock) -> None:
        from learning.storage import delete_file

        client_fn.return_value.remove_object.side_effect = MaxRetryError(MagicMock(), "/")
        with self.assertRaises(StoreTrouble):
            delete_file("users/1/x/y.md")

    def test_a_missing_storage_area_is_trouble(self, client_fn: MagicMock, _available: MagicMock) -> None:
        from learning.storage import delete_file

        client_fn.return_value.remove_object.side_effect = s3_error("NoSuchBucket", 404)
        with self.assertLogs(level="WARNING") as logs, self.assertRaises(StoreTrouble) as caught:
            delete_file("users/1/x/secret.md")
        self.assertTrue(caught.exception.untold)
        self.assertEqual(len(logs.output), 1)
        self.assertIn("NoSuchBucket", logs.output[0])
        self.assertNotIn("secret", logs.output[0])

    def test_a_file_that_is_already_gone_is_no_error(self, client_fn: MagicMock, _available: MagicMock) -> None:
        from learning.storage import delete_file

        client_fn.return_value.remove_object.side_effect = s3_error("NoSuchKey", 404)
        delete_file("users/1/x/y.md")

    def test_an_unexpected_error_is_not_hidden(self, client_fn: MagicMock, _available: MagicMock) -> None:
        from learning.storage import delete_file

        client_fn.return_value.remove_object.side_effect = ValueError("a mistake of ours")
        with self.assertRaises(ValueError):
            delete_file("users/1/x/y.md")


class SlowAndStuckStoreTests(TestCase):
    """Through the real client, against a store on this machine."""

    def save(self, data: bytes) -> str:
        from learning.storage import save_file

        return save_file(1, "folder", "document", "big.pdf", io.BytesIO(data))

    def test_an_upload_to_a_slow_store_is_saved(self) -> None:
        with fake_store(piece_delay=10) as asked:
            self.assertEqual(self.save(b"x" * 1024 * 1024), "users/1/folder/document_big.pdf")
        self.assertIn("PUT /learning/users/1/folder/document_big.pdf", asked)

    def test_a_stuck_store_is_found_before_the_file_is_sent(self) -> None:
        with fake_store(None):
            began = time.monotonic()
            with self.assertRaises(StoreTrouble):
                self.save(b"x")
            self.assertLess(time.monotonic() - began, 5)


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
        mock_page.get_size.return_value = (612, 792)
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
