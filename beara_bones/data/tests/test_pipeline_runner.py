"""Tests of the data app: pipeline runner."""

from django.test import SimpleTestCase, TestCase

from data.models import PipelineRun
from football.gates import GateFailure
from football.locking import DEFAULT_LOCK_FILE, get_pipeline_lock_file
from football.stages import Source

from .helpers import _stage_result


class PipelineLockPathTests(SimpleTestCase):
    """Tests take the pipeline lock in a temp directory, never the one real runs use."""

    def test_tests_never_use_the_real_lock_file(self) -> None:
        path = get_pipeline_lock_file()
        self.assertNotEqual(path, DEFAULT_LOCK_FILE)
        self.assertFalse(path.is_relative_to(DEFAULT_LOCK_FILE.parent))


class PipelineRunnerTests(TestCase):
    """pipeline_runner helpers track PipelineRun rows."""

    def test_run_with_pipeline_run_success(self) -> None:
        from data.models import PipelineRun
        from data.pipeline_runner import latest_successful_run, run_with_pipeline_run

        run = run_with_pipeline_run(
            league_id=39,
            season_year=2025,
            source="test",
            execute=lambda run_id: None,
        )
        self.assertEqual(run.status, PipelineRun.Status.SUCCESS)
        self.assertIsNotNone(run.finished_at)
        latest = latest_successful_run(league_id=39, season_year=2025)
        self.assertIsNotNone(latest)
        assert latest is not None
        self.assertEqual(latest.id, run.id)

    def test_run_with_pipeline_run_records_failure(self) -> None:
        from data.models import PipelineRun
        from data.pipeline_runner import run_with_pipeline_run

        def boom(run_id: int) -> None:
            raise ValueError("pipeline broke")

        with self.assertRaises(ValueError):
            run_with_pipeline_run(
                league_id=39,
                season_year=2025,
                source="test",
                execute=boom,
            )
        failed = PipelineRun.objects.filter(status=PipelineRun.Status.FAILED).latest(
            "id",
        )
        self.assertIn("pipeline broke", failed.error_summary or "")

    def test_run_with_pipeline_run_passes_the_run_id(self) -> None:
        from data.pipeline_runner import run_with_pipeline_run

        seen: list[int] = []
        run = run_with_pipeline_run(league_id=39, season_year=2025, source="test", execute=seen.append)
        self.assertEqual(seen, [run.pk])

    def _run(self, execute, **kwargs) -> PipelineRun:
        from data.pipeline_runner import run_with_pipeline_run

        return run_with_pipeline_run(league_id=39, season_year=2025, source="test", execute=execute, **kwargs)

    def _failed_run(self, error: Exception) -> PipelineRun:
        def boom(run_id: int):
            raise error

        with self.assertRaises(type(error)):
            self._run(boom)
        return PipelineRun.objects.latest("id")

    def test_records_the_stage_result(self) -> None:
        import uuid

        from football.stages import StageResult

        batch = uuid.uuid4()
        result = StageResult(
            39, 2025, Source.API, rows=380, loaded=True, pull_id="p1", timings={"pull": 1.234, "dbt": 2.0}
        )
        run = self._run(lambda run_id: result, batch_id=batch)
        run.refresh_from_db()
        self.assertEqual(run.status, PipelineRun.Status.SUCCESS)
        self.assertEqual(run.rows, 380)
        self.assertEqual(run.pull_id, "p1")
        self.assertEqual(run.timings, {"pull": 1.23, "dbt": 2.0})
        self.assertEqual(run.failures, [])
        self.assertEqual(run.batch_id, batch)

    def test_records_gate_failures(self) -> None:
        from dataclasses import replace

        from football.stages import GatesFailed

        result = replace(
            _stage_result("soda: no_rows: 0 fixtures", "dbt: unique_fixture_id: 2 dupes"),
            pull_id="p2",
            timings={"pull": 0.5},
        )
        run = self._failed_run(GatesFailed(result))
        self.assertEqual(run.status, PipelineRun.Status.FAILED)
        self.assertEqual(run.pull_id, "p2")
        self.assertEqual(run.rows, 1)
        self.assertEqual(run.timings, {"pull": 0.5})
        self.assertEqual(
            run.failures,
            [
                {"tool": "soda", "check": "no_rows", "detail": "0 fixtures"},
                {"tool": "dbt", "check": "unique_fixture_id", "detail": "2 dupes"},
            ],
        )
        self.assertIn("no_rows", run.error_summary)

    def test_records_a_failed_current_build(self) -> None:
        from football.stages import CurrentBuildFailed

        run = self._failed_run(CurrentBuildFailed("p3", [GateFailure("dbt", "fct_fixtures", "boom")]))
        self.assertEqual(run.status, PipelineRun.Status.FAILED)
        self.assertEqual(run.pull_id, "p3")
        self.assertEqual(run.failures, [{"tool": "dbt", "check": "fct_fixtures", "detail": "boom"}])

    def test_other_errors_record_only_the_message(self) -> None:
        run = self._failed_run(RuntimeError("s3 down"))
        self.assertEqual(run.error_summary, "s3 down")
        self.assertIsNone(run.rows)
        self.assertEqual(run.pull_id, "")
        self.assertEqual(run.timings, {})
        self.assertEqual(run.failures, [])
        self.assertIsNone(run.batch_id)

    def test_empty_result_records_zero_rows(self) -> None:
        run = self._run(lambda run_id: _stage_result(empty=True))
        run.refresh_from_db()
        self.assertEqual(run.status, PipelineRun.Status.SUCCESS)
        self.assertEqual(run.rows, 0)
        self.assertEqual(run.pull_id, "")

    def test_code_from_before_the_metadata_can_still_insert_runs(self) -> None:
        """During a deploy the worker runs old code against the new schema, which must give the new columns
        database defaults: old code's INSERT names only the columns it knows."""
        from django.db import connection

        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO data_pipelinerun (league_id, season_year, source, status, error_summary, started_at)"
                " VALUES (39, 2025, 'old', 'RUNNING', '', now()) RETURNING id"
            )
            run_id = cursor.fetchone()[0]
        run = PipelineRun.objects.get(pk=run_id)
        self.assertEqual((run.pull_id, run.timings, run.failures, run.rows, run.batch_id), ("", {}, [], None, None))

    def test_partial_success_is_gone(self) -> None:
        self.assertNotIn("PARTIAL_SUCCESS", PipelineRun.Status.values)

    def test_fail_interrupted_runs_fails_only_running_rows(self) -> None:
        from data.pipeline_runner import INTERRUPTED_SUMMARY, fail_interrupted_runs

        orphan = PipelineRun.objects.create(league_id=39, season_year=2025, status=PipelineRun.Status.RUNNING)
        done = PipelineRun.objects.create(league_id=39, season_year=2024, status=PipelineRun.Status.SUCCESS)
        self.assertEqual(fail_interrupted_runs(), 1)
        orphan.refresh_from_db()
        done.refresh_from_db()
        self.assertEqual(orphan.status, PipelineRun.Status.FAILED)
        self.assertEqual(orphan.error_summary, INTERRUPTED_SUMMARY)
        self.assertEqual(done.status, PipelineRun.Status.SUCCESS)

    def test_latest_successful_run_unscoped(self) -> None:
        from data.models import PipelineRun
        from data.pipeline_runner import latest_successful_run, run_with_pipeline_run

        run_with_pipeline_run(
            league_id=None,
            season_year=None,
            source="global",
            execute=lambda run_id: None,
        )
        latest = latest_successful_run()
        self.assertIsNotNone(latest)
        assert latest is not None
        self.assertEqual(latest.status, PipelineRun.Status.SUCCESS)
