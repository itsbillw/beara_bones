"""Blocking quality gates for the football pipeline: the Soda contract and the dbt build."""

import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

os.environ.setdefault("SODA_CORE_TELEMETRY_ENABLED", "false")

REPO_ROOT = Path(__file__).resolve().parent.parent
DBT_PROJECT_DIR = REPO_ROOT / "data_modelling"
# What the publisher builds: fixtures_current, everything downstream (the marts), and the seed the marts read.
CURRENT_SELECT = "fixtures_current+ league_zones"
# What rebuilds after each league-season's load: fixtures_current and fct_fixtures, with their tests; never
# the serving marts, so a mart failure stops only the publish (spec §3.1), never a league-season's load.
POST_LOAD_SELECT = "fixtures_current fct_fixtures"
# The marts the publisher copies into Postgres serving.*, in order. Each carries the dbt tag `serving`.
SERVING_MARTS = (
    "fct_matches",
    "dim_team",
    "dim_team_season",
    "dim_league_season",
    "fct_matchweeks",
    "fct_standings_by_round",
    "fct_team_season",
    "fct_season_records",
    "fct_game_state",
    "fct_elo_ratings",
    "fct_elo_seasons",
    "fct_head_to_head",
)
CONTRACT_PATH = Path(__file__).resolve().parent / "soda" / "contracts" / "fixtures.yaml"
ERROR_DETAIL_LIMIT = 500


@dataclass(frozen=True)
class GateFailure:
    tool: str
    check: str
    detail: str

    def __str__(self) -> str:
        return f"{self.tool}: {self.check}: {self.detail}"


def _soda_failure(check: str, detail: str) -> GateFailure:
    return GateFailure("soda", check, detail)


def run_soda(db_path: Path, league: int, season: int) -> list[GateFailure]:
    """Verify the Soda contract against the DuckDB file; an empty list means it passed."""
    from soda_core.contracts import verify_contract_locally

    # Soda reads the data source from YAML; write one for this file so the cwd doesn't matter.
    data_source = f"type: duckdb\nname: football\nconnection:\n  database: {json.dumps(str(db_path))}\n"
    with tempfile.TemporaryDirectory() as tmp:
        data_source_path = Path(tmp) / "ds.yml"
        data_source_path.write_text(data_source)
        try:
            result = verify_contract_locally(
                data_source_file_path=str(data_source_path),
                contract_file_path=str(CONTRACT_PATH),
                variables={"league": str(league), "season": str(season)},
            )
        except Exception as exc:  # a crash is a failure, never a pass
            return [_soda_failure("soda error", f"{type(exc).__name__}: {exc}"[:ERROR_DETAIL_LIMIT])]

    failures: list[GateFailure] = []
    if result.has_errors:
        failures.append(_soda_failure("soda error", result.get_errors_str()[:ERROR_DETAIL_LIMIT]))
    check_results = [
        cr for contract_result in result.contract_verification_results for cr in contract_result.check_results
    ]
    for check_result in check_results:
        name = check_result.check.name or check_result.check.type
        if check_result.is_failed:
            failures.append(_soda_failure(name, _detail(check_result)))
        elif not check_result.is_passed and not result.has_errors:  # not evaluated, excluded or warned: not a pass
            failures.append(_soda_failure(name, f"check outcome {check_result.outcome.name}"))
    if not check_results:
        failures.append(_soda_failure("soda error", "no contract was verified"))
    if not failures and not result.is_ok:
        failures.append(_soda_failure("soda error", "verification did not pass"))
    return failures


def _detail(check_result) -> str:
    values = check_result.diagnostic_metric_values or {}
    return ", ".join(f"{k}={v}" for k, v in values.items()) or "check failed"


def _dbt_failure(check: str, detail: str) -> GateFailure:
    return GateFailure("dbt", check, detail[:ERROR_DETAIL_LIMIT])


def _close_dbt_duckdb() -> None:
    """
    Close the DuckDB connection dbt-duckdb keeps open between invocations. Left open it holds
    the warehouse file's lock for the life of the process, and outlives the file being deleted.
    """
    from dbt.adapters.duckdb.connections import DuckDBConnectionManager

    DuckDBConnectionManager.close_all_connections()


def run_dbt(db_path: Path, pull_id: str | None, *, select: str | None = None) -> list[GateFailure]:
    """
    Run `dbt build` against the DuckDB file; an empty list means models and tests passed.
    `pull_id` selects the rows of fixtures_under_test; with None that table is empty.
    `select` limits the build to a dbt selector (e.g. "fixtures_current+"); None builds everything.
    """
    from dbt.cli.main import dbtRunner

    dbt_dir = db_path.parent / "dbt"
    args = [
        "build",
        "--project-dir", str(DBT_PROJECT_DIR),
        "--profiles-dir", str(DBT_PROJECT_DIR),
        "--target-path", str(dbt_dir / "target"),
        "--log-path", str(dbt_dir / "logs"),
        "--quiet",
    ]  # fmt: skip
    if pull_id is not None:
        args += ["--vars", json.dumps({"pull_id": pull_id})]
    if select is not None:
        args += ["--select", select]
    previous = os.environ.get("FOOTBALL_DUCKDB_PATH")
    os.environ["FOOTBALL_DUCKDB_PATH"] = str(db_path.resolve())  # profiles.yml reads this
    try:
        res = dbtRunner().invoke(args)
    except Exception as exc:  # a crash is a failure, never a pass
        return [_dbt_failure("dbt error", f"{type(exc).__name__}: {exc}")]
    finally:
        _close_dbt_duckdb()
        if previous is None:
            os.environ.pop("FOOTBALL_DUCKDB_PATH", None)
        else:
            os.environ["FOOTBALL_DUCKDB_PATH"] = previous

    node_results = list(getattr(res.result, "results", None) or [])
    failures = [
        _dbt_failure(node_result.node.name, node_result.message or str(node_result.status))
        for node_result in node_results
        if str(getattr(node_result.status, "value", node_result.status)) in ("error", "fail")
    ]
    if failures:
        return failures
    if res.success is not True:
        return [_dbt_failure("dbt error", str(res.exception) if res.exception else "dbt build did not succeed")]
    if not node_results:
        return [_dbt_failure("dbt error", "dbt build ran no nodes")]
    return []
