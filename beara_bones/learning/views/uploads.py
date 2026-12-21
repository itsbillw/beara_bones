"""Creating content: directories, file uploads and new notes."""

import json

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.files.base import ContentFile
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.utils.text import slugify
from django.views.decorators.http import require_http_methods

from ..forms import (
    NOTE_TEMPLATES,
    CreateDirectoryForm,
    CreateNoteForm,
    folder_exists_message,
    validate_upload_file,
)
from ..models import (
    LearningDocument,
)
from ._helpers import (
    VaultRequest,
    _get_directory_for_user,
    _save_directory,
    _save_uploaded_document,
    _starred_ids,
)


@login_required
@require_http_methods(["POST"])
def mkdir(request: VaultRequest) -> HttpResponse:
    """Create a new directory under current parent (or root)."""
    parent_id = request.POST.get("parent_id") or None
    parent = None
    if parent_id:
        parent = _get_directory_for_user(request.user, parent_id)

    form = CreateDirectoryForm(request.POST, owner=request.user, parent=parent)
    if form.is_valid():
        directory = form.save(commit=False)
        directory.owner = request.user
        directory.parent = parent
        if _save_directory(directory):
            messages.success(request, f'Created folder "{directory.name}".')
        else:
            messages.error(request, folder_exists_message(directory.name))
    elif form.has_error("name", "exists"):
        messages.error(request, str(form.errors["name"][0]))
    else:
        messages.error(request, "Could not create folder. Check the name and try again.")
    if parent:
        return redirect("learning:directory", dir_id=parent.id)
    return redirect("learning:vault")


@login_required
@require_http_methods(["POST"])
def upload(request: VaultRequest) -> HttpResponse:
    """Upload one or more PDF or markdown files into a directory."""
    directory_id = request.POST.get("directory_id")
    is_ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest"
    if not directory_id:
        if is_ajax:
            return JsonResponse(
                {"error": "Select a folder before uploading.", "results": [], "warnings": []},
                status=400,
            )
        messages.error(request, "Select a folder before uploading.")
        return redirect("learning:vault")

    directory = _get_directory_for_user(request.user, directory_id)
    files = request.FILES.getlist("file")
    if not files:
        if is_ajax:
            return JsonResponse(
                {"error": "No files selected.", "results": [], "warnings": []},
                status=400,
            )
        messages.error(request, "No files selected.")
        return redirect("learning:directory", dir_id=directory.id)

    uploaded_names: list[str] = []
    uploaded_docs: list[LearningDocument] = []
    results: list[dict[str, str]] = []
    warnings: list[str] = []
    for uploaded in files:
        name = uploaded.name or ""
        try:
            validate_upload_file(uploaded)
        except forms.ValidationError as exc:
            msg = f"{name}: {exc.messages[0]}"
            if is_ajax:
                return JsonResponse(
                    {
                        "error": msg,
                        "results": [
                            {
                                "name": name,
                                "status": "error",
                                "message": msg,
                            },
                        ],
                        "warnings": warnings,
                    },
                    status=400,
                )
            messages.error(request, msg)
            continue

        doc, dup_msg = _save_uploaded_document(request.user, directory, uploaded)
        if dup_msg:
            warnings.append(dup_msg)
            results.append(
                {
                    "name": name,
                    "status": "duplicate",
                    "message": dup_msg,
                    "doc_id": str(doc.id),
                },
            )
        else:
            results.append(
                {
                    "name": name,
                    "status": "ok",
                    "message": "",
                    "doc_id": str(doc.id),
                },
            )
        uploaded_names.append(name)
        uploaded_docs.append(doc)

    if request.headers.get("HX-Request"):
        return render(
            request,
            "learning/_upload_results.html",
            {
                "docs": uploaded_docs,
                "starred_ids": _starred_ids(request.user),
                "results": results,
                "results_json": json.dumps(results),
                "warnings": warnings,
            },
        )

    if is_ajax:
        return JsonResponse(
            {
                "uploaded": uploaded_names,
                "count": len(uploaded_names),
                "results": results,
                "warnings": warnings,
            },
        )

    if len(uploaded_names) == 1:
        messages.success(request, f'Uploaded "{uploaded_names[0]}".')
    elif uploaded_names:
        messages.success(request, f"Uploaded {len(uploaded_names)} files.")
    for warning in warnings:
        messages.warning(request, warning)

    return redirect("learning:directory", dir_id=directory.id)


@login_required
@require_http_methods(["POST"])
def create_note(request: VaultRequest) -> HttpResponse:
    """Create a new markdown note from a template."""
    directory_id = request.POST.get("directory_id")
    if not directory_id:
        messages.error(request, "Select a folder first.")
        return redirect("learning:vault")

    directory = _get_directory_for_user(request.user, directory_id)
    form = CreateNoteForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Could not create note.")
        return redirect("learning:directory", dir_id=directory.id)

    template_key = form.cleaned_data["template"]
    title = form.cleaned_data["title"]
    body = NOTE_TEMPLATES.get(template_key, "")
    if template_key == "blank" and not body:
        body = f"# {title}\n\n"
    elif "# " not in body[:200]:
        body = f"# {title}\n\n{body}"

    filename = slugify(title) or "note"
    filename = f"{filename}.md"
    content = body.encode("utf-8")

    doc, _ = _save_uploaded_document(
        request.user,
        directory,
        ContentFile(content, name=filename),
        warn_duplicates=False,
    )
    if doc:
        doc.title = title
        doc.save(update_fields=["title"])
        messages.success(request, f'Created note "{title}".')
        return redirect("learning:document_edit", doc_id=doc.id)
    return redirect("learning:directory", dir_id=directory.id)
