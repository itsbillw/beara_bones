"""The public "How this works" page: its lineage drawing, its figures, and what it must never show."""

import json
import uuid
from datetime import datetime, timedelta
from html import unescape
from typing import Any

from django.db import connection
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from data import how_it_works
from data.lineage_layout import layout, project_layout
from data.models import League, PipelineRun, Season
from data.pipeline_runner import fail_interrupted_runs, run_with_pipeline_run
from football import comparison
from football.gates import DBT_PROJECT_DIR, SERVING_MARTS, GateFailure
from football.lineage import Lineage, Node
from football.stages import CurrentBuildFailed, GatesFailed, Source, StageResult

from .helpers import _unpublish


def _lineage(*edges: tuple[str, str]) -> Lineage:
    names = sorted({name for edge in edges for name in edge})
    return Lineage({name: Node(name, name, "mart", "sql", False) for name in names}, set(edges))


class LineageLayoutTests(SimpleTestCase):
    def test_a_node_sits_one_row_below_its_furthest_parent(self) -> None:
        placed = {p.node.id: p for p in layout(_lineage(("a", "b"), ("b", "c"), ("a", "d"), ("c", "d"))).nodes}
        self.assertEqual({name: p.layer for name, p in placed.items()}, {"a": 0, "b": 1, "c": 2, "d": 3})
        self.assertLess(placed["a"].y, placed["b"].y)

    def test_a_node_without_parents_sits_just_above_its_first_reader(self) -> None:
        placed = {p.node.id: p.layer for p in layout(_lineage(("a", "b"), ("b", "c"), ("late", "c"))).nodes}
        self.assertEqual(placed["late"], 1)

    def test_real_project_draws_every_node_once_without_overlap(self) -> None:
        drawing = project_layout()
        self.assertTrue(set(SERVING_MARTS) <= {p.node.id for p in drawing.nodes})
        boxes = [(p.x, p.y, p.x + p.width, p.y + p.height) for p in drawing.nodes]
        for i, (left, top, right, bottom) in enumerate(boxes):
            self.assertGreaterEqual(min(left, top), 0)
            self.assertLessEqual(right, drawing.width)
            self.assertLessEqual(bottom, drawing.height)
            for other_left, other_top, other_right, other_bottom in boxes[i + 1 :]:
                apart = right <= other_left or other_right <= left or bottom <= other_top or other_bottom <= top
                self.assertTrue(apart)

    def test_real_project_fits_the_page_without_scrolling(self) -> None:
        self.assertLessEqual(project_layout().width, 1150)

    def test_real_project_draws_the_hand_kept_lists_as_one_box(self) -> None:
        drawing = project_layout()
        lists = [p.node for p in drawing.nodes if p.node.kind == "seed"]
        self.assertEqual([(node.id, node.label) for node in lists], [("lists", "hand-kept lists")])
        readers = {edge.child for edge in drawing.edges if edge.parent == "lists"}
        self.assertLessEqual({"dim_league_season", "dim_season_table", "dim_team", "fct_points_deductions"}, readers)

    def test_an_edge_runs_from_the_parents_bottom_to_the_childs_top(self) -> None:
        drawing = layout(_lineage(("a", "b")))
        placed = {p.node.id: p for p in drawing.nodes}
        parent, child = placed["a"], placed["b"]
        points = drawing.edges[0].points
        self.assertEqual(points[0], (parent.x + parent.width / 2, parent.y + parent.height))
        self.assertEqual(points[-1], (child.x + child.width / 2, child.y))

    def test_no_edge_crosses_a_box_it_does_not_belong_to(self) -> None:
        """Between rows an edge is free; through a row it goes straight down, so its x there must miss every box."""
        drawing = project_layout()
        for edge in drawing.edges:
            for x, y in edge.points[1:-1]:
                for box in drawing.nodes:
                    inside = box.x <= x <= box.x + box.width and box.y <= y <= box.y + box.height
                    self.assertFalse(inside, f"{edge.parent} to {edge.child} runs through {box.node.id}")

    def test_neighbours_are_ordered_to_avoid_crossings(self) -> None:
        """Alphabetical rows would cross these two edges; the ordering puts each child under its parent."""
        placed = {p.node.id: p for p in layout(_lineage(("a", "z"), ("b", "y"))).nodes}
        self.assertEqual(placed["a"].x < placed["b"].x, placed["z"].x < placed["y"].x)


