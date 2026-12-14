"""Smoke tests for home app: each view returns 200."""

import os
import subprocess  # nosec B404
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from unittest import mock

import manage
import requests
from data.models import Fixture
from data.season import league_season_defaults
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from home.services import SELF_HOSTED_SERVICES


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
        response = self.client.get(reverse("home:about"))
        for service in SELF_HOSTED_SERVICES:
            self.assertContains(response, f'href="{service.url}"', count=1)


class MySQLDriverCompatibilityTests(TestCase):
    """Production uses PyMySQL as MySQLdb; Django's MySQL backend must accept it."""

    def test_mysql_backend_imports_with_pymysql(self) -> None:
        import importlib

        # Raises ImproperlyConfigured at import if the driver version is too old.
        base = importlib.import_module("django.db.backends.mysql.base")
        self.assertGreaterEqual(base.Database.version_info[:3], (2, 2, 1))


def _kuma_response(payload: dict) -> mock.Mock:
    response = mock.Mock()
    response.json.return_value = payload
    response.raise_for_status.return_value = None
    return response


KUMA_PAGE = {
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
KUMA_BEATS = {
    "heartbeatList": {
        "7": [{"status": 1}],
        "4": [{"status": 1}, {"status": 0}],
        "10": [{"status": 1}],
        "6": [{"status": 1}],
    },
    "uptimeList": {"7_24": 0.99, "4_24": 0.5, "10_24": 1, "6_24": 0.9731},
}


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

    def test_football_teaser_empty_state(self) -> None:
        response = self.client.get(reverse("home:football_teaser"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "fresh from my data pipeline")

    def test_football_teaser_shows_top_three(self) -> None:
        league_id, season = league_season_defaults()
        assert league_id is not None and season is not None
        teams = ["Rovers", "Athletic", "United", "City"]
        results = [(3, 0), (2, 1), (1, 1), (0, 2), (4, 1), (1, 0)]
        fixture_id = 0
        for round_no, (home_goals, away_goals) in enumerate(results):
            for home, away in ((teams[0], teams[1]), (teams[2], teams[3])):
                fixture_id += 1
                Fixture.objects.create(
                    fixture_id=fixture_id,
                    date=datetime(season, 8, 10 + round_no, tzinfo=UTC),
                    status_short="FT",
                    league_id=league_id,
                    league_season=season,
                    home_team_name=home,
                    away_team_name=away,
                    goals_home=home_goals,
                    goals_away=away_goals,
                )
            teams = teams[1:] + teams[:1]
        response = self.client.get(reverse("home:football_teaser"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'class="leader"', count=3)
        self.assertContains(response, "pts")


class LegacySettingsModuleTests(TestCase):
    """The old single-file settings path must fail with a clear message."""

    def test_bare_settings_package_raises_clear_error(self) -> None:
        project_dir = Path(__file__).resolve().parents[1]
        env = {**os.environ, "DJANGO_SETTINGS_MODULE": "beara_bones.settings"}
        result = subprocess.run(  # nosec B603
            [sys.executable, "-c", "import django; django.setup()"],
            cwd=project_dir,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("ImproperlyConfigured", result.stderr)
        self.assertIn("beara_bones.settings.prod", result.stderr)


class ManagePySettingsSelectionTests(TestCase):
    """manage.py picks DJANGO_SETTINGS_MODULE from .env unless the environment sets it."""

    def _write_env(self, directory: str) -> Path:
        env_file = Path(directory) / ".env"
        env_file.write_text("DJANGO_SETTINGS_MODULE=beara_bones.settings.prod\n")
        return env_file

    def test_env_file_sets_settings_module_when_unset(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, clear=False):
            os.environ.pop("DJANGO_SETTINGS_MODULE", None)
            manage.load_env_file(self._write_env(tmp))
            self.assertEqual(os.environ["DJANGO_SETTINGS_MODULE"], "beara_bones.settings.prod")

    def test_explicit_environment_wins_over_env_file(self) -> None:
        with (
            tempfile.TemporaryDirectory() as tmp,
            mock.patch.dict(os.environ, {"DJANGO_SETTINGS_MODULE": "beara_bones.settings.dev"}),
        ):
            manage.load_env_file(self._write_env(tmp))
            self.assertEqual(os.environ["DJANGO_SETTINGS_MODULE"], "beara_bones.settings.dev")


def _load_sprite_builder():
    """Import scripts/build_icon_sprite.py (it lives outside the Django apps)."""
    import importlib.util

    path = Path(__file__).resolve().parents[2] / "scripts" / "build_icon_sprite.py"
    spec = importlib.util.spec_from_file_location("build_icon_sprite", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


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
