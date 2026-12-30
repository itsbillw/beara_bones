"""Runs under Dagster: the same work, lock and answers as without it, and a record of what was done."""

import json
import os
import signal
import tempfile
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from io import StringIO
from pathlib import Path
from typing import Any
from unittest.mock import patch

import dagster as dg
from dagster._core.errors import DagsterExecutionInterruptedError
from data.models import League, PipelineRun, Season
from data.tests.helpers import _gates_failed, _pipeline_running, _published, _stage_result
from django.core.management import CommandError, call_command
from django.test import TestCase

from football.comparison import Accept
from football.gates import Freshness
from football.locking import lock_info
from orchestration import assets, runs

PREMIER = "Premier League (39) 2025"
LA_LIGA = "La Liga (140) 2025"
WAREHOUSE = dg.AssetKey("warehouse_pulls")


class DagsterTestCase(TestCase):
    """A home for Dagster of its own, two leagues, and no API, store, dbt or publish."""

    def setUp(self) -> None:
        League.objects.all().delete()
        Season.objects.all().delete()
        League.objects.create(id=39, name="Premier League", order=0)
        League.objects.create(id=140, name="La Liga", order=1)
        Season.objects.create(api_year=2025, display="2025/26", order=0, is_current=True)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name) / "dagster"
        self.home.mkdir()
        (self.home / "dagster.yaml").write_text("telemetry:\n  enabled: false\n")
        self.warehouse = Path(folder.name) / "football.duckdb"
        env = {"DAGSTER_HOME": str(self.home), "FOOTBALL_DUCKDB_PATH": str(self.warehouse)}
        self._start(patch.dict(os.environ, env))
        self._start(patch("football.object_store.get_s3_client"))
        self._start(patch("football.retention.prune_raw", return_value=[]))
        self._start(patch("football.gates.run_freshness", return_value=Freshness("pass", "2h old")))
        self.publish = self._start(patch("data.publishing.publish", side_effect=self._publish))
        self.push = self._start(patch("football.heartbeat.push"))
        self.notify = self._start(patch("football.notify.notify"))
        self.stage = self._start(patch("football.stages.run_or_raise", side_effect=self._stage))
        self.fails: set[int] = set()
        self.build: list[dict[str, Any]] = [
            {"unique_id": "model.football.fct_matches", "status": "success", "execution_time": 1.5, "message": "OK"},
            {"unique_id": _test_id("unique_fct_matches_match_key"), "status": "pass", "execution_time": 0.1},
        ]

    def _start(self, patcher: Any) -> Any:
        self.addCleanup(patcher.stop)
        return patcher.start()

    def _stage(self, league: int, season: int, **_kwargs: Any) -> Any:
        if league in self.fails:
            raise _gates_failed("soda: no_rows: 0 fixtures")
        result = _stage_result(league=league, season=season)
        result.pull_id = f"league={league}/season={season}/x"
        result.timings = {"pull": 1.25}
        return result

    def _stage_failing_with_a_pull(self, league: int, season: int, **_kwargs: Any) -> Any:
        if league == 39:
            failed = _gates_failed("soda: no_rows: 0 fixtures")
            failed.result.pull_id = f"league={league}/season={season}/x"
            raise failed
        return self._stage(league, season)

    def _publish(self, _run_id: str) -> Any:
        """As the real one: dbt leaves its results beside the warehouse."""
        target = self.warehouse.parent / "dbt" / "target"
        target.mkdir(parents=True, exist_ok=True)
        when = datetime.now(UTC).isoformat()
        (target / "run_results.json").write_text(
            json.dumps({"metadata": {"generated_at": when}, "results": self.build})
        )
        return _published()

    def _refresh(self, *args: str) -> str:
        out = StringIO()
        call_command("run_football_pipeline", *args, stdout=out)
        return out.getvalue()

    @property
    def instance(self) -> dg.DagsterInstance:
        return dg.DagsterInstance.get()

    def _only_run(self) -> dg.DagsterRun:
        (run,) = self.instance.get_runs()
        return run


def _defs() -> dg.Definitions:
    """Loaded only by the tests that need it: the first time, it runs `dbt parse`, which takes seconds."""
    from orchestration.definitions import defs

    return defs


def _test_id(name: str) -> str:
    """dbt's id of a test, which ends in a hash."""
    ids = [spec.metadata["dagster_dbt/unique_id"] for spec in assets.dbt_specs()[1] if spec.name == name]
    return str(ids[0])


