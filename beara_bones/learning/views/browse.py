"""Vault browsing: home, directories, search and the note-titles API."""

import uuid

from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_http_methods

from ..models import (
    LearningActivity,
    LearningDirectory,
    LearningDocument,
    LearningStarred,
)
from ..search_utils import search_documents
from ._helpers import (
    VaultRequest,
    _apply_filters,
    _get_directory_for_user,
    _sort_items,
    _vault_context,
    _vault_context_with_breadcrumbs,
)


def _recent_documents(user: User, limit: int = 15) -> list[LearningDocument]:
    activities = (
        LearningActivity.objects.filter(user=user)
        .select_related("document", "document__directory")
        .order_by("-last_viewed_at")[:limit]
    )
    return [a.document for a in activities]


def _starred_documents(user: User) -> list[LearningDocument]:
    starred = (
        LearningStarred.objects.filter(user=user)
        .select_related("document", "document__directory")
        .order_by("-created_at")
    )
    return [s.document for s in starred]


@login_required
@require_http_methods(["GET"])
def vault(request: VaultRequest) -> HttpResponse:
    """Vault root: top-level directories, recent, and starred."""
    directories = list(
        LearningDirectory.objects.filter(
            owner=request.user,
            parent__isnull=True,
        ).order_by("name"),
    )
    child_directories, documents = _sort_items(
        directories,
        [],
        request.GET.get("sort") or "name",
    )
    ctx = _vault_context(
        request,
        current_directory=None,
        child_directories=child_directories,
        documents=documents,
        breadcrumbs=[],
        recent_documents=_recent_documents(request.user),
        starred_documents=_starred_documents(request.user),
        breadcrumb_levels=[],
    )
    return render(request, "learning/vault.html", ctx)


@login_required
@require_http_methods(["GET"])
def directory_detail(request: VaultRequest, dir_id: uuid.UUID) -> HttpResponse:
    """Browse a directory's subfolders and documents."""
    directory = _get_directory_for_user(request.user, dir_id)
    child_directories = list(
        directory.children.filter(owner=request.user).order_by("name"),
    )
    documents = list(
        directory.documents.filter(owner=request.user).prefetch_related("tags"),
    )
    content_filter = request.GET.get("type")
    tag_slug = request.GET.get("tag")
    sort_by = request.GET.get("sort") or "name"
    documents = _apply_filters(documents, content_filter, tag_slug)
    child_directories, documents = _sort_items(child_directories, documents, sort_by)
    breadcrumbs = directory.get_ancestors() + [directory]
    ctx = _vault_context_with_breadcrumbs(
        request,
        breadcrumbs,
        current_directory=directory,
        child_directories=child_directories,
        documents=documents,
        recent_documents=[],
        starred_documents=[],
    )
    return render(request, "learning/vault.html", ctx)


@login_required
@require_http_methods(["GET"])
def search(request: VaultRequest) -> HttpResponse:
    """Search documents by title and filename."""
    query = (request.GET.get("q") or "").strip()
    results: list[LearningDocument] = []
    if query:
        results = list(search_documents(request.user, query))
    ctx = _vault_context(
        request,
        query=query,
        results=results,
    )
    return render(request, "learning/search.html", ctx)


@login_required
@require_http_methods(["GET"])
def note_titles_api(request: VaultRequest) -> HttpResponse:
    """JSON list of markdown note titles for wikilink autocomplete."""
    titles = list(
        LearningDocument.objects.filter(
            owner=request.user,
            content_type=LearningDocument.ContentType.MARKDOWN,
        ).values_list("title", flat=True),
    )
    return JsonResponse({"titles": sorted(titles)})
