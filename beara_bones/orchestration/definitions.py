"""
What Dagster loads (`dagster api grpc -m orchestration.definitions`, from beara_bones/): the graph, the refresh
job and its schedule.
"""

import os

import dagster as dg
import django
from django.apps import apps

if not apps.ready:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "beara_bones.settings.dev")
    django.setup()

from orchestration import assets, runs  # noqa: E402

nightly = dg.ScheduleDefinition(
    name="nightly",
    job=runs.refresh,
    # Late enough for the day's results, and clear of the 04:00 backup.
    cron_schedule="45 23 * * *",
    execution_timezone="Europe/Madrid",
    # Stops a run that hangs, which would hold the pipeline's lock and block the next night's.
    tags={"dagster/max_runtime": str(2 * 60 * 60)},
    # On from the start: the page is view-only, so nobody could turn it on there.
    default_status=dg.DefaultScheduleStatus.RUNNING,
    description="The nightly refresh. A night missed while the server was off is made up for when it starts.",
)

defs = dg.Definitions(
    assets=[*assets.pulls, *assets.dbt_specs()[0], *assets.serving],
    asset_checks=assets.checks(),
    jobs=[runs.refresh],
    schedules=[nightly],
)
