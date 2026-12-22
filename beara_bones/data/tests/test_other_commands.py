"""Tests of the data app: other commands."""

import os
import tempfile
import unittest
from io import StringIO
from unittest.mock import patch

from django.core.management import CommandError, call_command
from django.test import SimpleTestCase, TestCase, TransactionTestCase, override_settings

from data.models import Fixture, League

from .helpers import _pipeline_running


class IngestFootballCommandTests(TestCase):
    """Management command ingest_football (data app)."""

    @patch("data.management.commands.ingest_football.run_ingest")
    def test_handle_success_writes_key(self, mock_run_data: unittest.mock.Mock) -> None:
        from io import StringIO

        from django.core.management import call_command

        mock_run_data.return_value = "league=39/season=2025/pulled_at=20261219T060000Z"
        out = StringIO()
        call_command("ingest_football", league=39, season=2025, stdout=out)
        self.assertIn("league=39/season=2025/pulled_at=20261219T060000Z", out.getvalue())
        mock_run_data.assert_called_once_with(league=39, season=2025)

    @patch("data.management.commands.ingest_football.run_ingest")
    def test_data_command_handle_success(self, mock_run: unittest.mock.Mock) -> None:
        """Run data app's ingest_football handle directly to cover its code path."""
        from io import StringIO

        from data.management.commands.ingest_football import Command

        mock_run.return_value = "league=40/season=2024/pulled_at=20261219T060000Z"
        out = StringIO()
        cmd = Command(stdout=out)
        cmd.handle(league=40, season=2024)
        self.assertIn("league=40/season=2024/pulled_at=20261219T060000Z", out.getvalue())
        mock_run.assert_called_once_with(league=40, season=2024)

    def test_data_command_add_arguments(self) -> None:
        from django.core.management.base import CommandParser

        from data.management.commands.ingest_football import Command

        parser = CommandParser()
        cmd = Command()
        cmd.add_arguments(parser)
        args = parser.parse_args(["--league", "42", "--season", "2023"])
        self.assertEqual(args.league, 42)
        self.assertEqual(args.season, 2023)
        args_default = parser.parse_args([])
        self.assertEqual(args_default.league, 39)
        # No fixed default: run_ingest resolves None to the current season.
        self.assertIsNone(args_default.season)

    @patch("data.management.commands.ingest_football.run_ingest")
    def test_handle_exception_exits_with_error(self, mock_run_data: unittest.mock.Mock) -> None:
        from io import StringIO

        from django.core.management import call_command

        mock_run_data.side_effect = ValueError("RAPIDAPI_KEY not set")
        out = StringIO()
        with self.assertRaises(SystemExit):
            call_command("ingest_football", stdout=out)
        self.assertIn("RAPIDAPI_KEY", out.getvalue())

    @patch("football.ingest.pull_fixtures")
    def test_refuses_while_another_run_holds_the_lock(self, mock_pull: unittest.mock.Mock) -> None:
        out = StringIO()
        with _pipeline_running(), self.assertRaises(SystemExit):
            call_command("ingest_football", league=39, season=2025, stdout=out)
        mock_pull.assert_not_called()
        self.assertIn("Another pipeline run is in progress", out.getvalue())


