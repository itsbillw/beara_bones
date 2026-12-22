"""Tests of the data app: pipeline service."""

import threading
import unittest
from datetime import timedelta
from unittest.mock import patch

from django.core.management import CommandError, call_command
from django.db import connection
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone
from django_tasks_db.models import DBTaskResult

from data.pipeline_service import enqueue_football_rebuild, enqueue_pipeline_refresh

from .helpers import _leave_lock_file_behind, _pipeline_running


class PipelineServiceTests(TestCase):
    """Unit tests for enqueue_pipeline_refresh and background task."""

    @override_settings(TASK_WORKER=False)
    @patch("data.pipeline_service.subprocess.Popen")
    def test_enqueue_starts_subprocess_without_task_worker(
        self,
        mock_popen: unittest.mock.Mock,
    ) -> None:
        from data.pipeline_service import enqueue_pipeline_refresh

        result = enqueue_pipeline_refresh(source="test")
        self.assertEqual(result["status"], "started")
        mock_popen.assert_called_once()

    @override_settings(TASK_WORKER=False)
    @patch("data.pipeline_service.subprocess.Popen")
    def test_enqueue_returns_already_running_while_a_run_holds_the_lock(self, mock_popen: unittest.mock.Mock) -> None:
        from data.pipeline_service import enqueue_pipeline_refresh

        with _pipeline_running():
            result = enqueue_pipeline_refresh()
        self.assertEqual(result["status"], "already_running")
        mock_popen.assert_not_called()

    @override_settings(TASK_WORKER=False)
    @patch("data.pipeline_service.subprocess.Popen")
    def test_enqueue_starts_despite_a_lock_file_left_by_a_dead_run(self, mock_popen: unittest.mock.Mock) -> None:
        from data.pipeline_service import enqueue_pipeline_refresh

        _leave_lock_file_behind()
        self.assertEqual(enqueue_pipeline_refresh()["status"], "started")
        mock_popen.assert_called_once()

    @override_settings(
        TASK_WORKER=True,
        TASKS={"default": {"BACKEND": "django.tasks.backends.dummy.DummyBackend"}},
    )
    def test_enqueue_task_returns_already_running_while_a_run_holds_the_lock(self) -> None:
        from django.tasks import default_task_backend

        from data.pipeline_service import enqueue_pipeline_refresh

        default_task_backend.clear()
        with _pipeline_running():
            result = enqueue_pipeline_refresh()
        self.assertEqual(result["status"], "already_running")
        self.assertEqual(default_task_backend.results, [])

    @override_settings(
        TASK_WORKER=True,
        TASKS={"default": {"BACKEND": "django.tasks.backends.dummy.DummyBackend"}},
    )
    @patch("data.pipeline_service.subprocess.Popen")
    def test_enqueue_queues_task_when_worker_enabled(
        self,
        mock_popen: unittest.mock.Mock,
    ) -> None:
        from django.tasks import default_task_backend

        from data.pipeline_service import enqueue_pipeline_refresh

        default_task_backend.clear()
        result = enqueue_pipeline_refresh(source="test")
        self.assertEqual(result["status"], "started")
        self.assertEqual(result["message"], "Refresh queued")
        mock_popen.assert_not_called()
        (queued,) = default_task_backend.results
        self.assertEqual(queued.id, result["task_id"])
        self.assertEqual(queued.task.name, "run_football_pipeline_task")
        self.assertEqual(queued.args, ["test"])

    @override_settings(
        TASK_WORKER=True,
        TASKS={"default": {"BACKEND": "django.tasks.backends.dummy.DummyBackend"}},
    )
    @patch("data.pipeline_service.subprocess.Popen")
    @patch("django.tasks.backends.dummy.DummyBackend.enqueue")
    def test_enqueue_falls_back_to_subprocess_when_enqueue_fails(
        self,
        mock_enqueue: unittest.mock.Mock,
        mock_popen: unittest.mock.Mock,
    ) -> None:
        from data.pipeline_service import enqueue_pipeline_refresh

        mock_enqueue.side_effect = RuntimeError("database unavailable")
        result = enqueue_pipeline_refresh(source="test")
        self.assertEqual(result["status"], "started")
        mock_popen.assert_called_once()

    @override_settings(TASK_WORKER=False)
    @patch("data.pipeline_service.subprocess.Popen")
    def test_rebuild_starts_subprocess_without_task_worker(self, mock_popen: unittest.mock.Mock) -> None:
        from data.pipeline_service import enqueue_football_rebuild

        result = enqueue_football_rebuild(source="test")
        self.assertEqual(result["status"], "started")
        (cmd,), _ = mock_popen.call_args
        self.assertIn("rebuild_football_from_storage", cmd)

    @override_settings(TASK_WORKER=False)
    @patch("data.pipeline_service.subprocess.Popen")
    def test_rebuild_returns_already_running_while_a_run_holds_the_lock(self, mock_popen: unittest.mock.Mock) -> None:
        from data.pipeline_service import enqueue_football_rebuild

        with _pipeline_running():
            result = enqueue_football_rebuild()
        self.assertEqual(result["status"], "already_running")
        mock_popen.assert_not_called()

    @override_settings(
        TASK_WORKER=True,
        TASKS={"default": {"BACKEND": "django.tasks.backends.dummy.DummyBackend"}},
    )
    def test_rebuild_task_returns_already_running_while_a_run_holds_the_lock(self) -> None:
        from django.tasks import default_task_backend

        from data.pipeline_service import enqueue_football_rebuild

        default_task_backend.clear()
        with _pipeline_running():
            result = enqueue_football_rebuild()
        self.assertEqual(result["status"], "already_running")
        self.assertEqual(default_task_backend.results, [])

    @override_settings(
        TASK_WORKER=True,
        TASKS={"default": {"BACKEND": "django.tasks.backends.dummy.DummyBackend"}},
    )
    @patch("data.pipeline_service.subprocess.Popen")
    def test_rebuild_queues_task_when_worker_enabled(self, mock_popen: unittest.mock.Mock) -> None:
        from django.tasks import default_task_backend

        from data.pipeline_service import enqueue_football_rebuild

        default_task_backend.clear()
        result = enqueue_football_rebuild(source="test")
        self.assertEqual(result["message"], "Rebuild queued")
        mock_popen.assert_not_called()
        (queued,) = default_task_backend.results
        self.assertEqual(queued.task.name, "rebuild_football_task")

    @override_settings(
        TASK_WORKER=True,
        TASKS={"default": {"BACKEND": "django.tasks.backends.dummy.DummyBackend"}},
    )
    @patch("data.pipeline_service.subprocess.Popen")
    @patch("django.tasks.backends.dummy.DummyBackend.enqueue")
    def test_rebuild_falls_back_to_subprocess_when_enqueue_fails(
        self,
        mock_enqueue: unittest.mock.Mock,
        mock_popen: unittest.mock.Mock,
    ) -> None:
        from data.pipeline_service import enqueue_football_rebuild

        mock_enqueue.side_effect = RuntimeError("database unavailable")
        self.assertEqual(enqueue_football_rebuild()["status"], "started")
        mock_popen.assert_called_once()

    @patch("django.core.management.call_command")
    def test_rebuild_football_task_runs_the_command(self, mock_cmd: unittest.mock.Mock) -> None:
        from data.tasks import rebuild_football_task

        rebuild_football_task.call()
        mock_cmd.assert_called_once_with("rebuild_football_from_storage")

    @patch("django.core.management.call_command")
    def test_run_football_pipeline_task(self, mock_cmd: unittest.mock.Mock) -> None:
        from data.tasks import run_football_pipeline_task

        run_football_pipeline_task.call("test")
        mock_cmd.assert_called_once_with("run_football_pipeline", source="test")

    def test_the_tasks_flush_the_run_summary_to_the_worker_log(self) -> None:
        """Under systemd the worker's stdout is a pipe, so block-buffered: without a flush the run's
        summary line ("...; published 12 tables, ...") sits in the buffer instead of reaching
        journalctl -u beara-worker. It is flushed even when the command fails."""
        from data.tasks import rebuild_football_task, run_football_pipeline_task

        for task, error in ((run_football_pipeline_task, None), (rebuild_football_task, CommandError("boom"))):
            with (
                self.subTest(task=task.name),
                patch("django.core.management.call_command", side_effect=error),
                patch("sys.stdout") as stdout,
            ):
                if error is None:
                    task.call()
                else:
                    with self.assertRaises(CommandError):
                        task.call()
                stdout.flush.assert_called_once_with()


