"""A note is shown as text and simple formatting, whatever is hidden in it."""

from html.parser import HTMLParser
from unittest.mock import patch
from urllib.parse import urlsplit

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from learning.markdown_utils import ALLOWED_ATTRIBUTES, ALLOWED_TAGS, build_preview_index, cached_render_markdown
from learning.models import LearningDirectory, LearningDocument

User = get_user_model()

HOSTILE = {
    "a script": "<script>alert(1)</script>",
    "a script in capitals": "<ScRiPt>alert(1)</sCrIpT>",
    "a script inside a script": "<scr<script>ipt>alert(1)</scr</script>ipt>",
    "a picture that fails": "<img src=x onerror=alert(1)>",
    "a drawing": "<svg onload=alert(1)><animate onbegin=alert(1)></svg>",
    "maths and style": "<math><mtext><style><img src=x onerror=alert(1)></style></mtext></math>",
    "a frame": '<iframe src="https://elsewhere.example"></iframe>',
    "a form": '<form action="https://elsewhere.example"><input name=password><button>Sign in</button></form>',
    "a style": "<style>body{display:none}</style><p style='position:fixed'>over the page</p>",
    "a base address": '<base href="https://elsewhere.example/">',
    "a refresh": '<meta http-equiv="refresh" content="0;url=https://elsewhere.example">',
    "an event on an allowed tag": '<a href="/" onclick="alert(1)">x</a><p onmouseover=alert(1)>x</p>',
    "a script as a link": "[x](javascript:alert(1))",
    "a script as a link, in HTML": '<a href="javascript:alert(1)">x</a>',
    "a script as a link, disguised": '<a href=" jAvAsCrIpT&#58;alert(1)">x</a><a href="java&#10;script:alert(1)">x</a>',
    "a page as a link": "[x](data:text/html;base64,PHNjcmlwdD5hbGVydCgxKTwvc2NyaXB0Pg==)",
    "a script in a code block": '```\n<script>alert(1)</script>\n```\n```"onclick="alert(1)\nx\n```',
    "a script in a table": "| a |\n| - |\n| <script>alert(1)</script> |",
    "a script in a link's title": '[x](/ "\\" onclick=\\"alert(1)")',
    "a script in a link to a note": '[["><script>alert(1)</script>]] [[Target|<img src=x onerror=alert(1)>]]',
    "a tag that never ends": "<img src=x onerror=alert(1) //",
}


class _Tags(HTMLParser):
    """Everything in a piece of HTML that a browser would act on."""

    def __init__(self, html: str) -> None:
        super().__init__(convert_charrefs=True)
        self.found: list[tuple[str, dict[str, str]]] = []
        self.feed(html)
        self.close()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.found.append((tag, {name: value or "" for name, value in attrs}))


class HostileNoteTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.user = User.objects.create_user("reader", password="pass")
        self.folder = LearningDirectory.objects.create(owner=self.user, name="Docs", slug="docs")
        self.note = self._note("Note")

    def _note(self, title: str) -> LearningDocument:
        return LearningDocument.objects.create(
            owner=self.user,
            directory=self.folder,
            title=title,
            original_filename="note.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key=title,
            size_bytes=1,
        )

    def assertHarmless(self, html: str) -> None:
        for tag, attributes in _Tags(html).found:
            self.assertIn(tag, ALLOWED_TAGS)
            self.assertLessEqual(set(attributes), set(ALLOWED_ATTRIBUTES.get(tag, [])), tag)
            address = "".join(attributes.get("href", "").split()).lower()
            self.assertIn(urlsplit(address).scheme, ("", "http", "https", "mailto"), address)

    def test_the_lists_of_what_is_allowed_hold_nothing_that_runs(self) -> None:
        """The other tests take these lists as right, so they are pinned here."""
        runs = {"script", "style", "iframe", "object", "embed", "form", "input", "button", "svg", "math", "base"}
        self.assertFalse((runs | {"img", "meta", "link", "template"}) & set(ALLOWED_TAGS))
        attributes = {name for names in ALLOWED_ATTRIBUTES.values() for name in names}
        self.assertEqual(attributes, {"href", "title", "class", "data-preview", "align"})

    def test_nothing_hostile_is_left_in_a_note(self) -> None:
        for name, text in HOSTILE.items():
            with self.subTest(name):
                cache.clear()
                html = cached_render_markdown(self.note, f"Before\n\n{text}\n\nAfter", [self.note], {})
                self.assertHarmless(html)
                self.assertIn("Before", html)

    def test_another_notes_title_and_text_cannot_carry_it_in(self) -> None:
        """A link to a note shows the start of that note in an attribute, where a quote could end it."""
        for name, text in {**HOSTILE, "a quote": '" onmouseover="alert(1)" x="'}.items():
            with self.subTest(name):
                cache.clear()
                target = self._note("Target")
                previews = build_preview_index([target], {str(target.id): text})
                html = cached_render_markdown(self.note, "See [[Target]].", [self.note, target], previews)
                self.assertHarmless(html)
                self.assertIn(str(target.id), html)
                target.delete()

    def test_the_page_of_a_note_uses_the_cleaned_text(self) -> None:
        text = "\n\n".join(["---\ntitle: <script>alert(2)</script>\n---", "**bold**", *HOSTILE.values()])
        with (
            patch("learning.views.documents.open_file", return_value=text.encode()),
            patch("learning.storage.open_file", return_value=text.encode()),
        ):
            self.client.force_login(self.user)
            response = self.client.get(reverse("learning:document", kwargs={"doc_id": self.note.id}))
        self.assertContains(response, "<strong>bold</strong>")
        for sign in ("<script>alert", "onerror=alert(1)>", 'elsewhere.example/">', "<iframe", "<svg onload"):
            self.assertNotContains(response, sign)
