"""Browser tests of the "Refresh pipeline" button and the panel "Pipeline activity".

Starting the pipeline is replaced by a function that writes the runs it would leave behind.

E2E=1 uv run pytest beara_bones/e2e/test_refresh_button.py
"""

import itertools
import unittest
import uuid
from collections.abc import Callable
from typing import Any
from unittest import mock

from django.db import connection
from django.test import override_settings, tag
from django.utils import timezone
from playwright.sync_api import Locator, Route, expect

from football.locking import PipelineLock

from .test_accessibility import AxeTestCase
from .test_smoke import E2E_ENABLED

REASON = "The new download has 12 games, and ours has 380. 158 games with a result are missing."
NO_COPY = "The Pi's football data file has no copy of this league, and no stored copy could be loaded into it."
LEAGUES = {39: "Premier League", 40: "Championship", 78: "Bundesliga"}
UPDATED = "Pipeline refresh complete. Dashboard updated."
NOT_ON_SITE = (
    "The new data couldn't be put on the site, which still shows the data from before. "
    "Press Refresh again. If it fails again, ask Claude."
)


# The button's text against what is behind it, as a visitor sees it: the colours as the browser works them out,
# and the whole button faded into the page when it is switched off.
CONTRAST = """(button) => {
  const canvas = document.createElement("canvas").getContext("2d", { willReadFrequently: true });
  const paint = (...colours) => {
    for (const [colour, alpha] of colours) {
      canvas.globalAlpha = alpha;
      canvas.fillStyle = colour;
      canvas.fillRect(0, 0, 1, 1);
    }
    return [...canvas.getImageData(0, 0, 1, 1).data].slice(0, 3);
  };
  const light = (rgb) => rgb
    .map((v) => v / 255)
    .map((v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4))
    .reduce((sum, v, i) => sum + v * [0.2126, 0.7152, 0.0722][i], 0);
  const style = getComputedStyle(button);
  const page = getComputedStyle(document.body).backgroundColor;
  const seen = Number(style.opacity);
  const under = () => paint(["white", 1], [page, 1], [style.backgroundColor, seen]);
  const behind = light(under());
  under();
  const text = light(paint([style.color, seen]));
  return (Math.max(text, behind) + 0.05) / (Math.min(text, behind) + 0.05);
}"""


def publish(batch: uuid.UUID) -> None:
    """What a good publish of this batch leaves in the log."""
    with connection.cursor() as cursor:
        cursor.execute("INSERT INTO serving.publish_log (run_id, rows, seconds) VALUES (%s, '{}', 1)", [str(batch)])


