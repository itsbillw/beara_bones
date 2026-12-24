"""Forms for learning vault: invites, uploads, directory creation."""

import unicodedata
from typing import Any

from django import forms
from django.conf import settings
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User
from django.core.files import File
from django.core.files.uploadedfile import UploadedFile
from django.utils.text import slugify

from .models import LearningDirectory, LearningDocument, LearningTag

ALLOWED_EXTENSIONS = {".pdf", ".md", ".markdown"}
MAX_FILENAME_LENGTH = 255  # in characters, as original_filename in the database

NOTE_TEMPLATES: dict[str, str] = {
    "blank": "",
    "book-note": """---
type: book-note
lang: en
tags: []
status: reading
---

# Book title

## Summary


## Key ideas

""",
    "concept": """---
type: concept
lang: en
tags: []
---

# Concept name

## Definition


## Related

""",
    "spanish": """---
type: spanish
lang: es
tags: []
---

# Título

## Notas


## Vocabulario

""",
}


class LearningLoginForm(AuthenticationForm):
    username = forms.CharField(
        widget=forms.TextInput(
            attrs={"class": "form-control", "placeholder": "Username"},
        ),
    )
    password = forms.CharField(
        widget=forms.PasswordInput(
            attrs={"class": "form-control", "placeholder": "Password"},
        ),
    )
    remember_me = forms.BooleanField(
        required=False,
        initial=False,
        label="Remember me",
        widget=forms.CheckboxInput(attrs={"class": "form-check-input"}),
    )


class InviteSignupForm(UserCreationForm):
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={"class": "form-control", "readonly": True}),
    )

    class Meta:
        model = User
        fields = ("username", "email", "password1", "password2")

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        for field in ("username", "password1", "password2"):
            self.fields[field].widget.attrs.update({"class": "form-control"})


def folder_exists_message(name: str, where: str = "here") -> str:
    return f"A folder called “{name}” already exists {where}."


class CreateDirectoryForm(forms.ModelForm):
    """A new folder's name. Pass ``owner`` and ``parent`` to refuse a name already used there."""

    class Meta:
        model = LearningDirectory
        fields = ("name",)
        widgets = {
            "name": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "Folder name"},
            ),
        }

    def __init__(
        self, *args: Any, owner: User | None = None, parent: LearningDirectory | None = None, **kwargs: Any
    ) -> None:
        super().__init__(*args, **kwargs)
        self.owner = owner
        self.parent = parent

    def clean_name(self) -> str:
        name = str(self.cleaned_data["name"])
        if self.owner is not None and LearningDirectory.name_taken(self.owner, self.parent, name):
            raise forms.ValidationError(folder_exists_message(name), code="exists")
        return name


class DocumentMetadataForm(forms.ModelForm):
    tag_names = forms.CharField(
        required=False,
        help_text="Comma-separated tag names",
        widget=forms.TextInput(
            attrs={"class": "form-control", "placeholder": "verbs, django"},
        ),
    )

    class Meta:
        model = LearningDocument
        fields = ("title", "language", "topic", "author", "difficulty")
        widgets = {
            "title": forms.TextInput(attrs={"class": "form-control"}),
            "language": forms.Select(attrs={"class": "form-select"}),
            "topic": forms.TextInput(attrs={"class": "form-control"}),
            "author": forms.TextInput(attrs={"class": "form-control"}),
            "difficulty": forms.Select(attrs={"class": "form-select"}),
        }

    def save_tags(self, owner: User) -> None:
        assert self.instance.pk is not None
        raw = self.cleaned_data.get("tag_names", "")
        names = [n.strip() for n in raw.split(",") if n.strip()]
        tags: list[LearningTag] = []
        for name in names:
            tag, _ = LearningTag.objects.get_or_create(
                owner=owner,
                slug=slugify(name) or "tag",
                defaults={"name": name},
            )
            tags.append(tag)
        self.instance.tags.set(tags)


class RenameDirectoryForm(forms.Form):
    name = forms.CharField(
        max_length=255,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )


class RenameDocumentForm(forms.Form):
    title = forms.CharField(
        max_length=255,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )


class MoveItemForm(forms.Form):
    directory_id = forms.UUIDField()


class CreateNoteForm(forms.Form):
    template = forms.ChoiceField(
        choices=[(k, k.replace("-", " ").title()) for k in NOTE_TEMPLATES],
    )
    title = forms.CharField(
        max_length=255,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )


def store_cannot_answer_with(character: str) -> bool:
    """True for a character that the file store's answers can't hold. They are XML, and name the file.

    That is so for many control characters, and the others are no use in a name either.
    """
    # Not str.isprintable(): it also refuses harmless characters, such as the Japanese wide space.
    return unicodedata.category(character) == "Cc" or character in "\ufffe\uffff"


def validate_upload_file(uploaded: File[bytes]) -> None:
    """Raise ValidationError if the uploaded file is not allowed."""
    name = uploaded.name or ""
    if ".." in name or name.startswith("/"):
        raise forms.ValidationError("Invalid filename.")
    # Django has already shortened and cleaned the name of an upload, but not that of a file in a zip.
    if len(name) > MAX_FILENAME_LENGTH:
        raise forms.ValidationError(f"File name too long. Maximum length is {MAX_FILENAME_LENGTH} characters.")
    if any(store_cannot_answer_with(character) for character in name):
        raise forms.ValidationError(
            "File name has a hidden character that can't be used. Rename that file and try again.",
        )
    ext = "." + name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise forms.ValidationError("Only PDF and Markdown files are allowed.")
    max_bytes = getattr(settings, "LEARNING_MAX_UPLOAD_MB", 25) * 1024 * 1024
    if uploaded.size > max_bytes:
        raise forms.ValidationError(
            f"File too large. Maximum size is {getattr(settings, 'LEARNING_MAX_UPLOAD_MB', 25)} MB.",
        )


class UploadDocumentForm(forms.Form):
    file = forms.FileField(
        widget=forms.FileInput(
            attrs={"class": "form-control", "accept": ".pdf,.md,.markdown"},
        ),
    )

    def clean_file(self) -> UploadedFile:
        uploaded: UploadedFile = self.cleaned_data["file"]
        validate_upload_file(uploaded)
        return uploaded
