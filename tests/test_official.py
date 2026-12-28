"""football.official: one league-season's points as the supplier's own table has them. A stand-in answers for it.

The answers have the shape that the supplier's documentation gives; no real one has been read.
"""

import json
import logging
import socket
import traceback
from typing import Any

import httpx
import pytest

from football.extract import ExtractError, pull_fixtures
from football.official import OutOfRequests, official_points
from tests.fakes import FakeMinio

KEY = "made-up-key-8675309"


@pytest.fixture(autouse=True)
def _key(monkeypatch):
    monkeypatch.setenv("RAPIDAPI_KEY", KEY)


def row(club: Any, points: Any) -> dict[str, Any]:
    return {"rank": 1, "team": {"id": club, "name": f"Club {club}"}, "points": points, "all": {"played": 46}}


def answer(response: Any, **extra: Any) -> httpx.Response:
    return httpx.Response(
        200, json={"get": "standings", "errors": [], "paging": {"current": 1, "total": 1}, "response": response} | extra
    )


def table(*groups: Any) -> list[Any]:
    return [{"league": {"id": 40, "season": 2019, "standings": list(groups)}}]


class Supplier:
    def __init__(self, reply: httpx.Response | Exception) -> None:
        self.reply = reply
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


def ask(reply: httpx.Response | Exception) -> tuple[tuple[dict[int, int], int | None], Supplier]:
    supplier = Supplier(reply)
    with httpx.Client(transport=httpx.MockTransport(supplier)) as http:
        return official_points(40, 2019, http=http), supplier


def fail(reply: httpx.Response | Exception) -> tuple[ExtractError, Supplier]:
    supplier = Supplier(reply)
    with httpx.Client(transport=httpx.MockTransport(supplier)) as http, pytest.raises(ExtractError) as caught:
        official_points(40, 2019, http=http)
    return caught.value, supplier


def test_one_request_gives_the_points_and_the_requests_left():
    reply = answer(table([row(61, 47), row(63, 93)]))
    reply.headers["x-ratelimit-requests-remaining"] = "7000"
    found, supplier = ask(reply)
    assert found == ({61: 47, 63: 93}, 7000)
    [request] = supplier.requests
    assert (request.method, request.url.path) == ("GET", "/v3/standings")
    assert dict(request.url.params) == {"league": "40", "season": "2019"}
    assert request.headers["x-rapidapi-key"] == KEY


def test_the_requests_left_are_unknown_when_the_supplier_does_not_say():
    assert ask(answer(table([row(61, 47)])))[0] == ({61: 47}, None)


def test_groups_are_joined_and_a_club_in_two_has_its_highest_total():
    found, _ = ask(answer(table([row(1, 60), row(2, -3)], [row(1, 33), row(2, -9), row(3, 0)])))
    assert found[0] == {1: 60, 2: -3, 3: 0}


@pytest.mark.parametrize("response", [[], table(), table([])], ids=["nothing", "no groups", "an empty group"])
def test_a_season_the_supplier_has_no_table_for_gives_no_clubs(response):
    assert ask(answer(response))[0] == ({}, None)


@pytest.mark.parametrize(
    "response",
    [
        None,
        {},
        "standings",
        [None],
        [{}],
        [{"league": {}}],
        [{"league": {"standings": None}}],
        [{"league": {"standings": {}}}],
        table() * 2,
        table(row(61, 47)),
        table([{"team": {"id": 61}}]),
        table([{"points": 47}]),
        table([row(61, None)]),
        table([row(61, "47")]),
        table([row(61, True)]),
        table([row(None, 47)]),
    ],
)
def test_a_surprising_shape_is_an_error_in_plain_words(response):
    error, _ = fail(answer(response))
    assert str(error) == "the supplier's answer isn't in the shape its documentation describes"


@pytest.mark.parametrize("paging", [None, [1], "1"])
def test_surprising_paging_is_an_error_too(paging):
    fail(answer(table([row(61, 47)]), paging=paging))


@pytest.mark.parametrize(
    "reply",
    [
        httpx.Response(429, headers={"retry-after": "1"}),
        answer([], errors={"rateLimit": "Too many requests. Your rate limit is 300 requests per minute."}),
    ],
    ids=["status", "in the answer"],
)
def test_too_many_requests_has_an_error_of_its_own(reply):
    error, supplier = fail(reply)
    assert isinstance(error, OutOfRequests)
    assert len(supplier.requests) == 1


