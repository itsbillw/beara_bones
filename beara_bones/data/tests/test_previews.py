"""Tests of the data app: the address of a link's picture, and who waits for it (data/previews.py)."""

import io
import queue
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any
from unittest.mock import patch
from urllib.robotparser import RobotFileParser

from django.conf import settings
from django.core.cache import cache, caches
from django.core.cache.backends.filebased import FileBasedCache
from django.db import connection
from django.http import QueryDict
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils.html import escape
from home import error_alerts
from PIL import Image

from data import previews
from data.cache_utils import invalidate_football_dashboard_cache
from data.headlines import words_for
from data.how_it_works import updated_on
from data.preview_facts import facts_for, from_one_publish
from data.preview_picture import draw
from data.previews import preview
from data.serving_models import ServingLeagueSeason
from data.serving_payload import elo_history, known_season, published_version, season_payload, season_tables
from data.share_link import CARDS, CLUB_CHARTS, ShareLink, read_link
from football.testing import FIXED_LISTS, story_pages

from .helpers import _publish, _unpublish, made_up_season
from .test_fixtures_card import NOW
from .test_headlines import rated

BASE = "league=39&season=2025"
MASCOT = (Path(__file__).resolve().parents[2] / "home/static/home/images/og-card.png").read_bytes()


def another_publish() -> None:
    """What an update does to the site, with the same figures again."""
    with connection.cursor() as cursor:
        cursor.execute(
            "INSERT INTO serving.publish_log (run_id, rows, seconds)"
            " SELECT 'again', rows, seconds FROM serving.publish_log ORDER BY id DESC LIMIT 1"
        )
    invalidate_football_dashboard_cache()


def kept() -> set[str]:
    """Everything that the site's two stores hold."""
    folders = [Path(str(settings.CACHES[name]["LOCATION"])) for name in ("default", "previews")]
    return {str(path) for folder in folders for path in folder.glob("*.djcache")}


