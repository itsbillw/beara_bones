"""Tests of the data app: api caching."""

import re
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from data.models import League

from .helpers import _page, _publish, _row
from .test_previews import another_publish


class ApiCachingTests(TestCase):
    """The JSON APIs send an ETag tied to the publish, so a returning browser gets a 304."""

    @classmethod
    def setUpTestData(cls) -> None:
        League.objects.get_or_create(id=39, defaults={"name": "Premier League", "order": 0})
        _publish(cls, {(39, 2025): _page(39, 2025, [_row(1)])}, run_id="api-caching-tests")

    def setUp(self) -> None:
        from django.core.cache import cache

        cache.clear()

    def _urls(self) -> list[tuple[str, dict]]:
        return [
            (reverse("data:season_api"), {"league": 39, "season": 2025}),
            (reverse("data:season_tables_api"), {"league": 39, "season": 2025}),
            (reverse("data:h2h_api"), {"a": 1, "b": 2}),
            (reverse("data:elo_api"), {"league": 39}),
        ]

    def test_every_api_sends_an_etag_and_asks_browsers_to_revalidate(self) -> None:
        """no-cache: a browser may keep the body but must ask (a cheap 304) before reusing it, so a publish,
        a league save or a deploy shows at once, and the page's embedded payload and prefetched tables agree."""
        for url, params in self._urls():
            response = self.client.get(url, params)
            self.assertEqual(response.status_code, 200, url)
            self.assertTrue(response.get("ETag"), url)
            self.assertEqual(response["Cache-Control"], "public, no-cache", url)

    def test_a_matching_etag_gets_a_304_without_building_the_payload(self) -> None:
        url, params = self._urls()[0]
        etag = self.client.get(url, params)["ETag"]
        with patch("data.views.season_payload") as build:
            response = self.client.get(url, params, HTTP_IF_NONE_MATCH=etag)
        self.assertEqual(response.status_code, 304)
        build.assert_not_called()

    def test_the_etag_differs_by_query(self) -> None:
        url = reverse("data:elo_api")
        self.assertNotEqual(self.client.get(url, {"league": 39})["ETag"], self.client.get(url, {"league": 40})["ETag"])

    def test_saving_a_league_changes_the_etag(self) -> None:
        url, params = self._urls()[0]
        before = self.client.get(url, params)["ETag"]
        League.objects.get(id=39).save()
        self.assertNotEqual(self.client.get(url, params)["ETag"], before)

    def test_a_new_publish_changes_the_etag(self) -> None:
        url, params = self._urls()[0]
        before = self.client.get(url, params)["ETag"]
        with patch("data.http_cache.published_version", return_value=10**9):
            self.assertNotEqual(self.client.get(url, params)["ETag"], before)

    def test_the_season_s_etag_begins_with_the_page_s_update(self) -> None:
        """The scripts take the update's number from it when they load a season (season/controls.js)."""
        url, params = self._urls()[0]
        for updates in range(2):
            with self.subTest(updates=updates):
                if updates:
                    another_publish()
                update = re.search(r'data-update="(\d+)"', self.client.get("/data").content.decode())
                assert update is not None
                etag = self.client.get(url, params)["ETag"]
                self.assertRegex(etag, rf'^"{update[1]}-')
                unchanged = self.client.get(url, params, HTTP_IF_NONE_MATCH=etag)
                self.assertEqual((unchanged.status_code, unchanged["ETag"]), (304, etag))

    def test_a_deploy_changes_the_etag(self) -> None:
        url, params = self._urls()[0]
        before = self.client.get(url, params)["ETag"]
        with patch("data.http_cache.release_id", return_value="another-commit"):
            self.assertNotEqual(self.client.get(url, params)["ETag"], before)

    def test_bad_requests_are_not_cached(self) -> None:
        response = self.client.get(reverse("data:elo_api"))
        self.assertEqual(response.status_code, 400)
        self.assertNotIn("public", response.get("Cache-Control", ""))
        self.assertFalse(response.has_header("ETag"))
