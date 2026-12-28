"""Tests of the home app: pages."""

import json
import re
import shutil
import tempfile
import unittest
from datetime import UTC, datetime
from importlib.util import find_spec
from pathlib import Path
from typing import Any
from unittest import mock

import requests
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import resolve, reverse

from home.services import SELF_HOSTED_SERVICES

# These publish marts, which `make test-site` has no packages for (ADR-0020).
needs_pipeline = unittest.skipUnless(find_spec("duckdb"), "needs the pipeline's packages")


def _kuma_response(payload: dict) -> mock.Mock:
    response = mock.Mock()
    response.json.return_value = payload
    response.raise_for_status.return_value = None
    return response


KUMA_PAGE: dict[str, Any] = {
    "publicGroupList": [
        {
            "name": "Services",
            "monitorList": [
                {"id": 7, "name": "Opencloud"},
                {"id": 4, "name": "Jellyfin"},
                {"id": 10, "name": "AudioBookShelf "},
                {"id": 6, "name": "Django"},
            ],
        }
    ]
}


KUMA_BEATS: dict[str, Any] = {
    "heartbeatList": {
        "7": [{"status": 1}],
        "4": [{"status": 1}, {"status": 0}],
        "10": [{"status": 1}],
        "6": [{"status": 1}],
    },
    "uptimeList": {"7_24": 0.99, "4_24": 0.5, "10_24": 1, "6_24": 0.9731},
}


def _serving_conninfo() -> str:
    from data.publishing import serving_conninfo

    return serving_conninfo()


