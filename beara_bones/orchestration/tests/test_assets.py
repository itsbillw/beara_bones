"""What Dagster's page draws: the path from the API to the site, from dbt's own project."""

import os
import tempfile
from pathlib import Path
from unittest.mock import patch

import dagster as dg
from django.test import SimpleTestCase

from football.gates import SERVING_MARTS
from orchestration import assets, manifest


class AssetGraphTests(SimpleTestCase):
    def setUp(self) -> None:
        from orchestration.definitions import defs

        self.graph = defs.get_repository_def().asset_graph

    def _upstream(self, key: dg.AssetKey) -> set[dg.AssetKey]:
        found: set[dg.AssetKey] = set()
        waiting = [key]
        while waiting:
            for parent in self.graph.get(waiting.pop()).parent_keys - found:
                found.add(parent)
                waiting.append(parent)
        return found

    def test_every_table_the_site_reads_leads_back_to_the_raw_pulls(self) -> None:
        for mart in SERVING_MARTS:
            with self.subTest(mart):
                upstream = self._upstream(dg.AssetKey(["serving", mart]))
                self.assertIn(dg.AssetKey(mart), upstream)
                self.assertIn(assets.RAW_PULLS, upstream)

    def test_every_model_of_the_publish_is_drawn_with_its_tests(self) -> None:
        models, checks = assets.dbt_specs()
        self.assertGreaterEqual(len(models), 19)
        self.assertGreaterEqual(len(checks), 40)
        self.assertLessEqual({spec.key for spec in checks}, self.graph.asset_check_keys)
        unfed = [spec.key.to_user_string() for spec in models if not self._upstream(spec.key)]
        self.assertEqual(
            sorted(unfed), ["league_ladder", "league_notes", "points_deductions", "table_places", "team_codes"]
        )  # files

    def test_the_cards_warnings_show_on_a_table(self) -> None:
        _, checks = assets.dbt_specs()
        shown = {(spec.asset_key.to_user_string(), spec.name) for spec in checks}
        self.assertIn(("dim_team_season", "warn_shared_team_codes"), shown)
        self.assertIn(("int_team_moves", "warn_odd_team_moves"), shown)
        self.assertIn(("fct_points_deductions", "warn_deductions_on_the_wrong_club"), shown)
        self.assertIn(("fct_standings_by_round", "warn_unexplained_relegation"), shown)


class ManifestTests(SimpleTestCase):
    """dbt's description of the project, kept until the project changes."""

    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.project = self.home / "project"
        self.project.mkdir()
        (self.project / "model.sql").write_text("select 1")
        for patcher in (
            patch.dict(os.environ, {"DAGSTER_HOME": str(self.home)}),
            patch.object(manifest, "DBT_PROJECT_DIR", self.project),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        parse = patch.object(manifest, "_parse", side_effect=lambda _folder: '{"nodes": {}}')
        self.parse = parse.start()
        self.addCleanup(parse.stop)

    def test_it_is_made_once_and_again_when_a_file_changes_or_goes(self) -> None:
        for times, change in enumerate(
            (
                lambda: None,
                lambda: (self.project / "model.sql").write_text("select 2"),
                lambda: (self.project / "extra.sql").write_text("select 3"),
                lambda: (self.project / "extra.sql").unlink(),
            ),
            start=1,
        ):
            change()
            with self.subTest(times):
                self.assertEqual(manifest.load_manifest(), {"nodes": {}})
                manifest.load_manifest()
                self.assertEqual(self.parse.call_count, times)
                self.assertEqual(len(list((self.home / "dbt").glob("*.json"))), 1)

    def test_what_dbt_writes_itself_does_not_count_as_a_change(self) -> None:
        manifest.load_manifest()
        for folder in ("target", "logs"):
            (self.project / folder).mkdir()
            (self.project / folder / "x.json").write_text("{}")
        manifest.load_manifest()
        self.parse.assert_called_once()
