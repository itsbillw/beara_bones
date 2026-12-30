"""Tests of the data app: run command."""

import logging
import unittest
from io import StringIO
from unittest.mock import patch

from django.core.management import CommandError, call_command
from django.test import TestCase

from data.fixture_diff import FixtureDiff
from data.models import League, PipelineRun, Season
from football.comparison import Accept
from football.stages import Source

from .helpers import (
    _REAL_PUBLISH,
    _assert_refused_when_lock_moves_after_import,
    _gates_failed,
    _leave_lock_file_behind,
    _pipeline_running,
    _published,
    _row,
    _stage_result,
    _unpublish,
)


class RunFootballPipelineCommandTests(TestCase):
    """Management command run_football_pipeline."""

    @classmethod
    def setUpTestData(cls) -> None:
        _unpublish()  # the check-only diffs below compare with an empty site

    def setUp(self) -> None:
        League.objects.get_or_create(
            id=39,
            defaults={"name": "Premier League", "order": 0},
        )
        Season.objects.get_or_create(
            api_year=2025,
            defaults={"display": "2025/26", "order": 0},
        )
        # Retention runs after every real run; keep it away from S3 unless a test looks at it.
        client_patcher = patch("football.object_store.get_s3_client")
        prune_patcher = patch("football.retention.prune_raw", return_value=[])
        client_patcher.start()
        self.prune = prune_patcher.start()
        self.addCleanup(client_patcher.stop)
        self.addCleanup(prune_patcher.stop)
        # Publishing runs after every loading run; keep it away from dbt and Postgres unless a test looks at it.
        publish_patcher = patch("data.publishing.publish", return_value=_published())
        self.publish = publish_patcher.start()
        self.addCleanup(publish_patcher.stop)

    @patch("football.stages.run_or_raise")
    def test_runs_of_one_invocation_share_a_batch_id(self, _stage) -> None:
        League.objects.create(id=140, name="La Liga", order=1)
        call_command("run_football_pipeline", stdout=StringIO())
        first = set(PipelineRun.objects.values_list("batch_id", flat=True))
        self.assertEqual(len(first), 1)
        self.assertIsNotNone(next(iter(first)))
        self.assertEqual(PipelineRun.objects.count(), 2)
        call_command("run_football_pipeline", stdout=StringIO())
        self.assertEqual(len(set(PipelineRun.objects.values_list("batch_id", flat=True))), 2)

    @patch("football.stages.run_or_raise")
    def test_publish_uses_the_batch_id(self, _stage) -> None:
        call_command("run_football_pipeline", stdout=StringIO())
        self.publish.assert_called_once_with(str(PipelineRun.objects.get().batch_id))

    @patch("football.stages.run_or_raise")
    def test_runs_record_rows_from_the_stage(self, mock_stage) -> None:
        from dataclasses import replace

        mock_stage.return_value = replace(_stage_result(), rows=380, pull_id="p1")
        call_command("run_football_pipeline", stdout=StringIO())
        run = PipelineRun.objects.get()
        self.assertEqual((run.rows, run.pull_id), (380, "p1"))

    @patch("football.stages.run_or_raise")
    def test_lock_info_carries_the_batch_id(self, mock_stage) -> None:
        from football.locking import lock_info

        seen: list[str | None] = []

        def stage(*args, **kwargs):
            seen.append((lock_info() or {}).get("batch_id"))
            return _stage_result()

        mock_stage.side_effect = stage
        call_command("run_football_pipeline", stdout=StringIO())
        self.assertEqual(seen, [str(PipelineRun.objects.get().batch_id)])

    @patch("football.stages.run_or_raise")
    def test_refuses_while_another_run_holds_the_lock(self, mock_stage: unittest.mock.Mock) -> None:
        with _pipeline_running(), self.assertRaises(CommandError):
            call_command("run_football_pipeline", stdout=StringIO())
        mock_stage.assert_not_called()
        self.assertFalse(PipelineRun.objects.exists())

    @patch("football.stages.run_or_raise")
    def test_looks_up_the_lock_path_when_run(self, mock_stage: unittest.mock.Mock) -> None:
        from data.management.commands.run_football_pipeline import Command

        _assert_refused_when_lock_moves_after_import(self, Command())
        mock_stage.assert_not_called()

    @patch("football.stages.run_or_raise")
    def test_runs_despite_a_lock_file_left_by_a_dead_run(self, mock_stage: unittest.mock.Mock) -> None:
        _leave_lock_file_behind()
        call_command("run_football_pipeline", stdout=StringIO())
        mock_stage.assert_called_once()

    @patch("football.stages.run_or_raise")
    def test_marks_runs_left_running_by_a_dead_run_as_failed(self, *_mocks) -> None:
        from data.pipeline_runner import INTERRUPTED_SUMMARY

        orphan = PipelineRun.objects.create(
            league_id=39,
            season_year=2025,
            source="web",
            status=PipelineRun.Status.RUNNING,
        )
        call_command("run_football_pipeline", stdout=StringIO())
        orphan.refresh_from_db()
        self.assertEqual(orphan.status, PipelineRun.Status.FAILED)
        self.assertEqual(orphan.error_summary, INTERRUPTED_SUMMARY)
        self.assertTrue(PipelineRun.objects.filter(status=PipelineRun.Status.SUCCESS).exists())

    @patch("football.stages.run_or_raise")
    def test_each_league_season_goes_through_the_stage_function(
        self,
        mock_stage: unittest.mock.Mock,
    ) -> None:
        call_command("run_football_pipeline", stdout=StringIO())
        run = PipelineRun.objects.get()
        mock_stage.assert_called_once_with(39, 2025, source=Source.API, run_id=str(run.pk), accept=None)

    @patch("football.stages.run_or_raise")
    def test_accepting_needs_one_league_and_one_season(self, mock_stage: unittest.mock.Mock) -> None:
        League.objects.create(id=140, name="La Liga", order=1)
        Season.objects.create(api_year=2024, display="2024/25", order=1)
        wanted = (
            "To accept a smaller download, type both the league and the season: "
            "make pipeline LEAGUE=357 SEASON=2026 ACCEPT_GAMES=171"
        )
        cases = [
            [],
            ["--season", "2025"],
            ["--league", "39"],
            ["--league", "39", "--league", "140", "--season", "2025"],
            ["--league", "39", "--season", "2025", "--season", "2024"],
            ["--league", "39", "--all-seasons"],
        ]
        for args in cases:
            with self.subTest(args=args):
                with self.assertRaises(CommandError) as caught:
                    call_command("run_football_pipeline", *args, "--accept-games", "171", stdout=StringIO())
                self.assertEqual(str(caught.exception), wanted)
        mock_stage.assert_not_called()
        self.assertFalse(PipelineRun.objects.exists())

    @patch("football.heartbeat.push")
    @patch("football.stages.run_league_season")
    @patch("football.stages.run_or_raise")
    def test_accepting_does_not_mix_with_other_kinds_of_run(
        self, mock_stage: unittest.mock.Mock, mock_check: unittest.mock.Mock, push: unittest.mock.Mock
    ) -> None:
        one = ["--league", "39", "--season", "2025"]
        alone = "To accept a smaller download, type the number of games too: ACCEPT_GAMES=171"
        numbers = "ACCEPT_GAMES must be 1 or more, and ACCEPT_RESULTS 0 or more."
        cases = [
            (["--accept-games", "171", "--from-storage"], "can't be used with --from-storage"),
            (["--accept-games", "171", "--check-only"], "can't be used with --check-only"),
            (["--accept-games", "171", "--scheduled"], "can't be used with --scheduled"),
            (["--accept-results", "80"], alone),
            (["--accept-games", "0"], numbers),
            (["--accept-games", "-1"], numbers),
            (["--accept-games", "171", "--accept-results", "-1"], numbers),
            (["--accept-games", "many"], "invalid int value"),
            (["--accept-games", "171", "--accept-results", ""], "invalid int value"),
        ]
        for args, wanted in cases:
            with self.subTest(args=args):
                with self.assertRaisesMessage(CommandError, wanted):
                    call_command("run_football_pipeline", *one, *args, stdout=StringIO())
        mock_stage.assert_not_called()
        mock_check.assert_not_called()
        push.assert_not_called()  # a mistyped command never tells Uptime Kuma that the nightly run failed

    @patch("football.stages.run_or_raise")
    def test_the_numbers_reach_the_stage(self, mock_stage: unittest.mock.Mock) -> None:
        cases = [
            (["--accept-games", "171", "--accept-results", "80"], Accept(171, 80)),
            (["--accept-games", "1", "--accept-results", "0"], Accept(1, 0)),  # early in a season
            (["--accept-games", "171"], Accept(171)),
        ]
        for args, accept in cases:
            with self.subTest(args=args):
                mock_stage.reset_mock()
                call_command("run_football_pipeline", "--league", "39", "--season", "2025", *args, stdout=StringIO())
                run = PipelineRun.objects.order_by("-id")[0]
                mock_stage.assert_called_once_with(39, 2025, source=Source.API, run_id=str(run.pk), accept=accept)

    @patch("football.stages.run_or_raise")
    def test_the_log_says_only_the_numbers_that_were_typed(self, _stage) -> None:
        one = ["--league", "39", "--season", "2025", "--accept-games", "342"]
        for more, said in (
            ([], "at least 342 games"),
            (["--accept-results", "0"], "at least 342 games, 0 with a result"),
        ):
            with self.subTest(more=more), self.assertLogs("data.management.commands", "INFO") as logs:
                call_command("run_football_pipeline", *one, *more, stdout=StringIO())
            [line] = [line for line in logs.output if "Accepting" in line]
            self.assertTrue(line.endswith(f"league=39 season=2025: {said}"), line)

    @patch("football.stages.run_or_raise")
    def test_prunes_raw_once_after_a_successful_run(self, _stage) -> None:
        call_command("run_football_pipeline", stdout=StringIO())
        self.prune.assert_called_once()

    @patch("data.fixture_diff.diff_against_db", return_value=FixtureDiff(0, 0, 0, 0, 0))
    @patch("football.stages.run_league_season")
    def test_check_only_never_prunes(self, mock_stage, _diff) -> None:
        mock_stage.return_value = unittest.mock.Mock(failures=[], rows_under_test=[])
        call_command("run_football_pipeline", "--check-only", stdout=StringIO())
        self.prune.assert_not_called()

    @patch("football.notify.notify")
    @patch("football.stages.run_or_raise")
    def test_prune_failure_alerts_once_and_the_command_still_succeeds(self, _stage, mock_notify) -> None:
        self.prune.side_effect = RuntimeError("s3 down")
        with self.assertLogs("data.management.commands.run_football_pipeline", level="ERROR"):
            call_command("run_football_pipeline", stdout=StringIO())
        mock_notify.assert_called_once()
        self.assertIn("s3 down", mock_notify.call_args.args[0])

    @patch("football.notify.notify")
    @patch("football.stages.run_or_raise")
    def test_prunes_even_when_a_pair_failed(self, mock_stage, _notify) -> None:
        mock_stage.side_effect = _gates_failed("soda: no_rows: 0 fixtures")
        with self.assertRaises(CommandError):
            call_command("run_football_pipeline", stdout=StringIO())
        self.prune.assert_called_once()

    @patch("football.notify.notify")
    @patch("football.stages.run_or_raise")
    def test_gate_failure_records_failed_run_with_summary(
        self,
        mock_stage: unittest.mock.Mock,
        _notify: unittest.mock.Mock,
    ) -> None:
        mock_stage.side_effect = _gates_failed("soda: no_rows: 0 fixtures", "dbt: not_null_x: 2 rows")
        with self.assertRaises(CommandError):
            call_command("run_football_pipeline", stdout=StringIO())
        run = PipelineRun.objects.get()
        self.assertEqual(run.status, PipelineRun.Status.FAILED)
        self.assertIn("soda: ", run.error_summary)
        self.assertIn("dbt: ", run.error_summary)

    @patch("football.notify.notify")
    @patch("football.stages.run_or_raise")
    def test_other_pairs_still_load_after_a_failure(
        self,
        mock_stage: unittest.mock.Mock,
        _notify: unittest.mock.Mock,
    ) -> None:
        League.objects.get_or_create(id=140, defaults={"name": "La Liga", "order": 1})
        seen: list[int] = []

        def stage(league: int, season: int, **_kwargs):
            seen.append(league)
            if league == 39:
                raise _gates_failed("soda: no_rows: 0 fixtures")

        mock_stage.side_effect = stage
        with self.assertRaises(CommandError):
            call_command("run_football_pipeline", stdout=StringIO())
        self.assertEqual(sorted(seen), [39, 140])
        self.assertEqual(PipelineRun.objects.get(league_id=140).status, PipelineRun.Status.SUCCESS)

    @patch("football.notify.notify")
    @patch("football.stages.run_or_raise")
    def test_any_failure_raises_command_error_and_notifies_once(
        self,
        mock_stage: unittest.mock.Mock,
        mock_notify: unittest.mock.Mock,
    ) -> None:
        League.objects.get_or_create(id=140, defaults={"name": "La Liga", "order": 1})
        mock_stage.side_effect = [
            _gates_failed("soda: a: 1", "soda: b: 2", "dbt: c: 3", "dbt: d: 4"),
            RuntimeError("API quota exceeded"),
        ]
        with self.assertRaisesMessage(CommandError, "2 league-season(s) failed"):
            call_command("run_football_pipeline", source="web", stdout=StringIO())
        mock_notify.assert_called_once()
        text = mock_notify.call_args.args[0]
        self.assertEqual(text.splitlines()[0], "Football pipeline failed (web): 2 of 2 league-seasons")
        self.assertIn("soda: a: 1", text)
        self.assertIn("dbt: c: 3", text)
        self.assertNotIn("dbt: d: 4", text)  # at most 3 lines per pair
        self.assertIn("API quota exceeded", text)

    @patch("football.notify.notify")
    @patch("football.stages.run_or_raise")
    def test_no_alert_when_everything_loads(
        self,
        _mock_stage: unittest.mock.Mock,
        mock_notify: unittest.mock.Mock,
    ) -> None:
        call_command("run_football_pipeline", stdout=StringIO())
        mock_notify.assert_not_called()

    @patch("football.notify.notify")
    @patch("football.stages.run_or_raise")
    @patch("football.stages.run_league_season")
    def test_check_only_writes_no_runs_and_no_alert(
        self,
        mock_check: unittest.mock.Mock,
        mock_stage: unittest.mock.Mock,
        mock_notify: unittest.mock.Mock,
    ) -> None:
        mock_check.return_value = _stage_result("soda: no_rows: 0 fixtures")
        out = StringIO()
        with self.assertRaises(CommandError):
            call_command("run_football_pipeline", check_only=True, stdout=out)
        self.assertFalse(PipelineRun.objects.exists())
        mock_stage.assert_not_called()
        mock_notify.assert_not_called()
        self.assertIs(mock_check.call_args.kwargs["check_only"], True)
        self.assertIn("soda: no_rows: 0 fixtures", out.getvalue())

    @patch("football.stages.run_league_season")
    def test_check_only_reports_ok(self, mock_check: unittest.mock.Mock) -> None:
        mock_check.return_value = _stage_result()
        out = StringIO()
        call_command("run_football_pipeline", check_only=True, verbosity=2, stdout=out)
        self.assertIn("league=39 season=2025: ok db=0 new=0 added=0 removed=0 changed=0", out.getvalue())
        self.assertFalse(PipelineRun.objects.exists())

    @patch("football.stages.run_or_raise")
    def test_from_storage_uses_raw_source(self, mock_stage: unittest.mock.Mock) -> None:
        call_command("run_football_pipeline", from_storage=True, stdout=StringIO())
        self.assertEqual(mock_stage.call_args.kwargs["source"], Source.RAW)

    @patch("football.stages.run_or_raise")
    def test_source_label_recorded(self, _mock_stage: unittest.mock.Mock) -> None:
        call_command("run_football_pipeline", source="web", stdout=StringIO())
        self.assertEqual(PipelineRun.objects.get().source, "web")

    @patch("data.cache_utils.invalidate_football_dashboard_cache")
    @patch("data.publishing.publish_marts", return_value=_published())
    @patch("football.stages.run_or_raise")
    def test_cache_invalidated_once_by_the_publish(
        self,
        _mock_stage: unittest.mock.Mock,
        _mock_publish: unittest.mock.Mock,
        mock_invalidate: unittest.mock.Mock,
    ) -> None:
        """The site reads the serving marts, so only a good publish changes what it shows."""
        self.publish.side_effect = _REAL_PUBLISH  # setUp mocks publish; only publish_marts is stubbed here
        call_command("run_football_pipeline", stdout=StringIO())
        mock_invalidate.assert_called_once()

    @patch("data.cache_utils.invalidate_football_dashboard_cache")
    @patch("data.publishing.publish_marts", side_effect=RuntimeError("Postgres down"))
    @patch("football.stages.run_or_raise")
    def test_cache_kept_when_the_publish_fails(
        self,
        _mock_stage: unittest.mock.Mock,
        _mock_publish: unittest.mock.Mock,
        mock_invalidate: unittest.mock.Mock,
    ) -> None:
        self.publish.side_effect = _REAL_PUBLISH  # setUp mocks publish; only publish_marts is stubbed here
        with self.assertRaises(CommandError):
            call_command("run_football_pipeline", stdout=StringIO())
        mock_invalidate.assert_not_called()


