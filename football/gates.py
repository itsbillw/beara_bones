"""Blocking quality gates for the football pipeline: the Soda contract (and, later, dbt)."""

import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

os.environ.setdefault("SODA_CORE_TELEMETRY_ENABLED", "false")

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
