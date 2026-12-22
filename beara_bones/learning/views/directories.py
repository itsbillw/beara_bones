"""Renaming, moving and zip import/export of directories."""

import logging
import uuid

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect
from django.utils.text import slugify
from django.views.decorators.http import require_http_methods
from home.error_alerts import page_failed

from ..forms import (
    MoveItemForm,
    RenameDirectoryForm,
    folder_exists_message,
)
from ..models import LearningDirectory
from ..zip_utils import ZipImportError, build_directory_zip, extract_zip_to_directory
from ._helpers import (
    VaultRequest,
    _get_directory_for_user,
    _is_directory_descendant,
    _save_directory,
    _save_uploaded_document,
    _user_directories,
)

logger = logging.getLogger(__name__)


@login_required
@require_http_methods(["POST"])
def directory_rename(request: VaultRequest, dir_id: uuid.UUID) -> HttpResponse:
    """Rename a directory."""
    directory = _get_directory_for_user(request.user, dir_id)
    form = RenameDirectoryForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Could not rename folder.")
        return redirect("learning:directory", dir_id=directory.id)
    name = form.cleaned_data["name"]
    if LearningDirectory.name_taken(request.user, directory.parent, name, exclude=directory):
        messages.error(request, folder_exists_message(name))
        return redirect("learning:directory", dir_id=directory.id)
    old_name, old_slug = directory.name, directory.slug
    directory.name = name
    directory.slug = slugify(name) or "folder"
    if _save_directory(directory, update_fields=["name", "slug", "updated_at"]):
        messages.success(request, "Folder renamed.")
    else:
        directory.name, directory.slug = old_name, old_slug
        messages.error(request, folder_exists_message(name))
    return redirect("learning:directory", dir_id=directory.id)


@login_required
@require_http_methods(["POST"])
def directory_move(request: VaultRequest, dir_id: uuid.UUID) -> HttpResponse:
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
            elif LearningDirectory.name_taken(request.user, new_parent, directory.name, exclude=directory):
                messages.error(request, folder_exists_message(directory.name, "there"))
            else:
                old_parent = directory.parent
                directory.parent = new_parent
                if _save_directory(directory, update_fields=["parent", "updated_at"]):
                    messages.success(request, "Folder moved.")
                    return redirect("learning:directory", dir_id=new_parent.id)
                directory.parent = old_parent
                messages.error(request, folder_exists_message(directory.name, "there"))
    else:
        messages.error(request, "Could not move folder.")
    return redirect("learning:directory", dir_id=directory.id)


@login_required
@require_http_methods(["POST"])
def directory_import_zip(request: VaultRequest, dir_id: uuid.UUID) -> HttpResponse:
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
        logger.exception("Zip import into folder %s failed", directory.id)
        page_failed(request)
        if is_ajax:
            return JsonResponse(
                {"status": "error", "message": "Could not import zip file."},
                status=500,
            )
        messages.error(request, "Could not import zip file.")
    return redirect("learning:directory", dir_id=directory.id)


@login_required
@require_http_methods(["GET"])
def directory_export_zip(request: VaultRequest, dir_id: uuid.UUID) -> HttpResponse:
    """Export a directory as a zip download."""
    directory = _get_directory_for_user(request.user, dir_id)
    buffer = build_directory_zip(directory)
    response = HttpResponse(buffer.getvalue(), content_type="application/zip")
    response["Content-Disposition"] = f'attachment; filename="{directory.name}.zip"'
    return response