class ScheduledRunTests(TestCase):
    """run_football_pipeline --scheduled: the nightly timer's run pings Uptime Kuma and checks freshness."""

    def setUp(self) -> None:
        from football.gates import Freshness

        League.objects.get_or_create(id=39, defaults={"name": "Premier League", "order": 0})
        Season.objects.get_or_create(api_year=2025, defaults={"display": "2025/26", "order": 0})
        patchers = {
            "client": patch("football.object_store.get_s3_client"),
            "prune": patch("football.retention.prune_raw", return_value=[]),
            "publish": patch("data.publishing.publish", return_value=_published()),
            "push": patch("football.heartbeat.push"),
            "freshness": patch(
                "football.gates.run_freshness", return_value=Freshness("pass", "newest passed pull 2h old")
            ),
            "notify": patch("football.notify.notify"),
            "stage": patch("football.stages.run_or_raise"),
        }
        for name, patcher in patchers.items():
            setattr(self, name, patcher.start())
            self.addCleanup(patcher.stop)

    def _run(self, *args: str) -> str:
        out = StringIO()
        call_command("run_football_pipeline", "--scheduled", *args, stdout=out)
        return out.getvalue()

    def _pushed(self) -> tuple[str, str]:
        self.push.assert_called_once()
        status, msg = self.push.call_args.args
        return status, msg

    def test_scheduled_success_pushes_up_with_the_summary(self) -> None:
        out = self._run()
        status, msg = self._pushed()
        self.assertEqual(status, "up")
        self.assertIn("freshness ok (newest passed pull 2h old)", msg)
        self.assertIn("freshness ok", out)
        self.notify.assert_not_called()

    def test_unscheduled_run_never_pushes_or_checks_freshness(self) -> None:
        call_command("run_football_pipeline", stdout=StringIO())
        self.push.assert_not_called()
        self.freshness.assert_not_called()

    def test_scheduled_with_check_only_is_refused(self) -> None:
        with self.assertRaises(CommandError):
            self._run("--check-only")
        self.push.assert_not_called()

    def test_scheduled_failed_pair_pushes_down(self) -> None:
        self.stage.side_effect = _gates_failed("soda: no_rows: 0 fixtures")
        with self.assertRaises(CommandError):
            self._run()
        status, msg = self._pushed()
        self.assertEqual(status, "down")
        self.assertIn("1 league-season(s) failed", msg)

    def test_scheduled_failed_publish_pushes_down(self) -> None:
        self.publish.return_value = _published(failures=["dbt: fct_matches: boom"])
        with self.assertRaises(CommandError):
            self._run()
        self.assertEqual(self._pushed()[0], "down")

    def test_scheduled_run_refused_by_the_lock_pushes_down(self) -> None:
        with _pipeline_running(), self.assertRaises(CommandError):
            self._run()
        status, msg = self._pushed()
        self.assertEqual(status, "down")
        self.assertIn("Another pipeline run", msg)

    def test_scheduled_unexpected_error_pushes_down_and_reraises(self) -> None:
        with (
            patch(
                "data.batch_runner.fail_interrupted_runs",
                side_effect=RuntimeError("Postgres down"),
            ),
            self.assertRaisesMessage(RuntimeError, "Postgres down"),
        ):
            self._run()
        status, msg = self._pushed()
        self.assertEqual(status, "down")
        self.assertIn("Postgres down", msg)

    def test_stale_freshness_alerts_once_and_still_pushes_up(self) -> None:
        from football.gates import Freshness

        self.freshness.return_value = Freshness("warn", "newest passed pull 40h old")
        out = self._run()
        self.notify.assert_called_once()
        self.assertIn("freshness warn: newest passed pull 40h old", self.notify.call_args.args[0])
        self.assertIn("freshness warn", out)
        self.assertEqual(self._pushed()[0], "up")

    def test_scheduled_run_with_nothing_to_refresh_pushes_down(self) -> None:
        League.objects.all().delete()
        with self.assertRaises(CommandError):
            self._run()
        self.assertEqual(self._pushed()[0], "down")