class SeedDemoFootballTests(TransactionTestCase):
    """seed_demo_football loads demo pulls into the warehouse and publishes them (no network)."""

    def test_seeds_two_seasons(self) -> None:
        from data.management.commands.seed_demo_football import DEMO_LEAGUE_ID
        from data.serving_payload import season_payload, season_tables
        from football.seasons import current_season

        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"FOOTBALL_DUCKDB_PATH": f"{tmp}/f.duckdb"}):
            out = StringIO()
            call_command("seed_demo_football", played=10, force=True, stdout=out)
            self.assertIn("Seeded 760 fixtures for Demo League", out.getvalue())
            this = season_payload(DEMO_LEAGUE_ID, current_season())
            self.assertEqual(len(this["teams"]), 20)
            self.assertEqual(len(this["matches"]), 380)
            played = [m for m in this["matches"] if m["state"] == "played"]
            self.assertTrue(90 <= len(played) <= 100)
            last = season_payload(DEMO_LEAGUE_ID, current_season() - 1)
            self.assertTrue(all(m["state"] == "played" for m in last["matches"]))
            self.assertEqual(
                sum(row[1] for row in season_tables(DEMO_LEAGUE_ID, current_season() - 1)["overall"][-1]), 760
            )
            with override_settings(DEBUG=True):  # DEBUG alone is enough; no --force needed
                call_command("seed_demo_football", played=10, stdout=StringIO())  # idempotent: the newer pull wins
            self.assertEqual(Fixture.objects.filter(league_id=DEMO_LEAGUE_ID).count(), 760)
            self.assertIn(DEMO_LEAGUE_ID, League.objects.values_list("id", flat=True))

    def test_refuses_without_debug_or_force(self) -> None:
        """Run on the Pi by mistake, it would put a permanent demo league into the production warehouse."""
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"FOOTBALL_DUCKDB_PATH": f"{tmp}/f.duckdb"}):
            with override_settings(DEBUG=False), self.assertRaisesMessage(CommandError, "--force"):
                call_command("seed_demo_football", played=10, stdout=StringIO())
            self.assertFalse(os.path.exists(f"{tmp}/f.duckdb"))
        self.assertFalse(League.objects.filter(name="Demo League").exists())

    def test_builds_its_pages_without_test_helpers(self) -> None:
        import inspect

        from data.management.commands import seed_demo_football

        self.assertNotIn("football.testing", inspect.getsource(seed_demo_football))


class ImportLegacyRawCommandTests(TestCase):
    def _run(self, report):
        out = StringIO()
        with (
            patch("football.object_store.get_s3_client", return_value=object()),
            patch("football.object_store.football_bucket", return_value="football"),
            patch("data.management.commands.import_legacy_raw.import_legacy_raw", return_value=report),
        ):
            call_command("import_legacy_raw", stdout=out)
        return out.getvalue()

    def test_prints_lists(self):
        from football.legacy_import import ImportReport

        text = self._run(ImportReport(imported=["p1"], skipped=[(1, 2024)], processed_only=[(78, 2023)]))
        self.assertIn("Imported 1, skipped 1 (already imported), 1 with only processed Parquet, 0 errors", text)
        self.assertIn("league=78: 2023", text)

    def test_errors_exit_non_zero(self):
        from football.legacy_import import ImportReport

        with self.assertRaises(CommandError):
            self._run(ImportReport(errors=[(1, 2024, "bad")]))


@patch("football.object_store.get_s3_client")
class PruneRawCommandTests(SimpleTestCase):
    @patch("football.retention.prune_raw", return_value=["league=39/season=2025/pulled_at=20250101T000000Z"])
    def test_dry_run_passes_the_flag_and_prints_would_delete(self, mock_prune: unittest.mock.Mock, _client) -> None:
        out = StringIO()
        call_command("prune_raw", "--dry-run", verbosity=2, stdout=out)
        self.assertTrue(mock_prune.call_args.kwargs["dry_run"])
        self.assertIn("would delete league=39/season=2025/pulled_at=20250101T000000Z", out.getvalue())
        self.assertIn("would delete 1 pull(s)", out.getvalue())

    @patch("football.retention.prune_raw", return_value=["a"])
    def test_real_run_prints_deleted(self, mock_prune: unittest.mock.Mock, _client) -> None:
        out = StringIO()
        call_command("prune_raw", verbosity=2, stdout=out)
        self.assertFalse(mock_prune.call_args.kwargs["dry_run"])
        self.assertIn("deleted a", out.getvalue())

    @patch("football.retention.prune_raw")
    def test_refuses_while_another_run_holds_the_lock(self, mock_prune: unittest.mock.Mock, _client) -> None:
        with _pipeline_running(), self.assertRaises(CommandError):
            call_command("prune_raw", stdout=StringIO())
        mock_prune.assert_not_called()
