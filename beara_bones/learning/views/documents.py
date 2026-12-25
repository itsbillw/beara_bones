"""Viewing and managing a single document."""

import io
import json
import uuid

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods

from football.object_store import StoreTrouble

from ..forms import (
    DocumentMetadataForm,
    MoveItemForm,
    RenameDocumentForm,
)
from ..markdown_utils import (
    build_preview_index,
    cached_render_markdown,
    get_user_markdown_raw_contents,
    parse_frontmatter,
)
from ..markdown_utils import (
    find_backlinks_with_contents as find_backlinks,
)
from ..models import (
    LearningActivity,
    LearningDocument,
    LearningStarred,
)
from ..storage import (
    delete_file,
    open_file,
    overwrite_file,
)
from ._helpers import (
    VaultRequest,
    _all_user_documents,
    _compute_content_hash,
    _get_directory_for_user,
    _get_document_for_user,
    _maybe_generate_thumbnail,
    _record_activity,
    _remove_late_picture,
    _starred_ids,
    _vault_context_with_breadcrumbs,
)


def _split_note(user: User, note_id: str | None) -> tuple[LearningDocument | None, str]:
    """The markdown note shown beside a PDF (``?note=<id>``), rendered to HTML.

    The note goes straight into the page rather than an iframe: the site's CSP forbids
    framing (frame-ancestors 'none'), and a frame would hold the whole site layout.
    An invalid, unknown, non-markdown or unreadable note id shows no note.
    """
    if not note_id:
        return None, ""
    try:
        note = LearningDocument.objects.get(
            id=uuid.UUID(note_id),
            owner=user,
            content_type=LearningDocument.ContentType.MARKDOWN,
        )
        raw = open_file(note.storage_key).decode("utf-8")
    except ValueError, LearningDocument.DoesNotExist, FileNotFoundError, UnicodeDecodeError:
        return None, ""

    all_docs = _all_user_documents(user)
    raw_contents = get_user_markdown_raw_contents(user.id, all_docs)
    raw_contents[str(note.id)] = raw
    _frontmatter, body = parse_frontmatter(raw)
    previews = build_preview_index(all_docs, raw_contents)
    keep = None not in raw_contents.values()
    return note, cached_render_markdown(note, body, all_docs, previews, keep=keep)


@login_required
@require_http_methods(["GET"])
def document_view(request: VaultRequest, doc_id: uuid.UUID) -> HttpResponse:
    """Render PDF or markdown document."""
    document = _get_document_for_user(request.user, doc_id)
    breadcrumbs = document.directory.get_ancestors() + [document.directory]
    _record_activity(request.user, document)

    if document.content_type == LearningDocument.ContentType.PDF:
        activity = LearningActivity.objects.filter(
            user=request.user,
            document=document,
        ).first()
        split_note, split_note_html = _split_note(request.user, request.GET.get("note"))
        folder_notes = list(
            LearningDocument.objects.filter(
                owner=request.user,
                directory=document.directory,
                content_type=LearningDocument.ContentType.MARKDOWN,
            ).order_by("title"),
        )
        ctx = _vault_context_with_breadcrumbs(
            request,
            breadcrumbs,
            document=document,
            current_directory=document.directory,
            raw_url=reverse("learning:document_raw", kwargs={"doc_id": document.id}),
            initial_page=activity.last_page if activity and activity.last_page else 1,
            progress_url=reverse(
                "learning:document_progress",
                kwargs={"doc_id": document.id},
            ),
            split_note=split_note,
            split_note_html=split_note_html,
            folder_notes=folder_notes,
            is_starred=LearningStarred.objects.filter(
                user=request.user,
                document=document,
            ).exists(),
        )
        return render(request, "learning/document_pdf.html", ctx)

    try:
        raw = open_file(document.storage_key).decode("utf-8")
    except FileNotFoundError, UnicodeDecodeError:
        raise Http404("Document content not found") from None

    all_docs = _all_user_documents(request.user)
    raw_contents = get_user_markdown_raw_contents(request.user.id, all_docs)
    raw_contents[str(document.id)] = raw

    frontmatter, body = parse_frontmatter(raw)
    previews = build_preview_index(all_docs, raw_contents)
    keep = None not in raw_contents.values()
    html_content = cached_render_markdown(document, body, all_docs, previews, keep=keep)
    backlinks = find_backlinks(document, all_docs, raw_contents)

    starred = _starred_ids(request.user)
    ctx = _vault_context_with_breadcrumbs(
        request,
        breadcrumbs,
        document=document,
        current_directory=document.directory,
        html_content=html_content,
        frontmatter=frontmatter,
        backlinks=backlinks,
        is_starred=document.id in starred,
    )
    return render(request, "learning/document_markdown.html", ctx)


