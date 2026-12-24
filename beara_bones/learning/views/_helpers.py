"""Shared helpers for the learning views (lookups, filtering, sorting, uploads)."""

import hashlib
import io
import logging
import uuid
from pathlib import Path
from typing import Any

from django.contrib.auth.models import User
from django.core.files import File
from django.db import IntegrityError, transaction
from django.http import Http404, HttpRequest
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django_htmx.middleware import HtmxDetails

from ..forms import (
    CreateDirectoryForm,
)
from ..models import (
    LearningActivity,
    LearningDirectory,
    LearningDocument,
    LearningStarred,
    LearningTag,
)
from ..storage import (
    build_storage_key,
    build_thumbnail_key,
    delete_file,
    save_file,
    save_thumbnail,
    undo_files,
)
from ..thumbnail_utils import generate_pdf_thumbnail
from ..tree_utils import active_directory_path, build_directory_tree

logger = logging.getLogger(__name__)


class VaultRequest(HttpRequest):
    """The request behind login_required and HtmxMiddleware. For annotations only."""

    user: User
    htmx: HtmxDetails


def _uuid_or_404(value: uuid.UUID | str) -> uuid.UUID:
    """An id from the URL or a form field; a malformed one is not found, not a server error."""
    if isinstance(value, uuid.UUID):
        return value
    try:
        return uuid.UUID(value)
    except TypeError, ValueError, AttributeError:
        raise Http404("No such folder or document.") from None


def _get_directory_for_user(user: User, dir_id: uuid.UUID | str) -> LearningDirectory:
    return get_object_or_404(LearningDirectory, id=_uuid_or_404(dir_id), owner=user)


def _save_directory(directory: LearningDirectory, **kwargs: Any) -> bool:
    """Save, or return False if a folder of the same name got there first (unique constraint)."""
    try:
        with transaction.atomic():
            directory.save(**kwargs)
    except IntegrityError:
        return False
    return True


def _get_document_for_user(user: User, doc_id: uuid.UUID) -> LearningDocument:
    return get_object_or_404(LearningDocument, id=doc_id, owner=user)


def _all_user_documents(user: User) -> list[LearningDocument]:
    return list(
        LearningDocument.objects.filter(owner=user).prefetch_related("tags"),
    )


def _user_directories(user: User) -> list[LearningDirectory]:
    return list(LearningDirectory.objects.filter(owner=user).select_related("parent"))


def _content_type_from_filename(filename: str) -> LearningDocument.ContentType:
    ext = Path(filename).suffix.lower()
    if ext == ".pdf":
        return LearningDocument.ContentType.PDF
    return LearningDocument.ContentType.MARKDOWN


def _title_from_filename(filename: str) -> str:
    return Path(filename).stem.replace("-", " ").replace("_", " ").title()


def _compute_content_hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _record_activity(
    user: User,
    document: LearningDocument,
    last_page: int | None = None,
) -> None:
    defaults: dict[str, Any] = {"last_viewed_at": timezone.now()}
    if last_page is not None:
        defaults["last_page"] = last_page
    LearningActivity.objects.update_or_create(
        user=user,
        document=document,
        defaults=defaults,
    )


def _starred_ids(user: User) -> set[uuid.UUID]:
    return set(
        LearningStarred.objects.filter(user=user).values_list("document_id", flat=True),
    )


def _build_sibling_map(
    all_dirs: list[LearningDirectory],
) -> dict[uuid.UUID | None, list[LearningDirectory]]:
    from collections import defaultdict

    by_parent: dict[uuid.UUID | None, list[LearningDirectory]] = defaultdict(list)
    for directory in all_dirs:
        by_parent[directory.parent_id].append(directory)
    for siblings in by_parent.values():
        siblings.sort(key=lambda d: d.name.lower())
    return by_parent


def _breadcrumb_siblings(
    breadcrumbs: list[LearningDirectory],
    sibling_map: dict[uuid.UUID | None, list[LearningDirectory]],
) -> list[dict[str, Any]]:
    """Sibling folders at each breadcrumb level for dropdown navigation."""
    levels: list[dict[str, Any]] = []
    for crumb in breadcrumbs:
        siblings = sibling_map.get(crumb.parent_id, [])
        levels.append({"current": crumb, "siblings": siblings})
    return levels


def _is_directory_descendant(
    candidate_id: uuid.UUID,
    ancestor_id: uuid.UUID,
    parent_map: dict[uuid.UUID, uuid.UUID | None],
) -> bool:
    current: uuid.UUID | None = candidate_id
    while current is not None:
        if current == ancestor_id:
            return True
        current = parent_map.get(current)
    return False


def _apply_filters(
    documents: list[LearningDocument],
    content_filter: str | None,
    tag_slug: str | None,
) -> list[LearningDocument]:
    result = documents
    if content_filter == "pdf":
        result = [d for d in result if d.content_type == LearningDocument.ContentType.PDF]
    elif content_filter == "markdown":
        result = [d for d in result if d.content_type == LearningDocument.ContentType.MARKDOWN]
    if tag_slug:
        result = [d for d in result if any(t.slug == tag_slug for t in d.tags.all())]
    return result


