"""
What Dagster loads (`dagster api grpc -m orchestration.definitions`, from beara_bones/): the graph, the refresh
job and its schedule.
"""

import os
import shutil
import subprocess  # nosec B404

import dagster as dg
import django
from django.apps import apps

if not apps.ready:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "beara_bones.settings.dev")
    django.setup()

from orchestration import assets, runs  # noqa: E402

TIMER = "beara-refresh.timer"


def _timer_is_on() -> bool:
    systemctl = shutil.which("systemctl")
    if systemctl is None:
        return False
    done = subprocess.run([systemctl, "is-active", "--quiet", TIMER], check=False)  # nosec B603
    return done.returncode == 0


def _tonight(_context: dg.ScheduleEvaluationContext) -> dg.RunRequest | dg.SkipReason:
    """If scripts/dagster.sh was cut off between the two, both are on, and only one should refresh."""
    if _timer_is_on():
        return dg.SkipReason(f"{TIMER} is on, so it runs the nightly refresh.")
    # The tag stops a run that hangs, which would hold the pipeline's lock and block the next night's.
    return dg.RunRequest(tags={"dagster/max_runtime": str(2 * 60 * 60)})


nightly = dg.ScheduleDefinition(
    name="nightly",
    job=runs.refresh,
    # Late enough for the day's results, and clear of the 04:00 backup.
    cron_schedule="45 23 * * *",
    execution_timezone="Europe/Madrid",
    execution_fn=_tonight,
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
