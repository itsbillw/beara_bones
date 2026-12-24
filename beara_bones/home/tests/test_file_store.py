"""Tests of the site's gate to the file store: who is let in, who is refused, and for how long."""

import multiprocessing
import os
import threading
import time
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import AbstractContextManager, contextmanager, nullcontext
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock, patch
from xml.etree.ElementTree import ParseError

import certifi
from django.conf import settings
from django.core.cache import caches
from django.core.cache.backends.base import BaseCache
from django.core.cache.backends.filebased import FileBasedCache
from django.test import SimpleTestCase, override_settings
from minio import Minio
from minio.error import InvalidResponseError, S3Error, ServerError
from urllib3.exceptions import MaxRetryError, ProtocolError, ReadTimeoutError

from football.object_store import ObjectStoreNotConfigured, StoreTrouble
from home import error_alerts, file_store
from home.file_store import badge_store, vault_store
from home.tests.fake_store import fake_store, s3_error, store_switched_off

Door = Callable[[], AbstractContextManager[Minio | None]]


def clearing_up() -> AbstractContextManager[Minio]:
    return vault_store(clearing_up=True)


def ask() -> None:
    """Ask the store one question, as a badge does."""
    with badge_store() as client:
        client.stat_object("football", "k")


def read(client: Minio, key: str) -> None:
    client.get_object("learning", key).read()


def read_in_pieces(client: Minio, key: str) -> None:
    for _ in client.get_object("learning", key).stream(700):
        pass


@contextmanager
def asking() -> Iterator[None]:
    """``ask`` in the form of a door."""
    ask()
    yield


def no_answer() -> MaxRetryError:
    return MaxRetryError(MagicMock(), "/", ReadTimeoutError(MagicMock(), "/", "too slow"))


def fail(door: Door = badge_store) -> None:
    """Go in, and have the store give no answer. Raises StoreTrouble, as any such request does."""
    with door():
        raise no_answer()


@contextmanager
def held_request(door: Door = badge_store, error: Exception | None = None) -> Iterator[Callable[[], None]]:
    """A request that stays inside the gate, in a thread of its own.

    Gives a function that ends it, well or with ``error``, and waits until it has left. Leaving this
    context ends it too, so a failed test leaves nothing behind for the next.
    """
    inside, may_leave = threading.Event(), threading.Event()

    def visit() -> None:
        try:
            with door():
                inside.set()
                may_leave.wait()
                if error:
                    raise error
        except StoreTrouble:
            pass  # what the gate makes of ``error``

    thread = threading.Thread(target=visit)

    def end() -> None:
        may_leave.set()
        thread.join()

    thread.start()
    try:
        if not inside.wait(5):
            raise AssertionError("the request was not let in")
        yield end
    finally:
        end()


