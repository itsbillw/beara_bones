"""Tests of the site's gate to the file store: who is let in, who is refused, and for how long."""

import os
import threading
import time
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import AbstractContextManager, contextmanager
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from xml.etree.ElementTree import ParseError

import certifi
from django.test import SimpleTestCase
from minio import Minio
from minio.error import S3Error, ServerError
from urllib3.exceptions import MaxRetryError, ReadTimeoutError

from football.object_store import ObjectStoreNotConfigured, StoreTrouble
from home import file_store
from home.file_store import badge_store, vault_store
from home.tests.fake_store import fake_store, s3_error, store_switched_off

Door = Callable[[], AbstractContextManager[Minio]]


def clearing_up() -> AbstractContextManager[Minio]:
    return vault_store(clearing_up=True)


def ask() -> None:
    """Ask the store one question, as a badge does."""
    with badge_store() as client:
        client.stat_object("football", "k")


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

    def test_trouble_says_whether_a_file_was_being_sent(self):
        self.fake_client()

        def trouble(error: Exception, *, sending: bool) -> StoreTrouble:
            with self.assertRaises(StoreTrouble) as caught, vault_store(sending=sending):
                raise error
            return caught.exception

        self.assertTrue(trouble(s3_error("EntityTooLarge", 413), sending=True).sending)
        self.assertTrue(trouble(no_answer(), sending=True).sending)
        self.assertFalse(trouble(AssertionError("let in"), sending=True).sending)  # refused: nothing was sent
        file_store.reset()
        self.assertFalse(trouble(no_answer(), sending=False).sending)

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