class EmptyLeagueSeasonCommandTests(TestCase):
    """A league-season the API has no data for is counted as empty: not failed, no alert, nothing loaded."""

    def setUp(self) -> None:
        League.objects.exclude(id=357).delete()
        Season.objects.exclude(api_year__in=(2018, 2019)).delete()
        League.objects.get_or_create(id=357, defaults={"name": "L357", "order": 0})
        for year in (2018, 2019):
            Season.objects.get_or_create(api_year=year, defaults={"display": str(year), "order": 0})
        for target in ("football.object_store.get_s3_client",):
            patcher = patch(target)
            patcher.start()
            self.addCleanup(patcher.stop)
        prune = patch("football.retention.prune_raw", return_value=[])
        prune.start()
        self.addCleanup(prune.stop)
        publish = patch("data.publishing.publish", return_value=_published())
        publish.start()
        self.addCleanup(publish.stop)

    def _stage(self, league, season, **kwargs):
        if season == 2018:
            return _stage_result(league=league, season=season, empty=True)
        return _stage_result(league=league, season=season)

    def test_rebuild_check_only_counts_empty_and_succeeds(self) -> None:
        out = StringIO()
        with (
            patch("data.management.commands.rebuild_football_from_storage._has_passed_pull", return_value=True),
            patch("football.stages.run_league_season", side_effect=self._stage),
        ):
            call_command("rebuild_football_from_storage", check_only=True, stdout=out)
        text = out.getvalue()
        self.assertIn("No data from the API:\n  league=357: 2018", text)
        self.assertIn("2 league-season(s): 1 identical, 0 differ, 1 empty, 0 skipped (no passed pull), 0 failed", text)
        self.assertNotIn("failed for", text)

    @patch("football.notify.notify")
    def test_rebuild_load_counts_empty_and_sends_no_alert(self, mock_notify) -> None:
        out = StringIO()
        with (
            patch("data.management.commands.rebuild_football_from_storage._has_passed_pull", return_value=True),
            patch("football.stages.run_or_raise", side_effect=self._stage),
        ):
            call_command("rebuild_football_from_storage", stdout=out)
        self.assertIn("2 league-season(s): 1 loaded, 1 empty, 0 skipped (no passed pull), 0 failed", out.getvalue())
        mock_notify.assert_not_called()

    @patch("football.notify.notify")
    def test_pipeline_counts_empty_and_sends_no_alert(self, mock_notify) -> None:
        out = StringIO()
        with patch("football.stages.run_or_raise", side_effect=self._stage):
            call_command("run_football_pipeline", "--all-seasons", stdout=out)
        self.assertIn("2 league-season(s): 1 loaded, 1 empty, 0 skipped (no passed pull), 0 failed", out.getvalue())
        mock_notify.assert_not_called()

    def test_pipeline_check_only_counts_empty(self) -> None:
        out = StringIO()
        with patch("football.stages.run_league_season", side_effect=self._stage):
            call_command("run_football_pipeline", "--all-seasons", check_only=True, stdout=out)
        self.assertIn("1 identical, 0 differ, 1 empty", out.getvalue())


