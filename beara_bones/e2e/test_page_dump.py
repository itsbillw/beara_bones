"""Opt-in: the football page's DOM, for comparing a JavaScript change before and after.

The football page must look exactly the same after a change that only moves where its facts come
from (Project D moved them from the browser into the dbt marts; the before/after compare of that
change found 2453 identical regions). This test loads every hand-made league-season
(tests/fixtures/marts, plus the smoke tests' 16-team season) and records, as outerHTML, the
KPIs, zones, scatter, records, results grid, game state and projection; the race chart at every
matchweek and in position mode; the league table, its caption and the matchweek label in every
view at every matchweek; and up to six teams' spotlights. Clock times are blanked: the 16-team
season is dated from now.

    # on the commit before the change
    PAGE_DUMP_OUT=/tmp/before.json E2E=1 uv run pytest beara_bones/e2e/test_page_dump.py
    # on the change: fails with the first regions that differ
    PAGE_DUMP_BASELINE=/tmp/before.json E2E=1 uv run pytest beara_bones/e2e/test_page_dump.py

Skipped unless one of those is set, so `make test-e2e` doesn't run it.
"""

import json
import os
import re
import unittest

from .test_smoke import MARTS_FIXTURES, BrowserTestCase

OUT = os.environ.get("PAGE_DUMP_OUT", "")
BASELINE = os.environ.get("PAGE_DUMP_BASELINE", "")

REGIONS = (
    "#fd-kpis",
    "#fd-zones",
    "#fd-scatter",
    "#fd-records",
    "#fd-grid",
    "#fd-gamestate",
    "#fd-proj",
    "#fd-proj-sub",
    "#fd-empty",
    "#fd-body",
    "#fd-league-name",
    "#fd-season-label",
)
OUTER_HTML = "(sel) => { const e = document.querySelector(sel); return e ? e.outerHTML : null; }"
CLICK = "(sel) => document.querySelector(sel).click()"
SCRUB_TO = "(k) => { const s = document.getElementById('fd-scrub'); s.value = k; s.dispatchEvent(new Event('input')); }"
PICK_TEAM = (
    "(t) => { const s = document.getElementById('fd-team-select'); s.value = t; s.dispatchEvent(new Event('change')); }"
)
CLOCK = re.compile(r"\d\d?:\d\d( [AP]M)?")


def _league_seasons() -> list[tuple[int, int]]:
    found = {(39, 2025)}  # the smoke tests' season stands in for the fixture of the same league-season
    for path in MARTS_FIXTURES.glob("*.json"):
        params = json.loads(path.read_text())["parameters"]
        found.add((int(params["league"]), int(params["season"])))
    return sorted(found)


@unittest.skipUnless(OUT or BASELINE, "set PAGE_DUMP_OUT or PAGE_DUMP_BASELINE (see the module docstring)")
class PageDumpTests(BrowserTestCase):
    def test_page_dump(self) -> None:
        from data.models import League, Season

        self._seed_season()
        for league, season in _league_seasons():
            League.objects.get_or_create(id=league, defaults={"name": f"League {league}", "order": 5})
            Season.objects.get_or_create(api_year=season, defaults={"display": str(season), "order": 5})
        dump = {f"{league}/{season}": self._dump(league, season) for league, season in _league_seasons()}
        dump = json.loads(CLOCK.sub("T", json.dumps(dump)))
        if OUT:
            with open(OUT, "w") as fh:
                json.dump(dump, fh, sort_keys=True)
        if BASELINE:
            with open(BASELINE) as fh:
                before = json.load(fh)
            self.assertEqual(sorted(dump), sorted(before), "league-seasons")
            differ = [
                f"{key} {region}"
                for key in sorted(dump)
                for region in sorted(set(dump[key]) | set(before[key]))
                if dump[key].get(region) != before[key].get(region)
            ]
            self.assertEqual(differ[:20], [], f"{len(differ)} regions differ from the baseline")

    def _dump(self, league: int, season: int) -> dict:
        # London time, as the site's matchweeks; reduced motion, so nothing is mid-animation.
        context = self.browser.new_context(
            reduced_motion="reduce", timezone_id="Europe/London", viewport={"width": 1280, "height": 900}
        )
        self.addCleanup(context.close)
        page = self._new_page(context)
        page.goto(self.url(f"/data?league={league}&season={season}"))
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(400)  # the projection runs after first paint
        out = {region: page.evaluate(OUTER_HTML, region) for region in REGIONS}
        if page.evaluate("document.getElementById('fd-body').hidden"):
            return out
        last = page.evaluate("Number(document.getElementById('fd-scrub').max)")
        views = page.evaluate(
            "[...document.querySelectorAll('[data-table-view]')]"
            ".filter((b) => !b.hidden).map((b) => b.dataset.tableView)"
        )
        for view in views:
            page.evaluate(CLICK, f"[data-table-view={view}]")
            for k in range(last, -1, -1):
                page.evaluate(SCRUB_TO, k)
                for region in ("#fd-table tbody", "#fd-table-sub", "#fd-mw"):
                    out[f"{view}/{k} {region}"] = page.evaluate(OUTER_HTML, region)
                if view == "overall":
                    out[f"race/{k}"] = page.evaluate(OUTER_HTML, "#fd-race-chart")
        page.evaluate(CLICK, "[data-table-view=overall]")
        page.evaluate(CLICK, "[data-race-mode=position]")
        out["race/position"] = page.evaluate(OUTER_HTML, "#fd-race-chart")
        teams = page.evaluate("[...document.querySelectorAll('#fd-team-select option')].map((o) => o.value)")
        for team in teams[:6]:
            page.evaluate(PICK_TEAM, team)
            page.wait_for_load_state("networkidle")
            page.wait_for_timeout(150)
            out[f"team/{team}"] = page.evaluate(OUTER_HTML, "#fd-team-body")
        return out
