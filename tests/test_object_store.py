"""The plain reason given for a stored copy that couldn't be read."""

import json
from typing import Any, cast

import pytest
import urllib3
from minio.error import InvalidResponseError, S3Error, ServerError

from football.object_store import (
    DAMAGED,
    LOG_SAYS_WHY,
    NO_ANSWER,
    ObjectStoreNotConfigured,
    error_kind,
    plain_reason,
)


def _s3(code: str, status: int | None = None) -> S3Error:
    response = None if status is None else type("Response", (), {"status": status})()
    return S3Error(cast(Any, response), code, "a message", "a/key", "req", None)


def _bad_json() -> Exception:
    with pytest.raises(json.JSONDecodeError) as caught:
        json.loads(b"not json")
    return caught.value


def _bad_bytes() -> Exception:
    with pytest.raises(UnicodeDecodeError) as caught:
        b"\xff".decode()
    return caught.value


POOL = cast(Any, None)


def test_the_three_reasons_in_words():
    assert DAMAGED == "a stored file is missing or damaged"
    assert NO_ANSWER == "the file store didn't answer"
    assert LOG_SAYS_WHY == "the log says why"


@pytest.mark.parametrize(
    "error",
    [
        _s3("NoSuchKey", 404),
        _s3("NoSuchKey"),
        _s3("NoSuchBucket", 404),
        _bad_json(),
        _bad_bytes(),
        TypeError("Expected a JSON object"),  # a wrong shape
        KeyError("number"),
        AttributeError("'list' object has no attribute 'get'"),
        ValueError("it held 380 rows, and no game can be read from its pages"),
    ],
    ids=repr,
)
def test_a_missing_or_damaged_file(error):
    assert plain_reason(error) == DAMAGED


@pytest.mark.parametrize(
    "error",
    [
        ConnectionError("Connection refused"),
        ConnectionResetError("reset"),
        TimeoutError("timed out"),
        urllib3.exceptions.MaxRetryError(POOL, "/football"),
        urllib3.exceptions.ReadTimeoutError(POOL, "/football", "Read timed out."),
        urllib3.exceptions.ProtocolError("Connection broken"),
        ServerError("server failed with HTTP status code 503", 503),
        _s3("InternalError", 500),
        InvalidResponseError(502, "text/html", "<html>"),
    ],
    ids=repr,
)
def test_a_store_that_did_not_answer(error):
    assert plain_reason(error) == NO_ANSWER


@pytest.mark.parametrize(
    "error",
    [
        _s3("AccessDenied", 403),
        _s3("SignatureDoesNotMatch"),
        InvalidResponseError(200, "text/html", "<html>"),
        PermissionError("denied"),
        RuntimeError("something else"),
        ObjectStoreNotConfigured("Set S3_ENDPOINT"),
    ],
    ids=repr,
)
def test_anything_else(error):
    assert plain_reason(error) == LOG_SAYS_WHY


@pytest.mark.parametrize(
    ("error", "kind"),
    [
        (_s3("AccessDenied", 403), "S3Error AccessDenied"),
        (ServerError("the store at 10.0.0.1 is down", 503), "ServerError 503"),
        (
            urllib3.exceptions.MaxRetryError(POOL, "/football/a-key", ConnectionError("x")),
            "MaxRetryError ConnectionError",
        ),
        (RuntimeError("the address and the name"), "RuntimeError"),
    ],
)
def test_what_is_logged_of_an_error_has_none_of_its_words(error, kind):
    assert error_kind(error) == kind