class CommandSummaryOutputTests(TestCase):
    """Commands over every league-season print problems and a summary; `-v 2` prints every line."""

    @classmethod
    def setUpTestData(cls) -> None:
        _unpublish()  # the check-only diffs below compare with an empty site

    def setUp(self) -> None:
        for lid in (39, 40):
            League.objects.get_or_create(id=lid, defaults={"name": f"L{lid}", "order": 0})
        for year in (2024, 2025):
            Season.objects.get_or_create(api_year=year, defaults={"display": str(year), "order": 0})
        patcher = patch("football.object_store.get_s3_client")
        patcher.start()
        self.addCleanup(patcher.stop)
        prune = patch("football.retention.prune_raw", return_value=[])
        prune.start()
        self.addCleanup(prune.stop)
        publish = patch("data.publishing.publish", return_value=_published())
        publish.start()
        self.addCleanup(publish.stop)

    def _check(self, league, season, *, source, check_only=False, run_id=None):
        # 39/2024 differs from the (empty) database; everything else is identical.
        rows = [_row(1)] if (league, season) == (39, 2024) else []
        return _stage_result(league=league, season=season, rows_under_test=rows)

    def _rebuild(self, *args, has_pull=lambda lid, say: say == 2025 or lid == 39, **kwargs) -> str:
        out = StringIO()
        with (
            patch("data.management.commands.rebuild_football_from_storage._has_passed_pull", side_effect=has_pull),
            patch("football.stages.run_league_season", side_effect=self._check),
            patch("football.stages.run_or_raise"),
        ):
            call_command("rebuild_football_from_storage", *args, stdout=out, **kwargs)
        return out.getvalue()

    def test_rebuild_check_only_prints_only_differences_and_a_summary(self) -> None:
        text = self._rebuild(check_only=True)
        self.assertIn("league=39 season=2024: ok db=0 new=1 added=1 removed=0 changed=0", text)
        self.assertNotIn("league=39 season=2025: ok", text)
        self.assertNotIn("Rebuilding from raw", text)
        self.assertIn("4 league-season(s): 2 identical, 1 differ, 0 empty, 1 skipped (no passed pull), 0 failed", text)
        self.assertIn("No passed raw pull:\n  league=40: 2024", text)
        self.assertLessEqual(len(text.strip().splitlines()), 5)

    def test_rebuild_verbose_prints_every_league_season(self) -> None:
        text = self._rebuild(check_only=True, verbosity=2)
        self.assertIn("league=39 season=2025: ok db=0 new=0 added=0 removed=0 changed=0", text)
        self.assertIn("league=40 season=2025: ok", text)

    def test_rebuild_load_prints_a_summary(self) -> None:
        text = self._rebuild()
        self.assertNotIn(": loaded", text)
        self.assertIn("4 league-season(s): 3 loaded, 0 empty, 1 skipped (no passed pull), 0 failed", text)

    def test_rebuild_failures_are_always_printed(self) -> None:
        def fail(league, season, **kwargs):
            if (league, season) == (40, 2025):
                return _stage_result("soda: dup: 2 rows", league=league, season=season)
            return self._check(league, season, **kwargs)

        out = StringIO()
        with (
            patch("data.management.commands.rebuild_football_from_storage._has_passed_pull", return_value=True),
            patch("football.stages.run_league_season", side_effect=fail),
            self.assertRaises(CommandError),
        ):
            call_command("rebuild_football_from_storage", check_only=True, stdout=out)
        self.assertIn("league=40 season=2025", out.getvalue())
        self.assertIn("soda: dup: 2 rows", out.getvalue())
        self.assertIn("1 failed", out.getvalue())

    def test_pipeline_check_only_prints_only_differences_and_a_summary(self) -> None:
        out = StringIO()
        with patch("football.stages.run_league_season", side_effect=self._check):
            call_command("run_football_pipeline", "--all-seasons", check_only=True, stdout=out)
        text = out.getvalue()
        self.assertNotIn("Processing league=", text)
        self.assertIn("league=39 season=2024: ok db=0 new=1", text)
        self.assertNotIn("league=40 season=2025: ok", text)
        self.assertIn("4 league-season(s): 3 identical, 1 differ, 0 empty, 0 skipped (no passed pull), 0 failed", text)

    def test_pipeline_load_prints_a_summary(self) -> None:
        out = StringIO()
        with patch("football.stages.run_or_raise"):
            call_command("run_football_pipeline", "--all-seasons", stdout=out)
        self.assertIn("4 league-season(s): 4 loaded, 0 empty, 0 skipped (no passed pull), 0 failed", out.getvalue())
        self.assertNotIn("Processing league=", out.getvalue())

    def test_prune_prints_a_count_and_lists_only_when_verbose(self) -> None:
        ids = [f"league=39/season=2025/pulled_at=2025010{d}T000000Z" for d in range(1, 4)]
        with patch("football.retention.prune_raw", return_value=ids):
            out = StringIO()
            call_command("prune_raw", "--dry-run", stdout=out)
            self.assertEqual(out.getvalue().strip(), "would delete 3 pull(s)")
            out = StringIO()
            call_command("prune_raw", "--dry-run", verbosity=2, stdout=out)
            self.assertIn(f"would delete {ids[0]}", out.getvalue())


