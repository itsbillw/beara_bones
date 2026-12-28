"""Tests of the data app: crests."""

import io
import os
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC
from unittest.mock import patch

from django.core.cache import caches
from django.test import RequestFactory, SimpleTestCase, TestCase
from django.urls import reverse
from home import file_store
from home.tests.fake_store import fake_store, s3_error, store_switched_off
from PIL import Image

from data.views import crest_serve
from football.testing import FIXED_LISTS

from .helpers import _page, _publish, _row

ORIGINAL_999 = "crests/team_999.png"
A_DAY = "public, max-age=86400"
A_MINUTE = "public, max-age=60"


def _png() -> bytes:
    """A small real image."""
    out = io.BytesIO()
    Image.new("RGBA", (100, 100), "red").save(out, "PNG")
    return out.getvalue()


class MonogramTests(TestCase):
    """A team without a crest gets a badge with its initials: the code published in serving.dim_team, which
    follows the team's most recent name.

    The colour comes from the first home_team_name for the id, else the first away_team_name, in Fixture's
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
                        game(6, 2025, (1356, "Blackpool"), (998, "Other"), day=19),
                    ],
                ),
            },
            run_id="monogram-tests",
            lists=FIXED_LISTS,
        )

    def setUp(self) -> None:
        from django.core.cache import cache

        cache.clear()
        caches["crests"].clear()

    def _badge(self, team_id: int) -> str:
        with patch("football.object_store.get_s3_client") as mock_get_client:
            client = mock_get_client.return_value
            client.stat_object.side_effect = s3_error("NoSuchKey", 404)
            client.get_object.side_effect = s3_error("NoSuchKey", 404)
            response = self.client.get(reverse("data:crest", kwargs={"team_id": team_id}))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/svg+xml")
        self.assertIn("max-age=86400", response["Cache-Control"])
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
        with patch("football.object_store.get_s3_client"):
            response = self.client.get(reverse("data:crest", kwargs={"team_id": 999}))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/webp")
        self.assertEqual(response.content, b"RIFF-small-webp")
        self.assertEqual(mock_sized.call_args.args[2:], (999, 64))

    @patch("data.views.get_sized_crest", return_value=b"RIFF-large-webp")
    def test_crest_serve_large_size_for_spotlight(self, mock_sized: unittest.mock.MagicMock) -> None:
        with patch("football.object_store.get_s3_client"):
            response = self.client.get(reverse("data:crest", kwargs={"team_id": 999}), {"s": "lg"})
        self.assertEqual(response["Content-Type"], "image/webp")
        self.assertEqual(mock_sized.call_args.args[2:], (999, 160))

    @patch("data.views.get_sized_crest", side_effect=OSError("cannot identify image file"))
    def test_crest_serve_falls_back_to_original_png(self, _mock_sized: unittest.mock.MagicMock) -> None:
        """If the stored crest can't be resized, serve the original as it is."""
        fake_png = b"\x89PNG\r\n\x1a\n"
        with patch("football.object_store.get_s3_client") as mock_get_client:
            mock_get_client.return_value.get_object.return_value.read.return_value = fake_png
            response = self.client.get(reverse("data:crest", kwargs={"team_id": 999}))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/png")
        self.assertEqual(response.content, fake_png)

    def test_an_unknown_team_is_not_found_and_caches_nothing(self) -> None:
        """Ids not in serving.dim_team 404 without touching the store or writing a cache entry."""
        with patch("football.object_store.get_s3_client") as mock_get_client:
            response = self.client.get(reverse("data:crest", kwargs={"team_id": 12345}))
        self.assertEqual(response.status_code, 404)
        mock_get_client.assert_not_called()
        self.assertIsNone(caches["crests"].get("football:crest:12345:sm"))

    def test_crests_live_in_their_own_cache(self) -> None:
        """A loop over crest ids can't evict the season payloads from the default cache."""
        from django.core.cache import cache

        self._badge(999)
        self.assertIsNotNone(caches["crests"].get("football:crest:999:sm"))
        self.assertIsNone(cache.get("football:crest:999:sm"))

    def test_the_first_home_name_wins_over_an_earlier_away_name(self) -> None:
        body = self._badge(997)
        self.assertIn(">NNA<", body)
        # The code follows the latest name either way, so only the colour tells which name was read.
        self.assertIn('fill="rgb(166,48,148)"', body)  # "New Name", at home; "Old Name" would be 89,48,166

    def test_a_team_never_at_home_takes_the_code_of_its_latest_name(self) -> None:
        self.assertIn(">ANE<", self._badge(996))

    def test_a_listed_club_is_drawn_with_its_own_code(self) -> None:
        self.assertIn(">BPL<", self._badge(1356))

    def _get(self, team_id: int, size: str = "sm") -> tuple[str, str, bytes]:
        """The badge's content type, its Cache-Control and its bytes."""
        response = self.client.get(reverse("data:crest", kwargs={"team_id": team_id}), {"s": size})
        self.assertEqual(response.status_code, 200)
        return response["Content-Type"], response["Cache-Control"], response.content

    def _kept(self, team_id: int) -> tuple[str, bytes] | None:
        kept: tuple[str, bytes] | None = caches["crests"].get(f"football:crest:{team_id}:sm")
        return kept

    def test_a_real_badge_is_kept_for_good(self) -> None:
        with fake_store():
            first = self._get(999)
        self.assertEqual(first[:2], ("image/webp", A_DAY))
        much_later = time.time() + 400 * 86400
        with store_switched_off(), patch("time.time", return_value=much_later):
            self.assertEqual(self._get(999), first)

    def test_a_badge_shown_for_the_first_time_gets_its_small_copy(self) -> None:
        with fake_store(files={ORIGINAL_999: _png()}) as asked:
            content_type, _, _ = self._get(999)
        self.assertEqual(content_type, "image/webp")
        self.assertIn("PUT /football/crests/team_999_64.webp", asked)

    def test_initials_shown_in_trouble_are_not_kept(self) -> None:
        with store_switched_off():
            content_type, cache_control, _ = self._get(999)
        self.assertEqual((content_type, cache_control), ("image/svg+xml", A_MINUTE))
        self.assertIsNone(self._kept(999))

    def test_the_real_badge_is_back_after_the_pause(self) -> None:
        with store_switched_off():
            self.assertEqual(self._get(999)[0], "image/svg+xml")
        after_the_pause = time.monotonic() + 61
        with fake_store(), patch.object(file_store, "_now", return_value=after_the_pause):
            self.assertEqual(self._get(999)[0], "image/webp")

    def test_a_team_without_a_badge_keeps_its_initials_for_a_day(self) -> None:
        with fake_store(files={}) as asked:
            content_type, cache_control, body = self._get(999)
            first = len(asked)
            self._get(998)
        self.assertEqual((content_type, cache_control), ("image/svg+xml", A_DAY))
        self.assertEqual(self._kept(999), ("image/svg+xml", body))
        self.assertGreater(len(asked), first)  # no pause: the next badge asks

    def test_an_error_from_the_store_is_not_a_missing_badge(self) -> None:
        with patch("football.object_store.get_s3_client") as mock_get_client:
            client = mock_get_client.return_value
            client.stat_object.side_effect = s3_error("InternalError")
            content_type, cache_control, _ = self._get(999)
        self.assertEqual((content_type, cache_control), ("image/svg+xml", A_MINUTE))
        self.assertIsNone(self._kept(999))
        client.get_object.assert_not_called()  # trouble leads to no second question

    def test_a_missing_bucket_is_not_a_missing_badge(self) -> None:
        with patch("football.object_store.get_s3_client") as mock_get_client:
            client = mock_get_client.return_value
            # As Garage answers: to the first question it can't say what is missing.
            client.stat_object.side_effect = s3_error("NoSuchKey", 404)
            client.get_object.side_effect = s3_error("NoSuchBucket", 404)
            content_type, cache_control, _ = self._get(999)
        self.assertEqual((content_type, cache_control), ("image/svg+xml", A_MINUTE))
        self.assertIsNone(self._kept(999))

    def test_a_damaged_badge_shows_the_original_and_starts_no_pause(self) -> None:
        damaged = {ORIGINAL_999: b"not an image"}
        with fake_store(files=damaged) as asked:
            content_type, _, body = self._get(999)
            first = len(asked)
            self._get(998)
        self.assertEqual((content_type, body), ("image/png", b"not an image"))
        self.assertGreater(len(asked), first)

    def test_a_badge_that_the_store_has_lost_shows_initials_for_a_minute(self) -> None:
        """Whether the small copy is lost or the original, from which a missing small copy is made."""
        small = "crests/team_999_64.webp"
        for lost, files in ((small, None), (ORIGINAL_999, {ORIGINAL_999: _png(), "crests/team_998_64.webp": _png()})):
            with self.subTest(lost=lost), fake_store(files=files, damaged={lost: "closed"}):
                caches["crests"].clear()
                content_type, cache_control, _ = self._get(999)
                self.assertEqual((content_type, cache_control), ("image/svg+xml", A_MINUTE))
                self.assertIsNone(self._kept(999))
                self.assertEqual(self._get(998)[0], "image/webp")  # no pause

    def test_without_a_file_store_initials_are_kept_for_a_day(self) -> None:
        with patch.dict(os.environ):
            for name in ("S3_ENDPOINT", "S3_ACCESS_KEY", "S3_SECRET_KEY"):
                os.environ.pop(name, None)
            content_type, cache_control, body = self._get(999)
        self.assertEqual((content_type, cache_control), ("image/svg+xml", A_DAY))
        self.assertEqual(self._kept(999), ("image/svg+xml", body))

    def test_a_mistake_in_the_store_settings_shows_initials(self) -> None:
        with fake_store(), patch.dict(os.environ, {"S3_FOOTBALL_BUCKET": "x"}):
            with self.assertLogs("data.views", "ERROR"):
                content_type, cache_control, _ = self._get(999)
        self.assertEqual((content_type, cache_control), ("image/svg+xml", A_MINUTE))
        self.assertIsNone(self._kept(999))