class HowItWorksTests(TestCase):
    now: datetime

    @classmethod
    def setUpTestData(cls) -> None:
        from data.publishing import serving_conninfo
        from football.serving import ensure_serving_schema

        ensure_serving_schema(serving_conninfo())
        cls.addClassCleanup(_unpublish)  # made outside the class's transaction
        cls.now = timezone.now()
        League.objects.update_or_create(id=39, defaults={"name": "Premier League", "order": 1})
        League.objects.update_or_create(
            id=357, defaults={"name": "League of Ireland", "calendar": "calendar", "order": 2}
        )
        for year in (2025, 2026):
            Season.objects.get_or_create(api_year=year)
        Season.objects.filter(api_year=2026).update(is_current=True, is_current_calendar=True)
        Season.objects.exclude(api_year=2026).update(is_current=False, is_current_calendar=False)

    def setUp(self) -> None:
        with connection.cursor() as cursor:  # inside the test's transaction, so other tests' publishes come back
            cursor.execute("DELETE FROM serving.publish_log")

    def _run(self, league: int = 39, season: int = 2026, *, hours_ago: float = 1, **fields: Any) -> PipelineRun:
        finished = self.now - timedelta(hours=hours_ago)
        values: dict[str, Any] = {"status": PipelineRun.Status.SUCCESS, "finished_at": finished, "rows": 380}
        run: PipelineRun = PipelineRun.objects.create(league_id=league, season_year=season, **(values | fields))
        PipelineRun.objects.filter(pk=run.pk).update(started_at=finished - timedelta(seconds=30))
        return run

    def _stage_result(self, *failures: GateFailure) -> StageResult:
        return StageResult(39, 2026, Source.API, rows=0, loaded=False, failures=list(failures), timings={"pull": 1.0})

    def _stage_raises(self, error: Exception) -> None:
        """Record a run whose stage raised, as the commands do."""

        def execute(_run_id: int) -> StageResult:
            raise error

        with self.assertRaises(type(error)):
            run_with_pipeline_run(league_id=39, season_year=2026, source="test", execute=execute)

    def _log_publish(self, run_id: str, *, hours_ago: float = 1, rows: dict[str, int] | None = None) -> None:
        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO serving.publish_log (run_id, finished_at, rows, seconds, dbt_seconds, copy_seconds)"
                " VALUES (%s, %s, %s, 61, 52, 9)",
                [
                    run_id,
                    self.now - timedelta(hours=hours_ago),
                    json.dumps(rows or {"dim_team": 20, "fct_matches": 380}),
                ],
            )

    def _page(self) -> str:
        response = self.client.get(reverse("data:how_it_works"))
        self.assertEqual(response.status_code, 200)
        return str(response.content.decode())

    # --- the latest runs ---------------------------------------------------------

    def test_shows_only_the_latest_finished_run_of_each_league_season(self) -> None:
        self._run(hours_ago=30, rows=100)
        self._run(hours_ago=2, rows=200, timings={"dbt": 3.0, "pull": 1.25})
        self._run(357, 2026, hours_ago=3, rows=300)
        self._run(hours_ago=0, status=PipelineRun.Status.RUNNING, finished_at=None, rows=None)
        runs = how_it_works.latest_runs()
        self.assertEqual(
            [(r["league"], r["season"], r["rows"]) for r in runs],
            [("Premier League", "2026/27", 200), ("League of Ireland", "2026", 300)],
        )
        self.assertEqual(runs[0]["timings"], "pull 1.2s · test 3.0s")  # named as the steps are
        self.assertEqual({r["outcome"] for r in runs}, {"passed"})

    def test_a_blocked_run_names_the_gate_and_check(self) -> None:
        self._stage_raises(GatesFailed(self._stage_result(GateFailure("soda", "fixture_id must be unique", "x"))))
        run = how_it_works.latest_runs()[0]
        self.assertEqual((run["outcome"], run["blocked_by"]), ("blocked", ["soda: fixture_id must be unique"]))
        self.assertEqual(how_it_works.gate_record()["blocked"], [("soda", 1)])

    def _refused(self, check: str, *more: str, rows: int = 12) -> None:
        """Record a download that the comparison with our copy refused, as the commands do."""
        failures = [GateFailure(comparison.TOOL, name, f"SECRET-REASON for {name}") for name in (check, *more)]
        result = StageResult(39, 2026, Source.API, rows, False, failures, {"pull": 1.0}, pull_id="SECRET-PULL")
        self._stage_raises(GatesFailed(result))

    def test_a_refused_download_is_blocked_and_names_the_check_without_a_tool(self) -> None:
        self._refused(comparison.FEWER_GAMES)
        run = how_it_works.latest_runs()[0]
        self.assertEqual((run["outcome"], run["blocked_by"]), ("blocked", ["Fewer games than before"]))
        body = self._page()
        self.assertIn('how-badge--blocked">', body)
        self.assertIn("<li>Fewer games than before</li>", body)
        self.assertIn("1 blocked by the comparison with our copy.", body)
        self.assertIn('<td class="how-num">12</td>', body)  # the games that came
        self.assertNotIn("SECRET", body)  # neither the reason nor any error text (ADR-0016)
        self.assertNotIn("comparison:", body)

    def test_every_refusal_of_the_comparison_shows_by_its_name(self) -> None:
        for check in (
            comparison.FEWER_GAMES,
            comparison.RESULTS_MISSING,
            comparison.RESULTS_GONE,
            comparison.EMPTY,
            comparison.UNREADABLE,
            comparison.UNDER_ACCEPTED,
        ):
            with self.subTest(check=check):
                self._refused(check)
                self.assertIn(f"<li>{check}</li>", unescape(self._page()))

    def test_an_empty_download_that_was_refused_shows_that_no_games_came(self) -> None:
        self._refused(comparison.EMPTY, rows=0)
        self.assertEqual(how_it_works.latest_runs()[0]["rows"], 0)
        self.assertIn('<td class="how-num">0</td>', self._page())

    def test_a_refusal_with_our_copy_not_put_back_counts_once_and_names_the_refusal(self) -> None:
        self._refused(comparison.FEWER_GAMES, comparison.NOT_PUT_BACK)
        self.assertEqual(how_it_works.latest_runs()[0]["blocked_by"], ["Fewer games than before"])
        body = unescape(self._page())
        self.assertIn("Last 30 days: 1 run, 0 passed, 1 blocked by the comparison with our copy.", body)
        self.assertNotIn(comparison.NOT_PUT_BACK, body)

    def test_the_thirty_day_line_names_each_blocker(self) -> None:
        self._refused(comparison.FEWER_GAMES)
        self._stage_raises(GatesFailed(self._stage_result(GateFailure("soda", "b", "x"))))
        self._stage_raises(GatesFailed(self._stage_result(GateFailure("dbt", "a", "x"))))
        self.assertIn(
            "0 passed, 1 blocked by the comparison with our copy, 1 blocked by dbt, 1 blocked by soda.", self._page()
        )

    def test_a_build_that_fails_after_the_gates_passed_is_not_blocked(self) -> None:
        """The pull passed; it was making it current that failed."""
        self._stage_raises(CurrentBuildFailed("p1", [GateFailure("dbt", "unique_fixtures_current", "x")]))
        run = how_it_works.latest_runs()[0]
        self.assertEqual((run["outcome"], run["blocked_by"]), ("failed", []))
        self.assertEqual(how_it_works.gate_record()["failed"], 1)

    def test_an_interrupted_run_is_failed_in_the_table_and_the_record(self) -> None:
        """A killed run never got a finish time."""
        PipelineRun.objects.create(league_id=39, season_year=2026, status=PipelineRun.Status.RUNNING)
        fail_interrupted_runs()
        run = how_it_works.latest_runs()[0]
        self.assertEqual((run["outcome"], run["finished_at"]), ("failed", None))
        self.assertEqual(how_it_works.gate_record()["failed"], 1)
        self._page()

    def test_a_failure_outside_the_gates_is_failed_not_blocked(self) -> None:
        self._run(status=PipelineRun.Status.FAILED, error_summary="API down")
        run = how_it_works.latest_runs()[0]
        self.assertEqual((run["outcome"], run["blocked_by"]), ("failed", []))

    def test_a_pull_with_no_fixtures_is_empty_not_passed(self) -> None:
        """The API returned nothing (a season not out yet), so the gates had nothing to check."""
        self._run(rows=0)
        self.assertEqual(how_it_works.latest_runs()[0]["outcome"], "empty")

    def test_a_success_from_before_row_counts_were_kept_is_only_finished(self) -> None:
        """It may have had no fixtures, so it can't claim the gates passed it."""
        self._run(rows=None)
        self.assertEqual(how_it_works.latest_runs()[0]["outcome"], "finished")
        self.assertEqual(how_it_works.gate_record()["finished"], 1)
        body = self._page()
        self.assertIn('how-badge--empty">Finished</span>', body)
        self.assertNotIn("Failed", body)

    def test_fixtures_a_refused_load_never_counted_show_as_unknown(self) -> None:
        self._stage_raises(GatesFailed(self._stage_result(GateFailure("dlt", "schema contract", "x"))))
        self.assertIsNone(how_it_works.latest_runs()[0]["rows"])

    def test_other_seasons_are_folded_away_and_do_not_set_the_typical_times(self) -> None:
        self._run(39, 2026, timings={"pull": 2.0})
        for season in (2023, 2024, 2025):
            self._run(39, season, timings={"pull": 0.1})  # rebuilt from storage: no API call
        response = self.client.get(reverse("data:how_it_works"))
        self.assertEqual([run["season"] for run in response.context["runs"]], ["2026/27"])
        self.assertEqual(len(response.context["older_runs"]), 3)
        self.assertContains(response, "3 other seasons")
        self.assertEqual(response.context["steps"][0]["seconds"], 2.0)

    def test_error_text_never_reaches_the_public_page(self) -> None:
        """ADR-0016: only the gate and check names are public."""
        self._run(
            status=PipelineRun.Status.FAILED,
            error_summary="SECRET-SUMMARY /home/bill/.env",
            pull_id="SECRET-PULL",
            source="SECRET-SOURCE",
            timings={"dbt": 1.0},
            failures=[{"tool": "dbt", "check": "unique_fct_matches", "detail": "SECRET-DETAIL"}],
        )
        body = self._page()
        self.assertIn("unique_fct_matches", body)
        self.assertNotIn("SECRET", body)

    # --- the gate record ---------------------------------------------------------

    def test_gate_record_counts_the_last_thirty_days_by_outcome(self) -> None:
        failed = PipelineRun.Status.FAILED
        self._run()
        self._run()
        self._run(status=failed, timings={"dbt": 1.0}, failures=[{"tool": "dbt", "check": "a", "detail": ""}])
        self._run(
            status=failed,
            timings={"dbt": 1.0},
            failures=[{"tool": "soda", "check": "b", "detail": ""}, {"tool": "soda", "check": "c", "detail": ""}],
        )
        self._run(status=failed)
        self._run(rows=0)
        self._run(hours_ago=24 * 31)
        self.assertEqual(
            how_it_works.gate_record(),
            {"total": 6, "passed": 2, "blocked": [("dbt", 1), ("soda", 1)], "failed": 1, "empty": 1, "finished": 0},
        )

    # --- freshness and publishes -------------------------------------------------

    def test_the_freshness_limit_is_the_one_dbt_warns_at(self) -> None:
        import yaml

        for path in DBT_PROJECT_DIR.glob("models/**/*.yml"):
            for source in yaml.safe_load(path.read_text()).get("sources", []):
                for table in source["tables"]:
                    limit = ((table.get("config") or {}).get("freshness") or table.get("freshness") or {}).get(
                        "warn_after"
                    )
                    if limit:
                        self.assertEqual(limit["period"], "hour")
                        self.assertEqual(timedelta(hours=limit["count"]), how_it_works.STALE_AFTER)
                        return
        self.fail("no source freshness found in the dbt project")

    def test_data_is_fresh_until_the_limit_then_stale(self) -> None:
        self.assertIsNone(how_it_works.freshness(how_it_works.publishes()))
        self._log_publish("old", hours_ago=37)
        stale = how_it_works.freshness(how_it_works.publishes())
        assert stale is not None
        self.assertFalse(stale["fresh"])
        self._log_publish("new", hours_ago=35)
        fresh = how_it_works.freshness(how_it_works.publishes())
        assert fresh is not None
        self.assertTrue(fresh["fresh"])

    def test_publishes_are_newest_first_with_rows_and_the_batch_they_came_from(self) -> None:
        batch = uuid.uuid4()
        self._run(batch_id=batch)
        self._run(357, 2026, batch_id=batch)
        self._log_publish("cli-publish", hours_ago=5)  # published by hand: no batch
        self._log_publish(str(batch), hours_ago=1)
        latest, by_hand = how_it_works.publishes()
        self.assertEqual((latest["rows"], latest["tables"], latest["league_seasons"]), (400, 2, 2))
        self.assertEqual((latest["seconds"], latest["dbt_seconds"], latest["copy_seconds"]), (61, 52, 9))
        self.assertEqual(by_hand["league_seasons"], 0)

    def test_a_publish_log_from_before_the_timing_split(self) -> None:
        """An old dump's log has no dbt_seconds or copy_seconds; the next publish adds them."""
        with connection.cursor() as cursor:  # rolled back with the test
            cursor.execute("ALTER TABLE serving.publish_log DROP COLUMN dbt_seconds, DROP COLUMN copy_seconds")
            cursor.execute("INSERT INTO serving.publish_log (run_id, rows, seconds) VALUES ('old', '{}', 61)")
        publish = how_it_works.publishes()[0]
        self.assertEqual((publish["seconds"], publish["dbt_seconds"], publish["copy_seconds"]), (61, None, None))
        self._page()

    def test_links_to_the_dbt_docs(self) -> None:
        self.assertIn('href="https://itsbillw.github.io/beara_bones/"', self._page())

    def test_only_the_last_ten_publishes(self) -> None:
        for hour in range(12):
            self._log_publish(f"p{hour}", hours_ago=hour)
        self.assertEqual(len(how_it_works.publishes()), 10)

    # --- the page ----------------------------------------------------------------

    def test_the_compare_step_stands_between_keep_and_load(self) -> None:
        body = self._page()
        names = [name for name in ("Keep", "Compare", "Load") if f'<h3 class="how-step-name">{name}</h3>' in body]
        self.assertEqual(names, ["Keep", "Compare", "Load"])
        keep, compare, load = (body.index(f'<h3 class="how-step-name">{name}</h3>') for name in names)
        self.assertTrue(keep < compare < load)
        step = body[compare:load]
        self.assertIn('<p class="how-step-tool">Python</p>', step)  # no time of its own
        self.assertIn(
            "The pull is compared with the copy in use. One that has clearly lost games or results stops here.", step
        )
        self.assertIn("docs/adr/0033-a-shrunken-download-is-refused.md", step)

    def test_every_step_links_to_a_decision_record_that_exists(self) -> None:
        records = {path.name for path in (DBT_PROJECT_DIR.parent / "docs" / "adr").glob("*.md")}
        for step in how_it_works.STEPS:
            self.assertIn(step.adr, records)

    def test_the_page_is_public_and_shows_every_section(self) -> None:
        self._run(timings={"pull": 1.0, "dbt": 2.0})
        self._log_publish("p")
        body = self._page()
        for text in ("How this works", "Premier League", "2026/27", "Last 30 days"):
            self.assertIn(text, body)
        for mart in SERVING_MARTS:
            self.assertIn(mart, body)

    def test_the_page_works_before_any_run_or_publish(self) -> None:
        self.assertIn("No runs yet", self._page())

    def test_the_page_works_before_the_serving_schema_exists(self) -> None:
        with connection.cursor() as cursor:
            cursor.execute("DROP SCHEMA serving CASCADE")  # rolled back with the test
        self.assertIn("Nothing published yet", self._page())

    def test_the_football_and_about_pages_link_to_it(self) -> None:
        url = reverse("data:how_it_works")
        self.assertEqual(url, "/data/how-it-works")
        for name in ("data:data", "home:about"):
            self.assertContains(self.client.get(reverse(name)), f'href="{url}"')
        self.assertContains(self.client.get("/sitemap.xml"), f"<loc>http://testserver{url}</loc>")
