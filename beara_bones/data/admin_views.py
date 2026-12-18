"""
Admin-only views to trigger football pipeline refresh and rebuild from the object store.
"""

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.core.management import call_command
from django.http import HttpResponseRedirect
from django.shortcuts import render
from django.urls import reverse

from data.pipeline_service import enqueue_pipeline_refresh
from football.locking import is_locked

ALREADY_RUNNING = "Pipeline already in progress. Try again when it finishes."


@staff_member_required
def pipeline_control(request):
    """Show a simple page with Refresh and Rebuild buttons."""
    return render(request, "admin/data/pipeline_control.html")


@staff_member_required
def pipeline_refresh(request):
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
def pipeline_rebuild(request):
    """POST only: run rebuild_football_from_storage (blocking)."""
    if request.method != "POST":
        return HttpResponseRedirect(reverse("data:admin_pipeline"))
    if is_locked():
        messages.warning(request, ALREADY_RUNNING)
        return HttpResponseRedirect(reverse("data:admin_pipeline"))
    try:
        call_command("rebuild_football_from_storage")
        messages.success(request, "Rebuild from storage completed.")
    except Exception as e:
        messages.error(request, str(e))
    return HttpResponseRedirect(reverse("data:admin_pipeline"))
