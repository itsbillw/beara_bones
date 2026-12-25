"""No member can see or change what belongs to another, on any page of the vault."""

import tempfile
import uuid
import zipfile
from io import BytesIO
from typing import Any
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.forms.models import model_to_dict
from django.test import TestCase, override_settings
from django.urls import URLPattern, reverse

from learning import storage, urls
from learning.models import LearningDirectory, LearningDocument, LearningStarred, LearningTag

User = get_user_model()

SECRET = "the words of the other member"  # pragma: allowlist secret


def _zip_file() -> SimpleUploadedFile:
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("planted.md", "# Planted")
    return SimpleUploadedFile("notes.zip", buffer.getvalue(), content_type="application/zip")


# Every page about one document or folder: how it is asked for, and with what. With these values the
# owner's own request succeeds, so that a refusal is about whose it is and nothing else.
PAGES: dict[str, tuple[str, dict[str, Any]]] = {
    "directory": ("get", {}),
    "directory_export_zip": ("get", {}),
    "directory_import_zip": ("post", {"file": _zip_file}),
    "directory_rename": ("post", {"name": "Renamed"}),
    "directory_move": ("post", {"directory_id": "own_folder"}),
    "document": ("get", {}),
    "document_raw": ("get", {}),
    "document_thumbnail": ("get", {}),
    "document_progress": ("post", {"page": 7}),
    "document_edit": ("post", {"content": "# Changed"}),
    "document_meta": ("post", {"title": "Changed", "tag_names": "changed"}),
    "document_star": ("post", {}),
    "document_move": ("post", {"directory_id": "own_folder"}),
    "document_rename": ("post", {"title": "Changed"}),
    "document_delete": ("post", {}),
}
WITHOUT_AN_ACCOUNT = {"login", "logout", "join"}
PATTERNS = [pattern for pattern in urls.urlpatterns if isinstance(pattern, URLPattern)]


