"""One odd file must not break the vault: not the page, not the member's other notes, not the server."""

import tempfile
import time
from io import BytesIO
from typing import Any
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from learning.markdown_utils import resolve_wikilinks, split_frontmatter
from learning.models import LearningDirectory, LearningDocument
from learning.thumbnail_utils import generate_pdf_thumbnail

User = get_user_model()

BAD_HEADERS = {
    "a colon too many": "title: Notes: part one",
    "a name with an at sign": "author: @bill",
    "a date that doesn't exist": "date: 2026-13-45",
    "a bracket left open": "tags: [one, two",
    "a tab": "title:\tx\n\t- y",
    "brackets in brackets": "x: " + "[" * 5000,
}


class HeaderTests(SimpleTestCase):
    def test_a_header_that_cannot_be_read_is_shown_as_text(self) -> None:
        for name, header in BAD_HEADERS.items():
            with self.subTest(name):
                text = f"---\n{header}\n---\n\nThe note itself."
                self.assertEqual(split_frontmatter(text), ({}, text))

    def test_a_header_in_another_format_that_cannot_be_read_is_text_too(self) -> None:
        for text in ("+++\ntitle = \n+++\n\nText", "{\n not json\n}\n\nText"):
            with self.subTest(text):
                self.assertEqual(split_frontmatter(text), ({}, text))

    def test_a_good_header_is_still_read(self) -> None:
        meta, body = split_frontmatter("---\ntitle: Part one\ntags: [a, b]\n---\n\nText")
        self.assertEqual((meta, body), ({"title": "Part one", "tags": ["a", "b"]}, "Text"))

    def test_a_small_header_cannot_grow_into_a_huge_one(self) -> None:
        """YAML can name a value and repeat it, so 9 short lines can stand for a thousand million words."""
        lines = ["a: &a [x, x, x, x, x, x, x, x, x, x]"]
        for name, before in zip("bcdefghi", "abcdefgh", strict=True):
            lines.append(f"{name}: &{name} [" + ", ".join([f"*{before}"] * 10) + "]")
        text = "---\n" + "\n".join(lines) + "\n---\n\nText"
        meta, body = split_frontmatter(text)
        self.assertTrue(not meta, "the header was read")  # not assertEqual: a failure would print it all
        self.assertEqual(body, text)


class LinkTests(SimpleTestCase):
    def test_many_open_brackets_take_no_time(self) -> None:
        for piece in ("[[", "[", "[[a ", "[[a|"):
            with self.subTest(piece):
                text = (piece * 10_000)[:10_000]
                start = time.monotonic()
                self.assertEqual(resolve_wikilinks(text, {}), text)
                self.assertLess(time.monotonic() - start, 1)

    def test_a_link_after_a_stray_bracket_works(self) -> None:
        html = resolve_wikilinks("[[ see [[Target|this]] and [[Other]]", {"target": "/t", "other": "/o"})
        self.assertEqual(
            html, '[[ see <a href="/t" class="wikilink">this</a> and <a href="/o" class="wikilink">Other</a>'
        )


def _pdf(width: int, height: int) -> bytes:
    """A PDF of one empty page of this size, in points (72 to the inch)."""
    objects = [
        b"<</Type/Catalog/Pages 2 0 R>>",
        b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
        f"<</Type/Page/Parent 2 0 R/MediaBox[0 0 {width} {height}]>>".encode(),
    ]
    body = b"%PDF-1.4\n"
    offsets = []
    for number, content in enumerate(objects, 1):
        offsets.append(len(body))
        body += b"%d 0 obj" % number + content + b"endobj\n"
    table = b"xref\n0 4\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    return body + table + b"trailer<</Size 4/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % len(body)


class PreviewTests(SimpleTestCase):
    def _size(self, width: int, height: int) -> tuple[int, int]:
        from PIL import Image

        picture = generate_pdf_thumbnail(_pdf(width, height))
        assert picture is not None
        return Image.open(BytesIO(picture)).size

    def test_the_preview_of_an_ordinary_page_is_half_its_size(self) -> None:
        self.assertEqual(self._size(612, 792), (306, 396))

    def test_the_preview_of_a_huge_page_is_small(self) -> None:
        """A page can say it is any size, and drawing a huge one would take more memory than the Pi has."""
        self.assertEqual(self._size(14_400, 14_400), (1000, 1000))
        self.assertEqual(self._size(14_400, 72), (1000, 5))


class VaultWithAwkwardFilesTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.enterContext(override_settings(MEDIA_ROOT=folder.name))
        self.enterContext(patch("learning.storage._object_store_available", return_value=False))
        self.user = User.objects.create_user("member", password="pass")
        self.folder = LearningDirectory.objects.create(owner=self.user, name="Docs", slug="docs")
        self.client.force_login(self.user)

    def _upload(self, name: str, text: str) -> LearningDocument:
        file = SimpleUploadedFile(name, text.encode())
        self.client.post(reverse("learning:upload"), {"file": file, "directory_id": self.folder.id})
        return LearningDocument.objects.get(original_filename=name)

    def _open(self, document: LearningDocument) -> Any:
        return self.client.get(reverse("learning:document", kwargs={"doc_id": document.id}))

    def test_a_note_with_a_bad_header_opens_and_so_do_the_others(self) -> None:
        bad = self._upload("bad.md", "---\ntitle: Notes: part one\n---\n\nThe bad note. See [[Good]].")
        good = self._upload("good.md", "The good note.")
        self.assertContains(self._open(bad), "The bad note.")
        self.assertContains(self._open(bad), "title: Notes: part one")
        page = self._open(good)
        self.assertContains(page, "The good note.")
        self.assertContains(page, str(bad.id))  # it links here, as before