class _Collect(logging.Handler):
    def __init__(self) -> None:
        super().__init__(level=logging.DEBUG)
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


class CommandLogNoiseTests(TestCase):
    """Soda's per-check INFO logs and the pipeline's per-pair INFO logs stay out of a normal run."""

    def setUp(self) -> None:
        League.objects.get_or_create(id=39, defaults={"name": "PL", "order": 0})
        Season.objects.get_or_create(api_year=2025, defaults={"display": "2025", "order": 0})
        self.handler = _Collect()
        for name in ("soda", "football", "httpx"):
            logging.getLogger(name).addHandler(self.handler)
            self.addCleanup(logging.getLogger(name).removeHandler, self.handler)

    def _stage(self, league, season, **kwargs):
        logging.getLogger("soda").info("check passed")
        logging.getLogger("httpx").info("HTTP Request: GET ...")
        logging.getLogger("football.stages").info("Loaded 380 rows")
        logging.getLogger("football.stages").warning("something odd")
        return _stage_result(league=league, season=season)

    def _rebuild(self, **kwargs) -> list[str]:
        with (
            patch("data.management.commands.rebuild_football_from_storage._has_passed_pull", return_value=True),
            patch("football.stages.run_league_season", side_effect=self._stage),
        ):
            call_command("rebuild_football_from_storage", check_only=True, stdout=StringIO(), **kwargs)
        return [f"{r.levelname} {r.name}: {r.getMessage()}" for r in self.handler.records]

    def test_soda_and_httpx_info_are_never_logged(self) -> None:
        self.assertGreaterEqual(logging.getLogger("soda").getEffectiveLevel(), logging.WARNING)
        self.assertGreaterEqual(logging.getLogger("httpx").getEffectiveLevel(), logging.WARNING)

    def test_normal_run_logs_only_warnings(self) -> None:
        self.assertEqual(self._rebuild(), ["WARNING football.stages: something odd"])

    def test_verbose_run_logs_pipeline_info(self) -> None:
        self.assertIn("INFO football.stages: Loaded 380 rows", self._rebuild(verbosity=2))
        self.assertNotIn("INFO soda: check passed", self._rebuild(verbosity=2))

    def test_level_is_restored_after_the_command(self) -> None:
        before = logging.getLogger("football").level
        self._rebuild()
        self.assertEqual(logging.getLogger("football").level, before)

    def test_pipeline_command_is_quiet_too(self) -> None:
        with (
            patch("football.stages.run_league_season", side_effect=self._stage),
            patch("football.object_store.get_s3_client"),
        ):
            call_command("run_football_pipeline", check_only=True, stdout=StringIO())
        names = [f"{r.levelname} {r.name}" for r in self.handler.records]
        self.assertEqual(names, ["WARNING football.stages"])
