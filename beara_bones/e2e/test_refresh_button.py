"""Browser tests of the "Refresh pipeline" button and the panel "Pipeline activity".

Starting the pipeline is replaced by a function that writes the runs it would leave behind.

E2E=1 uv run pytest beara_bones/e2e/test_refresh_button.py
"""

import unittest
import uuid
from collections.abc import Callable
from typing import Any
from unittest import mock

from django.test import override_settings, tag
from django.utils import timezone
from playwright.sync_api import Locator, expect

from football.locking import PipelineLock

from .test_accessibility import AxeTestCase
from .test_smoke import E2E_ENABLED

REASON = "The new download has 12 games, and ours has 380. 158 games with a result are missing."
NO_COPY = "The Pi's football data file has no copy of this league, and no stored copy could be loaded into it."
LEAGUES = {39: "Premier League", 40: "Championship", 78: "Bundesliga"}
UPDATED = "Pipeline refresh complete. Dashboard updated."


def write_run(batch: uuid.UUID, league: int = 39, *, refused: bool = False, status: str = "") -> None:
    from data.models import PipelineRun

    fields: dict[str, Any] = {"status": status or ("FAILED" if refused else "SUCCESS")}
    if refused:
        fields["failures"] = [{"tool": "comparison", "check": "Fewer games than before", "detail": REASON}]
        fields["error_summary"] = f"comparison: Fewer games than before: {REASON}"
    run = PipelineRun.objects.create(batch_id=batch, league_id=league, season_year=2026, source="api_refresh", **fields)
    if fields["status"] != "RUNNING":
        run.finished_at = timezone.now()
        run.save(update_fields=["finished_at"])


