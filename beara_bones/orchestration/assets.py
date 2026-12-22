"""
What Dagster's page draws: the path from the API to the site.

Raw pulls from the API (object store) → warehouse pulls → dbt's models and tests → the tables the site reads.
The two kinds of pull have a partition for each league and season. These only describe the data: the refresh
job (orchestration.runs) makes it, and says so as it goes.
"""

from collections.abc import Sequence
from functools import cache

import dagster as dg
from dagster_dbt import DagsterDbtTranslator
from dagster_dbt.asset_utils import build_dbt_specs

from football.gates import CURRENT_SELECT, SERVING_MARTS
from orchestration.manifest import load_manifest

DBT_ID = "dagster_dbt/unique_id"  # where dagster-dbt keeps dbt's own name of a model or test

RAW_PULLS = dg.AssetKey("raw_pulls")
WAREHOUSE_PULLS = dg.AssetKey("warehouse_pulls")
EVERY_PULL_PASSED = "every_pull_passed"

LEAGUE_SEASONS = dg.DynamicPartitionsDefinition(name="league_season")

pulls = [
    dg.AssetSpec(
        RAW_PULLS,
        partitions_def=LEAGUE_SEASONS,
        group_name="pulls",
        kinds={"api", "s3"},
        description="Every answer from API-Football, saved once and never changed, good or bad (ADR-0003).",
    ),
    dg.AssetSpec(
        WAREHOUSE_PULLS,
        deps=[RAW_PULLS],
        partitions_def=LEAGUE_SEASONS,
        group_name="pulls",
        kinds={"duckdb", "soda"},
        description="The newest pull of each league and season that passed every dbt and Soda check (ADR-0004).",
    ),
]

serving = [
    dg.AssetSpec(
        dg.AssetKey(["serving", mart]),
        deps=[dg.AssetKey(mart)],
        group_name="site",
        kinds={"postgres"},
        description=f"{mart} as the site reads it, swapped in together with the others (ADR-0007).",
    )
    for mart in SERVING_MARTS
]


@cache
def dbt_specs() -> tuple[Sequence[dg.AssetSpec], Sequence[dg.AssetCheckSpec]]:
    """The models that a publish builds and their tests. What they read from outside that set is a pull."""
    models, checks = build_dbt_specs(
        translator=DagsterDbtTranslator(),
        manifest=load_manifest(),
        select=CURRENT_SELECT,
        exclude="",
        selector="",
        io_manager_key=None,
        project=None,
    )
    inside = {spec.key for spec in models}
    drawn = []
    for spec in models:
        reads = {dep.asset_key for dep in spec.deps}
        deps = [key for key in sorted(reads) if key in inside]
        if reads - inside:
            deps.append(WAREHOUSE_PULLS)
        drawn.append(spec.replace_attributes(deps=deps, group_name="marts"))
    return drawn, checks


@cache
def checks() -> list[dg.AssetChecksDefinition]:
    """dbt's tests, and the one that says whether every league's pull passed. The refresh runs them all."""

    @dg.multi_asset_check(
        name="checks_of_the_refresh",
        specs=[
            *dbt_specs()[1],
            dg.AssetCheckSpec(
                EVERY_PULL_PASSED,
                asset=WAREHOUSE_PULLS,
                description="Whether each league and season passed its checks.",
            ),
        ],
    )
    def of_the_refresh():  # type: ignore[no-untyped-def]  # Dagster would want an annotation per check
        raise dg.Failure("These checks are part of the refresh job. Run that.")

    return [of_the_refresh]
