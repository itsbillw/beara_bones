"""Smoke tests for home app: each view returns 200."""

import io
import json
import os
import re
import secrets
import shutil
import subprocess  # nosec B404
import sys
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from unittest import mock

import manage
import requests
from asgiref.sync import async_to_sync
from data.models import League, PipelineRun, Season
from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.db import IntegrityError, connection, transaction
from django.test import TestCase, TransactionTestCase, override_settings
from django.urls import path as url_path
from django.urls import resolve, reverse
from django.views.decorators.debug import coroutine_functions_to_sensitive_variables

from home.auth_backends import CaseInsensitiveModelBackend
from home.db_counts import CUTOVER_EXCLUDES, model_counts
from home.services import SELF_HOSTED_SERVICES
from home.vitals import Vitals, get_vitals, parse, with_host_fallbacks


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
        from django.contrib.auth import get_user_model

        user = get_user_model().objects.create_user("reader", password="test-pass-123")  # nosec B106
        self.client.force_login(user)
        response = self.client.get(reverse("home:index"))
        self.assertContains(response, 'aria-label="Account menu for reader"')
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


class DatabaseSettingsTests(TestCase):
    """The site runs on Postgres everywhere, and production refuses to start without credentials."""

    def test_uses_postgres(self) -> None:
        self.assertEqual(settings.DATABASES["default"]["ENGINE"], "django.db.backends.postgresql")
        self.assertEqual(connection.vendor, "postgresql")

    def test_prod_refuses_missing_db_credentials(self) -> None:
        project_dir = Path(__file__).resolve().parents[1]
        credentials = {
            "DB_NAME": "beara",
            "DB_USER": "beara",
            "DB_PASSWORD": "not-a-real-password",  # pragma: allowlist secret
        }
        for name in credentials:
            with self.subTest(name):
                env = {
                    **os.environ,
                    **credentials,
                    "DJANGO_SETTINGS_MODULE": "beara_bones.settings.prod",
                    "DJANGO_SECRET_KEY": secrets.token_urlsafe(50),
                    "ALLOWED_HOSTS": "example.com",
                    name: "",
                }
                result = subprocess.run(  # nosec B603
                    [sys.executable, "-c", "import beara_bones.settings.prod"],
                    cwd=project_dir,
                    env=env,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(name, result.stderr)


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


def _serving_conninfo() -> str:
    from data.publishing import serving_conninfo

    return serving_conninfo()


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


class FootballTeaserTests(TestCase):
    """The landing page's teaser: the top of the default league's overall table at its last matchweek,
    read from the published marts."""

    TEAMS = ["Rovers", "Athletic", "United", "City"]

    @classmethod
    def setUpTestData(cls) -> None:
        from data.serving_payload import league_season_defaults

        from football.testing import api_page, publish_pages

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


class DeployCheckTests(TestCase):
    """`make deploy` runs `check --deploy` on the production settings; it should report nothing."""

    def test_production_settings_pass_the_deploy_checks(self) -> None:
        from django.core.checks.registry import registry

        project_dir = Path(__file__).resolve().parents[1]
        env = {
            **os.environ,
            "DJANGO_SETTINGS_MODULE": "beara_bones.settings.prod",
            "DJANGO_SECRET_KEY": secrets.token_urlsafe(50),
            "ALLOWED_HOSTS": "example.com",
            "DB_NAME": "beara",
            "DB_USER": "beara",
            "DB_PASSWORD": "not-a-real-password",  # pragma: allowlist secret
        }
        # The models and database checks connect to the database; the deploy warnings are in the others.
        tags = sorted(registry.tags_available(deployment_checks=True) - {"models", "database"})
        result = subprocess.run(  # nosec B603
            [
                sys.executable,
                "manage.py",
                "check",
                "--deploy",
                "--fail-level",
                "WARNING",
                *(arg for tag in tags for arg in ("--tag", tag)),
            ],
            cwd=project_dir,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("System check identified no issues", result.stdout)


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


class SiteFilesTests(TestCase):
    """Error pages, link previews and the small well-known files."""

    def test_404_page_uses_site_design(self) -> None:
        response = self.client.get("/no-such-page")
        self.assertEqual(response.status_code, 404)
        self.assertContains(response, "This page wandered off.", status_code=404)
        self.assertContains(response, "/no-such-page", status_code=404)
        self.assertContains(response, 'id="site-header"', status_code=404)

    def test_500_page_renders_without_request_context(self) -> None:
        from django.template import loader

        html = loader.get_template("500.html").render({})
        self.assertIn("Something broke on the Pi.", html)
        self.assertIn("home/css/site.css", html)

    def test_pages_have_title_description_and_link_preview(self) -> None:
        response = self.client.get(reverse("data:data") + "?league=39")
        self.assertContains(response, "<title>itsbillw - Football data</title>")
        self.assertContains(response, 'name="description"', count=1)
        # Canonical and og:url drop the query string.
        self.assertContains(response, '<link rel="canonical" href="http://testserver/data" />')
        self.assertContains(response, '<meta property="og:url" content="http://testserver/data" />')
        self.assertContains(response, 'content="http://testserver/static/home/images/og-card.png"')
        self.assertContains(response, 'name="twitter:card" content="summary_large_image"')
        self.assertContains(response, f'rel="manifest" href="{reverse("home:webmanifest")}"')
        self.assertNotContains(response, 'name="robots"')

    def test_learning_pages_are_titled_and_not_indexed(self) -> None:
        response = self.client.get(reverse("learning:login"))
        self.assertContains(response, "<title>itsbillw - Sign in</title>")
        self.assertContains(response, '<meta name="robots" content="noindex" />')

    def test_robots_txt(self) -> None:
        response = self.client.get("/robots.txt")
        self.assertEqual(response["Content-Type"], "text/plain; charset=utf-8")
        body = response.content.decode()
        self.assertIn("Disallow: /learning/", body)
        self.assertIn("Disallow: /admin/", body)
        self.assertIn("Sitemap: http://testserver/sitemap.xml", body)

    def test_sitemap_lists_public_pages_only(self) -> None:
        response = self.client.get("/sitemap.xml")
        self.assertEqual(response.status_code, 200)
        body = response.content.decode()
        for path in ("/", "/about", "/data"):
            self.assertIn(f"<loc>http://testserver{path}</loc>", body)
        self.assertNotIn("/learning/", body)
        self.assertNotIn("/if-", body)  # the poem stays a homepage secret

    def test_security_txt(self) -> None:
        from datetime import datetime, timedelta

        response = self.client.get("/.well-known/security.txt")
        body = response.content.decode()
        self.assertIn("Contact: mailto:admin@itsbillw.eu", body)
        self.assertIn("Canonical: http://testserver/.well-known/security.txt", body)
        expires = next(line for line in body.splitlines() if line.startswith("Expires: "))
        when = datetime.fromisoformat(expires.removeprefix("Expires: ").replace("Z", "+00:00"))
        self.assertLess(when - datetime.now(UTC), timedelta(days=365))

    def test_webmanifest(self) -> None:
        response = self.client.get("/site.webmanifest")
        self.assertEqual(response["Content-Type"], "application/manifest+json")
        manifest = response.json()
        self.assertEqual(manifest["start_url"], "/")
        sizes = {(icon["sizes"], icon.get("purpose", "any")) for icon in manifest["icons"]}
        self.assertEqual(sizes, {("192x192", "any"), ("512x512", "any"), ("512x512", "maskable")})

    def test_favicon_ico_redirects_to_png(self) -> None:
        response = self.client.get("/favicon.ico")
        self.assertRedirects(response, "/static/home/images/tukibill-64.png", fetch_redirect_response=False)

    def test_icon_and_preview_files_exist(self) -> None:
        static_dir = Path(__file__).resolve().parent / "static" / "home"
        for name in (
            "images/og-card.png",
            "icons/apple-touch-icon.png",
            "icons/icon-192.png",
            "icons/icon-512.png",
            "icons/icon-maskable-512.png",
            "images/tukibill-604.webp",
            "images/tukibill-420.webp",
            "images/tukibill-104.webp",
            "images/tukibill-64.png",
            "images/itsbillw-logo-106.webp",
        ):
            with self.subTest(name=name):
                self.assertTrue((static_dir / name).is_file())


NETDATA_FIXTURE = Path(__file__).resolve().parent / "testdata" / "netdata_allmetrics.json"


def _netdata_charts() -> dict[str, Any]:
    charts: dict[str, Any] = json.loads(NETDATA_FIXTURE.read_text())
    return charts


class PiVitalsParseTests(TestCase):
    """Netdata's allmetrics JSON becomes a handful of summary numbers."""

    def test_parse_reads_each_vital(self) -> None:
        vitals = parse(_netdata_charts())
        assert vitals.cpu_pct is not None and round(vitals.cpu_pct, 1) == 12.1  # everything but idle
        assert vitals.temp_c == 46.738  # the CPU sensor, not the RP1 chip
        assert vitals.mem_used_gb is not None and round(vitals.mem_used_gb, 2) == 2.42
        assert vitals.mem_total_gb is not None and round(vitals.mem_total_gb) == 8
        assert vitals.uptime_label == "23 days"
        assert vitals.disk_used_pct is not None and round(vitals.disk_used_pct) == 7  # "/" only, not /boot
        assert vitals.disk_total_gb is not None and round(vitals.disk_total_gb) == 487
        assert vitals.net_in_mbps is not None and round(vitals.net_in_mbps, 2) == 0.41
        assert vitals.net_out_mbps is not None and round(vitals.net_out_mbps, 2) == 1.39  # sent is negative

    def test_parse_leaves_out_missing_vitals(self) -> None:
        charts = _netdata_charts()
        vitals = parse({"system.uptime": charts["system.uptime"]})
        assert vitals.uptime_s == 1987654
        assert vitals.cpu_pct is None and vitals.temp_c is None and vitals.disk_used_pct is None
        assert parse({}).empty

    def test_parse_reads_root_disk_by_newer_name(self) -> None:
        charts = _netdata_charts()
        charts["disk_space._"] = charts.pop("disk_space./")
        vitals = parse(charts)
        assert vitals.disk_used_pct is not None and round(vitals.disk_used_pct) == 7

    def test_host_fallbacks_fill_temperature_and_disk(self) -> None:
        """Netdata in Docker sees neither the host's / nor a sensor; read them from the host."""
        with tempfile.TemporaryDirectory() as root:
            for name, kind, milli in (
                ("thermal_zone0", "gpu-thermal", "39000"),
                ("thermal_zone1", "cpu-thermal", "51234"),
            ):
                zone = Path(root) / name
                zone.mkdir()
                (zone / "type").write_text(kind + "\n")
                (zone / "temp").write_text(milli + "\n")
            (Path(root) / "thermal_zone2").mkdir()  # unreadable zones are skipped
            usage = mock.Mock(total=500_000_000_000, used=90_000_000_000, free=410_000_000_000)
            with (
                mock.patch("home.vitals.THERMAL_ROOT", Path(root)),
                mock.patch("home.vitals.shutil.disk_usage", return_value=usage),
            ):
                vitals = with_host_fallbacks(Vitals(cpu_pct=9.0))
        assert vitals.temp_c == 51.234  # the CPU zone, not the GPU one
        assert vitals.disk_used_pct == 18.0
        assert vitals.disk_total_gb == 500.0
        assert vitals.cpu_pct == 9.0

    def test_host_fallbacks_keep_netdata_values(self) -> None:
        with mock.patch("home.vitals.shutil.disk_usage") as disk_usage:
            vitals = with_host_fallbacks(parse(_netdata_charts()))
        disk_usage.assert_not_called()
        assert vitals.temp_c == 46.738

    def test_host_fallbacks_without_sensors(self) -> None:
        with (
            tempfile.TemporaryDirectory() as root,
            mock.patch("home.vitals.THERMAL_ROOT", Path(root)),
            mock.patch("home.vitals.shutil.disk_usage", side_effect=OSError),
        ):
            vitals = with_host_fallbacks(Vitals(cpu_pct=9.0))
        assert vitals.temp_c is None and vitals.disk_used_pct is None

    def test_uptime_label_units(self) -> None:
        assert Vitals(uptime_s=86400).uptime_label == "1 day"
        assert Vitals(uptime_s=3 * 3600 + 5).uptime_label == "3 hours"
        assert Vitals(uptime_s=60).uptime_label == "1 minute"
        assert Vitals(uptime_s=20).uptime_label == "just now"
        assert Vitals().uptime_label is None


@override_settings(NETDATA_URL="http://netdata.test:19999")
class PiVitalsTests(TestCase):
    """The About page's live vitals section, fetched from Netdata and cached briefly."""

    def setUp(self) -> None:
        cache.clear()
        self.addCleanup(cache.clear)

    def _ok(self) -> mock.MagicMock:
        response = mock.MagicMock()
        response.json.return_value = _netdata_charts()
        return response

    def test_get_vitals_is_cached(self) -> None:
        with mock.patch("home.vitals.requests.get", return_value=self._ok()) as get:
            first, second = get_vitals(), get_vitals()
        assert first == second and first is not None
        get.assert_called_once()
        assert get.call_args.args[0] == "http://netdata.test:19999/api/v1/allmetrics"

    def test_get_vitals_uses_host_fallbacks(self) -> None:
        charts = {k: v for k, v in _netdata_charts().items() if k.startswith("system.")}
        response = mock.MagicMock()
        response.json.return_value = charts
        with (
            mock.patch("home.vitals.requests.get", return_value=response),
            mock.patch("home.vitals._host_temperature", return_value=50.0),
            mock.patch("home.vitals._host_disk", return_value=(18.0, 500.0)),
        ):
            vitals = get_vitals()
        assert vitals is not None
        assert (vitals.temp_c, vitals.disk_used_pct, vitals.disk_total_gb) == (50.0, 18.0, 500.0)

    def test_get_vitals_caches_failure(self) -> None:
        with mock.patch("home.vitals.requests.get", side_effect=requests.ConnectionError) as get:
            assert get_vitals() is None
            assert get_vitals() is None
        get.assert_called_once()

    def test_about_shows_live_vitals(self) -> None:
        with mock.patch("home.vitals.requests.get", return_value=self._ok()):
            response = self.client.get(reverse("home:about"))
        self.assertContains(response, "Right now on the Pi")
        self.assertContains(response, reverse("home:pi_vitals"))
        self.assertContains(response, "47°C")
        self.assertContains(response, "23 days")
        self.assertContains(response, "of the 487 GB SSD used")

    def test_vitals_partial_without_netdata(self) -> None:
        with mock.patch("home.vitals.requests.get", side_effect=requests.Timeout):
            response = self.client.get(reverse("home:pi_vitals"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "isn't sharing its vitals right now")

    def test_vitals_partial_only_shows_numbers(self) -> None:
        with mock.patch("home.vitals.requests.get", return_value=self._ok()):
            body = self.client.get(reverse("home:pi_vitals")).content.decode()
        for private in ("cpu_thermal", "rp1", "InOctets", "netdata.test"):
            assert private not in body

    @override_settings(NETDATA_URL="")
    def test_about_hides_section_when_disabled(self) -> None:
        with mock.patch("home.vitals.requests.get") as get:
            response = self.client.get(reverse("home:about"))
        self.assertNotContains(response, "Right now on the Pi")
        get.assert_not_called()


_FAKE_DUMP = """#!{python}
import json, os, stat, sys
from pathlib import Path

if sys.argv[1:] == ["--version"]:
    print(os.environ.get("FAKE_PG_DUMP_VERSION", "pg_dump (PostgreSQL) 17.2"))
    sys.exit(0)

passfile = os.environ.get("PGPASSFILE", "")
Path(os.environ["FAKE_DUMP_RECORD"]).write_text(json.dumps({{
    "argv": sys.argv[1:],
    "env": dict(os.environ),
    "passfile": passfile,
    "passfile_mode": stat.S_IMODE(os.stat(passfile).st_mode) if passfile else None,
    "passfile_text": Path(passfile).read_text() if passfile else None,
}}))
code = int(os.environ.get("FAKE_DUMP_EXIT", "0"))
if code:
    sys.stderr.write('FATAL:  password authentication failed for user "beara"\\n')
else:
    sys.stdout.write("-- dump of " + sys.argv[-1] + "\\n")
sys.exit(code)
"""


def _pg_dump_major(path: str) -> int | None:
    out = subprocess.run([path, "--version"], capture_output=True, text=True, check=False).stdout  # nosec B603
    found = re.search(r"\)\s*(\d+)", out)
    return int(found.group(1)) if found else None


class DatabaseBackupTests(TestCase):
    """home.backup: a gzipped pg_dump that keeps the password off the command line and out of the env."""

    PASSWORD = "p:ss\\zq9"  # pragma: allowlist secret
    DB = {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": "beara",
        "USER": "beara",
        "PASSWORD": PASSWORD,
        "HOST": "127.0.0.1",
        "PORT": "5432",
    }

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.backups = self.tmp / "backups"
        self._original_path = os.environ["PATH"]
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir()
        fake = bin_dir / "pg_dump"
        fake.write_text(_FAKE_DUMP.format(python=sys.executable))
        fake.chmod(0o755)
        self.record = self.tmp / "record.json"
        self.scratch = self.tmp / "scratch"  # where the passfile is made
        self.scratch.mkdir()
        scratch = mock.patch("tempfile.tempdir", str(self.scratch))
        scratch.start()
        self.addCleanup(scratch.stop)
        env = mock.patch.dict(
            os.environ,
            {"PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}", "FAKE_DUMP_RECORD": str(self.record)},
        )
        env.start()
        self.addCleanup(env.stop)

    def _backup(self, **kwargs: Any) -> Path:
        from home.backup import backup_database

        return backup_database(self.DB, self.backups, **kwargs)

    def test_writes_gzipped_dump_with_private_mode(self) -> None:
        import gzip
        import stat

        path = self._backup(now=datetime(2026, 12, 19, 12, 0, tzinfo=UTC))
        self.assertEqual(path, self.backups / "beara-20261219T120000Z.sql.gz")
        self.assertEqual(gzip.decompress(path.read_bytes()).decode(), "-- dump of beara\n")
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(self.backups.stat().st_mode), 0o700)

    def test_password_never_on_command_line_or_env(self) -> None:
        self._backup()
        record = json.loads(self.record.read_text())
        self.assertNotIn(self.PASSWORD, " ".join(record["argv"]))
        self.assertNotIn("zq9", " ".join(record["argv"]))
        self.assertFalse([k for k, v in record["env"].items() if "zq9" in v and k != "PGPASSFILE"])
        self.assertNotIn("PGPASSWORD", record["env"])
        self.assertTrue(record["passfile"])
        self.assertEqual(record["passfile_mode"], 0o600)
        self.assertFalse(Path(record["passfile"]).exists())

    def test_passfile_escapes_colon_and_backslash(self) -> None:
        self._backup()
        record = json.loads(self.record.read_text())
        self.assertEqual(record["passfile_text"], "127.0.0.1:5432:beara:beara:p\\:ss\\\\zq9\n")

    def test_passes_host_port_user_and_dbname(self) -> None:
        self._backup()
        argv = json.loads(self.record.read_text())["argv"]
        for flag, value in (("--host", "127.0.0.1"), ("--port", "5432"), ("--username", "beara")):
            self.assertEqual(argv[argv.index(flag) + 1], value)
        self.assertIn("--no-password", argv)
        self.assertEqual(argv[-1], "beara")

    def test_failed_dump_leaves_nothing(self) -> None:
        from home.backup import BackupFailed

        with mock.patch.dict(os.environ, {"FAKE_DUMP_EXIT": "1"}):
            with self.assertRaisesMessage(BackupFailed, "password authentication failed"):
                self._backup()
        self.assertEqual(list(self.backups.iterdir()), [])
        self.assertFalse(Path(json.loads(self.record.read_text())["passfile"]).exists())
        self.assertEqual(list(self.scratch.iterdir()), [])

    def test_keeps_newest_ten(self) -> None:
        self.backups.mkdir()
        for day in range(1, 13):
            (self.backups / f"beara-202612{day:02d}T000000Z.sql.gz").write_bytes(b"old")
        (self.backups / "notes.txt").write_text("keep me")
        newest = self._backup(now=datetime(2026, 12, 18, tzinfo=UTC))
        names = sorted(p.name for p in self.backups.iterdir())
        self.assertEqual(len(names), 11)  # ten dumps and notes.txt
        self.assertIn(newest.name, names)
        self.assertIn("notes.txt", names)
        self.assertNotIn("beara-20261201T000000Z.sql.gz", names)
        self.assertNotIn("beara-20261203T000000Z.sql.gz", names)
        self.assertIn("beara-20261204T000000Z.sql.gz", names)

    def test_refuses_non_postgres_engine(self) -> None:
        from home.backup import BackupFailed, backup_database

        with self.assertRaisesMessage(BackupFailed, "Postgres"):
            backup_database({"ENGINE": "django.db.backends.oracle", "NAME": "beara"}, self.backups)

    def test_missing_pg_dump(self) -> None:
        from home.backup import BackupFailed

        with mock.patch.dict(os.environ, {"PATH": ""}):
            with self.assertRaisesMessage(BackupFailed, "postgresql-client-17"):
                self._backup()

    def test_refuses_pg_dump_older_than_server(self) -> None:
        from home.backup import BackupFailed

        with (
            mock.patch.dict(os.environ, {"FAKE_PG_DUMP_VERSION": "pg_dump (PostgreSQL) 15.10"}),
            mock.patch("home.backup._server_version_num", return_value=170002),
        ):
            with self.assertRaises(BackupFailed) as caught:
                self._backup()
        self.assertIn("15", str(caught.exception))
        self.assertIn("17", str(caught.exception))
        self.assertFalse(self.record.exists())  # no dump ran
        self.assertFalse(self.backups.exists() and list(self.backups.iterdir()))

    def _assert_failed_cleanly(self) -> None:
        self.assertFalse(self.backups.exists() and list(self.backups.iterdir()))
        self.assertEqual(list(self.scratch.iterdir()), [])  # no passfile left behind

    def test_database_down_is_a_backup_failure(self) -> None:
        from django.db import OperationalError

        from home.backup import BackupFailed

        with mock.patch("home.backup._server_version_num", side_effect=OperationalError("down")):
            with self.assertRaisesMessage(BackupFailed, "down"):
                self._backup()
        self._assert_failed_cleanly()

    def test_pg_dump_that_cannot_run_is_a_backup_failure(self) -> None:
        from home.backup import BackupFailed

        (self.tmp / "bin" / "pg_dump").chmod(0o644)  # no exec bit, so which() skips it...
        with mock.patch("home.backup.shutil.which", return_value=str(self.tmp / "bin" / "pg_dump")):
            with self.assertRaisesMessage(BackupFailed, "could not run"):  # ...but the path is given anyway
                self._backup()
        self._assert_failed_cleanly()

    def test_pg_dump_that_cannot_start_the_dump_is_a_backup_failure(self) -> None:
        from home.backup import BackupFailed

        with mock.patch("home.backup.subprocess.Popen", side_effect=PermissionError("denied")):
            with self.assertRaisesMessage(BackupFailed, "denied"):
                self._backup()
        self._assert_failed_cleanly()

    def test_accepts_pg_dump_newer_than_server(self) -> None:
        with (
            mock.patch.dict(os.environ, {"FAKE_PG_DUMP_VERSION": "pg_dump (PostgreSQL) 18.1"}),
            mock.patch("home.backup._server_version_num", return_value=170002),
        ):
            self.assertTrue(self._backup().exists())

    def test_real_dump_of_test_database(self) -> None:
        import gzip

        real = shutil.which("pg_dump", path=self._original_path)
        if not real:
            raise unittest.SkipTest("pg_dump is not installed")
        with connection.cursor() as cursor:
            server_major = cursor.connection.info.server_version // 10000
        client_major = _pg_dump_major(real)
        if client_major is None or client_major < server_major:
            self.skipTest(f"local pg_dump {client_major} is older than the Postgres {server_major} server")
        from home.backup import backup_database

        with mock.patch.dict(os.environ, {"PATH": self._original_path}):
            path = backup_database(dict(connection.settings_dict), self.backups)
        self.assertIn("CREATE TABLE public.learning_learningdocument", gzip.decompress(path.read_bytes()).decode())

    def test_command_reports_a_failed_backup_as_a_command_error(self) -> None:
        from django.core.management import CommandError, call_command

        from home.backup import BackupFailed

        failure = BackupFailed("pg_dump exited with 1: password authentication failed")
        with (
            mock.patch("home.management.commands.backup_db.backup_database", side_effect=failure),
            self.assertRaisesMessage(CommandError, "password authentication failed"),
        ):
            call_command("backup_db", dir=str(self.backups))


_FAKE_RCLONE = """#!{python}
import json, os, shutil, sys
from pathlib import Path

args = sys.argv[1:]
with open(os.environ["FAKE_RCLONE_RECORD"], "a") as f:
    env = {{k: v for k, v in os.environ.items() if k.startswith("RCLONE_")}}
    f.write(json.dumps({{"argv": args, "env": env}}) + "\\n")
if os.environ.get("FAKE_RCLONE_FAIL_ON") == args[0]:
    sys.stderr.write("ERROR : Failed to copy: AccessDenied\\n")
    sys.exit(int(os.environ.get("FAKE_RCLONE_FAIL_CODE", "1")))
root = Path(os.environ.get("FAKE_RCLONE_ROOT", "/nonexistent"))

def local(remote_path):
    return root / remote_path.split(":", 1)[1].split("/", 1)[1]

if args[0] == "lsf":
    folder = local(args[1])
    if not folder.is_dir():
        sys.exit(3)
    if "--dirs-only" in args:
        for p in sorted(q for q in folder.iterdir() if q.is_dir()):
            print(p.name + "/")
    else:
        for p in sorted(folder.glob("*.sql.gz")):
            print(p.name)
elif args[0] == "copyto":
    shutil.copyfile(local(args[1]), args[2])
elif args[0] == "purge":
    shutil.rmtree(local(args[1]))
"""


class _FakeRcloneMixin:
    """A fake rclone on PATH that records each call (argv and RCLONE_* env) and serves a local "remote"."""

    REMOTE = "offsite:beara"

    def _install_fake_rclone(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)  # type: ignore[attr-defined]
        self.tmp = Path(tmp.name)
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir()
        fake = bin_dir / "rclone"
        fake.write_text(_FAKE_RCLONE.format(python=sys.executable))
        fake.chmod(0o755)
        self.record = self.tmp / "rclone.jsonl"
        self.remote_root = self.tmp / "remote"
        (self.remote_root / "db").mkdir(parents=True)
        env = mock.patch.dict(
            os.environ,
            {
                "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
                "FAKE_RCLONE_RECORD": str(self.record),
                "FAKE_RCLONE_ROOT": str(self.remote_root),
            },
        )
        env.start()
        self.addCleanup(env.stop)  # type: ignore[attr-defined]

    def _calls(self) -> list[dict[str, Any]]:
        if not self.record.exists():
            return []
        return [json.loads(line) for line in self.record.read_text().splitlines()]


STORE_ENV = {
    "S3_ENDPOINT": "http://127.0.0.1:3900",
    "S3_ACCESS_KEY": "GKaccess",
    "S3_SECRET_KEY": "store-secret-zq9",  # pragma: allowlist secret
    "S3_REGION": "garage",
    "S3_FOOTBALL_BUCKET": "football",
    "S3_LEARNING_BUCKET": "learning",
}


class OffsiteBackupTests(_FakeRcloneMixin, TestCase):
    """home.offsite.copy_offsite: dumps and both buckets to the rclone remote, never deleting a live copy."""

    def setUp(self) -> None:
        self._install_fake_rclone()
        self.backups = self.tmp / "backups"
        self.backups.mkdir()
        (self.backups / "beara-20261221T043000Z.sql.gz").write_bytes(b"dump")
        store = mock.patch.dict(os.environ, STORE_ENV)
        store.start()
        self.addCleanup(store.stop)

    def _copy(self) -> str:
        from home.offsite import copy_offsite

        return copy_offsite(self.REMOTE, self.backups, now=datetime(2026, 12, 21, 4, 30, tzinfo=UTC))

    def test_copies_dumps_then_each_bucket_then_prunes_old_dumps(self) -> None:
        self._copy()
        argvs = [c["argv"] for c in self._calls()]
        self.assertEqual(argvs[0][:3], ["copy", str(self.backups), "offsite:beara/db"])
        self.assertIn("*.sql.gz", argvs[0])
        self.assertEqual(argvs[1][:3], ["copy", "bearastore:learning", "offsite:beara/learning"])
        self.assertEqual(argvs[2][:3], ["copy", "bearastore:football", "offsite:beara/football"])
        self.assertEqual(argvs[3][:2], ["delete", "offsite:beara/db"])
        self.assertEqual(argvs[3][argvs[3].index("--min-age") + 1], "90d")
        self.assertEqual(argvs[4][:3], ["lsf", "offsite:beara/replaced", "--dirs-only"])
        self.assertEqual(len(argvs), 5)  # nothing under replaced/ yet, so nothing to purge

    def test_replaced_folders_are_pruned_by_the_date_in_their_name_not_file_age(self) -> None:
        """A replaced file keeps its old modification time; pruning by file age would delete it at once."""
        old = self.remote_root / "replaced" / "20260901T043000Z" / "learning"
        recent = self.remote_root / "replaced" / "20261220T043000Z" / "learning"
        for folder in (old, recent):
            folder.mkdir(parents=True)
            (folder / "doc.txt").write_text("previous version")
        os.utime(recent / "doc.txt", (0, 0))  # modified in 1970, replaced yesterday
        self._copy()
        self.assertFalse(old.parent.exists())
        self.assertTrue((recent / "doc.txt").exists())
        purges = [c["argv"] for c in self._calls() if c["argv"][0] == "purge"]
        self.assertEqual(purges, [["purge", "offsite:beara/replaced/20260901T043000Z"]])

    def test_never_syncs_so_a_wiped_bucket_cannot_wipe_the_backup(self) -> None:
        self._copy()
        self.assertFalse([c for c in self._calls() if c["argv"][0] in ("sync", "move")])
        deletes = [c["argv"] for c in self._calls() if c["argv"][0] == "delete"]
        self.assertEqual([d[1] for d in deletes], ["offsite:beara/db"])  # only dumps are pruned by age

    def test_replaced_files_are_kept_under_a_dated_folder(self) -> None:
        self._copy()
        learning = self._calls()[1]["argv"]
        replaced = learning[learning.index("--backup-dir") + 1]
        self.assertEqual(replaced, "offsite:beara/replaced/20261221T043000Z/learning")

    def test_store_keys_reach_rclone_only_through_its_environment(self) -> None:
        self._copy()
        calls = self._calls()
        self.assertFalse([c for c in calls if any("zq9" in a or "GKaccess" in a for a in c["argv"])])
        env = calls[1]["env"]
        self.assertEqual(env["RCLONE_CONFIG_BEARASTORE_TYPE"], "s3")
        self.assertEqual(env["RCLONE_CONFIG_BEARASTORE_ENDPOINT"], "http://127.0.0.1:3900")
        self.assertEqual(env["RCLONE_CONFIG_BEARASTORE_SECRET_ACCESS_KEY"], STORE_ENV["S3_SECRET_KEY"])
        self.assertEqual(env["RCLONE_CONFIG_BEARASTORE_REGION"], "garage")
        self.assertEqual(env["RCLONE_CONFIG_BEARASTORE_FORCE_PATH_STYLE"], "true")

    def test_a_failed_copy_is_an_offsite_failure_with_rclones_message(self) -> None:
        from home.offsite import OffsiteFailed

        with mock.patch.dict(os.environ, {"FAKE_RCLONE_FAIL_ON": "copy"}):
            with self.assertRaisesMessage(OffsiteFailed, "AccessDenied"):
                self._copy()
        self.assertEqual(len(self._calls()), 1)  # stops at the first failure

    def test_pruning_a_folder_that_does_not_exist_yet_is_fine(self) -> None:
        """rclone exits 3 ("directory not found") when replaced/ doesn't exist yet, as on the first run."""
        with mock.patch.dict(os.environ, {"FAKE_RCLONE_FAIL_ON": "delete", "FAKE_RCLONE_FAIL_CODE": "3"}):
            self._copy()
        self.assertEqual(len(self._calls()), 5)

    def test_missing_rclone(self) -> None:
        from home.offsite import OffsiteFailed

        with mock.patch.dict(os.environ, {"PATH": ""}):
            with self.assertRaisesMessage(OffsiteFailed, "apt install rclone"):
                self._copy()

    def test_an_unconfigured_store_fails_before_copying_anything(self) -> None:
        from home.offsite import OffsiteFailed

        with mock.patch.dict(os.environ, {"S3_ENDPOINT": "", "MINIO_ENDPOINT": ""}):
            with self.assertRaisesMessage(OffsiteFailed, "S3_ENDPOINT"):
                self._copy()
        self.assertEqual(self._calls(), [])

    @mock.patch("home.management.commands.offsite_backup.notify")
    @mock.patch("home.management.commands.offsite_backup.push")
    @mock.patch("home.management.commands.offsite_backup.backup_database")
    def test_command_dumps_copies_and_pushes_up(self, dump: Any, push: Any, notify: Any) -> None:
        dump.return_value = self.backups / "beara-20261221T043000Z.sql.gz"
        out = io.StringIO()
        with override_settings(BACKUP_REMOTE=self.REMOTE):
            call_command("offsite_backup", dir=str(self.backups), stdout=out)
        dump.assert_called_once()
        self.assertEqual(push.call_args.args[0], "up")
        self.assertEqual(push.call_args.kwargs["url_env"], "BACKUP_PUSH_URL")
        notify.assert_not_called()
        self.assertIn("offsite:beara", out.getvalue())

    @mock.patch("home.management.commands.offsite_backup.notify")
    @mock.patch("home.management.commands.offsite_backup.push")
    @mock.patch("home.management.commands.offsite_backup.backup_database")
    def test_command_failure_pushes_down_alerts_and_errors(self, dump: Any, push: Any, notify: Any) -> None:
        from django.core.management import CommandError

        dump.return_value = self.backups / "beara-20261221T043000Z.sql.gz"
        with (
            override_settings(BACKUP_REMOTE=self.REMOTE),
            mock.patch.dict(os.environ, {"FAKE_RCLONE_FAIL_ON": "copy"}),
            self.assertRaisesMessage(CommandError, "AccessDenied"),
        ):
            call_command("offsite_backup", dir=str(self.backups), stdout=io.StringIO())
        self.assertEqual(push.call_args.args[0], "down")
        self.assertIn("AccessDenied", notify.call_args.args[0])

    @mock.patch("home.management.commands.offsite_backup.notify")
    @mock.patch("home.management.commands.offsite_backup.push")
    @mock.patch("home.management.commands.offsite_backup.backup_database", side_effect=MemoryError("boom"))
    def test_command_alerts_on_an_unexpected_error_too(self, _dump: Any, push: Any, notify: Any) -> None:
        with override_settings(BACKUP_REMOTE=self.REMOTE), self.assertRaises(MemoryError):
            call_command("offsite_backup", dir=str(self.backups), stdout=io.StringIO())
        self.assertEqual(push.call_args.args[0], "down")
        self.assertIn("boom", notify.call_args.args[0])

    @mock.patch("home.management.commands.offsite_backup.notify")
    @mock.patch("home.management.commands.offsite_backup.push")
    def test_command_needs_a_remote(self, push: Any, notify: Any) -> None:
        from django.core.management import CommandError

        with override_settings(BACKUP_REMOTE=""), self.assertRaisesMessage(CommandError, "BACKUP_REMOTE"):
            call_command("offsite_backup", dir=str(self.backups), stdout=io.StringIO())
        self.assertEqual(push.call_args.args[0], "down")


class RestoreTestTests(_FakeRcloneMixin, TransactionTestCase):
    """home.offsite.restore_latest: the newest off-site dump loads into a scratch database and holds data.

    Real pg_dump and psql against the test server; only rclone is faked."""

    def setUp(self) -> None:
        import psycopg

        self._install_fake_rclone()
        real = shutil.which("pg_dump", path=os.environ["PATH"])
        if real is None or not shutil.which("psql"):
            self.skipTest("the Postgres client tools are not installed")
        assert real is not None
        with connection.cursor() as cursor:
            server_major = cursor.connection.info.server_version // 10000
        client_major = _pg_dump_major(real)
        if client_major is None or client_major < server_major:
            self.skipTest(f"local pg_dump {client_major} is older than the Postgres {server_major} server")
        self.live = dict(connection.settings_dict)
        self.scratch_name = f"{self.live['NAME']}_restore_test"
        self.conninfo = psycopg.conninfo.make_conninfo(
            host=self.live["HOST"] or None,
            port=self.live["PORT"] or None,
            user=self.live["USER"],
            password=self.live["PASSWORD"],
            dbname=self.live["NAME"],
        )
        with psycopg.connect(self.conninfo, autocommit=True) as conn:
            conn.execute(f'DROP DATABASE IF EXISTS "{self.scratch_name}"')
            conn.execute(f'CREATE DATABASE "{self.scratch_name}"')
            conn.execute(f"COMMENT ON DATABASE \"{self.scratch_name}\" IS 'beara restore test scratch'")
        self.addCleanup(self._drop_scratch)
        get_user_model().objects.create_user("bill", "b@example.com", "pw-1")
        League.objects.get_or_create(id=39, defaults={"name": "Premier League", "order": 0})
        # Earlier tests may have published a real serving schema, which later tests read: add one
        # publish_log row and remove it again, and drop the schema only if this test created it.
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT EXISTS (SELECT 1 FROM pg_catalog.pg_class c"
                " JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace"
                " WHERE n.nspname = 'serving' AND c.relname = 'publish_log')"
            )
            existed = cursor.fetchone()[0]
            if not existed:
                cursor.execute("CREATE SCHEMA serving")
                cursor.execute(
                    "CREATE TABLE serving.publish_log (id bigserial PRIMARY KEY, run_id text NOT NULL,"
                    " rows jsonb NOT NULL, seconds double precision NOT NULL)"
                )
            cursor.execute(
                "INSERT INTO serving.publish_log (run_id, rows, seconds) VALUES ('restore-test', '{}', 0) RETURNING id"
            )
            row_id = cursor.fetchone()[0]
            cursor.execute("SELECT count(*) FROM serving.publish_log")
            self.publishes = cursor.fetchone()[0]
        self.addCleanup(self._undo_serving, existed, row_id)

    def _undo_serving(self, existed: bool, row_id: int) -> None:
        with connection.cursor() as cursor:
            if existed:
                cursor.execute("DELETE FROM serving.publish_log WHERE id = %s", [row_id])
            else:
                cursor.execute("DROP SCHEMA serving CASCADE")

    def _drop_scratch(self) -> None:
        import psycopg

        with psycopg.connect(self.conninfo, autocommit=True) as conn:
            conn.execute(f'DROP DATABASE IF EXISTS "{self.scratch_name}" WITH (FORCE)')

    def _dump(self, when: datetime) -> Path:
        from home.backup import backup_database

        return backup_database(self.live, self.remote_root / "db", now=when)

    def _scratch_tables(self) -> list[str]:
        import psycopg

        info = psycopg.conninfo.make_conninfo(self.conninfo, dbname=self.scratch_name)
        with psycopg.connect(info) as conn:
            rows = conn.execute(
                "SELECT table_schema || '.' || table_name FROM information_schema.tables"
                " WHERE table_schema NOT IN ('pg_catalog', 'information_schema')"
            ).fetchall()
        return [r[0] for r in rows]

    def _restore(self, now: datetime, **kwargs: Any) -> str:
        from home.offsite import restore_latest

        return restore_latest(self.REMOTE, self.live, self.scratch_name, now=now, **kwargs)

    def test_the_newest_dump_restores_with_its_data_and_the_scratch_db_is_emptied(self) -> None:
        self._dump(datetime(2026, 12, 19, 4, 30, tzinfo=UTC))
        (self.remote_root / "db" / "beara-20261218T043000Z.sql.gz").write_bytes(b"not a dump")  # older, ignored
        newest = self._dump(datetime(2026, 12, 20, 4, 30, tzinfo=UTC))
        summary = self._restore(datetime(2026, 12, 20, 12, 0, tzinfo=UTC))
        self.assertIn(newest.name, summary)
        self.assertIn("1 users", summary)
        self.assertIn(f"{self.publishes} publishes", summary)
        self.assertEqual(self._scratch_tables(), [])
        self.assertEqual([c["argv"][0] for c in self._calls()], ["lsf", "copyto"])

    def test_a_stale_newest_dump_fails(self) -> None:
        from home.offsite import OffsiteFailed

        self._dump(datetime(2026, 12, 10, 4, 30, tzinfo=UTC))
        with self.assertRaisesMessage(OffsiteFailed, "old"):
            self._restore(datetime(2026, 12, 20, 12, 0, tzinfo=UTC))

    def test_no_dumps_fails(self) -> None:
        from home.offsite import OffsiteFailed

        with self.assertRaisesMessage(OffsiteFailed, "no dumps"):
            self._restore(datetime(2026, 12, 20, 12, 0, tzinfo=UTC))

    def test_a_broken_dump_fails_and_leaves_the_scratch_db_empty(self) -> None:
        import gzip

        from home.offsite import OffsiteFailed

        (self.remote_root / "db" / "beara-20261220T043000Z.sql.gz").write_bytes(
            gzip.compress(b"CREATE TABLE public.half (id int);\nTHIS IS NOT SQL;\n")
        )
        with self.assertRaisesMessage(OffsiteFailed, "psql"):
            self._restore(datetime(2026, 12, 20, 12, 0, tzinfo=UTC))
        self.assertEqual(self._scratch_tables(), [])

    def test_a_missing_scratch_database_is_a_restore_failure_that_says_how_to_create_it(self) -> None:
        from home.offsite import OffsiteFailed, restore_latest

        self._dump(datetime(2026, 12, 20, 4, 30, tzinfo=UTC))
        self._drop_scratch()
        with self.assertRaisesMessage(OffsiteFailed, "createdb"):
            restore_latest(self.REMOTE, self.live, self.scratch_name, now=datetime(2026, 12, 20, 12, 0, tzinfo=UTC))

    def test_a_truncated_dump_is_a_restore_failure(self) -> None:
        from home.offsite import OffsiteFailed

        whole = self._dump(datetime(2026, 12, 20, 4, 30, tzinfo=UTC))
        whole.write_bytes(whole.read_bytes()[: len(whole.read_bytes()) // 2])
        with self.assertRaisesMessage(OffsiteFailed, "could not read"):
            self._restore(datetime(2026, 12, 20, 12, 0, tzinfo=UTC))

    def test_a_database_not_marked_as_scratch_is_never_emptied(self) -> None:
        import psycopg

        from home.offsite import OffsiteFailed

        self._dump(datetime(2026, 12, 20, 4, 30, tzinfo=UTC))
        info = psycopg.conninfo.make_conninfo(self.conninfo, dbname=self.scratch_name)
        with psycopg.connect(self.conninfo, autocommit=True) as conn:
            conn.execute(f'COMMENT ON DATABASE "{self.scratch_name}" IS NULL')
        with psycopg.connect(info, autocommit=True) as conn:
            conn.execute("CREATE TABLE precious (id int)")
        with self.assertRaisesMessage(OffsiteFailed, "beara restore test scratch"):
            self._restore(datetime(2026, 12, 20, 12, 0, tzinfo=UTC))
        self.assertEqual(self._scratch_tables(), ["public.precious"])

    def test_refuses_to_restore_over_the_live_database(self) -> None:
        from home.offsite import OffsiteFailed, restore_latest

        with self.assertRaisesMessage(OffsiteFailed, "live database"):
            restore_latest(self.REMOTE, self.live, self.live["NAME"])
        self.assertEqual(self._calls(), [])

    @mock.patch("home.management.commands.restore_test.notify")
    @mock.patch("home.management.commands.restore_test.push")
    @mock.patch("home.management.commands.restore_test.restore_latest", side_effect=MemoryError("boom"))
    def test_command_alerts_on_an_unexpected_error_too(self, _restore: Any, push: Any, notify: Any) -> None:
        with override_settings(BACKUP_REMOTE=self.REMOTE), self.assertRaises(MemoryError):
            call_command("restore_test", stdout=io.StringIO())
        self.assertEqual(push.call_args.args[0], "down")
        self.assertIn("boom", notify.call_args.args[0])

    @mock.patch("home.management.commands.restore_test.notify")
    @mock.patch("home.management.commands.restore_test.push")
    def test_command_pushes_up_on_success_and_down_on_failure(self, push: Any, notify: Any) -> None:
        from django.core.management import CommandError

        with override_settings(BACKUP_REMOTE=self.REMOTE, RESTORE_TEST_DB_NAME=self.scratch_name):
            with self.assertRaisesMessage(CommandError, "no dumps"):
                call_command("restore_test", stdout=io.StringIO())
            self.assertEqual(push.call_args.args[0], "down")
            self.assertEqual(push.call_args.kwargs["url_env"], "RESTORE_TEST_PUSH_URL")
            self.assertIn("no dumps", notify.call_args.args[0])
            self._dump(datetime.now(UTC))
            call_command("restore_test", stdout=io.StringIO())
        self.assertEqual(push.call_args.args[0], "up")


def _broken_view(request):
    raise RuntimeError("boom from a broken view")


urlpatterns = [url_path("broken/", _broken_view)]


class LoggingTests(TestCase):
    """Production logging: errors reach stderr (journald) with DEBUG off."""

    def _capture(self, logger_name: str) -> io.StringIO:
        """Point the stream handlers that serve ``logger_name`` at a buffer for this test."""
        import logging

        out = io.StringIO()
        logger: logging.Logger | None = logging.getLogger(logger_name)
        handlers = []
        while logger is not None:
            handlers += [h for h in logger.handlers if isinstance(h, logging.StreamHandler)]
            logger = logger.parent if logger.propagate else None
        for handler in handlers:
            old = handler.setStream(out)
            self.addCleanup(handler.setStream, old)
        return out

    @override_settings(DEBUG=False, ROOT_URLCONF="home.tests")
    def test_server_error_is_logged_with_its_traceback(self) -> None:
        out = self._capture("django.request")
        self.client.raise_request_exception = False
        response = self.client.get("/broken/")
        self.assertEqual(response.status_code, 500)
        self.assertIn("Internal Server Error: /broken/", out.getvalue())
        self.assertIn("RuntimeError: boom from a broken view", out.getvalue())
        self.assertIn("Traceback", out.getvalue())

    def test_app_info_messages_are_logged(self) -> None:
        import logging

        out = self._capture("data.tasks")
        logging.getLogger("data.tasks").info("Starting football pipeline task")
        self.assertIn("Starting football pipeline task", out.getvalue())


def _authenticate(**credentials: Any) -> Any:
    """authenticate() as a sign-in form calls it: with the request, which the lockout backend needs."""
    from django.test import RequestFactory

    return authenticate(RequestFactory().post("/learning/login/"), **credentials)


class LoginThrottleTests(TestCase):
    """django-axes: five failed sign-ins for one username from one address lock both login pages."""

    password = "s3cret-pass"  # pragma: allowlist secret
    wrong_password = "wrong"  # pragma: allowlist secret

    def setUp(self) -> None:
        self.user = get_user_model().objects.create_user("bill", "b@example.com", self.password)
        self.login_url = reverse("learning:login")

    def _fail(self, username: str = "bill", times: int = 1, **headers: str) -> Any:
        response = None
        for _ in range(times):
            response = self.client.post(
                self.login_url,
                {"username": username, "password": self.wrong_password},
                **headers,
            )
        return response

    def _sign_in(self, username: str = "bill", url: str | None = None, **headers: str) -> Any:
        return self.client.post(url or self.login_url, {"username": username, "password": self.password}, **headers)

    def test_four_failures_still_allow_the_right_password(self) -> None:
        self.assertEqual(self._fail(times=4).status_code, 200)
        self.assertEqual(self._sign_in().status_code, 302)

    def test_the_fifth_failure_locks_even_the_right_password(self) -> None:
        response = self._fail(times=5)
        self.assertEqual(response.status_code, 429)
        self.assertContains(response, "Too many failed sign-ins", status_code=429)
        self.assertEqual(self._sign_in().status_code, 429)

    def test_username_case_does_not_dodge_the_lock(self) -> None:
        for name in ("bill", "Bill", "BILL", "bIll", "biLL"):
            self._fail(name)
        self.assertEqual(self._sign_in("Bill").status_code, 429)

    def test_the_lock_covers_the_admin_login_too(self) -> None:
        self.user.is_staff = True
        self.user.save()
        self._fail(times=5)
        self.assertEqual(self._sign_in(url=reverse("admin:login")).status_code, 429)

    def test_other_users_are_not_locked(self) -> None:
        get_user_model().objects.create_user("ann", "a@example.com", self.password)
        self._fail(times=5)
        self.assertEqual(self._sign_in("ann").status_code, 302)

    def test_a_success_clears_earlier_failures(self) -> None:
        self._fail(times=4)
        self.assertEqual(self._sign_in().status_code, 302)
        self.client.logout()
        self._fail(times=4)
        self.assertEqual(self._sign_in().status_code, 302)

    @override_settings(TRUST_X_REAL_IP=True)
    def test_behind_nginx_the_lock_is_per_client_address(self) -> None:
        self._fail(times=5, HTTP_X_REAL_IP="203.0.113.7")
        self.assertEqual(self._sign_in(HTTP_X_REAL_IP="203.0.113.7").status_code, 429)
        self.assertEqual(self._sign_in(HTTP_X_REAL_IP="198.51.100.2").status_code, 302)

    def test_the_header_is_ignored_unless_trusted(self) -> None:
        from django.test import RequestFactory

        from home.throttle import client_ip

        request = RequestFactory().post("/", HTTP_X_REAL_IP="203.0.113.7", REMOTE_ADDR="10.0.0.1")
        self.assertEqual(client_ip(request), "10.0.0.1")
        with self.settings(TRUST_X_REAL_IP=True):
            self.assertEqual(client_ip(request), "203.0.113.7")

    def _age_attempts(self, minutes: int) -> None:
        from datetime import timedelta

        from axes.models import AccessAttempt
        from django.db.models import F

        AccessAttempt.objects.update(attempt_time=F("attempt_time") - timedelta(minutes=minutes))

    def test_the_lock_lifts_after_fifteen_minutes(self) -> None:
        self._fail(times=5)
        self._age_attempts(14)
        self.assertEqual(self._sign_in().status_code, 429)
        self._age_attempts(2)
        self.assertEqual(self._sign_in().status_code, 302)

    def test_trying_again_while_locked_does_not_restart_the_fifteen_minutes(self) -> None:
        self._fail(times=5)
        self._age_attempts(10)
        self._fail()  # still locked out
        self._age_attempts(6)
        self.assertEqual(self._sign_in().status_code, 302)


class CaseInsensitiveLoginTests(TestCase):
    password = "s3cret-pass"  # pragma: allowlist secret

    def test_login_ignores_username_case(self) -> None:
        user = get_user_model().objects.create_user("bill", "b@example.com", self.password)
        self.assertEqual(_authenticate(username="Bill", password=self.password), user)
        self.assertEqual(_authenticate(username="bill", password=self.password), user)
        self.assertIsNone(_authenticate(username="Bill", password="wrong"))  # pragma: allowlist secret

    def test_login_refuses_ambiguous_case_duplicates(self) -> None:
        User = get_user_model()
        # The unique index makes such duplicates impossible; drop it (DDL rolls back with the test)
        # to check the backend's own refusal, kept as defence in depth.
        with connection.cursor() as cursor:
            cursor.execute("DROP INDEX auth_user_username_lower_uniq")
        User.objects.create_user("bill", "b@example.com", self.password)
        User.objects.create_user("BILL", "b2@example.com", self.password)
        with mock.patch("home.auth_backends.UserModel.set_password") as hasher:
            self.assertIsNone(_authenticate(username="Bill", password=self.password))
        hasher.assert_called_once()

    def test_usernames_unique_ignoring_case_in_database(self) -> None:
        User = get_user_model()
        User.objects.create_user("bill", "b@example.com", self.password)
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user("Bill", "b2@example.com", self.password)

    def test_backend_hides_password_from_error_reports(self) -> None:
        # Django's wrapper sets the marker when the method runs; coroutines are registered by code location.
        backend = CaseInsensitiveModelBackend()
        backend.authenticate(None, username="nobody", password=self.password)
        self.assertEqual(CaseInsensitiveModelBackend.authenticate.sensitive_variables, ("password",))
        code = CaseInsensitiveModelBackend.aauthenticate.__code__
        key = hash(f"{code.co_filename}:{code.co_firstlineno}")
        self.assertEqual(coroutine_functions_to_sensitive_variables.get(key), ("password",))

    def test_async_login_ignores_username_case(self) -> None:
        user = get_user_model().objects.create_user("bill", "b@example.com", self.password)
        found = async_to_sync(CaseInsensitiveModelBackend().aauthenticate)(
            None, username="Bill", password=self.password
        )
        self.assertEqual(found, user)

    def test_login_refuses_inactive_user(self) -> None:
        get_user_model().objects.create_user("gone", "g@example.com", self.password, is_active=False)
        self.assertIsNone(_authenticate(username="Gone", password=self.password))

    def test_unknown_user_still_runs_the_password_hasher(self) -> None:
        with mock.patch("home.auth_backends.UserModel.set_password") as hasher:
            self.assertIsNone(_authenticate(username="nobody", password=self.password))
        hasher.assert_called_once()


class DbCountsTests(TestCase):
    def test_counts_every_concrete_model(self) -> None:
        User = get_user_model()
        before = model_counts()
        User.objects.create_user("alice", "a@example.com", "pw-1")
        User.objects.create_user("bob", "b@example.com", "pw-2")
        after = model_counts()
        for label in ("auth.User", "learning.LearningDocument", "data.League", "auth.User_groups"):
            self.assertIn(label, after)
        # Fixture reads the pipeline's serving table (managed = False): not Django's to count or move.
        self.assertNotIn("data.Fixture", after)
        self.assertTrue(all(isinstance(n, int) for n in after.values()))
        self.assertEqual(after["auth.User"], User.objects.count())
        self.assertEqual(after["auth.User"], before["auth.User"] + 2)

    def test_command_prints_sorted_json(self) -> None:
        out = io.StringIO()
        call_command("db_counts", stdout=out)
        parsed = json.loads(out.getvalue())
        self.assertEqual(list(parsed), sorted(parsed))
        self.assertEqual(parsed, model_counts())


class CutoverRoundTripTests(TransactionTestCase):
    def test_dump_and_load_round_trip_keeps_counts_and_sequences(self) -> None:
        from django.contrib.admin.models import ADDITION, LogEntry
        from django.contrib.auth.models import Group, Permission
        from django.contrib.contenttypes.models import ContentType
        from learning.models import (
            LearningActivity,
            LearningDirectory,
            LearningDocument,
            LearningInvite,
            LearningStarred,
            LearningTag,
        )

        User = get_user_model()
        # Football data lives in the pipeline's serving tables, not in what the cutover moves.
        League.objects.create(id=990001, name="Cutover League", order=1)
        Season.objects.create(api_year=1999, display="1999/00")
        # A deleted user leaves a gap, so ids on the live site are not 1, 2, 3...
        User.objects.create_user("gone", "g@example.com", "pw-0").delete()
        user = User.objects.create_user("bill", "b@example.com", "pw-1")
        self.assertGreater(user.pk, 1)
        folder = LearningDirectory.objects.create(owner=user, name="Notes")
        tag = LearningTag.objects.create(owner=user, name="Spanish")
        doc = LearningDocument.objects.create(
            owner=user,
            directory=folder,
            title="Verbs",
            original_filename="verbs.md",
            content_type=LearningDocument.ContentType.MARKDOWN,
            storage_key="docs/verbs.md",
        )
        doc.tags.add(tag)
        LearningInvite.objects.create(email="x@example.com", created_by=user)
        PipelineRun.objects.create(league_id=1, season_year=2025, source="cli")
        LearningActivity.objects.create(user=user, document=doc, last_page=3)
        LearningStarred.objects.create(user=user, document=doc)
        permission = Permission.objects.get(codename="view_user")
        group = Group.objects.create(name="Learners")
        group.permissions.add(permission)
        user.groups.add(group)
        user.user_permissions.add(permission)
        LogEntry.objects.create(
            user=user,
            content_type=ContentType.objects.get_for_model(User),
            object_id=str(user.pk),
            object_repr="bill",
            action_flag=ADDITION,
        )

        user_pk_before = user.pk
        through = LearningDocument.tags.through
        before = model_counts()
        before_links = through.objects.count()
        self.assertEqual(before_links, 1)

        with tempfile.TemporaryDirectory() as tmp:
            dump = Path(tmp) / "cutover.json"
            args = ["--natural-foreign"]
            for name in CUTOVER_EXCLUDES:
                args += ["--exclude", name]
            call_command("dumpdata", *args, output=str(dump), verbosity=0)
            call_command("flush", interactive=False, verbosity=0)
            self.assertEqual(User.objects.count(), 0)
            call_command("loaddata", str(dump), verbosity=0)

        # The cutover keeps ids: admin log object_ids, users/<id>/ upload paths and cache keys use them
        self.assertEqual(User.objects.get(username=user.username).pk, user_pk_before)

        after = model_counts()
        excluded_apps = {n for n in CUTOVER_EXCLUDES if "." not in n}
        excluded_models = {n.lower() for n in CUTOVER_EXCLUDES if "." in n}
        compared = [
            label
            for label in before
            if label.split(".")[0] not in excluded_apps and label.lower() not in excluded_models
        ]
        self.assertIn("data.League", compared)
        self.assertNotIn("data.Fixture", compared)
        self.assertIn("learning.LearningDocument", compared)
        for link in ("auth.User_groups", "auth.User_user_permissions", "auth.Group_permissions"):
            self.assertIn(link, compared)
        # Every compared model must hold rows, so a model added later and left unseeded fails here
        # instead of passing as 0 == 0. Add a label to EXPECTED_EMPTY only if it can't be seeded.
        expected_empty: set[str] = set()
        for label in compared:
            if label not in expected_empty:
                self.assertGreater(before[label], 0, f"{label} is not seeded")
            self.assertEqual(after[label], before[label], label)
        self.assertEqual(through.objects.count(), before_links)

        # Sequences were reset by loaddata: new rows must not collide with loaded ones.
        PipelineRun.objects.create(league_id=2, season_year=2025, source="cli")
        Season.objects.create(api_year=2099, display="2099/00")