def write_run(
    batch: uuid.UUID,
    league: int = 39,
    *,
    refused: bool = False,
    status: str = "",
    rows: int | None = 380,
    season: int = 2026,
    put_back: bool = True,
) -> None:
    from data.models import PipelineRun

    fields: dict[str, Any] = {"status": status or ("FAILED" if refused else "SUCCESS")}
    if fields["status"] == "SUCCESS":
        fields["rows"] = rows
    if refused:
        fields["failures"] = [{"tool": "comparison", "check": "Fewer games than before", "detail": REASON}]
        fields["error_summary"] = f"comparison: Fewer games than before: {REASON}"
    if not put_back:
        fields["failures"].append({"tool": "comparison", "check": "Our copy couldn't be put back", "detail": NO_COPY})
    run = PipelineRun.objects.create(
        batch_id=batch, league_id=league, season_year=season, source="api_refresh", **fields
    )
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

    @staticmethod
    def start_holding(lock: PipelineLock) -> Callable[[], None]:
        def start() -> None:
            lock.acquire()

        return start

    def finished_run(
        self,
        *refused: int,
        fine: tuple[int, ...] = (40,),
        failed: tuple[int, ...] = (),
        published: bool = True,
        rows: int = 380,
    ) -> None:
        batch = uuid.uuid4()
        for league in refused:
            write_run(batch, league, refused=True)
        for league in failed:
            write_run(batch, league, status="FAILED")
        for league in fine:
            write_run(batch, league, rows=rows)
        if published and fine and rows:
            publish(batch)

    def notice_after_refresh(self, label: str, notice: str, **runs: Any) -> Locator:
        """Press the button, with these runs behind it; check the whole label and notice."""
        refused = runs.pop("refused", ())
        self.refresh_does(lambda: self.finished_run(*refused, **runs))
        self.open()
        self.button.click()
        expect(self.chip).to_have_text(label)
        toast = self.page.locator(".toast", has_text=notice[:20])
        expect(toast.locator(".toast-body")).to_have_text(notice)
        expect(self.button).to_be_enabled()
        return toast

    def assert_stays(self, toast: Locator) -> None:
        self.page.wait_for_timeout(5500)
        expect(toast).to_be_visible()

    def reloads(self) -> list[str]:
        """The season's tables asked for again, as they are fetched from now on."""
        found: list[str] = []
        self.page.on("request", lambda r: "/data/api/season?" in r.url and found.append(r.url))
        return found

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
        publish(batch)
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

    # Measured here because axe can't judge this button: it calls it overlapped, and passes it.
    def assert_label_reads(self, state: str) -> None:
        # The colours fade from one state to the next.
        self.page.wait_for_function("() => !document.getAnimations().some(a => a instanceof CSSTransition)")
        ratio = self.page.locator("#refresh-btn").evaluate(CONTRAST)
        self.assertGreaterEqual(ratio, 4.5, f"{state}: {ratio:.2f} to 1")

    def test_the_label_reads_in_every_state_of_the_button(self) -> None:
        self.open()
        for theme in ("light", "dark"):
            self.page.evaluate("theme => { document.documentElement.dataset.theme = theme; }", theme)
            with self.subTest(theme=theme, state="at rest"):
                self.assert_label_reads("at rest")
            self.button.hover()
            with self.subTest(theme=theme, state="pointer on it"):
                self.assert_label_reads("pointer on it")
            self.page.mouse.down()
            with self.subTest(theme=theme, state="pressed"):
                self.assert_label_reads("pressed")
            self.page.mouse.move(0, 0)  # let go elsewhere, so that no refresh starts
            self.page.mouse.up()
            self.page.evaluate("() => document.activeElement.blur()")
            # By keyboard: focus from the script alone doesn't show as a keyboard's does.
            self.button.focus()
            self.page.keyboard.press("Shift+Tab")
            self.page.keyboard.press("Tab")
            expect(self.button).to_be_focused()
            with self.subTest(theme=theme, state="keyboard focus"):
                self.assert_label_reads("keyboard focus")
            self.page.evaluate("() => document.activeElement.blur()")
            # Switched off, with the pointer still where it was pressed.
            self.button.hover()
            self.button.evaluate("button => { button.disabled = true; }")
            with self.subTest(theme=theme, state="switched off"):
                self.assert_label_reads("switched off")
            self.button.evaluate("button => { button.disabled = false; }")
            self.page.mouse.move(0, 0)

    def test_no_accessibility_faults_after_a_refusal(self) -> None:
        def start() -> None:
            batch = uuid.uuid4()
            write_run(batch, 39, refused=True)
            write_run(batch, 40)
            publish(batch)
            write_run(batch, 78, status="FAILED")

        self.refresh_does(start)
        for width in (1280, 390):
            self.page.set_viewport_size({"width": width, "height": 900})
            self.open()
            self.button.click()
            expect(self.chip).to_have_text("2 leagues not updated")
            expect(self.page.locator(".pipeline-activity-recent")).to_contain_text(REASON)
            self.open_panel()
            expect(self.toast("wasn't updated")).to_be_visible()
            self.page.wait_for_load_state("networkidle")
            self.check(f"after a refusal at {width}")

    # --- Whether the notice may say that the site still shows our copy ------------

    def refused_notice(self, *, season: int = 2025, put_back: bool = True, failed: bool = False) -> Locator:
        """One league of `season` refused; the seeded site holds 2025 and not 2026."""

        def start() -> None:
            batch = uuid.uuid4()
            write_run(batch, 39, refused=True, season=season, put_back=put_back)
            if failed:
                write_run(batch, 40, status="FAILED")

        self.refresh_does(start)
        self.open()
        self.button.click()
        return self.toast("wasn't updated").locator(".toast-body")

    def test_the_notice_says_that_the_site_still_shows_our_copy(self) -> None:
        notice = self.refused_notice(failed=True)
        expect(notice).to_have_text(
            f"Premier League 2025/26 wasn't updated. {REASON} The site still shows ours. "
            "1 other league failed for another reason."
        )
        self.page.set_viewport_size({"width": 375, "height": 700})
        box = self.toast("wasn't updated").bounding_box()
        assert box is not None
        self.assertGreaterEqual(box["x"], 0)
        self.assertLessEqual(box["x"] + box["width"], 375)

    def test_the_notice_says_nothing_of_a_copy_that_could_not_be_put_back(self) -> None:
        expect(self.refused_notice(put_back=False)).to_have_text(f"Premier League 2025/26 wasn't updated. {REASON}")

    def test_the_notice_says_nothing_of_a_copy_when_the_site_has_none(self) -> None:
        expect(self.refused_notice(season=2026)).to_have_text(f"Premier League 2026/27 wasn't updated. {REASON}")

    # --- Refused and failed together, a failed publish, nothing new -------------

    def test_refused_and_failed_for_another_reason(self) -> None:
        toast = self.notice_after_refresh(
            "2 leagues not updated",
            f"Premier League 2026/27 wasn't updated. {REASON} 1 other league failed for another reason.",
            refused=(39,),
            failed=(40,),
            fine=(78,),
        )
        self.assert_stays(toast)

    def test_several_refused_and_several_failed(self) -> None:
        from data.models import League

        League.objects.get_or_create(id=61, defaults={"name": "Ligue 1", "order": 3})
        self.notice_after_refresh(
            "4 leagues not updated",
            "2 leagues weren't updated. Pipeline activity says why. 2 other leagues failed for another reason.",
            refused=(39, 40),
            failed=(78, 61),
            fine=(),
        )

    def test_the_publish_failed(self) -> None:
        self.page.clock.install()
        self.refresh_does(lambda: self.finished_run(fine=(39, 40), published=False))
        self.open()
        reloads = self.reloads()
        before = self.page.locator("#pipeline-last-refreshed").inner_text()
        self.button.click()
        toast = self.toast("couldn't be put on the site")
        expect(toast.locator(".toast-body")).to_have_text(NOT_ON_SITE)
        expect(self.chip).to_have_text("Site not updated")
        self.page.clock.run_for(6000)
        expect(toast).to_be_visible()
        expect(self.toast(UPDATED)).to_have_count(0)
        self.assertEqual(reloads, [])
        self.assertEqual(self.page.locator("#pipeline-last-refreshed").inner_text(), before)

    def test_the_publish_failed_and_a_league_was_refused(self) -> None:
        toast = self.notice_after_refresh(
            "Site not updated",
            f"{NOT_ON_SITE} 1 league was also refused. Pipeline activity says why.",
            refused=(39,),
            published=False,
        )
        self.assert_stays(toast)

    def test_the_publish_failed_with_leagues_refused_and_failed(self) -> None:
        from data.models import League

        League.objects.get_or_create(id=61, defaults={"name": "Ligue 1", "order": 3})
        self.notice_after_refresh(
            "Site not updated",
            f"{NOT_ON_SITE} 2 leagues were also refused. Pipeline activity says why. "
            "1 other league failed for another reason.",
            refused=(39, 40),
            failed=(78,),
            fine=(61,),
            published=False,
        )

    def test_the_panel_says_the_newest_data_is_not_on_the_site_until_it_is(self) -> None:
        self.refresh_does(lambda: self.finished_run(fine=(39,), published=False))
        self.open()
        panel = self.open_panel()
        line = panel.get_by_text(
            "The newest data isn't on the site: the last step failed. "
            "Press Refresh again. If it fails again, ask Claude."
        )
        expect(line).to_have_count(0)
        self.button.click()
        expect(line).to_be_visible()  # as the script draws it
        self.open()
        self.open_panel()
        expect(line).to_be_visible()  # as the server draws it
        for width in (1280, 390):
            self.page.set_viewport_size({"width": width, "height": 900})
            self.check(f"after a failed publish at {width}")
        self.finished_run(fine=(39,), rows=0)  # a later run that brought nothing
        self.open()
        self.open_panel()
        expect(line).to_be_visible()
        publish(uuid.uuid4())  # by hand, with an id that no run has
        self.open()
        self.open_panel()
        expect(panel.locator(".pipeline-activity-recent li")).to_have_count(2)
        expect(line).to_have_count(0)

    def test_nothing_new_for_one_league(self) -> None:
        self.finished_run(fine=(39,))  # the last refresh that brought games
        self.refresh_does(lambda: self.finished_run(fine=(39,), rows=0))
        self.open()
        reloads = self.reloads()
        refreshed = self.page.locator("#pipeline-last-refreshed time")
        before = refreshed.get_attribute("datetime")
        self.button.click()
        expect(self.chip).to_have_text("Nothing new")
        expect(self.toast("Nothing new").locator(".toast-body")).to_have_text(
            "Nothing new: the supplier has no games for this league yet. The site hasn't changed."
        )
        expect(self.toast(UPDATED)).to_have_count(0)
        self.assertEqual(reloads, [])
        expect(refreshed).to_have_attribute("datetime", before)

    def test_nothing_new_for_several_leagues(self) -> None:
        self.notice_after_refresh(
            "Nothing new",
            "Nothing new: the supplier has no games for these leagues yet. The site hasn't changed.",
            fine=(39, 40),
            rows=0,
        )

    # --- Runs that the page did not start ---------------------------------------

    def assert_no_old_result(self) -> None:
        expect(self.button).to_be_enabled(timeout=10_000)
        expect(self.chip).to_have_text("")
        expect(self.toast("wasn't updated")).to_have_count(0)

    def test_a_lock_without_runs_brings_back_no_old_refusal(self) -> None:
        """A deploy, say, holds the lock as the page opens."""
        self.finished_run(39)
        lock = self.pipeline_lock()
        lock.acquire()
        self.open()
        expect(self.button).to_be_disabled()
        lock.release()
        self.assert_no_old_result()

    def test_a_lock_taken_after_the_page_was_drawn_brings_back_no_old_refusal(self) -> None:
        self.finished_run(39)
        lock = self.pipeline_lock()

        def take(route: Route) -> None:
            lock.acquire()
            route.continue_()

        self.page.route("**/data/pipeline/status", take, times=1)
        self.open()
        expect(self.button).to_be_disabled()
        lock.release()
        self.assert_no_old_result()

    def test_a_run_that_ends_before_the_first_look(self) -> None:
        lock = self.pipeline_lock()
        batch = uuid.uuid4()
        lock.acquire()
        lock.update_info(total_pairs=2, batch_id=str(batch))
        write_run(batch, 39, status="RUNNING")

        def finish(route: Route) -> None:
            from data.models import PipelineRun

            PipelineRun.objects.filter(batch_id=batch).delete()
            write_run(batch, 39, refused=True)
            lock.release()
            route.continue_()

        self.page.route("**/data/pipeline/status", finish, times=1)
        self.open()
        expect(self.chip).to_have_text("1 league not updated")
        expect(self.toast("wasn't updated")).to_be_visible()
        expect(self.button).to_be_enabled()
        expect(self.page.locator(".pipeline-activity-badge")).to_have_count(0)

    def test_the_next_refresh_closes_the_old_notice(self) -> None:
        results = iter([(39,), ()])
        self.refresh_does(lambda: self.finished_run(*next(results)))
        self.open()
        self.button.click()
        expect(self.toast("wasn't updated")).to_be_visible()
        self.button.click()
        expect(self.toast(UPDATED)).to_be_visible()
        expect(self.toast("wasn't updated")).to_have_count(0)

    def test_signed_out_while_a_run_goes_on(self) -> None:
        lock = self.pipeline_lock()
        self.refresh_does(self.start_holding(lock))
        self.open()
        self.button.click()
        expect(self.chip).to_contain_text("Running")
        self.context.clear_cookies()
        expect(self.toast("signed out").locator(".toast-body")).to_have_text(
            "You've been signed out. That doesn't stop the refresh. Sign in again, then look in Pipeline activity."
        )
        expect(self.chip).to_have_text("")
        expect(self.button).to_be_enabled()

    def test_a_refresh_already_waiting_in_the_queue(self) -> None:
        """The request is answered "already running", then the run appears, then it ends."""
        lock = self.pipeline_lock()
        batch = uuid.uuid4()
        looks = itertools.count()

        def enqueue(**_kwargs: Any) -> dict[str, str]:
            return {"status": "already_running", "message": "Pipeline already in progress or waiting to start"}

        def look(route: Route) -> None:
            seen = next(looks)
            if seen == 3:  # the page's first look, the click's, and one more that finds it still queued
                lock.acquire()
                lock.update_info(total_pairs=1, batch_id=str(batch))
            elif seen == 4:
                write_run(batch, 39, refused=True)
                lock.release()
            route.continue_()

        patcher = mock.patch("data.views.enqueue_pipeline_refresh", enqueue)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.page.route("**/data/pipeline/status", look)
        self.open()
        self.button.click()
        expect(self.toast("already running")).to_be_visible()
        expect(self.chip).to_have_text("1 league not updated", timeout=15_000)
        expect(self.toast("wasn't updated")).to_be_visible()
        expect(self.button).to_be_enabled()