class CommandInDagsterTests(DagsterTestCase):
    """The command, as the admin's buttons run it, when Dagster is set up."""

    def test_the_run_is_recorded_and_says_what_it_says_without_dagster(self) -> None:
        with patch.dict(os.environ):
            del os.environ["DAGSTER_HOME"]
            plain = self._refresh("--source", "admin")
        self.assertEqual(self._refresh("--source", "admin"), plain)
        run = self._only_run()
        self.assertEqual((run.job_name, run.status), ("refresh", dg.DagsterRunStatus.SUCCESS))
        self.assertEqual(run.tags["trigger"], "admin")

    def test_the_numbers_the_owner_accepts_reach_the_stage(self) -> None:
        self._refresh("--league", "39", "--season", "2025", "--accept-games", "171", "--accept-results", "80")
        self.stage.assert_called_once()
        self.assertEqual(self.stage.call_args.kwargs["accept"], Accept(171, 80))
        self.assertEqual(self._only_run().status, dg.DagsterRunStatus.SUCCESS)

    def test_each_league_and_season_is_recorded_by_name(self) -> None:
        self._refresh()
        self.assertEqual(self.instance.get_materialized_partitions(WAREHOUSE), {PREMIER, LA_LIGA})
        event = self.instance.get_latest_materialization_event(WAREHOUSE)
        assert event is not None and event.asset_materialization is not None
        details = event.asset_materialization.metadata
        self.assertEqual(details["fixtures"].value, 1)
        self.assertEqual(details["seconds to pull"].value, 1.25)

    def test_the_tables_their_tests_and_the_sites_copies_are_recorded(self) -> None:
        self.build.append(
            {"unique_id": _test_id("relationships_fct_matches_home_key__team_key__ref_dim_team_"), "status": "fail"}
        )
        self._refresh()
        keys = {key.to_user_string() for key in self.instance.get_asset_keys()}
        self.assertLessEqual({"raw_pulls", "warehouse_pulls", "fct_matches", "serving/fct_matches"}, keys)
        checks = {
            entry.key.name: entry.status.value
            for entry in self.instance.event_log_storage.get_latest_asset_check_execution_by_key(
                [spec.key for spec in assets.dbt_specs()[1]]
            ).values()
        }
        self.assertEqual(
            checks,
            {
                "unique_fct_matches_match_key": "SUCCEEDED",
                "relationships_fct_matches_home_key__team_key__ref_dim_team_": "FAILED",
            },
        )

    def test_a_table_that_was_not_built_is_not_recorded_as_built(self) -> None:
        self.build[0]["status"] = "error"
        self._refresh()
        self.assertIsNone(self.instance.get_latest_materialization_event(dg.AssetKey("fct_matches")))

    def test_a_pull_that_failed_its_checks_is_kept_but_not_in_the_warehouse(self) -> None:
        self.stage.side_effect = self._stage_failing_with_a_pull
        with self.assertRaises(CommandError):
            self._refresh()
        self.assertEqual(self.instance.get_materialized_partitions(dg.AssetKey("raw_pulls")), {PREMIER, LA_LIGA})
        self.assertEqual(self.instance.get_materialized_partitions(WAREHOUSE), {LA_LIGA})

    def test_the_callers_signals_are_its_own(self) -> None:
        """The worker finishes the refresh and then stops, when it is restarted. It can't if Dagster takes these."""
        signals = (signal.SIGINT, signal.SIGTERM)
        before = [signal.getsignal(number) for number in signals]
        during = []
        self.stage.side_effect = lambda *args, **kwargs: (
            during.append([signal.getsignal(number) for number in signals]),
            self._stage(*args, **kwargs),
        )[1]
        self._refresh()
        self.assertEqual(during, [before, before])
        self.assertEqual([signal.getsignal(number) for number in signals], before)

    def test_an_earlier_builds_results_are_not_taken_for_this_ones(self) -> None:
        self._refresh()
        self.publish.side_effect = lambda _run_id: _published()  # dbt crashed, and wrote nothing
        before = self.instance.get_latest_materialization_event(dg.AssetKey("fct_matches"))
        self._refresh()
        after = self.instance.get_latest_materialization_event(dg.AssetKey("fct_matches"))
        assert before is not None and after is not None
        self.assertEqual(before.run_id, after.run_id)

    def test_a_failed_league_fails_the_run_after_the_rest_are_published(self) -> None:
        self.fails = {39}
        with self.assertRaisesMessage(CommandError, "1 league-season(s) failed"):
            self._refresh()
        self.publish.assert_called_once()
        self.notify.assert_called_once()
        self.assertEqual(self._only_run().status, dg.DagsterRunStatus.FAILURE)
        self.assertEqual(self.instance.get_materialized_partitions(WAREHOUSE), {LA_LIGA})
        check = dg.AssetCheckKey(WAREHOUSE, "every_pull_passed")
        found = self.instance.event_log_storage.get_latest_asset_check_execution_by_key([check])
        self.assertEqual(found[check].status.value, "FAILED")

    def test_an_error_comes_back_as_it_was_raised(self) -> None:
        self._start(patch("data.batch_runner.BatchRunner.publish", side_effect=ConnectionError("store is down")))
        with self.assertRaisesMessage(ConnectionError, "store is down"):
            self._refresh()
        self.assertEqual(self._only_run().status, dg.DagsterRunStatus.FAILURE)
        self.assertIsNone(lock_info())

    def test_a_run_that_cannot_start_leaves_no_record(self) -> None:
        with _pipeline_running(), self.assertRaisesMessage(CommandError, "Another pipeline run is in progress"):
            self._refresh()
        self.assertEqual(self.instance.get_runs(), [])

    def test_checking_only_is_not_recorded(self) -> None:
        with patch("football.stages.run_league_season", return_value=_stage_result(empty=True)):
            self._refresh("--check-only")
        self.assertEqual(self.instance.get_runs(), [])

    def test_the_data_is_refreshed_even_when_dagster_is_broken(self) -> None:
        for broken in ("dagster.DagsterInstance.get", "dagster.JobDefinition.execute_in_process"):
            with self.subTest(broken):
                PipelineRun.objects.all().delete()
                self.notify.reset_mock()
                with patch(broken, side_effect=OSError("disk full")):
                    out = self._refresh()
                self.assertIn("2 loaded", out)
                self.assertEqual(PipelineRun.objects.count(), 2)
                self.notify.assert_called_once()
                self.assertIn("without Dagster", self.notify.call_args.args[0])

    def test_nothing_is_done_twice_when_dagster_breaks_halfway(self) -> None:
        run_job = dg.JobDefinition.execute_in_process

        def breaks_after_the_first_step(job: Any, **kwargs: Any) -> None:
            run_job(job, **kwargs, op_selection=["load_pulls"])
            raise OSError("disk full")

        with (
            patch.object(dg.JobDefinition, "execute_in_process", breaks_after_the_first_step),
            self.assertRaisesMessage(CommandError, "disk full"),
        ):
            self._refresh()
        self.assertEqual(self.stage.call_count, 2)  # once for each league
        self.publish.assert_not_called()

    def test_trouble_with_the_record_does_not_stop_the_work(self) -> None:
        self._start(patch("orchestration.runs.partition_name", side_effect=ValueError("odd name")))
        self.assertIn("2 loaded", self._refresh())
        self.assertEqual(self._only_run().status, dg.DagsterRunStatus.SUCCESS)

    def test_a_run_that_died_is_marked_failed_by_the_next(self) -> None:
        dead = self.instance.create_run_for_job(runs.refresh, status=dg.DagsterRunStatus.STARTED)
        self._refresh()
        found = self.instance.get_run_by_id(dead.run_id)
        assert found is not None
        self.assertEqual(found.status, dg.DagsterRunStatus.FAILURE)

    def test_a_nightly_run_that_is_about_to_start_is_let_be(self) -> None:
        """It will find the lock taken, and say so to Kuma. Marked as failed now, it would say nothing."""
        waiting = self.instance.create_run_for_job(runs.refresh, status=dg.DagsterRunStatus.STARTING)
        self._refresh()
        found = self.instance.get_run_by_id(waiting.run_id)
        assert found is not None
        self.assertEqual(found.status, dg.DagsterRunStatus.STARTING)

    def test_runs_of_long_ago_are_forgotten(self) -> None:
        self._refresh()
        old = self._only_run().run_id
        self._refresh()
        self.assertEqual(len(self.instance.get_runs()), 2)
        with patch.object(runs, "KEEP_RUNS", timedelta(0)):
            self._refresh()
        self.assertNotIn(old, [run.run_id for run in self.instance.get_runs()])
        self.assertEqual(len(self.instance.get_runs()), 1)

    def test_the_rebuild_is_recorded_too(self) -> None:
        with patch(
            "data.management.commands.rebuild_football_from_storage._has_passed_pull",
            side_effect=lambda lg, _s: lg == 39,
        ):
            call_command("rebuild_football_from_storage", stdout=StringIO())
        self.assertEqual(self._only_run().tags["trigger"], "mgmt_cmd_rebuild")
        self.assertEqual(self.instance.get_materialized_partitions(WAREHOUSE), {PREMIER})


