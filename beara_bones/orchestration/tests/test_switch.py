"""What scripts/dagster.sh asks before it turns the old timer off."""

from io import StringIO
from typing import Any
from unittest.mock import patch

from django.test import SimpleTestCase

from orchestration import switch


def _state(*, loaded: bool = True, schedule: str = "RUNNING", healthy: bool = True) -> dict[str, Any]:
    schedules = [{"name": "nightly", "scheduleState": {"status": schedule}}]
    return {
        "repositoriesOrError": {"nodes": [{"schedules": schedules}]} if loaded else {"message": "no code yet"},
        "instance": {
            "daemonHealth": {"allDaemonStatuses": [{"daemonType": "SCHEDULER", "required": True, "healthy": healthy}]}
        },
    }


class ClearTests(SimpleTestCase):
    def test_only_what_never_ended_is_ended(self) -> None:
        import dagster as dg

        with dg.instance_for_test() as instance:
            status = dg.DagsterRunStatus
            runs = {
                state: instance.create_run_for_job(dg.GraphDefinition(name="refresh").to_job(), status=state).run_id
                for state in (status.NOT_STARTED, status.STARTED, status.SUCCESS, status.FAILURE)
            }
            self.assertEqual(switch.main(["clear"]), 0)
            found = {state: instance.get_run_by_id(run_id).status for state, run_id in runs.items()}
        ended = {status.NOT_STARTED: status.CANCELED, status.STARTED: status.CANCELED}
        self.assertEqual(found, ended | {state: state for state in (status.SUCCESS, status.FAILURE)})

    def test_a_night_missed_while_it_was_off_is_forgotten(self) -> None:
        """Dagster would make up for it the moment it starts, and that run would hold the lock."""
        import dagster as dg
        from dagster._core.definitions.run_request import InstigatorType
        from dagster._core.remote_origin import (
            GrpcServerCodeLocationOrigin,
            RemoteInstigatorOrigin,
            RemoteRepositoryOrigin,
        )
        from dagster._core.scheduler.instigation import InstigatorState, InstigatorStatus, ScheduleInstigatorData

        location = GrpcServerCodeLocationOrigin(host="127.0.0.1", port=3071, location_name="football")
        origin = RemoteInstigatorOrigin(RemoteRepositoryOrigin(location, "__repository__"), "nightly")
        with dg.instance_for_test() as instance:
            data = ScheduleInstigatorData("45 23 * * *", 1.0)
            state = InstigatorState(origin, InstigatorType.SCHEDULE, InstigatorStatus.DECLARED_IN_CODE, data)
            instance.add_instigator_state(state)
            self.assertEqual(len(instance.all_instigator_state()), 1)
            self.assertEqual(switch.main(["clear"]), 0)
            self.assertEqual(list(instance.all_instigator_state()), [])


class ReadyTests(SimpleTestCase):
    def setUp(self) -> None:
        for patcher in (patch.object(switch.time, "sleep"), patch("sys.stdout", new_callable=StringIO)):
            patcher.start()
            self.addCleanup(patcher.stop)

    def _ready(self, *answers: Any) -> int:
        with patch.object(switch, "_ask", side_effect=answers):
            return switch.main(["ready"])

    def test_it_waits_for_the_page_the_code_the_scheduler_and_the_schedule(self) -> None:
        waiting = (OSError("refused"), _state(loaded=False), _state(healthy=False), _state(schedule="STOPPED"))
        self.assertEqual(self._ready(*waiting, _state()), 0)

    def test_it_gives_up_and_says_why(self) -> None:
        with (
            patch.object(switch, "READY_SECONDS", -1),
            patch.object(switch, "_ask", return_value=_state(healthy=False)),
            patch("sys.stderr", new_callable=StringIO) as err,
        ):
            self.assertEqual(switch.main(["ready"]), 1)
        self.assertIn("scheduler", err.getvalue())


class RefreshTests(SimpleTestCase):
    """The proof: a refresh started just as the scheduler starts one."""

    def setUp(self) -> None:
        sleep, launch = patch.object(switch.time, "sleep"), patch.object(switch, "_launch", return_value="run-1")
        sleep.start()
        launch.start()
        self.addCleanup(sleep.stop)
        self.addCleanup(launch.stop)

    def _refresh(self, *statuses: str, lowest: int = 2400) -> tuple[int, str, str]:
        answers = [{"runOrError": {"status": status, "startTime": 100.0, "endTime": 304.0}} for status in statuses]
        with (
            patch.object(switch, "_ask", side_effect=answers),
            patch.object(switch, "_memory_available", side_effect=[4600, *([lowest] * len(statuses))]),
            patch("sys.stdout", new_callable=StringIO) as out,
            patch("sys.stderr", new_callable=StringIO) as err,
        ):
            return switch.main(["refresh"]), out.getvalue(), err.getvalue()

    def test_a_good_refresh_says_what_it_took(self) -> None:
        code, out, _err = self._refresh("QUEUED", "STARTED", "SUCCESS")
        self.assertEqual(code, 0)
        self.assertIn("204 s", out)
        self.assertIn("4600 MB", out)
        self.assertIn("2400 MB", out)

    def test_one_that_leaves_too_little_memory_fails(self) -> None:
        code, _out, err = self._refresh("SUCCESS", lowest=900)
        self.assertEqual(code, 1)
        self.assertIn("memory", err)

    def test_a_failed_or_cancelled_refresh_fails(self) -> None:
        for status in ("FAILURE", "CANCELED"):
            with self.subTest(status):
                code, _out, err = self._refresh("STARTED", status)
                self.assertEqual(code, 1)
                self.assertIn(status, err)

    def test_one_that_never_ends_fails(self) -> None:
        with patch.object(switch, "REFRESH_SECONDS", -1):
            code, _out, err = self._refresh("STARTED")
        self.assertEqual(code, 1)
        self.assertIn("STARTED", err)
