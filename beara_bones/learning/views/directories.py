"""Renaming, moving and zip import/export of directories."""

from __future__ import annotations

import uuid

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect
from django.utils.text import slugify
from django.views.decorators.http import require_http_methods

from ..forms import (
    MoveItemForm,
    RenameDirectoryForm,
)
from ..zip_utils import ZipImportError, build_directory_zip, extract_zip_to_directory
from ._helpers import (
    _get_directory_for_user,
    _is_directory_descendant,
    _save_uploaded_document,
    _user_directories,
)


@login_required
@require_http_methods(["POST"])
def directory_rename(request, dir_id: uuid.UUID):
    """Rename a directory."""
    directory = _get_directory_for_user(request.user, dir_id)
    form = RenameDirectoryForm(request.POST)
    if form.is_valid():
        directory.name = form.cleaned_data["name"]
        directory.slug = slugify(directory.name) or "folder"
        directory.save(update_fields=["name", "slug", "updated_at"])
        messages.success(request, "Folder renamed.")
    else:
        messages.error(request, "Could not rename folder.")
    return redirect("learning:directory", dir_id=directory.id)


@login_required
@require_http_methods(["POST"])
def directory_move(request, dir_id: uuid.UUID):
    """Move a directory to a new parent."""
    directory = _get_directory_for_user(request.user, dir_id)
    form = MoveItemForm(request.POST)
    if form.is_valid():
        target_id = form.cleaned_data["directory_id"]
        if target_id == directory.id:
            messages.error(request, "Cannot move folder into itself.")
        else:
            new_parent = _get_directory_for_user(request.user, target_id)
            parent_map = {d.id: d.parent_id for d in _user_directories(request.user)}
            if _is_directory_descendant(new_parent.id, directory.id, parent_map):
                messages.error(request, "Cannot move folder into its own subfolder.")
            else:
                directory.parent = new_parent
                directory.save(update_fields=["parent", "updated_at"])
                messages.success(request, "Folder moved.")
                return redirect("learning:directory", dir_id=new_parent.id)
    else:
        messages.error(request, "Could not move folder.")
    return redirect("learning:directory", dir_id=directory.id)


@login_required
@require_http_methods(["POST"])
def directory_import_zip(request, dir_id: uuid.UUID):
    """Import a zip archive into a directory."""
    directory = _get_directory_for_user(request.user, dir_id)
    is_ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest"
    zip_upload = request.FILES.get("file")
    if not zip_upload:
        if is_ajax:
            return JsonResponse(
                {"status": "error", "message": "No zip file provided."},
                status=400,
            )
        messages.error(request, "No zip file provided.")
        return redirect("learning:directory", dir_id=directory.id)

    try:
        dirs, docs = extract_zip_to_directory(
            request.user,
            directory,
            zip_upload,
            lambda user, dir_obj, buf: _save_uploaded_document(user, dir_obj, buf)[0],
        )
        msg = f"Imported {docs} file(s) and {dirs} folder(s)."
        if is_ajax:
            return JsonResponse(
                {"status": "ok", "message": msg, "dirs": dirs, "docs": docs},
            )
        messages.success(request, msg)
    except ZipImportError as exc:
        if is_ajax:
            return JsonResponse({"status": "error", "message": str(exc)}, status=400)
        messages.error(request, str(exc))
    except Exception:
        if is_ajax:
            return JsonResponse(
                {"status": "error", "message": "Could not import zip file."},
                status=500,
            )
        messages.error(request, "Could not import zip file.")
    return redirect("learning:directory", dir_id=directory.id)


@login_required
@require_http_methods(["GET"])
def directory_export_zip(request, dir_id: uuid.UUID):
    """Export a directory as a zip download."""
    directory = _get_directory_for_user(request.user, dir_id)
    buffer = build_directory_zip(directory)
    response = HttpResponse(buffer.getvalue(), content_type="application/zip")
    response["Content-Disposition"] = f'attachment; filename="{directory.name}.zip"'
    return response