class NightlyRunTests(DagsterTestCase):
    """The run that Dagster's scheduler starts."""

    def _nightly(self) -> dg.ExecuteInProcessResult:
        job = _defs().get_job_def("refresh")
        return job.execute_in_process(instance=self.instance, raise_on_error=False)

    def _pushed(self) -> tuple[str, str]:
        self.push.assert_called_once()
        status, message = self.push.call_args.args
        return status, message

    def test_it_refreshes_checks_freshness_and_tells_kuma(self) -> None:
        self.assertTrue(self._nightly().success)
        self.assertEqual(self.stage.call_count, 2)
        self.publish.assert_called_once()
        status, message = self._pushed()
        self.assertEqual(status, "up")
        self.assertIn("2 loaded", message)
        self.assertIn("freshness ok", message)
        self.assertEqual({run.source for run in PipelineRun.objects.all()}, {"dagster"})
        self.assertIsNone(lock_info())

    def test_it_does_not_take_itself_for_a_dead_run(self) -> None:
        self._nightly()
        log = self.instance.all_logs(self._only_run().run_id)
        self.assertEqual([entry.message for entry in log if "cut off" in entry.message], [])

    def test_trouble_with_the_history_does_not_stop_it(self) -> None:
        with patch.object(dg.DagsterInstance, "delete_run", side_effect=OSError("database is locked")):
            self._refresh()
            with patch.object(runs, "KEEP_RUNS", timedelta(0)):
                self.assertTrue(self._nightly().success)
        self.assertEqual(self._pushed()[0], "up")

    def test_a_refused_download_is_told_and_tells_kuma(self) -> None:
        refused = _gates_failed("comparison: Fewer games than before: The new download has 12 games, and ours has 380.")
        refused.result.pull_id = "league=39/season=2025/pulled_at=20260101T224500Z"
        self.stage.side_effect = lambda league, season, **_kwargs: (
            self._raise(refused) if league == 39 else self._stage(league, season)
        )
        self.assertFalse(self._nightly().success)
        self.assertEqual(self._pushed(), ("down", "1 league-season(s) failed"))
        self.notify.assert_called_once()
        message = self.notify.call_args.args[0]
        self.assertTrue(message.startswith("Premier League 2025/26 wasn't updated. The other league is fine."))
        self.assertIn("Nothing to do tonight", message)

    def _raise(self, error: Exception) -> None:
        raise error

    def test_a_failure_tells_kuma(self) -> None:
        self.fails = {39}
        self.assertFalse(self._nightly().success)
        self.assertEqual(self._pushed(), ("down", "1 league-season(s) failed"))

    def test_a_busy_lock_tells_kuma_and_does_nothing(self) -> None:
        with _pipeline_running():
            self.assertFalse(self._nightly().success)
        self.stage.assert_not_called()
        self.assertIn("Another pipeline run", self._pushed()[1])

    def test_nothing_to_refresh_is_a_failure(self) -> None:
        League.objects.all().delete()
        self.assertFalse(self._nightly().success)
        self.assertEqual(self._pushed(), ("down", "No League or Season to refresh. Add them in Admin."))

    def test_an_error_nobody_expected_tells_kuma(self) -> None:
        self._start(patch("data.batch_runner.BatchRunner.publish", side_effect=ConnectionError("store is down")))
        self.assertFalse(self._nightly().success)
        self.assertEqual(self._pushed(), ("down", "store is down"))

    def test_a_run_that_dagster_stops_says_so(self) -> None:
        self._start(patch("data.batch_runner.BatchRunner.publish", side_effect=DagsterExecutionInterruptedError()))
        with suppress(DagsterExecutionInterruptedError):
            self._nightly()
        self.assertEqual(self._pushed(), ("down", "the run was stopped before its end"))

    def test_the_schedule_is_the_nightly_timers(self) -> None:
        schedule = _defs().get_schedule_def("nightly")
        self.assertEqual((schedule.cron_schedule, schedule.execution_timezone), ("45 23 * * *", "Europe/Madrid"))
        self.assertEqual(schedule.default_status, dg.DefaultScheduleStatus.RUNNING)

    def test_a_night_has_a_two_hour_limit_and_is_left_to_the_timer_while_that_is_on(self) -> None:
        schedule = _defs().get_schedule_def("nightly")
        with dg.build_schedule_context(scheduled_execution_time=datetime(2026, 1, 1, 22, 45, tzinfo=UTC)) as context:
            with patch("orchestration.definitions._timer_is_on", return_value=False):
                (request,) = schedule.evaluate_tick(context).run_requests or []
            self.assertEqual(request.tags["dagster/max_runtime"], "7200")
            with patch("orchestration.definitions._timer_is_on", return_value=True):
                tick = schedule.evaluate_tick(context)
        self.assertFalse(tick.run_requests)
        self.assertIn("beara-refresh.timer is on", tick.skip_message or "")