class GateTests(SimpleTestCase):
    def setUp(self) -> None:
        self.clock = 0.0  # the pause goes by this; waiting for a place goes by real time
        self.enterContext(patch("home.file_store._now", side_effect=lambda: self.clock))

    def fake_client(self) -> MagicMock:
        """For tests of the gate alone, without a store: the patched get_s3_client."""
        mock: MagicMock = self.enterContext(patch("football.object_store.get_s3_client"))
        return mock

    def start_trouble(self) -> None:
        with self.assertRaises(StoreTrouble):
            fail()

    def assert_refused_at_once(self) -> None:
        """A vault page would wait 3 seconds for a place. A tighter limit could fail on a busy machine."""
        started = time.monotonic()
        with self.assertRaises(StoreTrouble), vault_store():
            pass
        self.assertLess(time.monotonic() - started, 1.5)

    # --- What the store does ---

    def test_a_stuck_store_is_given_up_after_three_seconds(self):
        with fake_store(None) as asked:
            started = time.monotonic()
            with self.assertRaises(StoreTrouble):
                ask()
            took = time.monotonic() - started
        self.assertGreater(took, 2.5)
        self.assertLess(took, 4.5)
        self.assertEqual(asked, ["HEAD /football/k"])  # no second try

    def test_a_store_that_is_switched_off_is_given_up_at_once(self):
        with store_switched_off():
            started = time.monotonic()
            with self.assertRaises(StoreTrouble):
                ask()
            self.assertLess(time.monotonic() - started, 1.5)

    def test_no_such_file_is_an_answer(self):
        with fake_store(files={}) as asked:
            for _ in range(2):
                with self.assertRaises(S3Error) as caught:
                    ask()
                self.assertEqual(caught.exception.code, "NoSuchKey")
        self.assertEqual(len(asked), 2)

    def test_an_error_from_the_store_is_trouble(self):
        self.fake_client()
        errors = [
            s3_error("InternalError"),
            s3_error("AccessDenied", 403),
            ServerError("server failed", 503),
            no_answer(),
            ConnectionResetError(),
            ParseError(),
        ]
        for error in errors:
            with self.subTest(error=repr(error)):
                file_store.reset()
                with self.assertRaises(StoreTrouble) as caught, badge_store():
                    raise error
                self.assertIs(caught.exception.__cause__, error)
                self.assert_refused_at_once()

    def test_a_request_the_store_calls_bad_starts_no_pause(self):
        self.fake_client()
        for status in (400, 413, 414):
            with self.subTest(status=status):
                with self.assertRaises(StoreTrouble), badge_store():
                    raise s3_error("InvalidRequest", status)
                with badge_store():
                    pass

    def test_a_refusal_without_a_reason_starts_no_pause(self):
        """Through the real client. If a new minio keeps the status elsewhere, this fails."""
        for method in ("get_object", "stat_object", "remove_object"):
            for status in (400, 413, 414):
                with self.subTest(method=method, status=status), fake_store(refusal=status):
                    file_store.reset()
                    with self.assertRaises(StoreTrouble) as caught, vault_store() as client:
                        getattr(client, method)("learning", "k")
                    self.assertTrue(caught.exception.untold)
                    with vault_store():
                        pass

    def test_any_other_answer_without_a_reason_is_trouble(self):
        for method in ("get_object", "stat_object", "remove_object"):
            for status in (403, 429, 500, 503):
                with self.subTest(method=method, status=status), fake_store(refusal=status):
                    file_store.reset()
                    with self.assertRaises(StoreTrouble) as caught, vault_store() as client:
                        getattr(client, method)("learning", "k")
                    self.assertFalse(caught.exception.untold)
                    self.assert_refused_at_once()

    def test_a_missing_bucket_is_a_bad_question_and_not_a_missing_file(self):
        self.fake_client()
        for door in (badge_store, vault_store):
            with self.subTest(door=door.__name__):
                with self.assertLogs("home.file_store", "WARNING") as logs:
                    with self.assertRaises(StoreTrouble) as caught, door():
                        raise s3_error("NoSuchBucket", 404)
                self.assertIn("NoSuchBucket", logs.output[0])
                self.assertTrue(caught.exception.untold)
                with door():
                    pass

    def test_an_answer_that_breaks_off_is_about_that_file_alone(self):
        for ending in ("closed", "reset"):
            for reading in (read, read_in_pieces):
                with self.subTest(ending=ending, reading=reading.__name__), fake_store(damaged={"private": ending}):
                    file_store.reset()
                    with self.assertLogs("home.file_store", "WARNING") as logs:
                        with self.assertRaises(StoreTrouble) as caught, vault_store() as client:
                            reading(client, "private")
                    self.assertTrue(caught.exception.untold)
                    self.assertIn("ProtocolError", logs.output[0])
                    self.assertNotIn("private", logs.output[0])
                    with vault_store() as client:
                        reading(client, "another")

    def test_an_answer_that_never_begins_or_gets_stuck_is_trouble(self):
        for ending in ("no answer", "stuck"):
            with (
                self.subTest(ending=ending),
                patch("home.file_store.ANSWER_SECONDS", 0.3),
                fake_store(damaged={"k": ending}),
            ):
                file_store.reset()
                with self.assertRaises(StoreTrouble) as caught, vault_store() as client:
                    read(client, "k")
                self.assertFalse(caught.exception.untold)
                self.assert_refused_at_once()

    def test_an_upload_that_gets_no_answer_is_trouble(self):
        """Sending a big file begins with a question for which the client raises the error of a broken-off answer."""
        size = 6 * 1024 * 1024
        with fake_store(damaged={"k": "no answer"}):
            with self.assertRaises(StoreTrouble) as caught, vault_store(sending=True) as client:
                client.put_object("learning", "k", BytesIO(bytes(size)), size)
            self.assertIsInstance(caught.exception.__cause__, ProtocolError)
            self.assert_refused_at_once()

    def test_a_store_that_crashed_while_answering_refuses_the_next_question(self):
        with fake_store(damaged={"k": "reset"}):
            with self.assertRaises(StoreTrouble), vault_store() as client:
                read(client, "k")
        with store_switched_off():
            with self.assertRaises(StoreTrouble) as caught, vault_store() as client:
                read(client, "another")
            self.assertIsInstance(caught.exception.__cause__, MaxRetryError)  # it was asked
        with fake_store() as asked:
            self.assert_refused_at_once()
        self.assertEqual(asked, [])

    def test_a_store_that_is_not_set_up_is_not_trouble(self):
        with patch.dict(os.environ):
            for name in [n for n in os.environ if n.startswith("S3_")]:
                del os.environ[name]
            for _ in range(2):
                with self.assertRaises(ObjectStoreNotConfigured):
                    ask()

    def test_a_file_sent_in_pieces_to_a_slow_store_is_saved(self):
        size = 6 * 1024 * 1024  # two pieces
        with (
            fake_store(piece_delay=3.5) as asked,
            self.assertNoLogs("urllib3", "WARNING"),  # it would name the address
            vault_store(sending=True) as client,
        ):
            client.put_object("learning", "k", BytesIO(bytes(size)), size)
        self.assertEqual(len([question for question in asked if question.startswith("PUT")]), 2)

    # --- The pause after trouble ---

    def test_after_trouble_the_store_is_left_alone_for_a_minute(self):
        get_client = self.fake_client()
        stat_object = get_client.return_value.stat_object
        stat_object.side_effect = no_answer()
        with self.assertRaises(StoreTrouble):
            ask()
        stat_object.side_effect = None

        self.clock = 59
        with self.assertRaises(StoreTrouble):
            ask()
        self.assertEqual(get_client.call_count, 1)

        self.clock = 61
        ask()
        ask()
        self.assertEqual(stat_object.call_count, 3)

    def test_only_one_request_tries_again(self):
        self.fake_client()
        self.start_trouble()
        self.clock = 61
        with held_request() as end:
            self.assert_refused_at_once()
            end()
            with held_request(), vault_store():
                pass  # the trouble is over: two are let in at once

    def test_a_try_that_fails_starts_another_minute(self):
        self.fake_client()
        self.start_trouble()
        self.clock = 61
        with self.assertRaises(StoreTrouble):
            fail()
        self.clock = 100
        self.assert_refused_at_once()
        self.clock = 122
        with vault_store():
            pass

    def test_an_unexpected_error_in_the_try_lets_the_next_request_try(self):
        self.fake_client()
        self.start_trouble()
        self.clock = 61
        with self.assertRaises(KeyError), badge_store():
            raise KeyError("a mistake of our own")
        with held_request():  # let in to try
            self.assert_refused_at_once()  # so the mistake was not taken for an answer

    def test_a_try_that_meets_a_damaged_file_lets_the_next_request_try(self):
        with fake_store(damaged={"k": "closed"}) as asked:
            self.start_trouble()
            self.clock = 61
            with self.assertRaises(StoreTrouble), vault_store() as client:
                read(client, "k")
            with held_request():  # let in to try
                self.assert_refused_at_once()  # so the broken-off answer didn't end the trouble
        self.assertEqual(asked, ["GET /learning/k"])

    def test_a_try_that_finds_no_place_lets_the_next_request_try(self):
        self.fake_client()
        with held_request() as end:
            self.start_trouble()
            with held_request(clearing_up):
                self.clock = 61
                with self.assertRaises(StoreTrouble), badge_store():
                    pass
                end()
                with vault_store():
                    pass

    def test_no_such_file_ends_the_trouble(self):
        self.fake_client()
        self.start_trouble()
        self.clock = 61
        with self.assertRaises(S3Error), badge_store():
            raise s3_error("NoSuchKey", 404)
        with held_request(), vault_store():
            pass  # two at once

    def test_an_answer_from_before_the_trouble_does_not_end_it(self):
        self.fake_client()
        with held_request() as end:
            self.start_trouble()
            end()
        self.clock = 59
        self.assert_refused_at_once()

    def test_a_failure_from_before_the_trouble_does_not_make_the_pause_longer(self):
        self.fake_client()
        with held_request(error=no_answer()) as end:
            self.start_trouble()
            self.clock = 30
            end()
        self.clock = 61
        with vault_store():
            pass

    def test_a_late_answer_does_not_end_a_newer_trouble(self):
        self.fake_client()
        self.start_trouble()
        self.clock = 61
        with held_request() as end_first_try:
            with clearing_up():
                pass  # an answer: the first trouble is over
            self.start_trouble()
            self.clock = 122
            with held_request():  # tries again in the second trouble
                end_first_try()
                self.assert_refused_at_once()

    def test_a_request_that_waited_while_trouble_came_is_refused(self):
        get_client = self.fake_client()
        with (
            ThreadPoolExecutor(1) as pool,
            held_request(error=no_answer()) as end,
            held_request(),
        ):
            waiting = pool.submit(ask)
            time.sleep(0.2)
            end()
            with self.assertRaises(StoreTrouble):
                waiting.result()
        self.assertEqual(get_client.call_count, 2)

    def test_clearing_up_is_let_in_during_the_pause(self):
        self.fake_client()
        self.start_trouble()
        self.assert_refused_at_once()
        with clearing_up():
            pass

    def test_clearing_up_that_gets_an_answer_ends_the_trouble(self):
        self.fake_client()
        self.start_trouble()
        with clearing_up():
            pass
        with vault_store():
            pass

    def test_clearing_up_that_fails_starts_another_minute(self):
        self.fake_client()
        self.start_trouble()
        self.clock = 30
        with self.assertRaises(StoreTrouble):
            fail(clearing_up)
        self.clock = 61
        self.assert_refused_at_once()
        self.clock = 91
        with vault_store():
            pass

    def test_clearing_up_does_not_take_the_turn_to_try_again(self):
        self.fake_client()
        self.start_trouble()
        self.clock = 61
        with held_request(clearing_up), vault_store():
            pass

    # --- Badges that arrive while one request tries again ---

    def seconds_until_refused(self, door: Door = badge_store) -> float:
        started = time.monotonic()
        with self.assertRaises(StoreTrouble), door():
            pass
        return time.monotonic() - started

    def test_all_badges_are_shown_once_the_store_is_back(self):
        with store_switched_off(), self.assertRaises(StoreTrouble):
            ask()
        self.clock = 61
        with fake_store(0.04), ThreadPoolExecutor(4) as pool:
            list(pool.map(lambda _: ask(), range(20)))  # raises if one was refused

    def test_a_store_that_is_still_stuck_holds_a_page_for_half_a_second(self):
        with store_switched_off(), self.assertRaises(StoreTrouble):
            ask()
        self.clock = 61
        with fake_store(None) as asked:
            started = time.monotonic()
            with ThreadPoolExecutor(4) as pool:
                badges = [pool.submit(self.seconds_until_refused, asking) for _ in range(20)]
                page = pool.submit(time.monotonic)
                waited = page.result() - started
                for badge in badges:
                    badge.result()
            took = time.monotonic() - started
        self.assertGreater(waited, 0.4)
        self.assertLess(waited, 1.5)
        self.assertLess(took, 4.5)  # the one try takes 3
        self.assertEqual(len(asked), 1)

    def test_a_try_that_fails_refuses_the_waiting_badges_at_once(self):
        self.fake_client()
        self.start_trouble()
        self.clock = 61
        with (
            patch("home.file_store.BADGE_WAIT", 4),
            held_request(error=no_answer()) as end,
            ThreadPoolExecutor(2) as pool,
        ):
            waiting = [pool.submit(self.seconds_until_refused) for _ in range(2)]
            time.sleep(0.5)
            self.assertFalse(any(badge.done() for badge in waiting))
            end()
            for badge in waiting:
                self.assertLess(badge.result(), 2)

    def test_after_one_badge_waited_in_vain_others_do_not_wait_for_that_try(self):
        self.fake_client()
        self.start_trouble()
        with patch("home.file_store.BADGE_WAIT", 1.5):
            for minutes in (1, 2):  # each try is waited for once
                self.clock = minutes * 61
                with held_request(error=no_answer()), ThreadPoolExecutor(2) as pool:
                    first = pool.submit(self.seconds_until_refused)
                    time.sleep(0.8)
                    already_waiting = pool.submit(self.seconds_until_refused)
                    self.assertGreater(first.result(), 1.4)
                    self.assertLess(already_waiting.result(), 1.2)
                    self.assertLess(self.seconds_until_refused(), 1)

    def test_in_the_pause_a_badge_is_refused_at_once(self):
        self.fake_client()
        self.start_trouble()
        with patch("home.file_store.BADGE_WAIT", 1.5):
            self.clock = 59
            self.assertLess(self.seconds_until_refused(), 1)
            self.clock = 61
            with held_request():
                with self.assertRaises(StoreTrouble):
                    fail(clearing_up)  # which starts another pause, although one is still trying
                self.assertLess(self.seconds_until_refused(), 1)

    def test_a_vault_page_does_not_wait_for_the_try(self):
        self.fake_client()
        self.start_trouble()
        self.clock = 61
        with patch("home.file_store.BADGE_WAIT", 3), held_request():
            self.assert_refused_at_once()

    def test_a_try_is_refused_if_a_new_pause_begins_before_it_has_a_place(self):
        self.fake_client()
        self.start_trouble()
        self.clock = 61
        with (
            held_request(clearing_up, no_answer()) as end,
            held_request(clearing_up),
            ThreadPoolExecutor(1) as pool,
        ):
            page = pool.submit(self.seconds_until_refused, vault_store)
            time.sleep(0.3)
            self.assertFalse(page.done())
            end()  # the place is free, but the store has just failed again
            self.assertLess(page.result(), 2)

    def test_one_waiting_badge_takes_the_turn_after_a_try_that_says_nothing(self):
        stat_object = self.fake_client().return_value.stat_object
        self.start_trouble()
        self.clock = 61
        stat_object.side_effect = no_answer()
        with (
            patch("home.file_store.BADGE_WAIT", 4),
            held_request(error=s3_error("InvalidRequest", 400)) as end,
            ThreadPoolExecutor(3) as pool,
        ):
            waiting = [pool.submit(self.seconds_until_refused, asking) for _ in range(3)]
            time.sleep(0.5)
            stat_object.assert_not_called()
            end()
            for badge in waiting:
                self.assertLess(badge.result(), 2)
        self.assertEqual(stat_object.call_count, 1)  # its try failed, so the other two were refused

    def test_a_waiting_badge_takes_over_when_the_one_trying_finds_no_place(self):
        self.fake_client()
        self.start_trouble()
        self.clock = 61
        with (
            patch("home.file_store.BADGE_WAIT", 1),
            patch("home.file_store.VAULT_WAIT", 0.6),
            held_request(clearing_up, no_answer()),
            held_request(clearing_up, no_answer()),
            ThreadPoolExecutor(2) as pool,
        ):
            page = pool.submit(self.seconds_until_refused, vault_store)
            time.sleep(0.3)
            badge = pool.submit(self.seconds_until_refused)
            page.result()
            # 0.3 until the page gives up, and then 1 for a place. If nobody told it, it would be 2.
            self.assertLess(badge.result(), 1.7)

    def test_a_waiting_badge_holds_no_place(self):
        self.fake_client()
        self.start_trouble()
        self.clock = 61
        with (
            patch("home.file_store.BADGE_WAIT", 4),
            held_request(),
            ThreadPoolExecutor(2) as pool,
        ):
            waiting = [pool.submit(ask) for _ in range(2)]
            time.sleep(0.5)
            self.assertFalse(any(badge.done() for badge in waiting))
            with clearing_up():  # let in, so the second place was free
                pass
            for badge in waiting:
                badge.result(2)  # let in too: that was an answer, so the trouble is over

    # --- Two places ---

    def test_a_badge_gives_up_when_no_place_comes_free(self):
        self.fake_client()
        with held_request() as end, held_request():
            started = time.monotonic()
            with self.assertRaises(StoreTrouble), badge_store():
                pass
            took = time.monotonic() - started
            self.assertGreater(took, 0.4)
            self.assertLess(took, 2)
            end()
            with badge_store():
                pass  # nothing was paused

    def test_after_a_badge_gave_up_others_do_not_wait_for_five_seconds(self):
        self.fake_client()

        def badge(seconds_later: float) -> float:
            """How long a badge waits before it gives up. Only the clock is moved, not the waiting itself."""
            clock = SimpleNamespace(monotonic=lambda: time.monotonic() + seconds_later)
            with patch("home.file_store.time", clock), patch("home.file_store.BADGE_WAIT", 1.5):
                started = time.monotonic()
                with self.assertRaises(StoreTrouble), badge_store():
                    pass
                return time.monotonic() - started

        with held_request(), held_request():
            self.assertGreater(badge(0), 1.4)
            self.assertLess(badge(3), 1)
            self.assertGreater(badge(5.1), 1.4)  # the one refused at 3 seconds didn't start the five again

    def test_when_a_badge_gives_up_those_already_waiting_do_too(self):
        self.fake_client()

        def gives_up_at() -> float:
            with self.assertRaises(StoreTrouble), badge_store():
                pass
            return time.monotonic()

        with (
            held_request(),
            held_request(),
            patch("home.file_store.BADGE_WAIT", 1.5),
            ThreadPoolExecutor(2) as pool,
        ):
            first = pool.submit(gives_up_at)
            time.sleep(1)
            second = pool.submit(gives_up_at)
            self.assertLess(second.result() - first.result(), 0.5)  # 1 if it waited its own time out

    def test_a_busy_store_loses_no_badge(self):
        self.fake_client()
        inside: list[int] = []
        most = 0

        def badge(number: int) -> None:
            nonlocal most
            with badge_store():
                inside.append(number)
                most = max(most, len(inside))
                time.sleep(0.2)
                inside.remove(number)

        with ThreadPoolExecutor(8) as pool:
            list(pool.map(badge, range(8)))  # raises if one was refused
        self.assertEqual(most, 2)

    def test_a_long_queue_of_badges_is_cut_short(self):
        self.fake_client()

        def badge(_: int) -> bool:
            try:
                with badge_store():
                    time.sleep(0.4)
            except StoreTrouble:
                return False
            return True

        started = time.monotonic()
        with ThreadPoolExecutor(4) as pool:
            shown = list(pool.map(badge, range(40)))
        self.assertLess(time.monotonic() - started, 6)  # 8 without a limit
        self.assertIn(True, shown)
        self.assertIn(False, shown)

    def test_a_vault_page_waits_its_turn_although_a_badge_gave_up(self):
        self.fake_client()
        with held_request() as end, held_request():
            with self.assertRaises(StoreTrouble), badge_store():
                pass
            later = threading.Timer(1, end)
            later.start()
            self.addCleanup(later.join)
            with vault_store():
                pass

    def test_a_vault_page_gives_up_after_three_seconds(self):
        self.fake_client()
        with held_request(), held_request():
            started = time.monotonic()
            with self.assertRaises(StoreTrouble), vault_store():
                pass
            took = time.monotonic() - started
        self.assertGreater(took, 2.9)
        self.assertLess(took, 4.5)

    # --- What the store and the owner are told ---

    def test_the_limits_and_the_certificates(self):
        get_client = self.fake_client()
        for sending, connect, answer in ((False, 1, 3), (True, 30, 30)):
            with self.subTest(sending=sending):
                with vault_store(sending=sending):
                    pass
                settings = get_client.call_args.kwargs["http_client"].connection_pool_kw
                self.assertEqual(settings["timeout"].connect_timeout, connect)
                self.assertEqual(settings["timeout"].read_timeout, answer)
                self.assertEqual(settings["retries"].total, 0)
                self.assertEqual(settings["cert_reqs"], "CERT_REQUIRED")

        for own_file, expected in (("", certifi.where()), ("/some/ca.pem", "/some/ca.pem")):
            with self.subTest(own_file=own_file), patch.dict(os.environ, {"SSL_CERT_FILE": own_file}):
                with vault_store():
                    pass
                settings = get_client.call_args.kwargs["http_client"].connection_pool_kw
                self.assertEqual(settings["ca_certs"], expected)

    def test_trouble_says_whether_the_page_should_tell_of_it(self):
        self.fake_client()

        def trouble(error: Exception, *, sending: bool) -> StoreTrouble:
            with self.assertRaises(StoreTrouble) as caught, vault_store(sending=sending):
                raise error
            return caught.exception

        self.assertTrue(trouble(s3_error("EntityTooLarge", 413), sending=True).untold)
        self.assertTrue(trouble(no_answer(), sending=True).untold)
        self.assertFalse(trouble(AssertionError("let in"), sending=True).untold)  # refused: nothing was sent
        file_store.reset()
        self.assertFalse(trouble(no_answer(), sending=False).untold)

    def test_a_question_that_the_store_calls_bad_is_left_for_the_page_to_tell_of(self):
        self.fake_client()
        for status in (400, 413, 414):
            for door in (badge_store, vault_store):
                with self.subTest(status=status, door=door.__name__):
                    with self.assertRaises(StoreTrouble) as caught, door():
                        raise s3_error("InvalidRequest", status)
                    self.assertTrue(caught.exception.untold)

    def test_the_log_does_not_name_the_file(self):
        with (
            store_switched_off(),
            self.assertLogs(level="WARNING") as logs,
            self.assertRaises(StoreTrouble),
            vault_store() as client,
        ):
            client.stat_object("learning", "users/7/private-name.pdf")
        text = "\n".join(logs.output)
        self.assertIn("MaxRetryError", text)
        for private in ("private-name", "users/7", "127.0.0.1"):
            self.assertNotIn(private, text)

    def test_the_log_has_the_code_of_the_store(self):
        self.fake_client()
        errors = (
            (s3_error("InternalError"), "S3Error InternalError"),
            (ServerError("private", 503), "ServerError 503"),
            (InvalidResponseError(414, "text/plain", "private"), "InvalidResponseError 414"),
        )
        for error, logged in errors:
            with self.subTest(logged=logged):
                file_store.reset()
                with (
                    self.assertLogs("home.file_store", "WARNING") as logs,
                    self.assertRaises(StoreTrouble),
                    badge_store(),
                ):
                    raise error
                self.assertIn(logged, logs.output[0])
                self.assertNotIn("private", logs.output[0])