@patch("data.views._team_code", return_value="QPA")
@patch("data.views._team_name", return_value="Queens Park")
@patch("data.views._known_team", return_value=True)
class BusyPageTests(SimpleTestCase):
    """A process has four threads. Many badges at once must not keep a page waiting behind them."""

    def setUp(self) -> None:
        caches["crests"].clear()  # real badges are kept for good, so one test could answer for the next

    def _load(self, teams: range) -> tuple[float, list[str]]:
        """Ask for the badges, then for a page. How long the page waited, and what the badges were."""
        factory = RequestFactory()
        with ThreadPoolExecutor(4) as pool:
            start = time.monotonic()
            badges = [pool.submit(crest_serve, factory.get(f"/data/crest/{team}/"), team) for team in teams]
            page = pool.submit(time.monotonic)
            waited = page.result() - start
            return waited, [badge.result()["Content-Type"] for badge in badges]

    def test_a_stuck_store_holds_a_page_for_under_five_seconds(self, *_: unittest.mock.MagicMock) -> None:
        with fake_store(None) as asked:
            first, _types = self._load(range(1, 21))
            second, _types = self._load(range(21, 41))
        self.assertTrue(asked)
        self.assertLess(first, 5)
        self.assertLess(second, 1.5)

    def test_a_store_that_is_switched_off_hardly_holds_a_page(self, *_: unittest.mock.MagicMock) -> None:
        with store_switched_off():
            first, first_types = self._load(range(1, 21))
            second, second_types = self._load(range(21, 41))
        self.assertEqual(set(first_types + second_types), {"image/svg+xml"})
        self.assertLess(first, 1.5)
        self.assertLess(second, 1.5)

    def test_the_first_page_after_an_outage_shows_every_badge(self, *_: unittest.mock.MagicMock) -> None:
        with store_switched_off():
            self._load(range(1, 21))
        after_the_pause = time.monotonic() + 61
        with fake_store(0.04), patch.object(file_store, "_now", return_value=after_the_pause):
            _waited, types = self._load(range(1, 21))
        self.assertEqual(types, ["image/webp"] * 20)

    def test_a_slow_store_holds_a_page_for_under_five_seconds(self, *_: unittest.mock.MagicMock) -> None:
        with fake_store(2.5) as asked:
            waited, _types = self._load(range(1, 21))
        self.assertTrue(asked)
        self.assertLess(waited, 5)

    def test_a_healthy_store_shows_every_badge(self, *_: unittest.mock.MagicMock) -> None:
        with fake_store(0.08) as asked:  # the slowest answer measured on the Pi
            _waited, types = self._load(range(1, 21))
        self.assertTrue(asked)
        self.assertEqual(set(types), {"image/webp"})

        caches["crests"].clear()
        # The gate counts badges less than BADGE_WAIT apart as one queue, and QUEUE_SECONDS would then cover
        # both halves. On a busy machine that runs out, so the second half starts with a new gate.
        file_store.reset()
        holding, done = threading.Event(), threading.Event()

        def upload() -> None:
            with file_store.vault_store(sending=True):
                holding.set()
                done.wait(30)

        with fake_store(0.04) as asked:
            uploader = threading.Thread(target=upload)
            uploader.start()
            try:
                self.assertTrue(holding.wait(5))
                _waited, types = self._load(range(21, 41))
            finally:
                done.set()
                uploader.join()
        self.assertTrue(asked)
        self.assertEqual(set(types), {"image/webp"})