@override_settings(TASK_WORKER=True)
class OnePendingRunTests(TestCase):
    """A second click, before the first run has taken the lock, must not queue a second run."""

    def _tasks(self) -> list[str]:
        return [task.task_path.rpartition(".")[2] for task in DBTaskResult.objects.order_by("enqueued_at")]

    def test_a_second_click_queues_nothing(self) -> None:
        for second in (enqueue_pipeline_refresh, enqueue_football_rebuild):
            with self.subTest(second=second.__name__):
                DBTaskResult.objects.all().delete()
                self.assertEqual(enqueue_pipeline_refresh()["status"], "started")
                self.assertEqual(second()["status"], "already_running")
                self.assertEqual(self._tasks(), ["run_football_pipeline_task"])

    def test_a_refresh_is_not_queued_behind_a_waiting_rebuild(self) -> None:
        enqueue_football_rebuild()
        self.assertEqual(enqueue_pipeline_refresh(seasons=[2024])["status"], "already_running")
        self.assertEqual(self._tasks(), ["rebuild_football_task"])

    def test_a_run_that_is_just_starting_counts(self) -> None:
        enqueue_pipeline_refresh()
        DBTaskResult.objects.get().claim("worker")
        self.assertEqual(enqueue_pipeline_refresh()["status"], "already_running")

    def test_a_run_cut_off_earlier_does_not_block_the_next(self) -> None:
        """A worker killed in the middle of a run leaves its task marked as running for good."""
        enqueue_pipeline_refresh()
        DBTaskResult.objects.get().claim("worker")
        DBTaskResult.objects.update(started_at=timezone.now() - timedelta(minutes=5))
        self.assertEqual(enqueue_pipeline_refresh()["status"], "started")

    def test_a_finished_run_does_not_block_the_next(self) -> None:
        for outcome in ("SUCCESSFUL", "FAILED"):
            with self.subTest(outcome=outcome):
                DBTaskResult.objects.all().delete()
                enqueue_pipeline_refresh()
                DBTaskResult.objects.update(status=outcome, started_at=timezone.now(), finished_at=timezone.now())
                self.assertEqual(enqueue_pipeline_refresh()["status"], "started")


