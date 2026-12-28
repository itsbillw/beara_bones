"""
The dbt project's lineage, read from its files: every seed, model and the sources they read, and
which depends on which. The "How this works" page draws it.

It reads the ``ref()`` and ``source()`` calls in the SQL models and the ``dbt.ref()`` and
``dbt.source()`` calls in the Python ones, after stripping comments, so it needs no dbt run and no
``target/manifest.json``. tests/test_lineage.py checks it against ``dbt parse``.
"""

import re
from dataclasses import dataclass, field
from pathlib import Path

from football.gates import SERVING_MARTS

# The folder under models/ a model sits in decides its kind.
KINDS = {"staging": "staging", "intermediate": "intermediate", "marts": "mart"}

_QUOTED = r"""\s*['"](\w+)['"]\s*"""
_REF = re.compile(rf"\bref\({_QUOTED}\)")
_SOURCE = re.compile(rf"\bsource\({_QUOTED},{_QUOTED}\)")
_SQL_COMMENTS = re.compile(r"\{#.*?#\}|/\*.*?\*/|--[^\n]*", re.DOTALL)
_PYTHON_COMMENTS = re.compile(r"#[^\n]*")


@dataclass(frozen=True)
class Node:
    id: str  # a model's or seed's name, or "source:<source>.<table>"
    label: str
    kind: str  # "source", "seed", "staging", "intermediate" or "mart"
    language: str  # "sql", "python", "csv"; "" for a source
    served: bool  # copied into Postgres serving.* by the publish


@dataclass
class Lineage:
    nodes: dict[str, Node] = field(default_factory=dict)
    edges: set[tuple[str, str]] = field(default_factory=set)  # (parent id, child id)


def _code(path: Path) -> str:
    text = path.read_text()
    return _PYTHON_COMMENTS.sub("", text) if path.suffix == ".py" else _SQL_COMMENTS.sub("", text)


def read_lineage(project_dir: Path) -> Lineage:
    """The project's lineage. Raises ValueError for a ref() to a model or seed that doesn't exist."""
    lineage = Lineage()
    for seed in sorted((project_dir / "seeds").glob("*.csv")):
        lineage.nodes[seed.stem] = Node(seed.stem, seed.stem, "seed", "csv", False)

    models = sorted(
        path for path in (project_dir / "models").rglob("*") if path.suffix in (".sql", ".py") and path.is_file()
    )
    for path in models:
        folder = path.relative_to(project_dir / "models").parts[0]
        language = "python" if path.suffix == ".py" else "sql"
        kind = KINDS.get(folder, "staging")
        lineage.nodes[path.stem] = Node(path.stem, path.stem, kind, language, path.stem in SERVING_MARTS)

    for path in models:
        code = _code(path)
        for source, table in _SOURCE.findall(code):
            source_id = f"source:{source}.{table}"
            lineage.nodes.setdefault(source_id, Node(source_id, table, "source", "", False))
            lineage.edges.add((source_id, path.stem))
        for parent in _REF.findall(code):
            if parent not in lineage.nodes:
                raise ValueError(f"{path.name} refs {parent!r}, which is not a model or seed in {project_dir}")
            lineage.edges.add((parent, path.stem))
    return lineage