@tag("e2e")
@unittest.skipUnless(E2E_ENABLED, "browser tests: set E2E=1 (see make test-e2e)")
@override_settings(UPTIME_KUMA_URL="", TASK_WORKER=False)
class RefreshButtonTests(AxeTestCase):
    def setUp(self) -> None:
        from data.models import League, Season

        super().setUp()
        self._seed_season()
        for order, (league, name) in enumerate(LEAGUES.items()):
            League.objects.update_or_create(id=league, defaults={"name": name, "order": order})
        Season.objects.get_or_create(api_year=2026, defaults={"display": "2026/27", "order": 2})
        user = self.sign_in()
        user.is_staff = user.is_superuser = True
        user.save()

    @property
    def button(self) -> Locator:
        return self.page.get_by_role("button", name="Refresh pipeline")

    @property
    def chip(self) -> Locator:
        return self.page.locator("#pipeline-status-chip")

    def toast(self, text: str) -> Locator:
        return self.page.locator(".toast", has_text=text)

    def open(self) -> None:
        """The football page, once its script has seen how things stand."""
        with self.page.expect_response(lambda r: r.url.endswith("/data/pipeline/status")):
            self.page.goto(self.url("/data?league=39&season=2025"))
        expect(self.page.locator("#fd.is-ready")).to_be_attached()

    def refresh_does(self, start: Callable[[], None]) -> None:
        def enqueue(**_kwargs) -> dict[str, str]:
            start()
            return {"status": "started", "message": "Refresh started"}

        patcher = mock.patch("data.views.enqueue_pipeline_refresh", enqueue)
        patcher.start()
        self.addCleanup(patcher.stop)

    def pipeline_lock(self) -> PipelineLock:
        """A lock to hold as a run would; let go at the end of the test, whatever happened."""
        lock = PipelineLock()
        self.addCleanup(lock.release)
        return lock

    def finished_run(self, *refused: int, fine: tuple[int, ...] = (40,)) -> None:
        batch = uuid.uuid4()
        for league in refused:
            write_run(batch, league, refused=True)
        for league in fine:
            write_run(batch, league)

    def open_panel(self) -> Locator:
        toggle = self.page.get_by_role("button", name="Pipeline activity")
        toggle.click()
        return self.page.locator("#pipeline-activity-body")

    def test_a_refused_league_is_named_with_the_reason(self) -> None:
        self.refresh_does(lambda: self.finished_run(39))
        self.open()
        with self.page.expect_response(lambda r: "/data/api/season?" in r.url):  # the tables load again
            self.button.click()
        notice = self.toast("wasn't updated")
        expect(notice).to_contain_text(f"Premier League 2026/27 wasn't updated. {REASON}")
        expect(self.chip).to_have_text("1 league not updated")
        expect(self.button).to_be_enabled()
        first = self.open_panel().locator(".pipeline-activity-recent li").first
        expect(first).to_contain_text("Not updated")
        expect(first).to_contain_text("Premier League 2026/27")
        expect(first).to_contain_text(REASON)
        expect(self.toast(UPDATED)).to_have_count(0)
        # The notice stays until it is closed.
        self.page.wait_for_timeout(5500)
        expect(notice).to_be_visible()
        notice.get_by_role("button", name="Close").press("Enter")
        expect(notice).to_have_count(0)
        self.assertNoBrowserErrors()

    def test_several_refused_leagues_are_counted(self) -> None:
        self.refresh_does(lambda: self.finished_run(39, 40, 78, fine=()))
        self.open()
        self.button.click()
        expect(self.toast("weren't updated")).to_contain_text("3 leagues weren't updated. Pipeline activity says why.")
        expect(self.chip).to_have_text("3 leagues not updated")

    def test_a_run_still_going_at_the_first_look(self) -> None:
        lock = self.pipeline_lock()
        batch = uuid.uuid4()

        def start() -> None:
            lock.acquire()
            lock.update_info(total_pairs=2, batch_id=str(batch))
            write_run(batch, 39, status="RUNNING")

        self.refresh_does(start)
        self.open()
        self.button.click()
        expect(self.chip).to_contain_text("Running 0/2")
        expect(self.button).to_be_disabled()
        from data.models import PipelineRun

        PipelineRun.objects.filter(batch_id=batch).delete()
        write_run(batch, 39, refused=True)
        write_run(batch, 40)
        lock.release()
        expect(self.chip).to_have_text("1 league not updated")
        expect(self.toast("wasn't updated")).to_be_visible()
        expect(self.button).to_be_enabled()

    def test_a_refresh_without_trouble(self) -> None:
        self.refresh_does(lambda: self.finished_run(fine=(39, 40)))
        self.open()
        with self.page.expect_response(lambda r: "/data/api/season?" in r.url):
            self.button.click()
        expect(self.toast(UPDATED)).to_be_visible()
        expect(self.chip).to_have_text("Updated just now")
        self.assertNoBrowserErrors()

    def test_a_refresh_that_never_starts_shows_no_earlier_result(self) -> None:
        self.refresh_does(lambda: None)
        self.page.clock.install()
        self.open()
        # A run that came and went while the page was open, such as the nightly one.
        self.finished_run(39)
        self.button.click()
        expect(self.chip).to_have_text("Starting…")
        failed = self.toast("The refresh hasn't started")
        for _ in range(20):
            if failed.count():
                break
            self.page.clock.run_for(2600)
            self.page.wait_for_timeout(150)
        expect(failed).to_be_visible()
        expect(self.chip).to_have_text("")
        expect(self.toast("wasn't updated")).to_have_count(0)
        expect(self.button).to_be_enabled()

    def test_a_refresh_whose_request_fails_shows_no_earlier_result(self) -> None:
        self.finished_run(39)
        self.page.route("**/data/refresh", lambda route: route.abort())
        self.open()
        expect(self.chip).to_have_text("")
        with self.page.expect_response(lambda r: r.url.endswith("/data/pipeline/status")):
            self.button.click()
        expect(self.toast("Request failed.")).to_be_visible()
        expect(self.button).to_be_enabled()
        expect(self.chip).to_have_text("")
        expect(self.toast("wasn't updated")).to_have_count(0)

    def test_a_league_name_shows_as_its_letters(self) -> None:
        from data.models import League

        name = "<b>x</b> & y"
        League.objects.filter(id=39).update(name=name)
        lock = self.pipeline_lock()
        batch = uuid.uuid4()

        def start() -> None:
            lock.acquire()
            lock.update_info(total_pairs=1, batch_id=str(batch))
            write_run(batch, 39, status="RUNNING")

        self.refresh_does(start)
        self.open()
        self.button.click()
        expect(self.chip).to_contain_text(f"{name} 2026/27")
        expect(self.chip.locator("b")).to_have_count(0)
        from data.models import PipelineRun

        PipelineRun.objects.filter(batch_id=batch).delete()
        write_run(batch, 39, refused=True)
        lock.release()
        expect(self.toast("wasn't updated")).to_contain_text(f"{name} 2026/27 wasn't updated.")
        expect(self.chip).to_have_text("1 league not updated")
        panel = self.open_panel()
        expect(panel).to_contain_text(f"{name} 2026/27")
        expect(self.page.locator("#pipeline-activity-panel b, .toast b")).to_have_count(0)

    def test_the_panel_can_be_used_from_the_keyboard(self) -> None:
        lock = self.pipeline_lock()
        batch = uuid.uuid4()

        def start() -> None:
            lock.acquire()
            lock.update_info(total_pairs=1, batch_id=str(batch))

        self.refresh_does(start)
        self.open()
        self.button.press("Enter")
        expect(self.chip).to_contain_text("Running")
        toggle = self.page.get_by_role("button", name="Pipeline activity")
        toggle.focus()
        toggle.press("Enter")
        # The panel is drawn again with each look; focus stays on its button.
        write_run(batch, 39, refused=True)
        lock.release()
        expect(self.page.locator("#pipeline-activity-body")).to_contain_text(REASON)
        expect(toggle).to_be_focused()
        expect(toggle).to_have_attribute("aria-expanded", "true")

    def test_no_accessibility_faults_after_a_refusal(self) -> None:
        def start() -> None:
            batch = uuid.uuid4()
            write_run(batch, 39, refused=True)
            write_run(batch, 40)
            write_run(batch, 78, status="FAILED")

        self.refresh_does(start)
        for width in (1280, 390):
            self.page.set_viewport_size({"width": width, "height": 900})
            self.open()
            self.button.click()
            expect(self.chip).to_have_text("1 league not updated")
            expect(self.page.locator(".pipeline-activity-recent")).to_contain_text(REASON)
            self.open_panel()
            expect(self.toast("wasn't updated")).to_be_visible()
            self.page.wait_for_load_state("networkidle")
            self.check(f"after a refusal at {width}")