@pytest.mark.parametrize(
    ("reply", "words"),
    [
        (httpx.Response(500), "HTTP 500"),
        (httpx.Response(403), "HTTP 403"),
        (httpx.Response(302, headers={"location": "https://example.org/"}), "HTTP 302"),
        (httpx.Response(200, content=b"<html>"), "not JSON"),
        (httpx.Response(200, content=b"[]"), "not a JSON object"),
        (answer([], errors={"plan": "No access to this season"}), "No access to this season"),
        (httpx.ReadTimeout("slow"), "ReadTimeout"),
        (httpx.DecodingError("bad gzip"), "DecodingError"),
    ],
    ids=["500", "403", "redirect", "html", "list", "errors", "timeout", "decoding"],
)
def test_any_other_failure_is_an_extract_error_after_one_try(reply, words):
    error, supplier = fail(reply)
    assert words in str(error)
    assert not isinstance(error, OutOfRequests)
    assert len(supplier.requests) == 1


@pytest.mark.parametrize(
    "reply",
    [
        answer([], errors={"token": f"Unknown key {KEY}"}),
        answer([], errors={"rateLimit": f"Too many requests for {KEY}"}),
        httpx.LocalProtocolError(f"Illegal header value b'{KEY}'"),
        httpx.DecodingError(f"bad answer for {KEY}"),
        httpx.Response(500, content=KEY.encode()),
    ],
    ids=["in the errors", "in too many", "in a connection error", "in a decoding error", "in a body"],
)
def test_the_key_is_in_no_error_and_no_log(reply, caplog):
    caplog.set_level(logging.DEBUG)
    error, _ = fail(reply)
    assert KEY not in "".join(traceback.format_exception(error))
    assert KEY not in caplog.text
    # Nor in an error hidden behind this one, which a tool that reports errors could still show.
    assert error.__cause__ is None
    assert error.__context__ is None


UNSENDABLE = pytest.mark.parametrize(
    "key",
    [f"{KEY} ", f" {KEY}", f"{KEY}\n", f"{KEY}\r\nx: y", f"{KEY}\u2019", f"{KEY}\x7f"],
    ids=["space after", "space before", "line end", "two lines", "curly quote", "control character"],
)


@UNSENDABLE
def test_a_key_that_cannot_be_sent_is_an_error_before_any_request(key, monkeypatch, caplog):
    caplog.set_level(logging.DEBUG)
    monkeypatch.setenv("RAPIDAPI_KEY", key)
    error, supplier = fail(answer([]))
    assert "RAPIDAPI_KEY" in str(error)
    assert KEY not in "".join(traceback.format_exception(error)) + repr(error) + caplog.text
    assert error.__context__ is None
    assert supplier.requests == []


@UNSENDABLE
def test_a_key_that_cannot_be_sent_is_not_logged_by_the_real_connection_either(key, monkeypatch, caplog):
    """httpcore, which the stand-in replaces, logs a bad header's value at DEBUG. So this one opens a real connection,
    to this computer."""
    caplog.set_level(logging.DEBUG)
    monkeypatch.setenv("RAPIDAPI_KEY", key)
    with socket.create_server(("127.0.0.1", 0)) as server, httpx.Client(trust_env=False, timeout=2) as http:
        monkeypatch.setattr("football.extract.RAPIDAPI_BASE", f"http://127.0.0.1:{server.getsockname()[1]}/v3")
        with pytest.raises(ExtractError):
            official_points(40, 2019, http=http)
    assert KEY not in caplog.text


def test_no_key_is_an_error_before_any_request(monkeypatch):
    monkeypatch.delenv("RAPIDAPI_KEY")
    error, supplier = fail(answer([]))
    assert "RAPIDAPI_KEY" in str(error)
    assert supplier.requests == []


def test_the_nightly_download_still_asks_for_fixtures():
    supplier = Supplier(httpx.Response(200, content=json.dumps({"paging": {"current": 1}, "response": []})))
    with httpx.Client(transport=httpx.MockTransport(supplier)) as http:
        pull_fixtures(40, 2019, run_id="run-1", client=FakeMinio(), bucket="b", http=http)
    assert [request.url.path for request in supplier.requests] == ["/v3/fixtures"]
