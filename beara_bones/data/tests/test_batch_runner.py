"""Tests of the data app: the batch runner both loading commands use."""

from contextlib import AbstractContextManager
from io import StringIO
from typing import Any
from unittest.mock import Mock, patch

from django.core.management import CommandError
from django.core.management.base import OutputWrapper
from django.core.management.color import no_style
from django.test import TestCase

from data.batch_runner import BatchRunner, NothingToRun
from data.fixture_diff import FixtureDiff
from data.models import League, PipelineRun, Season
from data.pipeline_status import get_pipeline_status
from football.locking import lock_info
from football.stages import GatesFailed, Source

from .helpers import _pipeline_running, _published, _stage_result

PAIRS = [(39, 2024), (39, 2025), (140, 2025)]


class BatchRunnerTests(TestCase):
    """One batch: lock, stage each league-season, report, publish once, alert."""

    def setUp(self) -> None:
        self.out = StringIO()
        self.stage = self._patch("football.stages.run_or_raise", side_effect=self._stage)
        self.publish = self._patch("data.publishing.publish", return_value=_published())
        self.notify = self._patch("football.notify.notify")
        self.fails: set[tuple[int, int]] = set()

    def _patch(self, target: str, **kwargs: Any) -> Mock:
        patcher: AbstractContextManager[Mock] = patch(target, **kwargs)
        self.addCleanup(patcher.__exit__, None, None, None)
        return patcher.__enter__()

    def _stage(self, league: int, season: int, **_kwargs: Any) -> Any:
        if (league, season) in self.fails:
            raise GatesFailed(_stage_result("dbt: some_test: got 1 row", league=league, season=season))
        return _stage_result(league=league, season=season)

    def _runner(self, **options: Any) -> BatchRunner:
        defaults: dict[str, Any] = {"name": "Pipeline", "trigger": "test", "stage_source": Source.API}
        return BatchRunner(stdout=OutputWrapper(self.out), style=no_style(), **(defaults | options))

    def test_every_league_season_is_run_and_the_marts_published_once(self) -> None:
        summary = self._runner().run(lambda: PAIRS)
        self.assertEqual([call.args for call in self.stage.call_args_list], PAIRS)
        self.assertTrue(summary.startswith("3 league-season(s): 3 loaded, 0 empty, 0 skipped"), summary)
        self.assertIn("; published ", summary)
        self.assertEqual(self.out.getvalue(), f"{summary}\nPipeline completed.\n")
        batch = {str(run.batch_id) for run in PipelineRun.objects.all()}
        self.assertEqual(len(batch), 1)
        self.publish.assert_called_once_with(batch.pop())
        self.notify.assert_not_called()

    def test_a_failure_does_not_stop_the_rest_and_is_alerted_once(self) -> None:
        self.fails = {(39, 2024)}
        with self.assertRaisesMessage(CommandError, "1 league-season(s) failed"):
            self._runner().run(lambda: PAIRS)
        self.assertEqual(self.stage.call_count, 3)
        self.assertIn("Pipeline failed for league=39 season=2024:\ndbt: some_test", self.out.getvalue())
        self.publish.assert_called_once()  # the two that passed still reach the site
        self.notify.assert_called_once()
        self.assertIn("(test): 1 of 3 league-seasons", self.notify.call_args.args[0])

    def test_nothing_is_published_when_nothing_loaded(self) -> None:
        for case in ("failed", "empty"):
            with self.subTest(case):
                self.publish.reset_mock()
                self.fails = {(39, 2025)}
                if case == "empty":
                    self.stage.side_effect = lambda *_a, **_k: _stage_result(empty=True)
                    self._runner().run(lambda: [(39, 2025)])
                else:
                    with self.assertRaises(CommandError):
                        self._runner().run(lambda: [(39, 2025)])
                self.publish.assert_not_called()

    def test_a_failed_publish_fails_the_batch(self) -> None:
        self.publish.return_value = _published(["rows dropped"])
        with self.assertRaisesMessage(CommandError, "Publish failed; the previous serving tables are still in place."):
            self._runner().run(lambda: PAIRS)
        self.assertNotIn("completed", self.out.getvalue())

    def test_the_lock_is_held_throughout_and_says_how_much_there_is_to_do(self) -> None:
        seen: list[dict[str, Any] | None] = []

        def stage(*args: Any, **kwargs: Any) -> Any:
            seen.append(lock_info())
            return self._stage(*args, **kwargs)

        self.stage.side_effect = stage
        self._runner(has_pull=lambda league, _season: league == 39).run(lambda: PAIRS)
        info = seen[0] or {}
        self.assertEqual(
            (info["total_pairs"], info["seasons"]), (2, [2024, 2025])
        )  # what will run, not what is skipped
        self.assertEqual(info["batch_id"], str(PipelineRun.objects.first().batch_id))
        self.assertEqual(len(seen), 2)

    def test_refuses_while_another_run_holds_the_lock(self) -> None:
        find_pairs = Mock()
        with _pipeline_running(), self.assertRaisesMessage(CommandError, "Another pipeline run is in progress"):
            self._runner().run(find_pairs)
        find_pairs.assert_not_called()

    def test_nothing_to_run_is_the_callers_to_handle_and_frees_the_lock(self) -> None:
        with self.assertRaises(NothingToRun):
            self._runner().run(list)
        with _pipeline_running():  # the lock is free again
            pass

    def test_a_dead_runs_rows_are_marked_failed_first(self) -> None:
        PipelineRun.objects.create(league_id=39, season_year=2025, status=PipelineRun.Status.RUNNING)
        self._runner().run(lambda: PAIRS)
        self.assertIn("Marked 1 interrupted run(s) as failed.", self.out.getvalue())

    def test_pairs_with_no_passed_pull_are_reported_as_skipped(self) -> None:
        """Whether the check finds none, or the pull goes between the check and the load."""
        self.stage.side_effect = FileNotFoundError("no passed pull")
        summary = self._runner(has_pull=lambda league, _season: league == 39).run(lambda: PAIRS)
        self.assertIn("0 loaded, 0 empty, 3 skipped (no passed pull), 0 failed", summary)
        self.assertEqual(self.stage.call_count, 2)
        self.assertIn("No passed raw pull:", self.out.getvalue())

    def test_the_status_panel_does_not_guess_a_total_while_pulls_are_looked_for(self) -> None:
        League.objects.get_or_create(id=39, defaults={"name": "Premier League", "order": 0})
        Season.objects.get_or_create(api_year=2025, defaults={"display": "2025/26", "order": 0})
        totals: list[int] = []

        def has_pull(*_pair: int) -> bool:
            totals.append(get_pipeline_status()["total_pairs"])
            return True

        self._runner(has_pull=has_pull).run(lambda: PAIRS)
        self.assertEqual(totals, [0, 0, 0])

    def test_a_store_that_cannot_be_read_stops_the_batch_before_any_work(self) -> None:
        """Not "no passed pull" for everything and a run that looks fine."""
        has_pull = Mock(side_effect=[True, ConnectionError("object store is down")])
        with self.assertRaisesMessage(ConnectionError, "object store is down"):
            self._runner(has_pull=has_pull).run(lambda: PAIRS)
        self.stage.assert_not_called()
        self.publish.assert_not_called()
        self.assertFalse(PipelineRun.objects.exists())
        self.assertIsNone(lock_info())

    def test_a_second_run_starts_its_counts_again(self) -> None:
        runner = self._runner()
        self.assertEqual(runner.run(lambda: PAIRS), runner.run(lambda: PAIRS))

    def test_a_missing_pull_is_a_failure_when_the_caller_asked_for_that_pair(self) -> None:
        self.stage.side_effect = FileNotFoundError("no passed pull")
        with self.assertRaisesMessage(CommandError, "3 league-season(s) failed"):
            self._runner().run(lambda: PAIRS)

    def test_the_callers_steps_run_under_the_lock_in_order(self) -> None:
        steps: list[str] = []

        def step(name: str) -> str:
            self.assertIsNotNone(lock_info())
            steps.append(name)
            return "freshness ok"

        self.publish.side_effect = lambda _run_id: (steps.append("publish"), _published())[1]
        runner = self._runner(before_publish=lambda: step("tidy"), closing_note=lambda: step("note"))
        summary = runner.run(lambda: PAIRS)
        self.assertEqual(steps, ["tidy", "publish", "note"])
        self.assertTrue(summary.endswith("; freshness ok"), summary)

    def test_check_only_writes_nothing_and_shows_the_differences(self) -> None:
        checks = {
            (39, 2024): _stage_result("dbt: some_test: got 1 row"),
            (39, 2025): _stage_result(),
            (140, 2025): _stage_result(),
        }
        same = FixtureDiff(0, 0, 0, 0, 0)
        tidy = Mock()
        with (
            patch("football.stages.run_league_season", side_effect=lambda lg, sy, **_k: checks[lg, sy]),
            patch("data.fixture_diff.diff_against_db", side_effect=[same, FixtureDiff(0, 2, 2, 0, 0)]),
            self.assertRaisesMessage(CommandError, "1 league-season(s) failed"),
        ):
            self._runner(check_only=True, before_publish=tidy).run(lambda: PAIRS)
        self.assertIn("3 league-season(s): 1 identical, 1 differ, 0 empty", self.out.getvalue())
        self.assertIn("league=140 season=2025: ok ", self.out.getvalue())
        self.assertNotIn("league=39 season=2025: ok ", self.out.getvalue())
        self.assertFalse(PipelineRun.objects.exists())
        for unwanted in (self.stage, self.publish, self.notify, tidy):
            unwanted.assert_not_called()

    def test_verbose_prints_a_line_for_each_league_season(self) -> None:
        self._runner(verbosity=2).run(lambda: [(39, 2025)])
        self.assertIn("Processing league=39 season=2025 ...\nleague=39 season=2025: loaded\n", self.out.getvalue())
