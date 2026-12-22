"""Tests of the data app: seasons."""

import unittest
from io import StringIO
from unittest.mock import patch

from django.core.management import CommandError, call_command
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from data.models import League, PipelineRun, Season

from .helpers import _leave_lock_file_behind, _pipeline_running, _published


class SeasonHelperTests(SimpleTestCase):
    """The pure helper the crest monogram uses."""

    def test_short_name(self) -> None:
        from data.serving_payload import short_name

        self.assertEqual(short_name("Manchester City"), "MCI")
        self.assertEqual(short_name("Arsenal"), "ARS")
        self.assertEqual(short_name("AC Milan"), "AMI")


class CurrentSeasonTests(TestCase):
    """Season.is_current: one current season; the pipeline refreshes only it by default."""

    def setUp(self) -> None:
        League.objects.get_or_create(id=39, defaults={"name": "Premier League", "order": 0})
        Season.objects.all().delete()  # drop the season the migrations seed
        self.old = Season.objects.create(api_year=2024, display="2024/25")
        self.last = Season.objects.create(api_year=2025, display="2025/26")
        self.now = Season.objects.create(api_year=2026, display="2026/27")
        publish = patch("data.publishing.publish", return_value=_published())
        publish.start()
        self.addCleanup(publish.stop)

    def test_current_falls_back_to_newest_when_none_flagged(self) -> None:
        self.assertEqual(Season.objects.current(), self.now)

    def test_flagging_a_season_unflags_the_others(self) -> None:
        self.old.is_current = True
        self.old.save()
        self.now.is_current = True
        self.now.save()
        self.assertEqual(list(Season.objects.filter(is_current=True)), [self.now])
        self.assertEqual(Season.objects.current(), self.now)
        self.old.refresh_from_db()
        self.assertTrue(self.old.is_finished)

    def test_calendar_current_falls_back_to_newest_when_none_flagged(self) -> None:
        self.assertEqual(Season.objects.current("calendar"), self.now)

    def test_each_calendar_has_its_own_current_season(self) -> None:
        self.last.is_current = True
        self.last.save()
        self.old.is_current_calendar = True
        self.old.save()
        self.assertEqual(Season.objects.current(), self.last)
        self.assertEqual(Season.objects.current("split"), self.last)
        self.assertEqual(Season.objects.current("calendar"), self.old)

    def test_flagging_a_calendar_season_leaves_the_august_may_flag_alone(self) -> None:
        self.last.is_current = True
        self.last.save()
        self.now.is_current_calendar = True
        self.now.save()
        self.last.is_current_calendar = True
        self.last.save()
        self.assertEqual(list(Season.objects.filter(is_current_calendar=True)), [self.last])
        self.assertEqual(list(Season.objects.filter(is_current=True)), [self.last])
        self.now.refresh_from_db()  # its calendar flag was cleared in the database
        self.now.is_current = True
        self.now.save()
        self.assertEqual(list(Season.objects.filter(is_current_calendar=True)), [self.last])

    def test_migration_starts_the_calendar_flag_on_todays_current_season(self) -> None:
        import importlib

        from django.apps import apps

        migration = importlib.import_module("data.migrations.0011_league_calendar")
        self.last.is_current = True
        self.last.save()
        migration.copy_current_to_calendar(apps, None)
        self.assertEqual(list(Season.objects.filter(is_current_calendar=True)), [self.last])

    def test_league_labels_follow_its_calendar(self) -> None:
        from data.models import season_label_for

        ireland = League.objects.create(id=357, name="League of Ireland", order=1, calendar=League.Calendar.CALENDAR)
        self.assertEqual(ireland.season_label(2026), "2026")
        self.assertEqual(League.objects.get(id=39).season_label(2026), "2026/27")
        self.assertEqual(League.objects.get(id=39).calendar, "split")
        self.assertEqual(season_label_for(357, 2026), "2026")
        self.assertEqual(season_label_for(39, 2026), "2026/27")
        self.assertEqual(season_label_for(4242, 2026), "2026/27")
        self.assertEqual(season_label_for(None, 2026), "2026/27")

    def _run(self, **options) -> list[int]:
        from io import StringIO

        from django.core.management import call_command

        seen: list[int] = []
        with patch("football.stages.run_or_raise", side_effect=lambda league, season, **_kw: seen.append(season)):
            call_command("run_football_pipeline", stdout=StringIO(), **options)
        return seen

    def _pairs(self, **options) -> list[tuple[int, int]]:
        from io import StringIO

        from django.core.management import call_command

        seen: list[tuple[int, int]] = []
        with patch(
            "football.stages.run_or_raise", side_effect=lambda league, season, **_kw: seen.append((league, season))
        ):
            call_command("run_football_pipeline", stdout=StringIO(), **options)
        return seen

    def _ireland(self) -> League:
        return League.objects.create(id=357, name="League of Ireland", order=1, calendar=League.Calendar.CALENDAR)

    def test_pipeline_refreshes_each_league_for_its_calendar(self) -> None:
        self._ireland()
        self.now.is_current = True
        self.now.save()
        self.last.is_current_calendar = True
        self.last.save()
        self.assertEqual(self._pairs(), [(39, 2026), (357, 2025)])

    def test_named_seasons_cover_every_league_whatever_its_calendar(self) -> None:
        self._ireland()
        self.last.is_current_calendar = True
        self.last.save()
        self.assertEqual(sorted(self._pairs(seasons=[2024])), [(39, 2024), (357, 2024)])

    def test_status_batch_size_counts_each_league_once(self) -> None:
        from data.pipeline_status import get_pipeline_status

        self._ireland()
        self.assertEqual(get_pipeline_status()["total_pairs"], 2)

    def _header(self) -> str:
        from django.contrib.auth import get_user_model

        self.client.force_login(get_user_model().objects.create_superuser("staff", "s@b.com", "pass"))
        return self.client.get(reverse("data:data")).content.decode()

    def test_season_dropdown_follows_the_selected_league_calendar(self) -> None:
        self._ireland()
        html = self.client.get(reverse("data:data") + "?league=357").content.decode()
        self.assertIn('data-calendar="calendar"', html)
        self.assertRegex(
            html, r'<option value="2026"[^>]*data-split="2026/27"[^>]*data-calendar="2026"[^>]*>2026</option>'
        )
        html = self.client.get(reverse("data:data") + "?league=39").content.decode()
        self.assertRegex(html, r'<option value="2026"[^>]*>2026/27</option>')

    def test_header_names_the_august_may_current_season(self) -> None:
        self.now.is_current = True
        self.now.save()
        self.assertIn("· 2026/27 only", self._header())

    def test_header_names_both_current_seasons_when_a_calendar_league_differs(self) -> None:
        self._ireland()
        self.last.is_current = True
        self.last.save()
        self.now.is_current_calendar = True
        self.now.save()
        self.assertIn("· 2025/26 and 2026 only", self._header())

    def test_header_leaves_out_a_calendar_with_no_leagues(self) -> None:
        from data.models import current_seasons_label

        League.objects.exclude(id=357).delete()
        self._ireland()
        self.last.is_current = True
        self.last.save()
        self.assertEqual(current_seasons_label(), "2026")

    def test_changing_a_league_calendar_clears_cached_labels(self) -> None:
        from data.cache_utils import football_dashboard_cache_version

        before = football_dashboard_cache_version()
        league = League.objects.get(id=39)
        league.calendar = League.Calendar.CALENDAR
        league.save()
        self.assertGreater(football_dashboard_cache_version(), before)

    def test_pipeline_refreshes_only_the_current_season(self) -> None:
        self.last.is_current = True
        self.last.save()
        self.assertEqual(self._run(), [2025])

    def test_pipeline_backfills_named_seasons(self) -> None:
        self.assertEqual(sorted(self._run(seasons=[2024, 2025])), [2024, 2025])

    def test_pipeline_all_seasons(self) -> None:
        self.assertEqual(sorted(self._run(all_seasons=True)), [2024, 2025, 2026])

    def test_pipeline_backfills_one_league_across_all_seasons(self) -> None:
        from io import StringIO

        from django.core.management import call_command

        League.objects.get_or_create(id=357, defaults={"name": "League of Ireland", "order": 1})
        seen: list[tuple[int, int]] = []
        out = StringIO()
        with patch(
            "football.stages.run_or_raise",
            side_effect=lambda league, season, **_kw: seen.append((league, season)),
        ):
            call_command("run_football_pipeline", leagues=[357, 4242], all_seasons=True, stdout=out)
        self.assertEqual(sorted(seen), [(357, 2024), (357, 2025), (357, 2026)])
        self.assertIn("Not in Admin, skipped: league 4242", out.getvalue())

    def test_ingest_failure_is_recorded_as_a_failed_run(self) -> None:
        from io import StringIO

        from django.core.management import call_command

        with (
            patch("football.stages.run_or_raise", side_effect=RuntimeError("API quota exceeded")),
            patch("football.notify.notify"),
            self.assertRaises(CommandError),
        ):
            call_command("run_football_pipeline", stdout=StringIO())
        run = PipelineRun.objects.get()
        self.assertEqual(run.status, PipelineRun.Status.FAILED)
        self.assertEqual(run.season_year, 2026)
        self.assertIn("API quota exceeded", run.error_summary)

    @patch("django.core.management.call_command")
    def test_task_passes_seasons_through(self, mock_cmd: unittest.mock.Mock) -> None:
        from data.tasks import run_football_pipeline_task

        run_football_pipeline_task.call("admin_backfill", [2024])
        mock_cmd.assert_called_once_with("run_football_pipeline", source="admin_backfill", seasons=[2024])

    @override_settings(TASK_WORKER=False)
    @patch("data.pipeline_service.subprocess.Popen")
    def test_subprocess_gets_season_args(self, mock_popen: unittest.mock.Mock) -> None:
        from data.pipeline_service import enqueue_pipeline_refresh

        enqueue_pipeline_refresh(source="test", seasons=[2024, 2025])
        args = mock_popen.call_args.args[0]
        self.assertEqual(args[-4:], ["--season", "2024", "--season", "2025"])

    def test_status_total_pairs_counts_only_the_current_season(self) -> None:
        from data.pipeline_status import get_pipeline_status

        self.assertEqual(get_pipeline_status()["total_pairs"], 1)

    def test_status_total_pairs_reads_the_running_batch_size(self) -> None:
        from data.pipeline_status import get_pipeline_status

        with _pipeline_running(total_pairs=3):
            self.assertEqual(get_pipeline_status()["total_pairs"], 3)

    def test_status_total_pairs_ignores_a_lock_file_left_by_a_dead_run(self) -> None:
        from data.pipeline_status import get_pipeline_status

        _leave_lock_file_behind()
        self.assertEqual(get_pipeline_status()["total_pairs"], 1)

    def test_running_pipeline_publishes_its_batch_size(self) -> None:
        from data.pipeline_status import get_pipeline_status

        seen: list[int | None] = []
        with patch(
            "football.stages.run_or_raise",
            side_effect=lambda league, season, **_kw: seen.append(get_pipeline_status()["total_pairs"]),
        ):
            call_command("run_football_pipeline", all_seasons=True, stdout=StringIO())
        self.assertEqual(seen, [3, 3, 3])