@login_required
@require_http_methods(["GET", "POST"])
def document_edit(request: VaultRequest, doc_id: uuid.UUID) -> HttpResponse:
    """Edit markdown document content."""
    document = _get_document_for_user(request.user, doc_id)
    if document.content_type != LearningDocument.ContentType.MARKDOWN:
        raise Http404("Only markdown documents can be edited")

    breadcrumbs = document.directory.get_ancestors() + [document.directory]

    if request.method == "POST":
        content = request.POST.get("content", "")
        data = content.encode("utf-8")
        size = overwrite_file(document.storage_key, io.BytesIO(data))
        document.size_bytes = size
        document.content_hash = _compute_content_hash(data)
        document.save(update_fields=["size_bytes", "content_hash", "updated_at"])
        messages.success(request, "Note saved.")
        return redirect("learning:document", doc_id=document.id)

    try:
        raw = open_file(document.storage_key).decode("utf-8")
    except FileNotFoundError, UnicodeDecodeError:
        raise Http404("Document content not found") from None

    all_docs = _all_user_documents(request.user)
    note_titles = sorted(
        {d.title for d in all_docs if d.content_type == LearningDocument.ContentType.MARKDOWN},
    )

    ctx = _vault_context_with_breadcrumbs(
        request,
        breadcrumbs,
        document=document,
        current_directory=document.directory,
        content=raw,
        note_titles_json=json.dumps(note_titles),
    )
    return render(request, "learning/document_edit.html", ctx)


@login_required
@require_http_methods(["GET"])
def document_raw(request: VaultRequest, doc_id: uuid.UUID) -> HttpResponse:
    """Stream raw file bytes for PDF.js or download."""
    document = _get_document_for_user(request.user, doc_id)
    try:
        data = open_file(document.storage_key)
    except FileNotFoundError:
        raise Http404("Document not found") from None

    if document.content_type == LearningDocument.ContentType.PDF:
        content_type = "application/pdf"
    else:
        content_type = "text/markdown; charset=utf-8"

    response = HttpResponse(data, content_type=content_type)
    response["Content-Disposition"] = f'inline; filename="{document.original_filename}"'
    return response


@login_required
@require_http_methods(["GET"])
def document_thumbnail(request: VaultRequest, doc_id: uuid.UUID) -> HttpResponse:
    """Serve document thumbnail PNG."""
    document = _get_document_for_user(request.user, doc_id)
    if not document.thumbnail_key:
        if document.content_type == LearningDocument.ContentType.PDF:
            try:
                data = open_file(document.storage_key)
                _maybe_generate_thumbnail(document, data)
            except FileNotFoundError:
                raise Http404("Thumbnail not found") from None
        if not document.thumbnail_key:
            raise Http404("Thumbnail not found")

    try:
        data = open_file(document.thumbnail_key)
    except FileNotFoundError:
        raise Http404("Thumbnail not found") from None

    return HttpResponse(data, content_type="image/png")


@login_required
@require_http_methods(["POST"])
def document_progress(request: VaultRequest, doc_id: uuid.UUID) -> HttpResponse:
    """Save PDF reading progress."""
    document = _get_document_for_user(request.user, doc_id)
    # The PDF viewer posts form data. CsrfViewMiddleware has already parsed that
    # body, so read request.POST; only JSON callers need request.body.
    try:
        if request.content_type == "application/json":
            page = int(json.loads(request.body).get("page", 1))
        else:
            page = int(request.POST.get("page", 1))
    except json.JSONDecodeError, AttributeError, TypeError, ValueError:
        return JsonResponse({"error": "Invalid page"}, status=400)

    _record_activity(request.user, document, last_page=max(1, page))
    return JsonResponse({"ok": True, "page": page})


