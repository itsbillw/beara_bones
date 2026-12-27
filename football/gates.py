"""Blocking quality gates for the football pipeline: the Soda contract and the dbt build."""

import json
import os
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

os.environ.setdefault("SODA_CORE_TELEMETRY_ENABLED", "false")

REPO_ROOT = Path(__file__).resolve().parent.parent
if TYPE_CHECKING:
    from dbt.cli.main import dbtRunnerResult

DBT_PROJECT_DIR = REPO_ROOT / "data_modelling"
# What the publisher builds: fixtures_current, everything downstream (the marts), and the seeds the marts read.
CURRENT_SELECT = "fixtures_current+ table_places team_codes league_ladder league_notes points_deductions"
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
    "dim_season_fixtures",
    "fct_fixture_labels",
    "fct_team_moves",
    "fct_points_deductions",
    "dim_season_table",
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


def _detail(check_result: Any) -> str:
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

    DuckDBConnectionManager.close_all_connections()  # type: ignore[no-untyped-call]


def _invoke_dbt(db_path: Path, args: list[str]) -> dbtRunnerResult:
    """
    Run one dbt command in-process against the DuckDB file, with its target and logs next to the
    file (never under data_modelling/), then close dbt's connection and restore the environment.
    """
    from dbt.cli.main import dbtRunner

    dbt_dir = db_path.parent / "dbt"
    args = [
        *args,
        "--project-dir", str(DBT_PROJECT_DIR),
        "--profiles-dir", str(DBT_PROJECT_DIR),
        "--target-path", str(dbt_dir / "target"),
        "--log-path", str(dbt_dir / "logs"),
        "--quiet",
    ]  # fmt: skip
    previous = os.environ.get("FOOTBALL_DUCKDB_PATH")
    os.environ["FOOTBALL_DUCKDB_PATH"] = str(db_path.resolve())  # profiles.yml reads this
    try:
        return dbtRunner().invoke(args)
    finally:
        _close_dbt_duckdb()
        if previous is None:
            os.environ.pop("FOOTBALL_DUCKDB_PATH", None)
        else:
            os.environ["FOOTBALL_DUCKDB_PATH"] = previous


def run_dbt(db_path: Path, pull_id: str | None, *, select: str | None = None) -> list[GateFailure]:
    """
    Run `dbt build` against the DuckDB file; an empty list means models and tests passed.
    `pull_id` selects the rows of fixtures_under_test; with None that table is empty.
    `select` limits the build to a dbt selector (e.g. "fixtures_current+"); None builds everything.
    """
    args = ["build"]
    if pull_id is not None:
        args += ["--vars", json.dumps({"pull_id": pull_id})]
    if select is not None:
        args += ["--select", select]
    try:
        res = _invoke_dbt(db_path, args)
    except Exception as exc:  # a crash is a failure, never a pass
        return [_dbt_failure("dbt error", f"{type(exc).__name__}: {exc}")]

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


def last_build(db_path: Path, *, since: datetime) -> list[dict[str, Any]]:
    """What the last dbt build did, one entry for each model and test, from the results dbt leaves beside the
    warehouse. Empty if that build is older than `since`: a dbt that crashed leaves an earlier build's results."""
    path = db_path.parent / "dbt" / "target" / "run_results.json"
    if not path.exists():
        return []
    build = json.loads(path.read_text())
    if datetime.fromisoformat(build["metadata"]["generated_at"]) < since:
        return []
    results: list[dict[str, Any]] = build["results"]
    return results


FRESHNESS_SELECT = "source:raw_api_football.pull_outcomes"
_NO_PASSED_PULL = "no passed pull in the warehouse"


@dataclass(frozen=True)
class Freshness:
    """dbt source freshness of passed pulls: status is "pass", "warn" or "error" (could not tell)."""

    status: str
    detail: str

    def __str__(self) -> str:
        if self.status == "pass":
            return f"freshness ok ({self.detail})"
        if self.status == "warn":
            return f"freshness warn: {self.detail}"
        return f"freshness unknown: {self.detail}"


def _has_outcomes(db_path: Path) -> bool:
    import duckdb

    if not db_path.exists():
        return False
    with duckdb.connect(str(db_path), read_only=True) as con:
        found = con.execute(
            "SELECT 1 FROM information_schema.tables WHERE table_schema = 'raw_api_football' "
            "AND table_name = 'pull_outcomes'"
        ).fetchone()
    return found is not None


def run_freshness(db_path: Path) -> Freshness:
    """
    `dbt source freshness` on passed pulls (sources.yml: warn after 36 hours). Never raises:
    a crash is status "error", and a warehouse with no passed pull at all is a warning.
    """
    try:
        if not _has_outcomes(db_path):
            return Freshness("warn", _NO_PASSED_PULL)
        res = _invoke_dbt(db_path, ["source", "freshness", "--select", FRESHNESS_SELECT])
        results = list(getattr(res.result, "results", None) or [])
        if len(results) != 1:
            detail = str(res.exception) if res.exception else f"dbt returned {len(results)} freshness results"
            return Freshness("error", detail[:ERROR_DETAIL_LIMIT])
        result = results[0]
        status = str(getattr(result.status, "value", result.status))
        if status not in ("pass", "warn"):
            return Freshness("error", (getattr(result, "message", None) or status)[:ERROR_DETAIL_LIMIT])
        if result.max_loaded_at is None or result.max_loaded_at.year <= 1:  # dbt's "no rows" date
            return Freshness("warn", _NO_PASSED_PULL)
        return Freshness(status, f"newest passed pull {round(result.age / 3600)}h old")
    except Exception as exc:  # freshness only reports; it never takes a run down
        return Freshness("error", f"{type(exc).__name__}: {exc}"[:ERROR_DETAIL_LIMIT])