def _load_sprite_builder():
    """Import scripts/build_icon_sprite.py (it lives outside the Django apps)."""
    import importlib.util

    path = Path(__file__).resolve().parents[3] / "scripts" / "build_icon_sprite.py"
    spec = importlib.util.spec_from_file_location("build_icon_sprite", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class HomeViewTests(TestCase):
    """Home, About, and If— poem pages load successfully."""

    def test_index_returns_200(self) -> None:
        response = self.client.get(reverse("home:index"))
        self.assertEqual(response.status_code, 200)

    def test_about_returns_200(self) -> None:
        response = self.client.get(reverse("home:about"))
        self.assertEqual(response.status_code, 200)

    def test_poetry_returns_200(self) -> None:
        response = self.client.get(reverse("home:if-"))
        self.assertEqual(response.status_code, 200)

    def test_poetry_renders_every_line_with_its_stylesheet(self) -> None:
        response = self.client.get(reverse("home:if-"))
        self.assertContains(response, "home/css/poem.css")
        # Four stanzas of eight lines, as Kipling printed it.
        self.assertContains(response, 'class="poem-stanza', count=4)
        self.assertContains(response, 'class="poem-line', count=32)

    def test_index_has_theme_support(self) -> None:
        response = self.client.get(reverse("home:index"))
        self.assertContains(response, 'data-theme-choice="light"')
        self.assertContains(response, 'data-theme-choice="dark"')
        self.assertContains(response, "itsbillw-theme")

    def test_about_has_theme_support(self) -> None:
        response = self.client.get(reverse("home:about"))
        self.assertContains(response, 'data-theme-choice="light"')
        self.assertContains(response, 'data-theme-choice="dark"')
        self.assertContains(response, "home/js/theme.js")

    def test_poetry_has_theme_support(self) -> None:
        response = self.client.get(reverse("home:if-"))
        self.assertContains(response, 'data-theme-choice="light"')
        self.assertContains(response, 'data-theme-choice="dark"')
        self.assertContains(response, "dataset.theme")

    def test_base_template_sets_theme_cookie_inline(self) -> None:
        response = self.client.get(reverse("home:index"))
        self.assertContains(response, "itsbillw-theme=")
        self.assertContains(response, "document.documentElement.dataset.theme")


class SelfHostedServicesTests(TestCase):
    """Landing tiles and navbar dropdown both render from SELF_HOSTED_SERVICES."""

    def test_each_service_in_tiles_and_nav(self) -> None:
        response = self.client.get(reverse("home:index"))
        for service in SELF_HOSTED_SERVICES:
            # Once as a landing tile, once in the navbar dropdown.
            self.assertContains(response, f'href="{service.url}"', count=2)
            self.assertContains(response, f"bi-{service.icon}")

    def test_nav_rendered_on_other_pages(self) -> None:
        response = self.client.get(reverse("home:if-"))
        for service in SELF_HOSTED_SERVICES:
            self.assertContains(response, f'href="{service.url}"', count=1)

    def test_about_shows_service_grid_with_live_dots(self) -> None:
        response = self.client.get(reverse("home:about"))
        for service in SELF_HOSTED_SERVICES:
            # Navbar panel plus the "Also running on the Pi" grid.
            self.assertContains(response, f'href="{service.url}"', count=2)
        # Every out-of-band target the status view swaps exists on the page.
        self.assertContains(response, 'id="site-uptime"')
        self.assertContains(response, f'hx-get="{reverse("home:service_status")}"')


class SiteChromeTests(TestCase):
    """Header and footer shared by every page."""

    def test_current_section_is_marked_in_nav(self) -> None:
        cases = {
            reverse("home:index"): reverse("home:index"),
            reverse("home:about"): reverse("home:about"),
            reverse("data:data"): reverse("data:data"),
        }
        for path, current in cases.items():
            with self.subTest(path=path):
                html = self.client.get(path).content.decode()
                self.assertEqual(html.count('aria-current="page"'), 1)
                self.assertRegex(html, rf'href="{current}"\s+aria-current="page"')

    def test_signed_out_header_offers_sign_in(self) -> None:
        response = self.client.get(reverse("home:index"))
        self.assertContains(response, 'aria-label="Sign in"')
        self.assertNotContains(response, 'id="account-menu"')

    def test_signed_in_header_has_account_menu(self) -> None:

        user = get_user_model().objects.create_user("reader", password="test-pass-123")  # nosec B106
        self.client.force_login(user)
        response = self.client.get(reverse("home:index"))
        # The button is named by its text, so its spoken name includes what it shows.
        self.assertContains(response, '<span class="visually-hidden">account menu</span>', html=True)
        self.assertContains(response, f'action="{reverse("learning:logout")}"')
        self.assertNotContains(response, reverse("admin:index"))  # staff only

    def test_footer_loads_site_pulse_lazily(self) -> None:
        response = self.client.get(reverse("home:about"))
        self.assertContains(response, f'hx-get="{reverse("home:site_pulse")}"')
        self.assertContains(response, 'hx-trigger="intersect once"')
        self.assertContains(response, "https://github.com/itsbillw/beara_bones")


@override_settings(UPTIME_KUMA_URL="https://status.itsbillw.eu")
class SitePulseTests(TestCase):
    """The footer's 'all systems go' pill, from Uptime Kuma."""

    def setUp(self) -> None:
        cache.clear()

    @mock.patch("home.status.requests.get")
    def test_all_up(self, get: mock.Mock) -> None:
        beats = {**KUMA_BEATS, "heartbeatList": {**KUMA_BEATS["heartbeatList"], "4": [{"status": 1}]}}
        get.side_effect = [_kuma_response(KUMA_PAGE), _kuma_response(beats)]
        response = self.client.get(reverse("home:site_pulse"))
        self.assertContains(response, "All systems go")
        self.assertContains(response, "97.3% uptime over 24h")
        self.assertContains(response, 'href="https://status.itsbillw.eu/status/status"')

    @mock.patch("home.status.requests.get")
    def test_counts_services_down(self, get: mock.Mock) -> None:
        get.side_effect = [_kuma_response(KUMA_PAGE), _kuma_response(KUMA_BEATS)]
        response = self.client.get(reverse("home:site_pulse"))
        # Jellyfin is down; Opencloud, Audiobookshelf, Status (Uptime Kuma itself) and the site are up.
        self.assertContains(response, "1 of 5 services down")
        self.assertContains(response, "is-down")

    @mock.patch("home.status.requests.get", side_effect=requests.ConnectionError("down"))
    def test_empty_when_kuma_unreachable(self, get: mock.Mock) -> None:
        with self.assertLogs("home.status", level="WARNING"):
            response = self.client.get(reverse("home:site_pulse"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content.decode().strip(), "")

    def test_speculation_rules_prerender_only_public_pages(self) -> None:
        """Hovered links to public pages prerender; signed-in and admin pages never do."""
        response = self.client.get(reverse("home:index"))
        html = response.content.decode()
        start = html.index('<script type="speculationrules" nonce="')
        nonce = html[start:].split('nonce="', 1)[1].split('"', 1)[0]
        assert nonce and nonce in response["Content-Security-Policy"]
        body = html[html.index(">", start) + 1 : html.index("</script>", start)]
        rules = json.loads(body)
        patterns = [m["pathname"] for rule in rules["prerender"] for m in rule["where"]["href_matches"]]
        assert patterns == ["/", "/about", "/data", "/data/how-it-works", "/if-"]
        for pathname in patterns:
            resolve(pathname)  # every allowed page exists


@override_settings(UPTIME_KUMA_URL="https://status.itsbillw.eu")
class LandingPageTests(TestCase):
    """Landing page shell and its HTMX-loaded live fragments."""

    def setUp(self) -> None:
        cache.clear()

    def test_index_wires_up_live_fragments(self) -> None:
        response = self.client.get(reverse("home:index"))
        self.assertContains(response, f'hx-get="{reverse("home:service_status")}"')
        self.assertContains(response, f'hx-get="{reverse("home:football_teaser")}"')
        self.assertContains(response, 'id="mascot"')
        self.assertContains(response, "home/css/landing.css")
        self.assertContains(response, "home/js/landing.js")
        # Partials are only rendered by their own views, not inline on the page.
        self.assertNotContains(response, 'hx-swap-oob="true"')

    @mock.patch("home.status.requests.get")
    def test_service_status_renders_oob_dots(self, get: mock.Mock) -> None:
        get.side_effect = [_kuma_response(KUMA_PAGE), _kuma_response(KUMA_BEATS)]
        response = self.client.get(reverse("home:service_status"))
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertEqual(html.count('hx-swap-oob="true"'), len(SELF_HOSTED_SERVICES) + 1)
        self.assertIn('aria-label="Opencloud is up"', html)
        self.assertIn('aria-label="Jellyfin is down"', html)
        # Monitor names match case-insensitively and ignore stray whitespace.
        self.assertIn('aria-label="Audiobookshelf is up"', html)
        # Services without a monitor stay hidden.
        self.assertRegex(html, r'id="status-netdata"\s+hx-swap-oob="true"\s+hidden')
        # Uptime Kuma has no monitor of its own, but it answered, so it's up.
        self.assertIn('aria-label="Status is up"', html)
        self.assertIn("Up right now", html)
        self.assertIn("97.3% this 24h", html)

    @mock.patch("home.status.requests.get")
    def test_service_status_is_cached(self, get: mock.Mock) -> None:
        get.side_effect = [_kuma_response(KUMA_PAGE), _kuma_response(KUMA_BEATS)]
        self.client.get(reverse("home:service_status"))
        self.client.get(reverse("home:service_status"))
        self.assertEqual(get.call_count, 2)  # page + heartbeat, once

    @mock.patch("home.status.requests.get", side_effect=requests.ConnectionError("down"))
    def test_service_status_survives_kuma_outage(self, get: mock.Mock) -> None:
        with self.assertLogs("home.status", level="WARNING"):
            response = self.client.get(reverse("home:service_status"))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "is-up")
        self.assertNotContains(response, "Up right now")
        self.assertRegex(response.content.decode(), r'id="status-status"\s+hx-swap-oob="true"\s+hidden')

    @override_settings(UPTIME_KUMA_URL="")
    @mock.patch("home.status.requests.get")
    def test_service_status_disabled_without_url(self, get: mock.Mock) -> None:
        response = self.client.get(reverse("home:service_status"))
        self.assertEqual(response.status_code, 200)
        get.assert_not_called()


class VaultWordingTests(TestCase):
    """What a visitor without an account reads about the vault."""

    def test_the_vault_card_and_sign_in_page_say_it_is_invite_only(self) -> None:
        for name in ("home:index", "learning:login"):
            with self.subTest(name):
                self.assertContains(self.client.get(reverse(name)), "by invitation only")

    def test_the_vault_card_promises_only_the_search_there_is(self) -> None:
        """The search covers titles and file names, not the text of the notes."""
        response = self.client.get(reverse("home:index"))
        self.assertContains(response, "Search by title")
        self.assertNotContains(response, "Full-text")


@needs_pipeline
class FootballTeaserEmptyTests(TestCase):
    """Nothing published yet: the teaser shows its empty state."""

    @classmethod
    def setUpTestData(cls) -> None:
        from football.testing import drop_serving

        drop_serving(_serving_conninfo())

    def setUp(self) -> None:
        cache.clear()

    def test_football_teaser_empty_state(self) -> None:
        response = self.client.get(reverse("home:football_teaser"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "fresh from my data pipeline")


@needs_pipeline
class FootballTeaserTests(TestCase):
    """The landing page's teaser: the top of the default league's overall table at its last matchweek,
    read from the published marts."""

    TEAMS = ["Rovers", "Athletic", "United", "City"]

    @classmethod
    def setUpTestData(cls) -> None:
        from data.serving_payload import league_season_defaults

        from football.testing import api_page, drop_serving, publish_pages

        # A read of another class's publish would hold its lock to the end of this class, and the publish below, on
        # a connection of its own, would wait for it for ever. With no tables there is nothing to lock.
        drop_serving(_serving_conninfo())
        cache.clear()
        league_id, season = league_season_defaults()
        assert league_id is not None and season is not None
        cls.league_season = (league_id, season)
        teams = list(cls.TEAMS)
        results = [(3, 0), (2, 1), (1, 1), (0, 2), (4, 1), (1, 0)]
        rows: list[dict[str, Any]] = []
        for round_no, (home_goals, away_goals) in enumerate(results, start=1):
            for home, away in ((teams[0], teams[1]), (teams[2], teams[3])):
                when = datetime(season, 8, 10 + round_no, tzinfo=UTC)
                rows.append(
                    {
                        "fixture_id": len(rows) + 1,
                        "date": when,
                        "status_short": "FT",
                        "league_round": f"Regular Season - {round_no}",
                        "home_team_id": 100 + cls.TEAMS.index(home),
                        "home_team_name": home,
                        "away_team_id": 100 + cls.TEAMS.index(away),
                        "away_team_name": away,
                        "goals_home": home_goals,
                        "goals_away": away_goals,
                    }
                )
            teams = teams[1:] + teams[:1]
        tmp = Path(tempfile.mkdtemp())
        cls.addClassCleanup(shutil.rmtree, tmp, ignore_errors=True)
        publish_pages(
            tmp, {(league_id, season): api_page(league_id, season, rows)}, _serving_conninfo(), run_id="teaser"
        )

    def setUp(self) -> None:
        cache.clear()

    def test_football_teaser_shows_the_top_three_of_the_overall_table(self) -> None:
        from data.serving_payload import season_payload

        payload = season_payload(*self.league_season)
        names = {t["id"]: t["name"] for t in payload["teams"]}
        top = [names[row[0]] for row in payload["table"][:3]]
        response = self.client.get(reverse("home:football_teaser"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'class="leader"', count=3)
        self.assertContains(response, "pts")
        html = response.content.decode()
        found = re.findall(r'<span class="leader-team">(.*?)</span>', html)
        self.assertEqual(found, top)
        self.assertEqual(sorted(top + [n for n in self.TEAMS if n not in top]), sorted(self.TEAMS))


class IconTests(TestCase):
    """The {% icon %} tag and the SVG sprite it points at."""

    def test_icon_tag_renders_decorative_svg_use(self) -> None:
        from django.template import Context, Template

        html = Template('{% icon "star-fill" "me-2" %}').render(Context())
        self.assertIn('class="bi bi-star-fill me-2"', html)
        self.assertIn('aria-hidden="true"', html)
        self.assertIn('home/icons/sprite.svg#star-fill"', html)

    def test_icon_tag_with_label_is_announced(self) -> None:
        from django.template import Context, Template

        html = Template('{% icon "github" label="GitHub" %}').render(Context())
        self.assertIn('role="img" aria-label="GitHub"', html)
        self.assertNotIn("aria-hidden", html)

    def test_sprite_has_every_icon_the_site_uses(self) -> None:
        builder = _load_sprite_builder()
        used = builder.used_icon_names()
        self.assertIn("layout-sidebar", used, "icons set from JS should be found too")
        self.assertIn(SELF_HOSTED_SERVICES[0].icon, used)
        missing = used - builder.sprite_symbol_ids()
        self.assertFalse(
            missing,
            f"Icons missing from the sprite: {sorted(missing)}. Run scripts/build_icon_sprite.py.",
        )
