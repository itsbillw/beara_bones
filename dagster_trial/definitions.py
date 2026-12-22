"""The dbt project as Dagster assets, for the trial only: the build that each publish runs."""

import os
import sys
from pathlib import Path

import dagster as dg
from dagster_dbt import DbtCliResource, DbtProject, dbt_assets

from football.gates import CURRENT_SELECT

ROOT = Path(__file__).resolve().parents[1]
project = DbtProject(ROOT / "data_modelling", profiles_dir=ROOT / "data_modelling")


@dbt_assets(manifest=project.manifest_path, project=project, select=CURRENT_SELECT)
def marts(context: dg.AssetExecutionContext, dbt: DbtCliResource):
    yield from dbt.cli(["build"], context=context).stream()


refresh = dg.define_asset_job("refresh", selection=[marts])
defs = dg.Definitions(
    assets=[marts],
    jobs=[refresh],
    schedules=[dg.ScheduleDefinition(job=refresh, cron_schedule="45 23 * * *", execution_timezone="Europe/Madrid")],
    resources={"dbt": DbtCliResource(project_dir=project, dbt_executable=str(Path(sys.executable).with_name("dbt")))},
)
os.environ.setdefault("DBT_SEND_ANONYMOUS_USAGE_STATS", "false")