OUTAGE = (
    "The file store isn't answering (14:05, Spain time). Football pages work, but some badges may show initials. "
    "Vault files can't be opened or saved. I'll tell you when the site next gets an answer from it."
)
BACK = "The file store is answering again."


def shared_notes() -> BaseCache:
    return caches["file_store_notes"]


@contextmanager
def slow_claims(seconds: float) -> Iterator[None]:
    """Hold open the moment between looking for the note that a message is being sent, and writing it.

    It ends as soon as two are in it, so that both have found no note.
    """
    write = FileBasedCache.set
    two = threading.Barrier(2)

    def slow_write(notes: FileBasedCache, key: str, *args: Any, **kwargs: Any) -> None:
        if key.startswith("file-store-telling"):
            try:
                two.wait(seconds)
            except threading.BrokenBarrierError:
                pass
        write(notes, key, *args, **kwargs)

    with patch.object(FileBasedCache, "set", slow_write):
        yield


def one_process(folder: str, both_ready: threading.Barrier, sent: multiprocessing.Queue[str]) -> None:
    """One of the site's processes. It asks a question that fails and one that is answered, as the other does."""
    settings.CACHES["file_store_notes"]["LOCATION"] = folder
    settings.ERROR_ALERTS = True

    def notify(text: str) -> bool:
        sent.put(text)
        return True

    with patch("home.error_alerts.notify", notify), patch("football.object_store.get_s3_client"), slow_claims(0.5):
        both_ready.wait(30)
        try:
            fail()
        except StoreTrouble:
            pass
        error_alerts.wait()
        both_ready.wait(30)
        with clearing_up():
            pass
        error_alerts.wait()


