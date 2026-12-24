"""Zip import/export helpers for the learning vault."""

import io
import zipfile
from collections.abc import Callable
from pathlib import PurePosixPath
from typing import IO, TYPE_CHECKING

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models.functions import Lower
from django.utils.text import slugify

from .forms import ALLOWED_EXTENSIONS, store_cannot_answer_with, validate_upload_file
from .models import LearningDirectory, LearningDocument
from .storage import undo_files

if TYPE_CHECKING:
    from django.contrib.auth.models import User

MAX_ZIP_MEMBERS = 500
MAX_ZIP_UNCOMPRESSED_BYTES = 100 * 1024 * 1024
MAX_SHOWN_NAME = 40  # characters of a file's name in a message


class ZipImportError(Exception):
    """Raised when a zip archive fails safety checks."""


def _safe_zip_path(name: str) -> PurePosixPath | None:
    """Return a safe posix path inside the zip, or None if invalid."""
    path = PurePosixPath(name.replace("\\", "/"))
    if path.is_absolute() or ".." in path.parts:
        return None
    return path


def _shown_name(filename: str) -> str:
    """A file's name for a message: "?" for each character that is refused, and cut if it is long."""
    name = "".join("?" if store_cannot_answer_with(character) else character for character in filename)
    return name if len(name) <= MAX_SHOWN_NAME else name[: MAX_SHOWN_NAME - 1] + "…"


def extract_zip_to_directory(
    user: User,
    parent: LearningDirectory,
    zip_file: IO[bytes],
    save_document_fn: Callable[[User, LearningDirectory, ContentFile[bytes]], LearningDocument],
) -> tuple[int, int]:
    """Extract allowed files from zip into directory tree. Returns (dirs, docs) counts.

    All or nothing: if any file fails, the folders and documents already added are taken out again.
    """
    saved: list[LearningDocument] = []
    try:
        with transaction.atomic():
            dirs_created = _extract(user, parent, zip_file, save_document_fn, saved)
    except Exception:
        # The database has undone its rows; the stored files need removing.
        undo_files(key for document in saved for key in (document.storage_key, document.thumbnail_key))
        raise
    return dirs_created, len(saved)


def _extract(
    user: User,
    parent: LearningDirectory,
    zip_file: IO[bytes],
    save_document_fn: Callable[[User, LearningDirectory, ContentFile[bytes]], LearningDocument],
    saved: list[LearningDocument],
) -> int:
    """Add the zip's folders and files, listing each document in ``saved``. Returns the number of new folders."""
    dirs_created = 0
    dir_cache: dict[str, LearningDirectory] = {"": parent}
    total_uncompressed = 0
    file_members = 0

    with zipfile.ZipFile(zip_file) as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            file_members += 1
            if file_members > MAX_ZIP_MEMBERS:
                raise ZipImportError(
                    f"Zip contains more than {MAX_ZIP_MEMBERS} files.",
                )
            total_uncompressed += info.file_size
            if total_uncompressed > MAX_ZIP_UNCOMPRESSED_BYTES:
                raise ZipImportError("Zip uncompressed size exceeds limit.")

        for info in zf.infolist():
            if info.is_dir():
                continue
            safe = _safe_zip_path(info.filename)
            if safe is None:
                continue
            ext = "." + safe.suffix.lstrip(".").lower() if safe.suffix else ""
            if ext not in ALLOWED_EXTENSIONS:
                continue

            parts = list(safe.parts)
            filename = parts[-1]
            dir_parts = parts[:-1]

            current = parent
            path_key = ""
            for part in dir_parts:
                path_key = f"{path_key}/{part}" if path_key else part
                if path_key not in dir_cache:
                    # Add to a folder that already exists (names ignore case, as the
                    # database's unique constraint does) rather than clash with it.
                    subdir: LearningDirectory | None = (
                        LearningDirectory.objects.annotate(lowered_name=Lower("name"))
                        .filter(owner=user, parent=current, lowered_name=part.lower())
                        .first()
                    )
                    if subdir is None:
                        subdir = LearningDirectory.objects.create(
                            owner=user,
                            name=part,
                            slug=slugify(part) or "folder",
                            parent=current,
                        )
                        dirs_created += 1
                    dir_cache[path_key] = subdir
                current = dir_cache[path_key]

            data = zf.read(info)
            buffer = ContentFile(data, name=filename)
            try:
                validate_upload_file(buffer)
            except ValidationError as exc:
                raise ZipImportError(
                    f'Nothing was imported. The file "{_shown_name(filename)}" in the zip was refused: '
                    f"{exc.messages[0]}"
                ) from exc
            buffer.seek(0)
            saved.append(save_document_fn(user, current, buffer))

    return dirs_created


def build_directory_zip(directory: LearningDirectory) -> io.BytesIO:
    """Build a zip archive of a directory and its contents recursively."""
    from .storage import open_file

    buffer = io.BytesIO()
    base_name = directory.name

    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:

        def add_directory(dir_obj: LearningDirectory, prefix: str) -> None:
            for sub in dir_obj.children.filter(owner=dir_obj.owner).order_by("name"):
                sub_prefix = f"{prefix}{sub.name}/"
                zf.writestr(sub_prefix, "")
                add_directory(sub, sub_prefix)
            for doc in dir_obj.documents.filter(owner=dir_obj.owner).order_by("title"):
                try:
                    data = open_file(doc.storage_key)
                except FileNotFoundError:
                    continue
                arcname = f"{prefix}{doc.original_filename}"
                zf.writestr(arcname, data)

        zf.writestr(f"{base_name}/", "")
        add_directory(directory, f"{base_name}/")

    buffer.seek(0)
    return buffer
