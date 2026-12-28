"""
Admin-only views to trigger football pipeline refresh and rebuild from the object store.
"""

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.shortcuts import render
from django.urls import reverse

from data.pipeline_service import enqueue_football_rebuild, enqueue_pipeline_refresh

ALREADY_RUNNING = "Pipeline already in progress or waiting to start. Try again when it finishes."


@staff_member_required
def pipeline_control(request: HttpRequest) -> HttpResponse:
    """Show a simple page with Refresh and Rebuild buttons."""
    return render(request, "admin/data/pipeline_control.html")


@staff_member_required
def pipeline_refresh(request: HttpRequest) -> HttpResponse:
    """POST only: start run_football_pipeline in background."""
    if request.method != "POST":
        return HttpResponseRedirect(reverse("data:admin_pipeline"))
    result = enqueue_pipeline_refresh(source="admin_button")
    if result["status"] == "already_running":
        messages.warning(request, ALREADY_RUNNING)
    else:
        messages.success(request, result.get("message", "Pipeline refresh started."))
    return HttpResponseRedirect(reverse("data:admin_pipeline"))


@staff_member_required
def pipeline_rebuild(request: HttpRequest) -> HttpResponse:
    """POST only: queue rebuild_football_from_storage (minutes long, so never in the request)."""
    if request.method != "POST":
        return HttpResponseRedirect(reverse("data:admin_pipeline"))
    result = enqueue_football_rebuild(source="admin_button")
    if result["status"] == "already_running":
        messages.warning(request, ALREADY_RUNNING)
    else:
        messages.success(request, result.get("message", "Rebuild started."))
    return HttpResponseRedirect(reverse("data:admin_pipeline"))
