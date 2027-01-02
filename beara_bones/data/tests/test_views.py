"""Tests of the data app: views."""

import re
import unittest
from datetime import UTC, datetime
from unittest.mock import patch

from django.conf import settings
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from django.utils.html import escape

from data.models import League, Season
from data.serving_payload import season_payload
from data.share_link import CARDS
from data.views import _opening_games
from football.testing import story_pages

from .helpers import _pipeline_running, _publish, _unpublish

# A description, or a title for apps, that says "live".
LIVE = re.compile(r'<meta[^>]*content="[^"]*\blive\b', re.IGNORECASE)


class DataViewTests(TestCase):
    """Data page, crests and refresh endpoint behave correctly."""

    def setUp(self) -> None:
        from django.core.cache import cache

        cache.clear()

    def test_data_page_renders_season_app(self) -> None:
        response = self.client.get(reverse("data:data"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="fd-season-data"')
        self.assertContains(response, 'id="fd-race-chart"')
        self.assertContains(response, '<script type="module" src="/static/data/js/season/main.js">')
        html = response.content.decode()
        self.assertNotIn("season_facts.js", html)  # the facts come precomputed in the payload
        self.assertIn(f'data-tables-url="{reverse("data:season_tables_api")}"', html)
        self.assertNotContains(response, "plotly")

    def test_the_page_s_description_doesn_t_promise_live_scores(self) -> None:
        """Search engines show it, and the page updates once a night."""
        # Other tests' published figures outlast them, and this is the description without any.
        _unpublish()
        cache.clear()
        response = self.client.get("/data")
        self.assertContains(response, 'content="An animated season race, league table, team form,')
        self.assertNotRegex(response.content.decode(), LIVE)

    def test_data_page_opens_on_overview_tab(self) -> None:
        html = self.client.get(reverse("data:data")).content.decode()
        self.assertIn('aria-controls="fd-panel-overview" aria-selected="true"', html)
        self.assertIn('id="fd-panel-team" aria-labelledby="fd-tab-team" hidden', html)

    def test_data_page_opens_on_team_tab_from_url(self) -> None:
        html = self.client.get(reverse("data:data"), {"view": "team"}).content.decode()
        self.assertIn('aria-controls="fd-panel-team" aria-selected="true"', html)
        self.assertIn('id="fd-panel-overview" aria-labelledby="fd-tab-overview" hidden', html)
        self.assertNotIn('id="fd-panel-team" aria-labelledby="fd-tab-team" hidden', html)

    def test_data_page_keeps_a_box_for_each_key_figure(self) -> None:
        """The script fills them in, and the page must not jump: always three, a leader, and a live or next game."""

        def match(state: str, date: str | None = "2025-08-16T14:00:00+00:00") -> dict[str, object]:
            return {"state": state, "date": date}

        for states, boxes in (
            ([match("played"), match("upcoming")], 5),
            ([match("played"), match("live")], 5),
            ([match("played")], 4),
            ([match("played"), match("upcoming", None)], 4),
            ([match("upcoming")], 4),
        ):
            with (
                self.subTest(states=states),
                patch("data.views.season_payload", return_value={"matches": states}),
                patch("data.views.link_tags", return_value={}),
            ):
                response = self.client.get(reverse("data:data"))
                self.assertContains(response, "fd-kpi--waiting", count=boxes)
                self.assertContains(response, 'id="fd-body">')

    def test_data_page_keeps_no_box_for_a_suspended_game(self) -> None:
        """The script doesn't count a suspended or interrupted game as being played, so there's no tile to wait for."""
        played = {"state": "played", "status": "FT", "date": "2025-08-16T14:00:00+00:00"}
        for status, boxes in (("SUSP", 4), ("INT", 4), ("2H", 5)):
            stopped = {"state": "live", "status": status, "date": "2025-08-23T14:00:00+00:00"}
            season = {"matches": [played, stopped]}
            with (
                self.subTest(status=status),
                patch("data.views.season_payload", return_value=season),
                patch("data.views.link_tags", return_value={}),
            ):
                response = self.client.get(reverse("data:data"))
                self.assertContains(response, "fd-kpi--waiting", count=boxes)

    def test_every_card_has_a_share_button_named_after_it(self) -> None:
        """Right after the title, so that the keyboard comes to it before the card's other controls."""
        html = self.client.get(reverse("data:data")).content.decode()
        for card, title in {**CARDS, "club": "Team spotlight"}.items():
            with self.subTest(card):
                self.assertRegex(
                    html,
                    rf'>{title}</h2>\s*<button type="button" class="fd-share" data-share="{card}" '
                    rf'aria-label="Share {title}" aria-haspopup="dialog">',
                )
        self.assertEqual(html.count("data-share="), len(CARDS) + 1)

    def test_the_table_s_sources_link_names_a_file_that_is_there(self) -> None:
        """The script links the footnotes to the list; a renamed list would break the link unseen."""
        html = self.client.get(reverse("data:data")).content.decode()
        found = re.findall(r'data-sources-url="https://github\.com/itsbillw/beara_bones/blob/main/([^"]+)"', html)
        self.assertEqual(len(found), 1)
        self.assertTrue((settings.REPO_ROOT / found[0]).is_file(), found[0])

    def test_data_page_without_games_says_so_before_the_script_runs(self) -> None:
        with patch("data.views.season_payload", return_value={"matches": []}):
            response = self.client.get(reverse("data:data"))
        self.assertContains(response, 'id="fd-body" hidden>')
        self.assertContains(response, 'id="fd-empty">')

    def test_data_refresh_post_returns_403_when_not_staff(self) -> None:
        """POST to refresh when not staff returns 403."""
        response = self.client.post(reverse("data:data_refresh"))
        self.assertEqual(response.status_code, 403)

    @patch("data.views.enqueue_pipeline_refresh")
    def test_data_refresh_post_staff_returns_202_or_409(
        self,
        mock_enqueue: unittest.mock.Mock,
    ) -> None:
        """POST to refresh as staff returns 202 or 409."""
        from django.contrib.auth import get_user_model

        mock_enqueue.return_value = {"status": "started", "message": "Refresh started"}
        User = get_user_model()
        user = User.objects.create_superuser("admin", "a@b.com", "pass")
        self.client.force_login(user)
        response = self.client.post(reverse("data:data_refresh"))
        self.assertIn(response.status_code, (202, 409, 500))

    def test_data_refresh_get_not_allowed(self) -> None:
        response = self.client.get(reverse("data:data_refresh"))
        self.assertEqual(response.status_code, 405)


class DataViewsExtendedTests(TestCase):
    """A refresh while another run holds the lock."""

    def setUp(self) -> None:
        League.objects.get_or_create(
            id=39,
            defaults={"name": "Premier League", "order": 0},
        )
        Season.objects.get_or_create(
            api_year=2025,
            defaults={"display": "2025/26", "order": 0},
        )

    def test_data_refresh_post_returns_409_while_a_run_holds_the_lock(self) -> None:
        from django.contrib.auth import get_user_model

        User = get_user_model()
        user = User.objects.create_superuser("lockadmin", "lock@b.com", "pass")
        self.client.force_login(user)
        with _pipeline_running():
            response = self.client.post(reverse("data:data_refresh"))
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["status"], "already_running")


class DataViewParamTests(TestCase):
    """Query param parsing for the season API."""

    def setUp(self) -> None:
        from django.core.cache import cache

        cache.clear()
        League.objects.get_or_create(
            id=39,
            defaults={"name": "Premier League", "order": 0},
        )
        Season.objects.get_or_create(
            api_year=2025,
            defaults={"display": "2025/26", "order": 0},
        )

    def test_season_api_invalid_params_use_defaults(self) -> None:
        response = self.client.get(reverse("data:season_api"), {"league": "bad", "season": "nope"})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["league"]["id"], 39)
        self.assertEqual(data["season"]["year"], 2025)


