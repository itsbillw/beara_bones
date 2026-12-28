"""Tests of the data app: fixture diff."""

from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase

from data.models import League, PipelineRun, Season

from .helpers import _page, _publish, _row, _stage_result


class FixtureDiffTests(TestCase):
    """data.fixture_diff.diff_against_db compares a pull's rows with serving.fct_matches."""

    @classmethod
    def setUpTestData(cls) -> None:
        _publish(
            cls,
            {(39, 2025): _page(39, 2025, [_row(1), _row(2)]), (40, 2025): _page(40, 2025, [_row(9, league_id=40)])},
            run_id="fixture-diff-tests",
        )
        League.objects.get_or_create(id=39, defaults={"name": "Premier League", "order": 0})
        Season.objects.get_or_create(api_year=2025, defaults={"display": "2025/26", "order": 0})

    def _diff(self, rows: list) -> str:
        from data.fixture_diff import diff_against_db

        return str(diff_against_db(rows, 39, 2025))

    def test_identical_rows_change_nothing(self) -> None:
        self.assertEqual(self._diff([_row(1), _row(2)]), "db=2 new=2 added=0 removed=0 changed=0")

    def test_score_change_is_changed(self) -> None:
        self.assertEqual(self._diff([_row(1), _row(2, goals_home=2)]), "db=2 new=2 added=0 removed=0 changed=1")

    def test_any_column_change_is_changed(self) -> None:
        self.assertEqual(self._diff([_row(1, referee="Someone"), _row(2)]), "db=2 new=2 added=0 removed=0 changed=1")

    def test_extra_row_is_added(self) -> None:
        self.assertEqual(self._diff([_row(1), _row(2), _row(3)]), "db=2 new=3 added=1 removed=0 changed=0")

    def test_missing_row_is_removed(self) -> None:
        self.assertEqual(self._diff([_row(1)]), "db=2 new=1 added=0 removed=1 changed=0")

    def test_other_leagues_rows_are_ignored(self) -> None:
        from data.fixture_diff import diff_against_db

        self.assertEqual(self._diff([_row(1), _row(2)]), "db=2 new=2 added=0 removed=0 changed=0")
        self.assertEqual(
            str(diff_against_db([_row(9, league_id=40)], 40, 2025)), "db=1 new=1 added=0 removed=0 changed=0"
        )

    def _command(self, name: str, rows: list) -> str:
        out = StringIO()
        with (
            patch("football.stages.run_league_season", return_value=_stage_result(rows_under_test=rows)) as check,
            patch("data.management.commands.rebuild_football_from_storage._has_passed_pull", return_value=True),
            patch("football.notify.notify") as notify,
        ):
            call_command(name, check_only=True, stdout=out)
        self.assertIs(check.call_args.kwargs["check_only"], True)
        notify.assert_not_called()
        self.assertFalse(PipelineRun.objects.exists())
        return out.getvalue()

    def test_pipeline_check_only_prints_the_diff_against_the_site(self) -> None:
        text = self._command("run_football_pipeline", [_row(1), _row(2, goals_home=3), _row(3)])
        self.assertIn("league=39 season=2025: ok db=2 new=3 added=1 removed=0 changed=1", text)

    def test_rebuild_check_only_prints_the_diff_against_the_site(self) -> None:
        text = self._command("rebuild_football_from_storage", [_row(1)])
        self.assertIn("league=39 season=2025: ok db=2 new=1 added=0 removed=1 changed=0", text)