@override_settings(TASK_WORKER=True)
class ClicksAtOnceTests(TransactionTestCase):
    """Two clicks handled at the same moment, on two connections: needs committed rows."""

    def test_two_clicks_at_once_queue_one_run(self) -> None:
        both_checking = threading.Barrier(2)
        statuses: list[str] = []

        def is_locked() -> bool:
            # Hold the first click here until the second arrives. If the second is kept out, stop waiting.
            try:
                both_checking.wait(timeout=1)
            except threading.BrokenBarrierError:
                pass
            return False

        def click() -> None:
            try:
                statuses.append(enqueue_pipeline_refresh()["status"])
            finally:
                connection.close()

        with patch("data.pipeline_service.is_locked", is_locked):
            threads = [threading.Thread(target=click) for _ in range(2)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(timeout=20)

        self.assertEqual(sorted(statuses), ["already_running", "started"])
        self.assertEqual(DBTaskResult.objects.count(), 1)


class PipelineWorkerTests(TransactionTestCase):
    """The real db_worker, which needs committed rows and its own connection handling.

    A TestCase transaction breaks it (close_old_connections() closes a
    non-autocommit connection), so this runs as a TransactionTestCase.
    """

    @override_settings(TASK_WORKER=True)
    def test_db_worker_runs_queued_pipeline_task(self) -> None:
        """End to end: enqueue on the database backend, then a db_worker batch runs it."""
        from django.tasks import TaskResultStatus

        from data.pipeline_service import enqueue_pipeline_refresh
        from data.tasks import run_football_pipeline_task

        result = enqueue_pipeline_refresh(source="test")
        with patch("django.core.management.call_command") as mock_cmd:
            call_command("db_worker", batch=True, verbosity=0)
        mock_cmd.assert_called_once_with("run_football_pipeline", source="test")
        finished = run_football_pipeline_task.get_result(result["task_id"])
        self.assertEqual(finished.status, TaskResultStatus.SUCCESSFUL)