@login_required
@require_http_methods(["POST"])
def document_meta(request: VaultRequest, doc_id: uuid.UUID) -> HttpResponse:
    """Update document metadata and tags."""
    document = _get_document_for_user(request.user, doc_id)
    form = DocumentMetadataForm(request.POST, instance=document)
    if form.is_valid():
        form.save()
        form.save_tags(request.user)
        if request.htmx:
            return HttpResponse(status=204)
        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return JsonResponse({"ok": True})
        messages.success(request, "Metadata updated.")
    else:
        if request.htmx:
            return JsonResponse({"error": form.errors}, status=422)
        messages.error(request, "Could not update metadata.")
    return redirect("learning:document", doc_id=document.id)


@login_required
@require_http_methods(["POST"])
def document_star(request: VaultRequest, doc_id: uuid.UUID) -> HttpResponse:
    """Toggle starred status."""
    document = _get_document_for_user(request.user, doc_id)
    starred = LearningStarred.objects.filter(user=request.user, document=document)
    if starred.exists():
        starred.delete()
        is_starred = False
    else:
        LearningStarred.objects.create(user=request.user, document=document)
        is_starred = True
    if request.htmx:
        starred_ids = _starred_ids(request.user)
        return render(
            request,
            "learning/_file_item.html",
            {"doc": document, "show_star": True, "starred_ids": starred_ids},
        )
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return JsonResponse({"starred": is_starred})
    came_from = request.META.get("HTTP_REFERER", "")
    if url_has_allowed_host_and_scheme(came_from, {request.get_host()}, require_https=request.is_secure()):
        return redirect(came_from)
    return redirect("learning:vault")


@login_required
@require_http_methods(["POST"])
def document_delete(request: VaultRequest, doc_id: uuid.UUID) -> HttpResponse:
    """Delete a document and its storage."""
    document = _get_document_for_user(request.user, doc_id)
    directory_id = document.directory_id
    try:
        if document.thumbnail_key:
            delete_file(document.thumbnail_key)
            # Saved at once: if the file then can't be removed, the document has no picture, not a broken one.
            # update() rather than save(), which fails if the same delete has just removed the row.
            LearningDocument.objects.filter(pk=document.pk).update(thumbnail_key="")
        delete_file(document.storage_key)
    except StoreTrouble:
        messages.error(request, "Not deleted. The vault can't reach its files right now. Try again in a few minutes.")
    else:
        document.delete()
        if document.content_type == LearningDocument.ContentType.PDF:
            # A browser may have asked for the picture since it was removed, and a new one was then made. Once the
            # document has gone, no more are kept.
            _remove_late_picture(doc_id)
        messages.success(request, "Document deleted.")
    return redirect("learning:directory", dir_id=directory_id)


@login_required
@require_http_methods(["POST"])
def document_rename(request: VaultRequest, doc_id: uuid.UUID) -> HttpResponse:
    """Rename a document title."""
    document = _get_document_for_user(request.user, doc_id)
    form = RenameDocumentForm(request.POST)
    if form.is_valid():
        document.title = form.cleaned_data["title"]
        document.save(update_fields=["title", "updated_at"])
        messages.success(request, "Document renamed.")
    else:
        messages.error(request, "Could not rename document.")
    return redirect("learning:directory", dir_id=document.directory_id)


@login_required
@require_http_methods(["POST"])
def document_move(request: VaultRequest, doc_id: uuid.UUID) -> HttpResponse:
    """Move a document to another directory."""
    document = _get_document_for_user(request.user, doc_id)
    form = MoveItemForm(request.POST)
    if form.is_valid():
        target = _get_directory_for_user(
            request.user,
            form.cleaned_data["directory_id"],
        )
        document.directory = target
        document.save(update_fields=["directory", "updated_at"])
        messages.success(request, "Document moved.")
        return redirect("learning:directory", dir_id=target.id)
    messages.error(request, "Could not move document.")
    return redirect("learning:directory", dir_id=document.directory_id)
