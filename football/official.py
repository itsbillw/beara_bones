"""
The supplier's own league tables, for comparing their points with ours (manage.py compare_points).

One request, one try, nothing saved. The API key is never in an error: not in its words, nor in an error behind it.
"""

import os
from typing import Any

import httpx

from football.extract import _TIMEOUT, RAPIDAPI_HOST, ExtractError, _attempt, _int_header, _Retry, _TooManyRequests


class OutOfRequests(ExtractError):
    """The supplier says the key has made too many requests: asking on is pointless."""


def official_points(league: int, season: int, *, http: httpx.Client | None = None) -> tuple[dict[int, int], int | None]:
    """The points by club id in the supplier's table, and how many requests the key has left, if the supplier says.

    No clubs means that the supplier has no table for the season. Any failure is an ExtractError.
    """
    key = os.environ.get("RAPIDAPI_KEY")
    if not key:
        raise ExtractError("RAPIDAPI_KEY not set in environment")
    # Refused here because httpcore, below httpx, logs a header it can't send with its value (at DEBUG).
    if key != key.strip() or not (key.isascii() and key.isprintable()):
        raise ExtractError("RAPIDAPI_KEY can't be sent: it has a space at one end, or a character that isn't allowed")
    headers = {"x-rapidapi-key": key, "x-rapidapi-host": RAPIDAPI_HOST}
    session = http if http is not None else httpx.Client(timeout=_TIMEOUT)
    failure: ExtractError
    try:
        response, answer = _attempt(session, headers, 1, {"league": league, "season": season}, "standings")
        return _points(answer), _int_header(response, "x-ratelimit-requests-remaining")
    except _TooManyRequests:
        failure = OutOfRequests("the supplier says there were too many requests")
    except (_Retry, ExtractError) as exc:
        failure = ExtractError(str(exc).removeprefix("Page 1: ").replace(key, "[key]"))
    except (httpx.HTTPError, ValueError, AttributeError) as exc:  # an answer that httpx or _attempt can't handle
        failure = ExtractError(type(exc).__name__)
    finally:
        if http is None:
            session.close()
    # Raised out here so that it doesn't carry the first error along, which can hold the key.
    raise failure


def _points(answer: dict[str, Any]) -> dict[int, int]:
    """Every club's points, all groups together. A club in two groups has its highest total."""
    if answer.get("response") == []:
        return {}
    points: dict[int, int] = {}
    try:
        [found] = answer["response"]
        for group in _list(found["league"]["standings"]):
            for row in _list(group):
                club, total = _whole(row["team"]["id"]), _whole(row["points"])
                points[club] = max(total, points.get(club, total))
    except (KeyError, TypeError, ValueError) as exc:
        raise ExtractError("the supplier's answer isn't in the shape its documentation describes") from exc
    return points


def _list(value: Any) -> list[Any]:
    if not isinstance(value, list):
        raise TypeError("not a list")
    return value


def _whole(value: Any) -> int:
    if type(value) is not int:  # True is an int to isinstance
        raise TypeError("not a whole number")
    return value
