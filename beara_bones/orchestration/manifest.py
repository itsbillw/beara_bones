"""
dbt's manifest: its own description of the project's models and tests, which Dagster draws its graph from.

Parsing the project takes many seconds on a Raspberry Pi, and each Dagster process needs the result, so it is
kept in DAGSTER_HOME under a name made from the project's files. A deploy that changes them gets a new one.
"""

import hashlib
import json
import os
import subprocess  # nosec B404
import sys
import tempfile
from pathlib import Path
from typing import Any

from football.gates import DBT_PROJECT_DIR

# What dbt writes into the project itself, when it is run there by hand.
NOT_SOURCE = {"target", "logs", "dbt_packages", ".user.yml"}


def load_manifest() -> dict[str, Any]:
    """The manifest of the project as it is now, parsed only if its files have changed."""
    home = os.environ.get("DAGSTER_HOME") or str(DBT_PROJECT_DIR.parent / "data" / "dagster")
    folder = Path(home) / "dbt"
    path = folder / f"manifest-{_fingerprint()}.json"
    if not path.exists():
        folder.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=folder) as work:
            made = Path(work) / "made"
            made.write_text(_parse(Path(work)))
            made.replace(path)  # in one step: another process may be looking for it
        for old in folder.glob("manifest-*.json"):
            if old != path:
                old.unlink(missing_ok=True)
    manifest: dict[str, Any] = json.loads(path.read_text())
    return manifest


def _fingerprint() -> str:
    from importlib.metadata import version

    digest = hashlib.sha256(version("dbt-core").encode())
    for path in sorted(DBT_PROJECT_DIR.rglob("*")):
        name = path.relative_to(DBT_PROJECT_DIR)
        if path.is_file() and name.parts[0] not in NOT_SOURCE:
            digest.update(f"{name}\0{path.stat().st_size}\0".encode())
            digest.update(path.read_bytes())
    return digest.hexdigest()[:16]


def _parse(folder: Path) -> str:
    """Run `dbt parse` as a process of its own: dbt would add 150 MB to this one for as long as it lives."""
    command = [
        str(Path(sys.executable).with_name("dbt")), "parse", "--quiet",
        "--project-dir", str(DBT_PROJECT_DIR),
        "--profiles-dir", str(DBT_PROJECT_DIR),
        "--target-path", str(folder / "target"),
        "--log-path", str(folder / "logs"),
    ]  # fmt: skip
    done = subprocess.run(command, capture_output=True, text=True, check=False)  # nosec B603
    if done.returncode:
        raise RuntimeError(f"dbt parse failed: {(done.stdout + done.stderr)[-1000:]}")
    return (folder / "target" / "manifest.json").read_text()
