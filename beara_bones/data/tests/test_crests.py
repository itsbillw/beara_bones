"""Tests of the data app: crests."""

import unittest
from datetime import UTC
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from .helpers import _page, _publish, _row


class MonogramTests(TestCase):
    """A team without a crest gets a badge with its initials: today's rule, now over serving.fct_matches.

    The name is the first home_team_name for the id, else the first away_team_name, in Fixture's
    ordering (league_id, league_season, date)."""

    @classmethod
    def setUpTestData(cls) -> None:
        from datetime import datetime

        def game(fixture_id, season, home, away, day=16):
            (home_id, home_name), (away_id, away_name) = home, away
            when = datetime(season, 8, day, 15, tzinfo=UTC)
            return _row(
                fixture_id,
                date=when,
                timestamp=int(when.timestamp()),
                league_season=season,
                home_team_id=home_id,
                home_team_name=home_name,
                away_team_id=away_id,
                away_team_name=away_name,
            )

        _publish(
            cls,
            {
                (39, 2024): _page(
                    39,
                    2024,
                    [
                        game(1, 2024, (998, "Other"), (997, "Old Name")),
                        game(2, 2024, (998, "Other"), (996, "Away Old")),
                    ],
                ),
                (39, 2025): _page(
                    39,
                    2025,
                    [
                        game(3, 2025, (999, "Queens <Park>"), (998, "Other")),
                        game(4, 2025, (997, "New Name"), (998, "Other"), day=17),
                        game(5, 2025, (998, "Other"), (996, "Away New"), day=18),
                    ],
                ),
            },
            run_id="monogram-tests",
        )

    def setUp(self) -> None:
        from django.core.cache import cache, caches

        cache.clear()
        caches["crests"].clear()

    def _badge(self, team_id: int) -> str:
        with patch("data.views.get_s3_client") as mock_get_client:
            mock_get_client.return_value.get_object.side_effect = Exception("Not found")
            response = self.client.get(reverse("data:crest", kwargs={"team_id": team_id}))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/svg+xml")
        self.assertIn("max-age", response["Cache-Control"])
        body: str = response.content.decode()
        return body

    def test_crest_serve_falls_back_to_monogram(self) -> None:
        """A known team's missing crest becomes a generated SVG badge."""
        body = self._badge(999)
        self.assertIn(">QPA<", body)
        self.assertNotIn("<Park>", body)

    @patch("data.views.get_sized_crest", return_value=b"RIFF-small-webp")
    def test_crest_serve_returns_small_webp_by_default(self, mock_sized: unittest.mock.MagicMock) -> None:
        """Crests are shown at 20-36 px, so the default is the 64 px WebP copy."""
        with patch("data.views.get_s3_client"):
            response = self.client.get(reverse("data:crest", kwargs={"team_id": 999}))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/webp")
        self.assertEqual(response.content, b"RIFF-small-webp")
        self.assertEqual(mock_sized.call_args.args[2:], (999, 64))

    @patch("data.views.get_sized_crest", return_value=b"RIFF-large-webp")
    def test_crest_serve_large_size_for_spotlight(self, mock_sized: unittest.mock.MagicMock) -> None:
        with patch("data.views.get_s3_client"):
            response = self.client.get(reverse("data:crest", kwargs={"team_id": 999}), {"s": "lg"})
        self.assertEqual(response["Content-Type"], "image/webp")
        self.assertEqual(mock_sized.call_args.args[2:], (999, 160))

    @patch("data.views.get_sized_crest", side_effect=OSError("cannot identify image file"))
    def test_crest_serve_falls_back_to_original_png(self, _mock_sized: unittest.mock.MagicMock) -> None:
        """If the stored crest can't be resized, serve the original as it is."""
        fake_png = b"\x89PNG\r\n\x1a\n"
        with patch("data.views.get_s3_client") as mock_get_client:
            mock_get_client.return_value.get_object.return_value.read.return_value = fake_png
            response = self.client.get(reverse("data:crest", kwargs={"team_id": 999}))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/png")
        self.assertEqual(response.content, fake_png)

    def test_an_unknown_team_is_not_found_and_caches_nothing(self) -> None:
        """Ids not in serving.dim_team 404 without touching the store or writing a cache entry."""
        from django.core.cache import caches

        with patch("data.views.get_s3_client") as mock_get_client:
            response = self.client.get(reverse("data:crest", kwargs={"team_id": 12345}))
        self.assertEqual(response.status_code, 404)
        mock_get_client.assert_not_called()
        self.assertIsNone(caches["crests"].get("football:crest:12345:sm"))

    def test_crests_live_in_their_own_cache(self) -> None:
        """A loop over crest ids can't evict the season payloads from the default cache."""
        from django.core.cache import cache, caches

        self._badge(999)
        self.assertIsNotNone(caches["crests"].get("football:crest:999:sm"))
        self.assertIsNone(cache.get("football:crest:999:sm"))

    def test_the_first_home_name_wins_over_an_earlier_away_name(self) -> None:
        self.assertIn(">NNA<", self._badge(997))

    def test_a_team_never_at_home_takes_its_first_away_name(self) -> None:
        self.assertIn(">AOL<", self._badge(996))
