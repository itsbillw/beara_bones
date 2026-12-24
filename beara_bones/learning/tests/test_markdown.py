"""Tests of the learning vault: markdown."""

from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from home.tests.fake_store import s3_error

from football.object_store import StoreTrouble
from learning.models import (
    LearningDirectory,
    LearningDocument,
)

User = get_user_model()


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

    def test_a_half_read_set_of_notes_is_not_kept(self) -> None:
        from learning.markdown_utils import get_user_markdown_raw_contents

        cache.clear()
        folder = LearningDirectory.objects.create(owner=self.user, name="Docs", slug="docs")
        notes = [
            LearningDocument.objects.create(
                owner=self.user,
                directory=folder,
                title=name,
                original_filename=f"{name}.md",
                content_type=LearningDocument.ContentType.MARKDOWN,
                storage_key=name,
                size_bytes=1,
            )
            for name in ("one", "two", "three")
        ]
        now = 1000.0
        with (
            patch("home.file_store._now", side_effect=lambda: now),
            patch("learning.storage._object_store_available", return_value=True),
            patch("football.object_store.get_s3_client"),
            patch("football.object_store.get_bytes_object") as read,
        ):
            read.side_effect = [b"text", s3_error("InternalError"), b"text"]
            with self.assertRaises(StoreTrouble):
                get_user_markdown_raw_contents(self.user.id, notes)
            now += 61
            read.side_effect = None
            read.return_value = b"text"
            self.assertEqual(len(get_user_markdown_raw_contents(self.user.id, notes)), 3)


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