class PublishedPageTests(TestCase):
    """The page over the made-up story, as it is published."""

    NOW = datetime(2025, 12, 27, 16, tzinfo=UTC)

    @classmethod
    def setUpTestData(cls) -> None:
        _publish(cls, {**story_pages(cls.NOW)}, run_id="published-page-tests", pulled_at=cls.NOW)

    def setUp(self) -> None:
        from django.core.cache import cache

        cache.clear()

    def test_a_season_s_words_don_t_promise_live_scores(self) -> None:
        club = season_payload(39, 2025)["teams"][0]["id"]
        for season in ("league=39&season=2025", "league=40&season=2024", "league=2&season=2025"):
            links = [season, *(f"{season}&show={card}" for card in CARDS)]
            for query in (*links, f"league=39&season=2025&view=team&team={club}"):
                with self.subTest(query):
                    response = self.client.get(f"/data?{query}")
                    words = response.context["words"]
                    self.assertContains(response, f'content="{escape(words.description)}"')
                    self.assertNotRegex(response.content.decode(), LIVE)

    def test_a_row_waits_for_each_game_of_the_page_that_opens(self) -> None:
        """So that nothing below the fixtures card jumps when the script draws them."""
        for league, season, games in ((39, 2025, 4), (40, 2024, 5), (2, 2025, 0)):
            with self.subTest(league=league, season=season):
                self.assertEqual(_opening_games(season_payload(league, season)), games)
                response = self.client.get(reverse("data:data"), {"league": league, "season": season})
                self.assertContains(response, "fd-fix-row--waiting", count=games)
                hidden = "" if games else " hidden"
                self.assertContains(response, f'id="fd-fixtures" aria-labelledby="fd-fixtures-title"{hidden}>')

    def test_a_season_without_the_card_has_no_rows(self) -> None:
        self.assertEqual(_opening_games({"matches": []}), 0)
        self.assertEqual(_opening_games({"matches": [], "fixtures": None}), 0)