class OwnershipTests(TestCase):
    target: LearningDirectory  # where the moves in PAGES go
    pdf: LearningDocument

    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.enterContext(override_settings(MEDIA_ROOT=folder.name))
        self.enterContext(patch("learning.storage._object_store_available", return_value=False))
        self.owner = User.objects.create_user("owner", password="pass")
        self.other = User.objects.create_user("other", password="pass")
        self.folder, self.note = self._things_of(self.owner, "Private", SECRET)
        self.own_folder, self.own_note = self._things_of(self.other, "Mine", "my own words")

    def _things_of(self, user: Any, name: str, text: str) -> tuple[LearningDirectory, LearningDocument]:
        folder = LearningDirectory.objects.create(owner=user, name=name, slug=name.lower())
        note = self._document(user, folder, f"{name} note", text)
        note.tags.add(LearningTag.objects.create(owner=user, name=f"{name} tag", slug=f"{name.lower()}-tag"))
        return folder, note

    def _document(self, user: Any, folder: LearningDirectory, title: str, text: str) -> LearningDocument:
        name = f"{title}.md".replace(" ", "-").lower()
        key = storage.save_file(user.id, str(folder.id), str(uuid.uuid4()), name, BytesIO(text.encode()))
        return LearningDocument.objects.create(
            owner=user,
            directory=folder,
            title=title,
            original_filename=name,
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key=key,
            size_bytes=len(text),
        )

    def _pdf(self, document: LearningDocument) -> LearningDocument:
        """The document as a PDF with a preview picture."""
        document.content_type = LearningDocument.ContentType.PDF
        document.thumbnail_key = document.storage_key
        document.save()
        return document

    def _for(self, page: str, note: LearningDocument) -> LearningDocument:
        """What to ask the page for: only a PDF has a preview picture and a raw file to show."""
        return self.pdf if page in ("document_raw", "document_thumbnail") else note

    def _ask(self, page: str, folder: LearningDirectory, note: LearningDocument) -> Any:
        method, values = PAGES[page]
        kwargs = {"dir_id": folder.id} if page.startswith("directory") else {"doc_id": note.id}
        data = {
            key: self.target.id if value == "own_folder" else value() if callable(value) else value
            for key, value in values.items()
        }
        return getattr(self.client, method)(reverse(f"learning:{page}", kwargs=kwargs), data)

    def _everything(self) -> list[Any]:
        """What the owner has: folders, documents with their tags and text, stars."""
        documents = LearningDocument.objects.filter(owner=self.owner).order_by("id")
        return [
            [model_to_dict(folder) for folder in LearningDirectory.objects.filter(owner=self.owner).order_by("id")],
            [(model_to_dict(document), storage.open_file(document.storage_key)) for document in documents],
            LearningStarred.objects.count(),
        ]

    def test_every_page_about_one_thing_is_in_the_list(self) -> None:
        """A new page fails here until it is added to PAGES, and so checked below."""
        about_one = {p.name for p in PATTERNS if {"doc_id", "dir_id"} & set(p.pattern.converters)}
        self.assertEqual(about_one, set(PAGES))

    def test_another_member_gets_not_found_and_changes_nothing(self) -> None:
        self.pdf = self._pdf(self._document(self.owner, self.folder, "Private pdf", SECRET))
        before = self._everything()
        self.target = self.own_folder
        self.client.force_login(self.other)
        for page in PAGES:
            with self.subTest(page):
                self.assertEqual(self._ask(page, self.folder, self._for(page, self.note)).status_code, 404)
                self.assertEqual(self._everything(), before)

    def test_the_same_requests_work_for_the_owner(self) -> None:
        """Without this, a request that is wrong for everybody would pass the test above."""
        self.client.force_login(self.owner)
        for page in PAGES:
            with self.subTest(page):
                folder, note = self._things_of(self.owner, f"Folder for {page}", "text")
                self.target = LearningDirectory.objects.create(owner=self.owner, name=f"To {page}", slug="to")
                self.pdf = self._pdf(self._document(self.owner, folder, f"Pdf for {page}", "text"))
                self.assertIn(self._ask(page, folder, self._for(page, note)).status_code, (200, 204, 302))

    def test_nothing_can_be_put_into_another_members_folder(self) -> None:
        before = self._everything()
        self.client.force_login(self.other)
        upload = SimpleUploadedFile("planted.md", b"# Planted", content_type="text/markdown")
        requests = {
            "mkdir": (reverse("learning:mkdir"), {"name": "Planted", "parent_id": self.folder.id}),
            "upload": (reverse("learning:upload"), {"file": upload, "directory_id": self.folder.id}),
            "create_note": (
                reverse("learning:create_note"),
                {"title": "Planted", "template": "blank", "directory_id": self.folder.id},
            ),
            "directory_move": (
                reverse("learning:directory_move", kwargs={"dir_id": self.own_folder.id}),
                {"directory_id": self.folder.id},
            ),
            "document_move": (
                reverse("learning:document_move", kwargs={"doc_id": self.own_note.id}),
                {"directory_id": self.folder.id},
            ),
        }
        for name, (url, data) in requests.items():
            with self.subTest(name):
                self.assertEqual(self.client.post(url, data).status_code, 404)
                self.assertEqual(self.folder.children.count(), 0)
                self.assertEqual(self.folder.documents.count(), 1)
                self.assertEqual(self._everything(), before)

    def test_no_page_shows_another_members_things(self) -> None:
        LearningStarred.objects.create(user=self.owner, document=self.note)
        self.client.force_login(self.owner)
        self.client.get(reverse("learning:document", kwargs={"doc_id": self.note.id}))  # so it is "recent"
        self.assertContains(self.client.get(reverse("learning:vault")), "Private note")
        # The other member links to the note by its title, and asks to see it beside a PDF of their own.
        self._pdf(self.own_note)
        linking = self._document(self.other, self.own_folder, "Linking", "See [[Private note]].")
        self.client.force_login(self.other)
        pages = [
            reverse("learning:vault"),
            reverse("learning:directory", kwargs={"dir_id": self.own_folder.id}),
            reverse("learning:search") + "?q=private",
            reverse("learning:note_titles_api"),
            reverse("learning:document", kwargs={"doc_id": linking.id}),
            reverse("learning:document", kwargs={"doc_id": self.own_note.id}),
            reverse("learning:document", kwargs={"doc_id": self.own_note.id}) + f"?note={self.note.id}",
        ]
        for url in pages:
            with self.subTest(url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                for word in (SECRET, "Private tag", str(self.note.id), str(self.folder.id)):
                    if f"note={word}" in url:  # the address of the page itself has the id
                        continue
                    self.assertNotContains(response, word)
        titles = self.client.get(reverse("learning:note_titles_api")).json()["titles"]
        self.assertEqual(titles, ["Linking"])

    def test_a_folder_shows_and_exports_only_its_owners_things(self) -> None:
        """A second lock: nothing puts one member's document into another's folder, but if a slip did."""
        stray = self._document(self.owner, self.own_folder, "Stray", SECRET)
        LearningDirectory.objects.create(owner=self.owner, name="Stray folder", slug="s", parent=self.own_folder)
        self.client.force_login(self.other)
        page = self.client.get(reverse("learning:directory", kwargs={"dir_id": self.own_folder.id}))
        self.assertContains(page, "Mine note")
        self.assertNotContains(page, "Stray")
        pdf = self._pdf(self._document(self.other, self.own_folder, "My pdf", "text"))
        beside = self.client.get(reverse("learning:document", kwargs={"doc_id": pdf.id}))
        self.assertContains(beside, "?note=")
        self.assertNotContains(beside, "Stray")
        pdf.delete()
        export = self.client.get(reverse("learning:directory_export_zip", kwargs={"dir_id": self.own_folder.id}))
        content = b"".join(export) if export.streaming else export.content
        names = zipfile.ZipFile(BytesIO(content)).namelist()
        self.assertEqual(names, ["Mine/", "Mine/mine-note.md"])
        self.assertNotIn(stray.original_filename, "".join(names))

    def test_a_visitor_without_an_account_is_sent_to_sign_in(self) -> None:
        before = self._everything()
        for pattern in PATTERNS:
            if pattern.name in WITHOUT_AN_ACCOUNT:
                continue
            kwargs = {name: self.note.id if name == "doc_id" else self.folder.id for name in pattern.pattern.converters}
            url = reverse(f"learning:{pattern.name}", kwargs=kwargs)
            for method in ("get", "post"):
                with self.subTest(pattern.name, method=method):
                    response = getattr(self.client, method)(url)
                    self.assertRedirects(
                        response, f"{reverse('learning:login')}?next={url}", fetch_redirect_response=False
                    )
        self.assertEqual(self._everything(), before)
