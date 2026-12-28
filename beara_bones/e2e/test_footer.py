"""Browser tests: the footer does not jump while its HTML is still arriving.

On a page shorter than the screen the footer sits on the bottom edge, so one painted
half-arrived would grow upwards when the rest came. Here the server sends the page in
two pieces, with a pause inside the footer, so that happens every time.

    E2E=1 uv run pytest beara_bones/e2e/test_footer.py
"""

import itertools
import time
from collections.abc import Callable, Iterator

from django.conf import settings
from django.http import HttpRequest, HttpResponse, HttpResponseBase, StreamingHttpResponse
from django.test import modify_settings, override_settings
from django.urls import include, path
from django.views.generic import TemplateView
from playwright.sync_api import expect

from e2e.test_smoke import BrowserTestCase

# Where the page is split: the first piece ends where the given text begins.
SPLITS = {
    "after the opening tag": b'<div class="site-footer-inner">',
    "in the middle": b'<nav aria-labelledby="footer-explore">',
    "before the bottom line": b'<div class="site-footer-bottom">',
}
# Long enough for the browser to paint the first piece.
PAUSE_SECONDS = 1.0
# A short page with no data to seed: the one for a locked sign-in. It has no address of its own,
# as it comes after five wrong passwords, so it gets one here.
SHORT_PAGE = "/locked-out/"
# A phone and a computer, both tall enough that the whole page fits on the screen.
SCREENS = ((390, 2000), (1280, 1200))

# Adds up the layout shift of the footer and what's in it, and notes whether it was ever
# drawn (a frame came round) while the page was still arriving.
WATCH_FOOTER = """
window.footerShift = 0;
window.sawPartFooter = false;
new PerformanceObserver(list => {
  const footer = document.querySelector('.site-footer');
  for (const entry of list.getEntries())
    if (entry.sources.some(source => footer.contains(source.node))) window.footerShift += entry.value;
}).observe({type: 'layout-shift', buffered: true});
(function frame() {
  if (document.readyState === 'loading') {
    if (document.querySelector('.site-footer')) window.sawPartFooter = true;
    requestAnimationFrame(frame);
  }
})();
"""


urlpatterns = [
    path("locked-out/", TemplateView.as_view(template_name="home/locked_out.html")),
    path("", include("beara_bones.urls")),
]


def send_in_pieces(get_response: Callable[[HttpRequest], HttpResponse]) -> Callable[[HttpRequest], HttpResponseBase]:
    """Test-only middleware: ?split=<name> pauses the page there; ?cut=<name> ends it there."""

    def middleware(request: HttpRequest) -> HttpResponseBase:
        response = get_response(request)
        name = request.GET.get("split") or request.GET.get("cut")
        if not name:
            return response
        head, marker, tail = response.content.partition(SPLITS[name])
        assert marker, f"{name}: no {SPLITS[name]!r} in {request.path}"

        def pieces() -> Iterator[bytes]:
            yield head
            if "split" in request.GET:
                time.sleep(PAUSE_SECONDS)
                yield marker + tail

        streamed = StreamingHttpResponse(pieces(), content_type=response["Content-Type"])
        streamed.cookies = response.cookies
        return streamed

    return middleware


@override_settings(ROOT_URLCONF=__name__)
@modify_settings(MIDDLEWARE={"prepend": f"{__name__}.send_in_pieces"})
class FooterArrivalTests(BrowserTestCase):
    """The footer is drawn once it has all arrived, and is never lost."""

    def _open(self, address: str, width: int, height: int, **options):
        page = self._new_page(self._new_context(viewport={"width": width, "height": height}, **options))
        self.addCleanup(page.context.close)
        if options.get("java_script_enabled", True):
            page.add_init_script(WATCH_FOOTER)
        page.goto(self.url(address))
        return page

    def test_footer_does_not_jump_while_it_arrives(self) -> None:
        self.assertTrue(settings.MIDDLEWARE[0].endswith("send_in_pieces"))
        for split, (width, height) in itertools.product(SPLITS, SCREENS):
            with self.subTest(split=split, width=width):
                page = self._open(f"{SHORT_PAGE}?split={split}", width, height)
                page.wait_for_timeout(200)
                # The test means something only if the page fits and was drawn half-way.
                self.assertEqual(page.evaluate("document.documentElement.scrollHeight"), height)
                self.assertTrue(page.evaluate("window.sawPartFooter"))
                self.assertLess(page.evaluate("window.footerShift"), 0.001)
        self.assertNoBrowserErrors()

    def test_footer_of_a_finished_page_shows_at_once_without_javascript(self) -> None:
        for width, height in SCREENS:
            with self.subTest(width=width):
                page = self._open(SHORT_PAGE, width, height, java_script_enabled=False)
                # Read once, not waited for: the late fallback must play no part here.
                style = page.locator(".site-footer").evaluate(
                    "e => [getComputedStyle(e).visibility, getComputedStyle(e).animationName]"
                )
                self.assertEqual(style, ["visible", "none"])

    def test_footer_of_a_cut_off_page_shows_in_the_end(self) -> None:
        for javascript in (True, False):
            with self.subTest(javascript=javascript):
                page = self._open(f"{SHORT_PAGE}?cut=in the middle", 1280, 1200, java_script_enabled=javascript)
                expect(page.locator(".site-footer")).to_be_visible(timeout=6000)
                expect(page.locator(".site-footer-bottom")).to_have_count(0)