class PreviewAddressTests(TestCase):
    """What /data/preview.jpg answers, and what the page says of it, over the made-up story."""

    @classmethod
    def setUpTestData(cls) -> None:
        _publish(cls, {**story_pages(NOW)}, run_id="link-preview-tests", pulled_at=NOW, lists=FIXED_LISTS)

    def setUp(self) -> None:
        cache.clear()
        caches["previews"].clear()
        self.draw = self.enterContext(patch("data.views.draw", wraps=draw))

    def ask(self, query: str, **headers: str) -> Any:
        return self.client.get(f"/data/preview.jpg?{query}", headers=headers)

    def assert_picture(self, response: Any, seconds: int) -> bytes:
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/jpeg")
        self.assertEqual(response["Cache-Control"], f"public, max-age={seconds}")
        self.assertEqual(response["Cross-Origin-Resource-Policy"], "same-origin")
        picture: bytes = response.content
        with Image.open(io.BytesIO(picture)) as image:
            self.assertEqual((image.format, image.size), ("JPEG", (1200, 630)))
        return picture

    def assert_mascot(self, response: Any) -> None:
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/png")
        self.assertEqual(response["Cache-Control"], "public, max-age=60")
        self.assertEqual(response["Cross-Origin-Resource-Policy"], "same-origin")
        self.assertEqual(response.content, MASCOT)

    # ------------------------------------------------------------- the answers

    def test_any_update_s_number_gets_the_current_picture(self) -> None:
        another_publish()
        current = published_version()
        assert current is not None
        picture = self.assert_picture(self.ask(f"{BASE}&show=race&v={current}"), seconds=86400)
        for v in (f"&v={current - 1}", "", f"&v={current + 1}", "&v=0", "&v=abc", "&v=" + "9" * 5000):
            with self.subTest(v[:20]):
                self.assertEqual(self.assert_picture(self.ask(f"{BASE}&show=race{v}"), seconds=300), picture)
        self.draw.assert_called_once()

    def test_head_has_the_same_headers_and_no_body(self) -> None:
        address = f"/data/preview.jpg?{BASE}&show=race&v={published_version()}"
        response = self.client.head(address)
        self.assertEqual(response.content, b"")
        self.assertEqual(dict(response.headers), dict(self.client.get(address).headers))
        self.draw.assert_called_once()

    def test_only_get_and_head_are_answered(self) -> None:
        self.assertEqual(self.client.post(f"/data/preview.jpg?{BASE}").status_code, 405)

    def test_what_doesn_t_exist_is_not_found_and_nothing_is_drawn_or_kept(self) -> None:
        club = season_payload(39, 2025)["teams"][0]["id"]  # also stores the season, as any page does
        before = kept()
        for query in (
            "league=999&season=2025",
            "league=39&season=1999",
            f"league={'9' * 18}&season=2025",
            "league=-5&season=2025",
            f"{BASE}&show=nonsense",
            f"{BASE}&show=finish",  # a club's chart, without the club
            f"{BASE}&show=race&week=99",
            f"{BASE}&show=table&week=0",
            f"{BASE}&show=race&week=playoffs",
            f"{BASE}&show=fixtures&week=playoffs",
            f"{BASE}&week=2",
            f"{BASE}&view=team&team=999",
            f"{BASE}&view=team",
            f"{BASE}&view=nonsense",
            f"{BASE}&team={club}",
            f"{BASE}&view=team&team={club}&show=race",
            "",
            "league=39",
            "season=2025",
            "show=race",
            "league=abc&season=2025",
            "league=39&season=2_025",
            "league=39&season=%202025",
            f"league={'9' * 5000}&season=2025",
            "league=39&season=2025%00",
        ):
            with self.subTest(query[:60]):
                response = self.ask(query)
                self.assertEqual(response.status_code, 404)
                self.assertEqual(response["Cross-Origin-Resource-Policy"], "same-origin")
        self.draw.assert_not_called()
        self.assertEqual(kept(), before)

    def test_a_season_without_games_on_the_page_is_not_found(self) -> None:
        with patch("data.views.known_season", return_value=True):
            self.assertEqual(self.ask("league=39&season=1999").status_code, 404)
        self.draw.assert_not_called()

    def test_other_words_that_don_t_fit_are_ignored(self) -> None:
        """As on the page."""
        race = self.assert_picture(self.ask(f"{BASE}&show=race"), seconds=300)
        for adds in ("&by=nonsense", "&clubs=middle", "&table=home", "&against=1", "&utm_source=x"):
            with self.subTest(adds):
                self.assertEqual(self.ask(f"{BASE}&show=race{adds}").content, race)
        self.draw.assert_called_once()

    def test_each_link_gets_the_picture_of_its_own_words(self) -> None:
        club = season_payload(39, 2025)["teams"][0]["id"]
        for query in (
            BASE,
            f"{BASE}&show=race&week=2&by=position&clubs=bottom",
            f"{BASE}&show=table",
            f"{BASE}&show=table&week=2",
            f"{BASE}&show=table&week=2&table=away",
            f"{BASE}&show=ratings",
            f"{BASE}&show=attack-defence",
            f"{BASE}&show=fixtures&week=3",
            f"{BASE}&view=team&team={club}&show=rating",
            "league=40&season=2024&show=fixtures&week=playoffs",
            "league=78&season=2025&show=fixtures",  # before that season's first game
            "league=78&season=2025&show=table&table=home",
            "league=2&season=2025&show=table",  # a cup
        ):
            with self.subTest(query):
                league, season = (int(QueryDict(query)[word]) for word in ("league", "season"))
                payload, ratings = season_payload(league, season), elo_history(league)
                found, updated = read_link(QueryDict(query), payload, None), updated_on(league, season)
                assert found is not None and updated is not None
                said = words_for(found[0], payload, updated, ratings)
                shown = facts_for(found[0], payload, tables=season_tables(league, season), ratings=ratings)
                self.assertEqual(self.assert_picture(self.ask(query), seconds=300), draw(said, shown))

    def test_only_what_the_picture_needs_is_read(self) -> None:
        tables = self.enterContext(patch("data.views.season_tables", wraps=season_tables))
        ratings = self.enterContext(patch("data.views.elo_history", wraps=elo_history))
        latest = season_payload(39, 2025)["snapshots"][-1][2]
        club = season_payload(39, 2025)["teams"][0]["id"]
        for query in (
            BASE,
            f"{BASE}&show=race&week=2",
            f"{BASE}&show=table",
            f"{BASE}&show=table&week={latest}",
            f"{BASE}&show=grid",
            f"{BASE}&show=fixtures&week=2",
            f"{BASE}&view=team&team={club}&show=rating",
            "league=78&season=2025&show=table&table=home",  # before the first game
        ):
            self.ask(query)
        tables.assert_not_called()
        ratings.assert_not_called()
        self.ask(f"{BASE}&show=table&table=home")
        self.ask(f"{BASE}&show=table&week=2")
        self.assertEqual([call.args for call in tables.call_args_list], [(39, 2025)] * 2)
        self.ask(f"{BASE}&show=ratings")
        ratings.assert_called_once_with(39)

    # ------------------------------------------------------------- what is kept

    def test_a_new_publish_release_or_league_setting_draws_again(self) -> None:
        self.ask(BASE)
        another_publish()
        self.ask(BASE)
        self.assertEqual(self.draw.call_count, 2)
        with patch("data.previews.release_id", return_value="another-commit"):
            self.ask(BASE)
            self.ask(BASE)
        self.assertEqual(self.draw.call_count, 3)
        invalidate_football_dashboard_cache()  # as saving a league does: its seasons can have other names
        self.ask(BASE)
        self.assertEqual(self.draw.call_count, 4)
        # Each took the place of the one before.
        self.assertEqual(len([name for name in kept() if "/previews/" in name]), 1)

    def test_a_publish_while_the_figures_are_gathered_draws_again(self) -> None:
        """Whichever figures the publish comes after: old ones must not stay until the next one."""

        def publish_lands_after(read: Callable[..., Any]) -> Callable[..., Any]:
            def reading(*args: Any) -> Any:
                figures = read(*args)
                another_publish()
                return figures

            return reading

        for name, read in (
            ("known_season", known_season),
            ("season_payload", season_payload),
            ("words_for", words_for),
        ):
            with self.subTest(name):
                self.draw.reset_mock()
                caches["previews"].clear()
                number = published_version()
                assert number is not None
                with patch(f"data.views.{name}", side_effect=publish_lands_after(read)):
                    # The address already names the new publish, and the answer may not be kept as if it were from it.
                    self.assert_picture(self.ask(f"{BASE}&v={number + 1}"), seconds=300)
                self.assert_picture(self.ask(BASE), seconds=300)
                self.assertEqual(self.draw.call_count, 2)
                self.ask(BASE)
                self.assertEqual(self.draw.call_count, 2)

    def test_a_card_that_borrows_the_table_shares_its_picture(self) -> None:
        grid = self.ask(f"{BASE}&show=grid").content
        self.assertEqual(self.ask(f"{BASE}&show=table").content, grid)
        self.draw.assert_called_once()
        self.assertNotEqual(self.ask(f"{BASE}&show=table&table=home").content, grid)
        self.assertEqual(self.draw.call_count, 2)

    def test_a_stored_picture_that_can_t_be_read_is_drawn_again(self) -> None:
        """Else that link would have the mascot until somebody emptied the store: a new publish doesn't help."""
        picture = self.ask(BASE).content
        [file] = Path(str(settings.CACHES["previews"]["LOCATION"])).glob("*.djcache")
        whole = file.read_bytes()
        for why, damaged in (
            ("cut short", whole[: len(whole) // 2]),
            ("without its last byte", whole[:-1]),
            ("zeros", bytes(len(whole))),
        ):
            with self.subTest(why):
                file.write_bytes(damaged)
                self.draw.reset_mock()
                with self.assertLogs("data", "WARNING") as logs:
                    self.assertEqual(self.assert_picture(self.ask(BASE), seconds=300), picture)
                self.assertEqual({record.levelname for record in logs.records}, {"WARNING"})
                self.assertIn("Link preview: could not read a stored picture", logs.output[0])
                with self.assertNoLogs("data", "WARNING"):  # a good file has taken its place
                    self.assertEqual(self.ask(BASE).content, picture)
                self.draw.assert_called_once()
        file.write_bytes(b"")  # Django takes an empty file for one that is too old
        self.assertEqual(self.ask(BASE).content, picture)

    def test_a_stored_picture_costs_few_questions(self) -> None:
        self.ask(BASE)
        with self.assertNumQueries(3):  # two for the publish's number, and one for the season
            self.assert_picture(self.ask(BASE), seconds=300)

    # ------------------------------------------------------------- when it can't be drawn

    def assert_one_stand_in(self, logs: Any, kind: str, why: str) -> None:
        said = [record.getMessage() for record in logs.records if "stand-in" in record.getMessage()]
        self.assertEqual(said, [f"Link preview: stand-in for {kind} ({why})"])

    def test_a_fault_gives_the_mascot_and_is_not_kept(self) -> None:
        number = published_version()
        for target, kind in (
            ("published_version", "unknown"),
            ("previews.stamp", "unknown"),
            ("known_season", "unknown"),
            ("season_payload", "unknown"),
            ("read_link", "unknown"),
            ("words_for", "race"),
            ("facts_for", "race"),
            ("draw", "race"),
        ):
            with self.subTest(target):
                caches["previews"].clear()
                with patch(f"data.views.{target}", side_effect=RuntimeError("broken")):
                    with self.assertLogs("data", "INFO") as logs:
                        self.assert_mascot(self.ask(f"{BASE}&v={number}&by=typed"))
                self.assert_one_stand_in(logs, kind, "failed")
                [error] = [line for line in logs.output if line.startswith("ERROR:")]
                self.assertIn("could not make the picture for league 39, season 2025\n", error)
                self.assertIn("RuntimeError: broken", error)
                self.assertNotIn("typed", "".join(logs.output))
                self.assertFalse([name for name in kept() if "/previews/" in name])
                self.assert_picture(self.ask(BASE), seconds=300)

    @override_settings(ERROR_ALERTS=True)
    def test_the_owner_is_told_of_a_fault_and_where_it_was(self) -> None:
        error_alerts._recent.clear()
        with (
            patch("home.error_alerts.notify", return_value=True) as notify,
            patch("data.views.draw", side_effect=RuntimeError("broken")),
            self.assertLogs(level="ERROR"),
        ):
            self.ask(f"{BASE}&show=race")
            error_alerts.wait()
        notify.assert_called_once()
        self.assertIn("RuntimeError in ", notify.call_args.args[0])
        self.assertIn("Page: GET /data/preview.jpg\n", notify.call_args.args[0])

    def test_a_store_that_can_t_be_written_gives_the_mascot(self) -> None:
        """As on a full disk. The owner hears of it, and the next request can still draw."""
        for why, store, kind in (
            ("no store can, so the season's figures fail first", FileBasedCache, "unknown"),
            ("only the pictures' own", caches["previews"], "race"),
        ):
            with self.subTest(why):
                caches["previews"].clear()
                with patch.object(store, "set", side_effect=OSError("No space left on device")):
                    for _ in range(previews.AT_ONCE + 1):
                        with self.assertLogs("data", "INFO") as logs:
                            self.assert_mascot(self.ask(BASE))
                        self.assertIn("No space left on device", "".join(logs.output))
                        self.assert_one_stand_in(logs, kind, "failed")
                self.assert_picture(self.ask(BASE), seconds=300)

    def test_tables_from_another_publish_give_the_mascot(self) -> None:
        """The two are stored apart, so just after a publish one can be older than the other."""
        tables = season_tables(39, 2025)
        shorter = {view: rows[:-1] for view, rows in tables.items()}
        changed = {
            view: [[[*row[:7], row[7] + 1, row[8]] for row in rows] for rows in ks] for view, ks in tables.items()
        }
        for older in (shorter, changed, {view: [] for view in tables}):
            for adds in ("&show=table&table=home", "&show=table&week=2"):
                with self.subTest(adds), patch("data.views.season_tables", return_value=older):
                    with self.assertLogs("data.views", "ERROR"):
                        self.assert_mascot(self.ask(BASE + adds))
        self.draw.assert_not_called()
        for adds in ("&show=table&table=home", "&show=table&week=2"):
            self.assert_picture(self.ask(BASE + adds), seconds=300)

    def test_the_figures_of_one_publish_fit_together(self) -> None:
        """Else that season's views and earlier matchweeks would never have a picture."""
        for league, season in ServingLeagueSeason.objects.values_list("league", "season"):
            payload = season_payload(league, season)
            if len(payload["snapshots"]) > 1:
                with self.subTest(league=league, season=season):
                    self.assertTrue(from_one_publish(payload, season_tables(league, season)))

    def test_a_visitor_who_asks_too_much_gets_the_mascot(self) -> None:
        with override_settings(TRUST_X_REAL_IP=True), patch("data.previews.DRAWINGS_A_MINUTE", 1):
            one, other = {"X-Real-IP": "192.0.2.1"}, {"X-Real-IP": "192.0.2.2"}
            self.assert_picture(self.ask(f"{BASE}&show=race", **one), seconds=300)
            with self.assertNoLogs("data.views", "ERROR"):  # it is no fault, so nobody is told
                with self.assertLogs("data", "INFO") as logs:
                    self.assert_mascot(self.ask(f"{BASE}&show=table&v={published_version()}", **one))
            self.assert_one_stand_in(logs, "table", "limit")
            self.assert_picture(self.ask(f"{BASE}&show=race", **one), seconds=300)
            self.assert_picture(self.ask(f"{BASE}&show=table", **other), seconds=300)

    # ------------------------------------------------------------- the page

    def picture_of(self, path: str) -> str:
        """The address in the page's og:image."""
        response = self.client.get(path)
        self.assertEqual(response.status_code, 200)
        address = str(response.context["og_image_url"])
        self.assertContains(response, f'<meta property="og:image" content="{escape(address)}" />', count=1)
        return address

    def test_the_page_names_the_picture_of_its_link(self) -> None:
        another_publish()
        current = published_version()
        assert current is not None
        club = season_payload(39, 2025)["teams"][0]["id"]
        for query, words in (
            ("", BASE),
            (f"?{BASE}", BASE),
            ("?show=race&week=2&season=2025&league=39&utm_source=x", f"{BASE}&show=race&week=2"),
            (f"?{BASE}&show=race&v={current - 1}", f"{BASE}&show=race"),
            (f"?{BASE}&view=team&team={club}", f"{BASE}&view=team&team={club}"),
            (f"?{BASE}&show=nonsense", BASE),
        ):
            with self.subTest(query):
                address = self.picture_of(f"/data{query}")
                self.assertEqual(address, f"http://testserver/data/preview.jpg?{words}&v={current}")
                self.assert_picture(self.client.get(address.removeprefix("http://testserver")), seconds=86400)

    def test_the_page_never_draws(self) -> None:
        self.draw.side_effect = RuntimeError("broken")
        self.assertIn("/data/preview.jpg?", self.picture_of(f"/data?{BASE}&show=race"))
        self.draw.assert_not_called()

    def test_without_a_link_the_page_keeps_the_mascot(self) -> None:
        mascot = "http://testserver/static/home/images/og-card.png"
        self.assertEqual(self.picture_of("/data?league=39&season=1999"), mascot)
        with patch("data.views.words_for", side_effect=RuntimeError("broken")), self.assertLogs("data.views", "ERROR"):
            self.assertEqual(self.picture_of(f"/data?{BASE}"), mascot)

    def test_robots_txt_lets_apps_fetch_the_picture(self) -> None:
        robots = RobotFileParser()
        robots.parse(self.client.get("/robots.txt").content.decode().splitlines())
        self.assertTrue(robots.can_fetch("*", f"http://testserver/data/preview.jpg?{BASE}"))
        self.assertFalse(robots.can_fetch("*", "http://testserver/data/api/season"))


class BeforeTheFirstPublishTests(TestCase):
    def test_nothing_is_found(self) -> None:
        """There are no tables yet, which is no fault."""
        _unpublish()
        cache.clear()
        with self.assertNoLogs("data", "INFO"):
            self.assertEqual(self.client.get(f"/data/preview.jpg?{BASE}").status_code, 404)


class OnePublishTests(SimpleTestCase):
    """from_one_publish, where a change is too small to see in the last table."""

    def test_an_earlier_matchweek_with_other_points_or_places(self) -> None:
        payload = made_up_season({"Arsenal": [3, 6, 9], "Chelsea": [1, 4, 7], "Leeds": [1, 2, 3]})

        def tables() -> dict[str, list[list[Any]]]:
            by_k = []
            for k in range(3):
                rows = [
                    (places[k] or 0, [team, 0, 0, 0, 0, 0, 0, points[k], []])
                    for team, places, points, _differences in payload["series"]
                ]
                by_k.append([row for _place, row in sorted(rows)])
            return {"overall": [*by_k, payload["table"]]}

        self.assertTrue(from_one_publish(payload, tables()))
        other_points = tables()
        other_points["overall"][1][0][7] -= 1
        other_places = tables()
        other_places["overall"][1][1:] = reversed(other_places["overall"][1][1:])  # those two are level
        another_club = tables()
        another_club["overall"][1][0][0] = 99
        for older in (other_points, other_places, another_club):
            self.assertFalse(from_one_publish(payload, older))


class StoredPictureTests(SimpleTestCase):
    def test_links_share_a_stored_picture_only_if_it_is_the_same(self) -> None:
        points = {"Arsenal": [3, 6, 9], "Chelsea": [1, 2, 7], "Leeds": [0, 3, 3]}
        payload = made_up_season(points, playoffs=True, half_time=True)
        ratings = rated(c1=[(2025, 1636)], c2=[(2025, 1600)])
        # Every view has tables of its own.
        tables = {
            view: [[[1 + (n + k) % 3, k, 0, 0, 0, 0, 0, 10 * v + n, []] for n in range(3)] for k in range(4)]
            for v, view in enumerate(("overall", "home", "away", "form", "ht"))
        }
        queries = ["", "&show=race&week=1", "&show=race&by=position", "&show=race&clubs=top", "&show=race&clubs=bottom"]
        queries += [f"&show={card}{adds}" for card in CARDS for adds in ("", "&v=1")]
        queries += [f"&show=table&table={view}{week}" for view in ("home", "away", "ht") for week in ("", "&week=1")]
        queries += ["&show=table&week=1", "&show=fixtures&week=1", "&show=fixtures&week=playoffs"]
        for club in (1, 2):
            queries += [f"&view=team&team={club}{adds}" for adds in ("", "&against=3")]
            queries += [f"&view=team&team={club}&show={chart}" for chart in CLUB_CHARTS]

        shown: dict[str, set[Any]] = {}
        for query in queries:
            found = read_link(QueryDict(BASE + query), payload, 1)
            assert found is not None
            self.assertEqual(found[1], [], query)
            said = words_for(found[0], payload, NOW.date(), ratings)
            facts = facts_for(found[0], payload, tables=tables, ratings=ratings)
            shown.setdefault(previews._key(found[0]), set()).add((said.label, said.headline, said.when, facts))
        for key, pictures in shown.items():
            with self.subTest(key):
                self.assertEqual(len(pictures), 1)

    def test_what_doesn_t_change_the_picture_is_not_in_the_key(self) -> None:
        for links in (
            [ShareLink(39, 2025, show=show, v=v) for show in (None, "race") for v in (None, 1, 2)],
            [ShareLink(39, 2025, show=show) for show in ("table", "projection", "game-state", "records", "grid")],
            [ShareLink(39, 2025, team=1, show=show) for show in (None, *CLUB_CHARTS)],
            [ShareLink(39, 2025, team=1, against=against) for against in (None, 2, 3)],
        ):
            with self.subTest(links[-1]):
                self.assertEqual(len({previews._key(link) for link in links}), 1)


PICTURE = b"a picture"
STAMP = "release:7:3"


def race(week: int) -> ShareLink:
    """Links to different pictures."""
    return ShareLink(39, 2025, show="race", week=week)


class SlowDrawing:
    """A drawing that goes on until the test lets it finish."""

    def __init__(self) -> None:
        self.began = 0
        self.inside = threading.Event()
        self.may_finish = threading.Event()

    def __call__(self) -> bytes:
        self.began += 1
        self.inside.set()
        if not self.may_finish.wait(30):
            raise AssertionError("the test never let the drawing finish")
        return PICTURE


class WatchedLock:
    """A lock that says when somebody comes for it."""

    def __init__(self) -> None:
        self.came = threading.Semaphore(0)
        self._lock = threading.Lock()

    def acquire(self, timeout: float) -> bool:
        self.came.release()
        return self._lock.acquire(timeout=timeout)

    def release(self) -> None:
        self._lock.release()


def unexpected() -> bytes:
    raise AssertionError("drawn again")


def broken() -> bytes:
    raise RuntimeError("broken")


class RushTests(SimpleTestCase):
    """Many requests at once. Nobody waits for time alone to pass, except where the wait is what is tried."""

    def setUp(self) -> None:
        caches["previews"].clear()
        self.drawing = SlowDrawing()
        self.answers: queue.Queue[bytes | None] = queue.Queue()
        self.threads: list[threading.Thread] = []
        # Long enough that a busy machine doesn't end it. No test but one waits for it.
        self.enterContext(patch("data.previews.WAIT_SECONDS", 20))
        self.lock = WatchedLock()
        self.enterContext(patch.object(previews._limits, "drawing", self.lock))
        self.addCleanup(self.finish)  # the last one here is done first, while the two above still hold

    def finish(self) -> None:
        self.drawing.may_finish.set()
        for thread in self.threads:
            thread.join()

    def ask(self, link: ShareLink, make: Callable[[], bytes] | None = None) -> bytes | None:
        return preview(link, STAMP, None, make or self.drawing)

    def begin(self, link: ShareLink) -> None:
        """Ask in a thread of its own."""
        thread = threading.Thread(target=lambda: self.answers.put(self.ask(link)))
        self.threads.append(thread)
        thread.start()

    def begin_and_wait_for_the_lock(self, link: ShareLink) -> None:
        self.begin(link)
        self.assertTrue(self.lock.came.acquire(timeout=20))

    def next_answer(self) -> bytes | None:
        return self.answers.get(timeout=20)

    def test_two_at_once_for_one_picture_draw_it_once(self) -> None:
        self.begin_and_wait_for_the_lock(race(1))
        self.assertTrue(self.drawing.inside.wait(20))
        self.begin_and_wait_for_the_lock(race(1))
        self.drawing.may_finish.set()
        self.assertEqual([self.next_answer(), self.next_answer()], [PICTURE, PICTURE])
        self.assertEqual(self.drawing.began, 1)

    def test_ten_at_once_for_one_picture(self) -> None:
        for _ in range(10):
            self.begin(race(1))
        # These come while the picture is still being drawn.
        self.assertEqual([self.next_answer() for _ in range(8)], [None] * 8)
        self.drawing.may_finish.set()
        self.assertEqual([self.next_answer() for _ in range(2)], [PICTURE] * 2)
        self.assertEqual(self.drawing.began, 1)
        self.assertEqual([self.ask(race(1), unexpected) for _ in range(10)], [PICTURE] * 10)

    def test_the_third_for_a_third_picture_doesn_t_wait(self) -> None:
        for week in (1, 2):
            self.begin_and_wait_for_the_lock(race(week))
        with self.assertLogs("data.previews", "INFO") as logs:
            started = time.monotonic()
            self.assertIsNone(self.ask(race(3)))
            took = time.monotonic() - started
        self.assertLess(took, 0.5)
        self.assertEqual(logs.output, ["INFO:data.previews:Link preview: stand-in for race (busy)"])
        self.drawing.may_finish.set()
        self.assertEqual([self.next_answer(), self.next_answer()], [PICTURE, PICTURE])
        self.assertEqual(self.ask(race(3)), PICTURE)  # both places are free again

    def test_a_stored_picture_needs_no_place(self) -> None:
        self.ask(race(3), lambda: PICTURE)
        for week in (1, 2):
            self.lock.came = threading.Semaphore(0)
            self.begin_and_wait_for_the_lock(race(week))
        self.assertEqual(self.ask(race(3), unexpected), PICTURE)

    def test_a_slow_drawing_is_given_up_by_the_second_and_kept_by_the_first(self) -> None:
        self.begin(race(1))
        self.assertTrue(self.drawing.inside.wait(20))
        with patch("data.previews.WAIT_SECONDS", 0.2), self.assertLogs("data.previews", "INFO") as logs:
            for _ in range(previews.AT_ONCE):  # the one who gave up gave its place back
                self.assertIsNone(self.ask(race(1)))
        self.assertEqual(logs.output, ["INFO:data.previews:Link preview: stand-in for race (slow)"] * 2)
        self.drawing.may_finish.set()
        self.assertEqual(self.next_answer(), PICTURE)
        self.assertEqual(self.ask(race(1), unexpected), PICTURE)

    def test_a_drawing_that_fails_lets_the_next_one_try(self) -> None:
        with self.assertNoLogs("data.previews", "INFO"):  # the view says it, whatever failed
            for _ in range(previews.AT_ONCE + 1):
                with self.assertRaisesMessage(RuntimeError, "broken"):
                    self.ask(race(1), broken)
        self.assertEqual(self.ask(race(1), lambda: PICTURE), PICTURE)

    def test_a_picture_of_another_stamp_is_drawn_again(self) -> None:
        self.ask(race(1), lambda: b"older")
        self.assertEqual(preview(race(1), "release:8:3", None, lambda: PICTURE), PICTURE)
        self.assertEqual(preview(race(1), "release:8:3", None, unexpected), PICTURE)

    def test_the_log_says_what_was_drawn(self) -> None:
        for link, kind in (
            (ShareLink(39, 2025), "race"),
            (ShareLink(39, 2025, show="grid"), "table"),
            (ShareLink(39, 2025, team=1, show="rating"), "club"),
            (ShareLink(39, 2025, show="fixtures", week=3), "fixtures"),
        ):
            with self.subTest(kind), self.assertLogs("data.previews", "INFO") as logs:
                self.ask(link, lambda: PICTURE)
                self.assertEqual(len(logs.output), 1)
                self.assertRegex(logs.output[0], rf"Link preview: drew {kind} in \d+\.\d s$")


class AllowanceTests(SimpleTestCase):
    """How many new pictures one visitor can have drawn in a minute."""

    def setUp(self) -> None:
        caches["previews"].clear()
        self.clock = 1000.0
        self.enterContext(patch("data.previews._now", side_effect=lambda: self.clock))

    def draws(self, week: int, address: str | None) -> bool:
        return preview(race(week), STAMP, address, lambda: PICTURE) is not None

    def use_up(self, address: str | None) -> None:
        for week in range(previews.DRAWINGS_A_MINUTE):
            self.assertTrue(self.draws(1000 + week, address))
        caches["previews"].clear()

    def test_the_21st_new_picture_in_a_minute_is_the_mascot(self) -> None:
        with self.assertLogs("data.previews", "INFO") as logs:
            for week in range(1, 21):
                self.assertTrue(self.draws(week, "192.0.2.1"))
            self.assertFalse(self.draws(21, "192.0.2.1"))
            self.assertTrue(self.draws(21, "192.0.2.2"))
        self.assertTrue(logs.output[20].endswith("Link preview: stand-in for race (limit)"))
        self.assertNotIn("192.0.2", "".join(logs.output))
        for _ in range(3):
            self.assertTrue(self.draws(20, "192.0.2.1"))  # a stored one costs nothing

    def test_a_minute_later_the_visitor_is_forgotten(self) -> None:
        self.use_up("192.0.2.1")
        self.clock += 59
        self.assertFalse(self.draws(1, "192.0.2.1"))
        self.clock += 1
        self.assertTrue(self.draws(1, "192.0.2.2"))
        self.assertEqual([visitor for _, visitor in previews._limits.drawn], ["192.0.2.2"])
        self.assertTrue(self.draws(2, "192.0.2.1"))

    def test_who_shares_an_allowance(self) -> None:
        for address, same, other in (
            ("2001:db8:1:2::1", "2001:db8:1:2:ffff:ffff:ffff:ffff", "2001:db8:1:3::1"),
            ("192.0.2.1", "::ffff:192.0.2.1", "::ffff:192.0.2.2"),  # as a server that speaks both may write it
            (None, "not an address", "192.0.2.1"),
        ):
            with self.subTest(address):
                previews.reset()
                self.use_up(address)
                self.assertFalse(self.draws(1, same))
                self.assertTrue(self.draws(1, other))

    def test_a_drawing_that_fails_counts(self) -> None:
        """It costs as much as one that works."""
        for _ in range(previews.DRAWINGS_A_MINUTE):
            with self.assertRaises(RuntimeError):
                preview(race(1), STAMP, "192.0.2.1", broken)
        self.assertFalse(self.draws(1, "192.0.2.1"))
