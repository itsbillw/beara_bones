"""football/dbt_docs.py: the page GitHub Pages serves is complete and stands alone."""

import json
from pathlib import Path

from football.dbt_docs import build_docs
from football.gates import SERVING_MARTS


def test_the_docs_are_one_page_with_every_model_and_its_column_types(tmp_path: Path) -> None:
    page = build_docs(tmp_path / "site")
    assert page == tmp_path / "site" / "index.html"
    html = page.read_text()
    assert "These are the tables behind the" in html  # our overview, not dbt's default one

    # --static writes the manifest and the catalog into the page; the catalog's types come from built tables.
    manifest, catalog = (
        json.JSONDecoder().raw_decode(html, html.index(f'{name}:{{"metadata"') + len(name) + 1)[0]
        for name in ("manifest", "catalog")
    )
    assert {f"model.football.{mart}" for mart in SERVING_MARTS} <= set(manifest["nodes"])
    assert catalog["nodes"]["model.football.dim_team"]["columns"]["team_key"]["type"] == "BIGINT"


def test_no_path_from_the_build_machine_is_published(tmp_path: Path) -> None:
    html = build_docs(tmp_path / "site").read_text()
    assert str(Path(__file__).resolve().parents[1]) not in html
    assert str(tmp_path) not in html