def broken_cache(*methods: str) -> AbstractContextManager[object]:
    """Has these methods of the cache raise, in every thread."""

    def broken(*args: object, **kwargs: object) -> None:
        raise OSError("No space left on device")

    replaced: dict[str, Any] = dict.fromkeys(methods, broken)
    return patch.multiple(FileBasedCache, **replaced)


@override_settings(ERROR_ALERTS=True)
class StoreMessageTests(SimpleTestCase):
    """What the owner is told. ``file_store.reset()`` stands in for another process, or for a restart."""

    def setUp(self) -> None:
        shared_notes().clear()
        self.now = datetime(2026, 12, 23, 13, 5, tzinfo=UTC).timestamp()
        for clock in ("home.file_store._now", "time.time"):
            self.enterContext(patch(clock, side_effect=lambda: self.now))
        self.notify = self.enterContext(patch("home.error_alerts.notify", return_value=True))
        self.enterContext(patch("football.object_store.get_s3_client"))
        self.addCleanup(error_alerts.wait)

    def fails(self, *, after: float = 0, error: Exception | None = None) -> None:
        self.now += after
        with self.assertRaises(StoreTrouble), badge_store():
            raise error or no_answer()
        error_alerts.wait()

    def answers(self, *, after: float = 0) -> None:
        self.now += after
        ask()
        error_alerts.wait()

    def texts(self) -> list[str]:
        error_alerts.wait()
        return [call.args[0] for call in self.notify.call_args_list]

    def test_a_healthy_store_sends_nothing(self):
        for _ in range(3):
            self.answers(after=3600)
        self.assertEqual(self.texts(), [])

    def test_a_short_wobble_sends_nothing(self):
        self.fails()
        self.answers(after=61)
        self.fails(after=61)  # a new trouble, which has only begun
        self.assertEqual(self.texts(), [])

    def test_trouble_that_lasts_is_told_once_with_the_time_it_began(self):
        self.fails()
        self.assertEqual(self.texts(), [])
        for _ in range(3 * 60):
            self.fails(after=61)
        self.assertEqual(self.texts(), [OUTAGE])

    def test_trouble_that_began_on_another_day_is_told_with_its_date(self):
        for began, told, expected in (
            (
                datetime(2026, 12, 22, 22, 30, tzinfo=UTC),
                datetime(2026, 12, 22, 23, 15, tzinfo=UTC),
                "22 December, 23:30",
            ),
            # Past midnight in Spain, but not yet in UTC.
            (datetime(2026, 7, 1, 21, 59, tzinfo=UTC), datetime(2026, 7, 1, 22, 1, tzinfo=UTC), "1 July, 23:59"),
        ):
            with self.subTest(expected=expected):
                shared_notes().clear()
                file_store.reset()
                self.now = began.timestamp()
                self.fails()
                self.now = told.timestamp()
                self.fails()
                self.assertEqual(self.texts()[-1:], [OUTAGE.replace("14:05", expected)])

    # Notes that work, a disk that nothing can be written to, and notes that can't be used at all.
    BROKEN: tuple[tuple[str, ...], ...] = (
        (),
        ("set", "touch"),
        ("get", "set", "add", "delete", "has_key", "touch"),
    )

    @contextmanager
    def from_the_start(self, broken: tuple[str, ...]) -> Iterator[None]:
        """Begin at 14:05 with no notes, and with these methods of their cache broken."""
        shared_notes().clear()
        file_store.reset()
        self.notify.reset_mock(side_effect=True)
        self.now = datetime(2026, 12, 23, 13, 5, tzinfo=UTC).timestamp()
        with self.subTest(broken=broken), broken_cache(*broken) if broken else nullcontext():
            yield

    def test_failures_more_than_an_hour_apart_are_separate(self):
        for broken in self.BROKEN:
            with self.from_the_start(broken):
                self.fails()
                self.fails(after=3601)
                self.assertEqual(self.texts(), [])
                self.fails(after=61)
                self.assertEqual(self.texts(), [OUTAGE.replace("14:05", "15:05")])

    def test_failures_at_most_an_hour_apart_are_one_outage_with_its_first_time(self):
        for broken in self.BROKEN:
            with self.from_the_start(broken):
                self.notify.side_effect = [False] * 8 + [True]  # Telegram takes it after more than seven hours
                self.fails()
                self.fails(after=3600)
                for _ in range(10):
                    self.fails(after=50 * 60)
                self.assertEqual(self.texts(), [OUTAGE] * 9)

    def test_a_disk_that_fills_up_during_an_outage_does_not_change_its_time(self):
        self.notify.side_effect = [False, False, True]
        self.fails()
        with broken_cache("set", "touch"):
            for _ in range(4):
                self.fails(after=50 * 60)
        self.assertEqual(self.texts(), [OUTAGE] * 3)

    def test_a_gap_after_the_message_changes_nothing(self):
        for broken in self.BROKEN:
            with self.from_the_start(broken):
                self.fails()
                self.fails(after=61)
                for seconds in (5 * 3600, 61, 5 * 3600):
                    self.fails(after=seconds)
                self.assertEqual(self.texts(), [OUTAGE])
                for seconds in (5 * 3600, 61, 5 * 3600):
                    self.answers(after=seconds)
                self.assertEqual(self.texts(), [OUTAGE, BACK])

    def test_two_processes_share_the_time_of_the_last_failure(self):
        self.fails()
        this_process = file_store._gate
        file_store.reset()
        self.fails(after=3601)  # nothing in this hour: new trouble
        self.assertEqual(self.texts(), [])
        with patch("home.file_store._gate", this_process):
            self.fails(after=50 * 60)
        self.assertEqual(self.texts(), [OUTAGE.replace("14:05", "15:05")])

    def test_two_processes_that_fail_once_each_are_enough(self):
        self.fails()
        file_store.reset()
        self.fails(after=61)
        self.assertEqual(self.texts(), [OUTAGE])

    def test_two_processes_do_not_send_it_together(self):
        self.fails()
        taken = threading.Event()
        self.addCleanup(taken.set)
        self.notify.side_effect = lambda text: taken.wait(5)
        self.now += 61
        with self.assertRaises(StoreTrouble):
            fail()  # its message is still on the way
        file_store.reset()
        self.now += 5
        with self.assertRaises(StoreTrouble):
            fail()
        taken.set()
        self.assertEqual(self.texts(), [OUTAGE])

    def test_the_owner_hears_when_it_is_back(self):
        self.fails()
        self.fails(after=61)
        for _ in range(3):
            self.answers(after=61)
        self.assertEqual(self.texts(), [OUTAGE, BACK])

    def test_the_all_clear_comes_after_a_restart_too(self):
        self.fails()
        self.fails(after=61)
        file_store.reset()
        self.fails(after=61)
        file_store.reset()
        for _ in range(3):
            self.answers()
        self.assertEqual(self.texts(), [OUTAGE, BACK])

    def test_only_one_process_sends_the_all_clear(self):
        self.fails()
        self.fails(after=61)
        this_process = file_store._gate
        file_store.reset()
        self.answers(after=61)
        with patch("home.file_store._gate", this_process):
            self.answers()
        self.assertEqual(self.texts(), [OUTAGE, BACK])

    def test_a_restart_does_not_lose_the_all_clear_on_its_way(self):
        self.fails()
        self.fails(after=61)
        with patch("threading.Thread.start"):  # the restart comes before the message has left
            self.answers(after=61)
        file_store.reset()
        self.answers(after=5)
        self.assertEqual(self.texts(), [OUTAGE])  # the site can't tell yet that it was lost
        for seconds in (56, 61):
            self.answers(after=seconds)
            self.assertEqual(self.texts(), [OUTAGE, BACK])

    def test_an_answer_while_the_message_is_on_its_way_is_told_right_after_it(self):
        def another_process() -> None:
            file_store.reset()
            ask()

        def this_process() -> None:
            with clearing_up():
                pass

        for answer, cache_works in ((another_process, True), (this_process, True), (this_process, False)):
            with self.subTest(answer=answer.__name__, cache_works=cache_works):
                shared_notes().clear()
                file_store.reset()
                self.notify.reset_mock()

                def on_its_way(text: str, answer: Callable[[], None] = answer) -> bool:
                    if text != BACK:
                        answer()
                    return True

                self.notify.side_effect = on_its_way
                with nullcontext() if cache_works else broken_cache("set"):
                    self.fails()
                    self.fails(after=61)
                    self.assertEqual([text == BACK for text in self.texts()], [False, True])

    def test_an_answer_elsewhere_while_a_failure_is_noted_is_not_undone(self):
        self.fails()
        touch = FileBasedCache.touch

        def another_process_is_answered_first(notes: FileBasedCache, *args: Any) -> bool:
            this_process = file_store._gate
            file_store.reset()
            ask()
            file_store._gate = this_process
            return touch(notes, *args)

        file_store.reset()  # it isn't paused yet
        with patch.object(FileBasedCache, "touch", another_process_is_answered_first):
            self.fails(after=30)
        self.assertIsNone(shared_notes().get("file-store-since"))
        self.fails(after=61)  # a new trouble, which has only begun
        self.assertEqual(self.texts(), [])

    def test_a_failure_elsewhere_just_after_an_answer_is_new_trouble(self):
        self.fails()
        self.fails(after=61)
        delete = FileBasedCache.delete
        first_step = threading.Event()

        def another_process_fails_next(notes: FileBasedCache, key: str) -> bool:
            if key == "file-store-since":
                error_alerts.wait()  # a message sent before this step has then been taken, and noted
            deleted = delete(notes, key)
            if not first_step.is_set():
                first_step.set()
                file_store.reset()
                with self.assertRaises(StoreTrouble):
                    fail()
            return deleted

        with patch.object(FileBasedCache, "delete", another_process_fails_next):
            self.answers(after=61)
        self.assertTrue(first_step.is_set())
        self.assertEqual(self.texts(), [OUTAGE, BACK])

    def test_many_answers_at_once_send_one_all_clear(self):
        write = FileBasedCache.set

        def slow_write(*args: Any, **kwargs: Any) -> None:
            time.sleep(0.05)  # so that many find no note before the first has written it
            write(*args, **kwargs)

        def answer(_: int) -> None:
            with clearing_up():
                pass

        for name, writes in (
            ("slow", patch.object(FileBasedCache, "set", slow_write)),
            ("failing", broken_cache("set")),
        ):
            with self.subTest(writes=name), writes:
                shared_notes().clear()
                file_store.reset()
                self.notify.reset_mock(side_effect=True)
                self.fails()
                self.fails(after=61)
                all_answered = threading.Event()
                self.notify.side_effect = lambda text, done=all_answered: done.wait(5)
                with ThreadPoolExecutor(20) as pool:
                    list(pool.map(answer, range(20)))
                all_answered.set()
                self.assertEqual([text == BACK for text in self.texts()], [False, True])

    def test_an_all_clear_telegram_refused_outlasts_a_second_outage(self):
        self.notify.side_effect = [True, False, True]
        self.fails()
        self.fails(after=61)
        self.answers(after=61)
        for _ in range(3):
            self.fails(after=61)
        self.assertEqual(self.texts(), [OUTAGE, BACK])  # as far as the owner knows, it never came back
        self.answers(after=61)
        self.assertEqual(self.texts(), [OUTAGE, BACK, BACK])

    def test_a_note_that_cannot_be_deleted_does_not_repeat_the_all_clear(self):
        self.fails()
        self.fails(after=61)
        with broken_cache("set", "delete"):
            for _ in range(3):
                self.answers(after=61)
        self.assertEqual(self.texts(), [OUTAGE, BACK])

    def test_two_processes_that_ask_at_the_same_moment_send_each_message_once(self):
        def together(error: Exception | None) -> None:
            with ThreadPoolExecutor(2) as pool:
                file_store.reset()
                with held_request(error=error) as end_one:
                    file_store.reset()
                    with held_request(error=error) as end_other, slow_claims(0.5):
                        list(pool.map(lambda end: end(), (end_one, end_other)))
                        error_alerts.wait()

        self.fails()
        self.now += 61
        together(no_answer())
        self.assertEqual(self.texts(), [OUTAGE])
        together(None)
        self.assertEqual(self.texts(), [OUTAGE, BACK])

    def test_two_real_processes_send_each_message_once(self):
        spawn = multiprocessing.get_context("spawn")
        both_ready, sent = spawn.Barrier(2), spawn.Queue()
        with TemporaryDirectory() as folder:
            began = datetime.now(UTC).timestamp() - 61
            FileBasedCache(folder, {}).set("file-store-since", began, timeout=None)
            processes = [spawn.Process(target=one_process, args=(folder, both_ready, sent)) for _ in range(2)]
            for process in processes:
                process.start()
            for process in processes:
                process.join()
        self.assertEqual([process.exitcode for process in processes], [0, 0])
        texts = []
        while not sent.empty():
            texts.append(sent.get())
        self.assertEqual([text == BACK for text in texts], [False, True])

    def test_a_full_default_cache_leaves_the_notes_alone(self):
        """Its clean-up deletes a third of its entries by chance. Here it deletes all it can reach."""

        def page_views_meanwhile(text: str) -> bool:
            if text == OUTAGE:
                for number in range(1001):
                    caches["default"].set(f"season-{number}", "data")
            return True

        self.addCleanup(caches["default"].clear)
        self.notify.side_effect = page_views_meanwhile
        everything = patch(
            "django.core.cache.backends.filebased.random.sample", side_effect=lambda files, _: list(files)
        )
        with everything as cleaned_up:
            self.fails()
            self.fails(after=61)
        cleaned_up.assert_called()
        self.assertEqual(self.texts(), [OUTAGE])
        self.answers(after=61)
        self.assertEqual(self.texts(), [OUTAGE, BACK])

    def test_a_lock_that_cannot_be_used_does_not_stop_the_message(self):
        folder = Path(str(settings.CACHES["file_store_notes"]["LOCATION"]))
        for message in ("file-store-telling", "file-store-telling-back"):
            in_the_way = folder / f"{message}.lock"
            in_the_way.unlink(missing_ok=True)
            in_the_way.mkdir(parents=True)  # a folder can't be opened as a file
            self.addCleanup(in_the_way.rmdir)
        with self.assertLogs("home.file_store", "WARNING") as logs:
            self.fails()
            self.fails(after=61)
            self.answers(after=61)
        self.assertEqual(self.texts(), [OUTAGE, BACK])
        self.assertIn("IsADirectoryError", "\n".join(logs.output))

    def test_an_answer_while_trouble_is_being_noted_clears_its_time(self):
        """On a full disk, when each process has only its own notes."""
        answered = threading.Event()

        def answer_meanwhile(*args: object, **kwargs: object) -> None:
            if not answered.is_set():
                answered.set()
                with clearing_up():
                    pass
            raise OSError("No space left on device")

        with patch.object(FileBasedCache, "set", answer_meanwhile):
            self.fails()
            self.fails(after=61)  # a new trouble, which has only begun
        self.assertTrue(answered.is_set())
        self.assertEqual(self.texts(), [])

    def test_no_such_file_is_an_all_clear_too(self):
        self.fails()
        self.fails(after=61)
        self.now += 61
        with self.assertRaises(S3Error), badge_store():
            raise s3_error("NoSuchKey", 404)
        self.assertEqual(self.texts(), [OUTAGE, BACK])

    def test_an_answer_to_another_process_ends_the_trouble(self):
        self.fails()
        file_store.reset()
        self.answers()
        self.fails(after=61)
        self.assertEqual(self.texts(), [])

    def test_what_says_nothing_about_the_store_is_no_answer(self):
        with held_request() as end:
            self.fails()
            end()  # a question from before the trouble
        file_store.reset()
        self.fails(error=s3_error("InvalidRequest", 400))
        self.fails(error=ProtocolError("Connection broken"))
        with self.assertRaises(KeyError), badge_store():
            raise KeyError("a mistake of our own")
        self.fails(after=61)
        self.assertEqual(self.texts(), [OUTAGE])

    def test_a_damaged_file_is_no_outage(self):
        for _ in range(5):
            self.fails(after=61, error=ProtocolError("Connection broken"))
        self.assertEqual(self.texts(), [])

    def test_a_second_outage_is_told_too(self):
        first = self.now
        for minutes in (0, 5):
            self.now = first + minutes * 60
            self.fails()
            self.fails(after=61)
            self.answers(after=61)
        self.assertEqual(self.texts(), [OUTAGE, BACK, OUTAGE.replace("14:05", "14:10"), BACK])

    def test_a_message_telegram_did_not_take_is_tried_again(self):
        self.notify.side_effect = [False, True, False, True]
        for _ in range(4):
            self.fails(after=61)
        self.assertEqual(len(self.texts()), 2)
        self.assertEqual(len(set(self.texts())), 1)
        for _ in range(3):
            self.answers(after=61)
        self.assertEqual(self.texts()[2:], [BACK, BACK])

    def test_notes_that_cannot_be_used_do_not_reach_the_page(self):
        reason = ReadTimeoutError(MagicMock(), "/", "too slow")
        error = MaxRetryError(MagicMock(), "/learning/users/7/private-name.pdf", reason)
        with (
            broken_cache("get", "set", "add", "delete", "has_key", "touch"),
            self.assertLogs("home.file_store", "WARNING") as logs,
        ):
            self.fails(error=error)
            for _ in range(3):
                self.fails(after=61, error=error)
            self.assertEqual(self.texts(), [OUTAGE])
            for _ in range(3):
                self.answers(after=61)
            self.assertEqual(self.texts(), [OUTAGE, BACK])
        log = "\n".join(logs.output)
        self.assertIn("OSError", log)
        self.assertNotIn("private-name", log)

    def test_a_full_disk_loses_and_repeats_no_message(self):
        """Then nothing can be written down, but looking up and deleting still work."""
        self.notify.side_effect = [True, False, True]
        with broken_cache("set"):
            for _ in range(4):
                self.fails(after=61)
            self.assertEqual(len(self.texts()), 1)
            for _ in range(3):
                self.answers(after=61)
        self.assertEqual(self.texts()[1:], [BACK, BACK])  # Telegram didn't take the first

    def test_a_slow_note_keeps_nobody_from_the_store(self):
        noting, may_end = threading.Event(), threading.Event()

        def slow_once(*args: object, **kwargs: object) -> bool:
            if not noting.is_set():
                noting.set()
                may_end.wait(5)
            return False

        with patch.object(FileBasedCache, "delete", slow_once), ThreadPoolExecutor(1) as pool:
            slow = pool.submit(ask)
            self.assertTrue(noting.wait(5))
            with held_request(), vault_store():
                self.assertFalse(slow.done())  # both places were free, and so was the lock
            may_end.set()
            slow.result()
