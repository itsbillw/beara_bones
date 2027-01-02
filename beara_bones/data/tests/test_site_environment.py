"""The site without the pipeline's packages, as the web service runs it (.venv-web, ADR-0020).

`make test-site` runs these, and the home app's tests, in an environment that has no dbt, Soda, dlt or
DuckDB. `make test` runs them too: the test of the imports works anywhere.
"""

import ast
import io
import os
import sys
import unittest
from collections.abc import Iterator
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import Mock, patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from PIL import Image

from data.headlines import Words
from data.models import League, Season
from data.pipeline_service import enqueue_football_rebuild, enqueue_pipeline_refresh
from data.preview_facts import Club, Row, Table
from data.preview_picture import draw

SITE_ONLY = os.environ.get("SITE_ONLY") == "1"  # set by make test-site
PIPELINE_ONLY = ("dagster", "dbt", "dlt", "duckdb", "httpx", "soda_core")

REPO = Path(settings.BASE_DIR).parent
# Only management commands use these, and commands run from .venv.
FOR_COMMANDS = {f"data.{name}" for name in ("batch_report", "batch_runner", "fixture_diff", "publishing")}
FOR_DAGSTER = "orchestration"  # the whole package
# The status page uses this module, but only the commands call the function that imports the stages.
ALLOWED = {"data.pipeline_runner": "football.stages"}


def _imports(tree: ast.AST, *, inside_functions: bool) -> Iterator[str]:
    """Every module named by an import, except those only for type checkers."""
    for node in ast.iter_child_nodes(tree):
        if isinstance(node, ast.If) and "TYPE_CHECKING" in ast.unparse(node.test):
            continue
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            yield node.module
            yield from (f"{node.module}.{alias.name}" for alias in node.names)
        elif inside_functions or not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            yield from _imports(node, inside_functions=inside_functions)


def _needs_the_pipeline(module: str, seen: frozenset[str] = frozenset()) -> bool:
    """Whether importing `module` would import a package that .venv-web lacks, through football/ too."""
    if module.split(".")[0] in (*PIPELINE_ONLY, FOR_DAGSTER) or module in FOR_COMMANDS:
        return True
    path = REPO / f"{module.replace('.', '/')}.py"
    if module in seen or not module.startswith("football.") or not path.exists():
        return False
    found = _imports(ast.parse(path.read_text()), inside_functions=False)
    return any(_needs_the_pipeline(name, seen | {module}) for name in found)


class SiteImportTests(SimpleTestCase):
    def test_no_module_of_the_site_imports_the_pipelines_packages(self) -> None:
        """Even inside a function, where only a request would find out."""
        apps = REPO / "beara_bones"
        checked = 0
        for path in sorted(apps.rglob("*.py")):
            parts = path.relative_to(apps).with_suffix("").parts
            module = ".".join(parts)
            if {"tests", "e2e", "commands", FOR_DAGSTER} & set(parts) or module in FOR_COMMANDS:
                continue
            checked += 1
            with self.subTest(module):
                names = set(_imports(ast.parse(path.read_text()), inside_functions=True))
                names -= {ALLOWED.get(module, "")}
                self.assertEqual(sorted(name for name in names if _needs_the_pipeline(name)), [])
        self.assertGreater(checked, 50)

    def test_an_import_through_football_is_followed(self) -> None:
        self.assertTrue(_needs_the_pipeline("football.stages"))
        self.assertFalse(_needs_the_pipeline("football.seasons"))


class SiteEnvironmentTests(TestCase):
    @unittest.skipUnless(SITE_ONLY, "the full environment has them (make test-site)")
    def test_the_pipelines_packages_are_absent(self) -> None:
        self.assertEqual([name for name in PIPELINE_ONLY if find_spec(name)], [])

    def test_every_page_of_the_data_app_is_served_with_nothing_published(self) -> None:
        League.objects.get_or_create(id=39, defaults={"name": "Premier League"})
        Season.objects.get_or_create(api_year=2025, defaults={"display": "2025/26"})
        self.client.force_login(get_user_model().objects.create_superuser("boss"))
        season = {"league": 39, "season": 2025}
        pages = {
            "data:data": season,
            "data:how_it_works": {},
            "data:season_api": season,
            "data:season_tables_api": season,
            "data:h2h_api": {"league": 39, "a": 1, "b": 2},
            "data:elo_api": {"league": 39},
            "data:elo_club_api": {"league": 39, "team": 1},
            "data:pipeline_status": {},
            "data:pipeline_activity": {},
            "data:admin_pipeline": {},
            "admin:data_league_changelist": {},
            "admin:data_season_changelist": {},
        }
        for name, query in pages.items():
            with self.subTest(name):
                self.assertLess(self.client.get(reverse(name), query).status_code, 500)
        self.assertLess(self.client.get(reverse("data:crest", args=[42])).status_code, 500)

    def test_the_picture_of_a_link_is_drawn(self) -> None:
        words = Words("", "K\u00f6ln lead by 3 points", "As of 1 January 2027", "", "", "Bundesliga 2026/27")
        picture = draw(words, Table((Row(1, Club("K\u00f6ln", "K\u00d6L", (166, 48, 148)), 1, 2, 3),)))
        with Image.open(io.BytesIO(picture)) as image:
            self.assertEqual((image.format, image.size), ("JPEG", (1200, 630)))

    @override_settings(TASK_WORKER=False)
    def test_the_buttons_start_the_pipeline_where_its_packages_are(self) -> None:
        full = str(Path(settings.BASE_DIR).parent / ".venv" / "bin" / "python")
        for packages, python in ((Mock(), sys.executable), (None, full)):
            for start in (enqueue_pipeline_refresh, enqueue_football_rebuild):
                with (
                    self.subTest(python=python, start=start.__name__),
                    patch("data.pipeline_service.find_spec", return_value=packages),
                    patch("data.pipeline_service.subprocess.Popen") as popen,
                ):
                    self.assertEqual(start()["status"], "started")
                    self.assertEqual(popen.call_args.args[0][:2], [python, "beara_bones/manage.py"])
