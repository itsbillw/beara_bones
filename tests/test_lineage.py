"""football.lineage: the dbt graph read from the project's files, checked against dbt's own parse."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from football.gates import DBT_PROJECT_DIR, SERVING_MARTS, _invoke_dbt
from football.lineage import Lineage, Node, read_lineage


def _project(root: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return root


def test_reads_refs_and_sources_from_sql_and_python_models(tmp_path: Path) -> None:
    project = _project(
        tmp_path,
        {
            "seeds/zones.csv": "league,zone\n",
            "models/staging/stg_a.sql": "select * from {{ source('raw', 'pulls') }}",
            "models/intermediate/int_b.py": 'def model(dbt, session):\n    return dbt.ref("stg_a")\n',
            "models/marts/fct_matches.sql": "select * from {{ ref( 'int_b' ) }} join {{ref(\"zones\")}} using (x)",
        },
    )
    lineage = read_lineage(project)
    assert lineage.nodes == {
        "source:raw.pulls": Node("source:raw.pulls", "pulls", "source", "", False),
        "zones": Node("zones", "zones", "seed", "csv", False),
        "stg_a": Node("stg_a", "stg_a", "staging", "sql", False),
        "int_b": Node("int_b", "int_b", "intermediate", "python", False),
        "fct_matches": Node("fct_matches", "fct_matches", "mart", "sql", "fct_matches" in SERVING_MARTS),
    }
    assert lineage.edges == {
        ("source:raw.pulls", "stg_a"),
        ("stg_a", "int_b"),
        ("int_b", "fct_matches"),
        ("zones", "fct_matches"),
    }


def test_commented_out_refs_are_not_dependencies(tmp_path: Path) -> None:
    project = _project(
        tmp_path,
        {
            "models/staging/stg_a.sql": "select 1",
            "models/staging/stg_b.sql": "select 1",
            "models/staging/stg_c.sql": "select 1",
            "models/marts/m.sql": (
                "-- was {{ ref('stg_a') }}\n/* also {{ ref('stg_b') }} */\n{# and {{ ref('stg_c') }} #}\nselect 1"
            ),
            "models/marts/p.py": "def model(dbt, session):\n    # dbt.ref('stg_a')\n    return None\n",
        },
    )
    assert read_lineage(project).edges == set()


def test_a_ref_to_a_model_that_does_not_exist_is_an_error(tmp_path: Path) -> None:
    project = _project(tmp_path, {"models/marts/m.sql": "select * from {{ ref('ghost') }}"})
    with pytest.raises(ValueError, match="ghost"):
        read_lineage(project)


def test_the_real_project_matches_dbt_parse(tmp_path: Path) -> None:
    """A parsing slip (a missed ref, a comment read as code) must fail here, not draw a wrong graph."""
    result = _invoke_dbt(tmp_path / "parse.duckdb", ["parse"])
    assert result.success, result.exception
    manifest = result.result

    def name(unique_id: str) -> str:
        kind, _project_name, *rest = unique_id.split(".")
        return f"source:{rest[0]}.{rest[1]}" if kind == "source" else rest[-1]

    expected_nodes = {name(uid) for uid, node in manifest.nodes.items() if node.resource_type in ("model", "seed")}
    expected_nodes |= {name(uid) for uid in manifest.sources}
    expected_edges = {
        (name(parent), name(uid))
        for uid, node in manifest.nodes.items()
        if node.resource_type == "model"
        for parent in node.depends_on.nodes
    }

    lineage: Lineage = read_lineage(DBT_PROJECT_DIR)
    assert set(lineage.nodes) == expected_nodes - _unused(manifest, name)
    assert lineage.edges == expected_edges
    assert {n.id for n in lineage.nodes.values() if n.served} == set(SERVING_MARTS)


def _unused(manifest: Any, name: Callable[[str], str]) -> set[str]:
    """Sources declared in sources.yml that no model reads: dbt lists them, the graph leaves them out."""
    read = {parent for node in manifest.nodes.values() for parent in getattr(node.depends_on, "nodes", [])}
    return {name(uid) for uid in manifest.sources if uid not in read}
