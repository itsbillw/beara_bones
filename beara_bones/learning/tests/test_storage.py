"""Tests of the learning vault: storage."""

import io
import tempfile
import uuid
from unittest.mock import MagicMock, patch

from django.test import TestCase, override_settings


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