def _sort_items(
    directories: list[LearningDirectory],
    documents: list[LearningDocument],
    sort_by: str,
) -> tuple[list[LearningDirectory], list[LearningDocument]]:
    if sort_by == "date":
        directories = sorted(directories, key=lambda d: d.updated_at, reverse=True)
        documents = sorted(documents, key=lambda d: d.updated_at, reverse=True)
    elif sort_by == "size":
        documents = sorted(documents, key=lambda d: d.size_bytes, reverse=True)
    elif sort_by == "type":
        documents = sorted(documents, key=lambda d: d.content_type)
    else:
        directories = sorted(directories, key=lambda d: d.name.lower())
        documents = sorted(documents, key=lambda d: d.title.lower())
    return directories, documents


def _vault_context(
    request: VaultRequest,
    current_directory: LearningDirectory | None = None,
    **extra: Any,
) -> dict[str, Any]:
    """Shared context for vault and document pages."""
    user = request.user
    all_dirs = _user_directories(user)
    tree_nodes = build_directory_tree(all_dirs)
    active_path = active_directory_path(current_directory)
    sibling_map = _build_sibling_map(all_dirs)
    all_tags = list(LearningTag.objects.filter(owner=user).order_by("name"))
    starred = _starred_ids(user)

    content_filter = request.GET.get("type") or ""
    tag_slug = request.GET.get("tag") or ""
    sort_by = request.GET.get("sort") or "name"

    ctx: dict[str, Any] = {
        "current_directory": current_directory,
        "tree_nodes": tree_nodes,
        "active_path": active_path,
        "sibling_map": sibling_map,
        "all_tags": all_tags,
        "starred_ids": starred,
        "content_filter": content_filter,
        "tag_slug": tag_slug,
        "sort_by": sort_by,
        "mkdir_form": CreateDirectoryForm(),
        "search_query": request.GET.get("q", ""),
    }
    ctx.update(extra)
    return ctx


def _vault_context_with_breadcrumbs(
    request: VaultRequest,
    breadcrumbs: list[LearningDirectory],
    **extra: Any,
) -> dict[str, Any]:
    ctx = _vault_context(request, **extra)
    ctx["breadcrumbs"] = breadcrumbs
    ctx["breadcrumb_levels"] = _breadcrumb_siblings(breadcrumbs, ctx["sibling_map"])
    return ctx


def _maybe_generate_thumbnail(document: LearningDocument, data: bytes) -> None:
    if document.content_type != LearningDocument.ContentType.PDF:
        return
    png = generate_pdf_thumbnail(data)
    if png:
        thumb_key = save_thumbnail(str(document.id), png)
        document.thumbnail_key = thumb_key
        try:
            with transaction.atomic():
                document.save(update_fields=["thumbnail_key"])
        except LearningDocument.NotUpdated:  # the document was deleted while its picture was being made
            document.thumbnail_key = ""
            _remove_late_picture(document.id)


def _remove_late_picture(doc_id: uuid.UUID) -> None:
    """Remove a picture that may have been stored while its document was being deleted.

    Nothing else points to it. Trouble is only logged: the document has gone, and that is what was asked for.
    """
    try:
        delete_file(build_thumbnail_key(str(doc_id)))
    except Exception as error:
        # No traceback: it would show the store's error as well, and that can name the file.
        logger.warning("Could not remove the picture of deleted document %s: %s", doc_id, type(error).__name__)


def _save_uploaded_document(
    user: User,
    directory: LearningDirectory,
    uploaded: File[bytes],
    *,
    warn_duplicates: bool = True,
) -> tuple[LearningDocument, str | None]:
    name = uploaded.name or ""  # validate_upload_file has refused a file with no name
    data = uploaded.read()
    uploaded.seek(0)
    content_hash = _compute_content_hash(data)

    duplicate_msg: str | None = None
    if warn_duplicates:
        duplicate = (
            LearningDocument.objects.filter(
                owner=user,
                content_hash=content_hash,
            )
            .exclude(content_hash="")
            .first()
        )
        if duplicate:
            duplicate_msg = f'"{name}" looks like a duplicate of "{duplicate.title}".'

    doc_id = uuid.uuid4()
    content_type = _content_type_from_filename(name)
    try:
        storage_key = save_file(user.id, str(directory.id), str(doc_id), name, io.BytesIO(data))
        with transaction.atomic():
            document = LearningDocument.objects.create(
                id=doc_id,
                owner=user,
                directory=directory,
                title=_title_from_filename(name),
                original_filename=Path(name).name,
                content_type=content_type,
                storage_key=storage_key,
                size_bytes=len(data),
                content_hash=content_hash,
            )
            _maybe_generate_thumbnail(document, data)
    except Exception:
        # Either file may be there, whole or in part, whatever failed.
        undo_files([build_storage_key(user.id, str(directory.id), str(doc_id), name), build_thumbnail_key(str(doc_id))])
        raise
    return document, duplicate_msg
