import json
import logging
from datetime import UTC, datetime

import httpx
import pytest

from football import extract
from football.extract import ExtractError, pages_response, pull_fixtures
from football.raw_store import make_pull_id, manifest_key, page_key
from tests.fakes import FakeMinio

BUCKET = "b"
T0 = datetime(2025, 8, 16, 12, 0, 0, tzinfo=UTC)
PULL_ID = make_pull_id(39, 2025, T0)


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    monkeypatch.setenv("RAPIDAPI_KEY", "sekret")
    monkeypatch.setattr(extract.random, "uniform", lambda a, b: 0.0)


def body(n: int, total: int, items=None, errors=None) -> bytes:
    return json.dumps(
        {
            "errors": [] if errors is None else errors,
            "results": len(items or []),
            "paging": {"current": n, "total": total},
            "response": items if items is not None else [{"fixture": {"id": n}}],
        }
    ).encode()


class Server:
    """Replays a script of responses, one per call; records request count and order."""

    def __init__(self, script):
        self.script = list(script)
        self.calls = 0
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        item = self.script[min(self.calls, len(self.script) - 1)]
        self.calls += 1
        if isinstance(item, Exception):
            raise item
        return item


def run(script, *, sleeps=None, client=None):
    server = Server(script)
    http = httpx.Client(transport=httpx.MockTransport(server))
    client = client or FakeMinio()
    sleeps = [] if sleeps is None else sleeps
    pull = pull_fixtures(
        39, 2025, run_id="run-1", client=client, bucket=BUCKET, http=http, now=lambda: T0, sleep=sleeps.append
    )
    return pull, client, server, sleeps


def ok(n, total, **kw):
    return httpx.Response(200, content=body(n, total, **kw))


def test_three_pages_stored_byte_exact_with_manifest():
    bodies = [body(i, 3) for i in (1, 2, 3)]
    script = [httpx.Response(200, content=b) for b in bodies]
    pull, client, server, _ = run(script)
    assert pull.pull_id == PULL_ID
    for i, b in enumerate(bodies, 1):
        assert client.objects[page_key(PULL_ID, i)] == b
    m = json.loads(client.objects[manifest_key(PULL_ID)])
    assert m == pull.manifest
    assert m["format_version"] == 1
    assert m["endpoint"] == "/v3/fixtures"
    assert m["params"] == {"league": 39, "season": 2025}
    assert m["legacy_import"] is False
    assert m["run_id"] == "run-1"
    assert len(m["pages"]) == 3
    p = m["pages"][1]
    assert p["number"] == 2 and p["key"] == page_key(PULL_ID, 2)
    assert p["http_status"] == 200 and p["bytes"] == len(bodies[1]) and p["attempts"] == 1
    assert len(p["sha256"]) == 64 and p["results"] == 1 and p["received_at"]
    keys = list(client.objects)
    assert keys[-1] == manifest_key(PULL_ID)
    assert len(pull.pages) == 3
    assert server.requests[0].headers["x-rapidapi-key"] == "sekret"


def test_429_with_retry_after_then_success():
    _, _, _, sleeps = run([httpx.Response(429, headers={"Retry-After": "5"}), ok(1, 1)])
    assert sleeps == [5.0]


def test_retry_after_capped_at_60():
    _, _, _, sleeps = run([httpx.Response(429, headers={"Retry-After": "600"}), ok(1, 1)])
    assert sleeps == [60.0]


def test_backoff_exponential():
    _, _, _, sleeps = run([httpx.Response(500), httpx.Response(503), ok(1, 1)])
    assert sleeps == [1.0, 2.0]


def test_500_retries_five_attempts_then_raises():
    client = FakeMinio()
    with pytest.raises(ExtractError):
        run([httpx.Response(500)], client=client)
    assert manifest_key(PULL_ID) not in client.objects


def test_500_call_count():
    server = Server([httpx.Response(500)])
    http = httpx.Client(transport=httpx.MockTransport(server))
    with pytest.raises(ExtractError):
        pull_fixtures(
            39, 2025, run_id="r", client=FakeMinio(), bucket=BUCKET, http=http, now=lambda: T0, sleep=lambda s: None
        )
    assert server.calls == 5


def test_connection_error_retried():
    _, _, _, sleeps = run([httpx.ConnectTimeout("x"), ok(1, 1)])
    assert len(sleeps) == 1


def test_401_fails_without_retry():
    server = Server([httpx.Response(401)])
    http = httpx.Client(transport=httpx.MockTransport(server))
    with pytest.raises(ExtractError):
        pull_fixtures(
            39, 2025, run_id="r", client=FakeMinio(), bucket=BUCKET, http=http, now=lambda: T0, sleep=lambda s: None
        )
    assert server.calls == 1


def test_errors_object_fails():
    with pytest.raises(ExtractError):
        run([ok(1, 1, errors={"token": "bad"})])


def test_errors_rate_limit_retried():
    _, _, server, sleeps = run([ok(1, 1, errors={"rateLimit": "Too many requests"}), ok(1, 1)])
    assert server.calls == 2 and len(sleeps) == 1


@pytest.mark.parametrize("empty", [[], {}])
def test_empty_errors_list_or_dict_is_ok(empty):
    pull, _, _, _ = run([ok(1, 1, errors=empty)])
    assert len(pull.pages) == 1


def test_paging_current_mismatch_fails():
    with pytest.raises(ExtractError):
        run([ok(1, 2), ok(1, 2)])


def test_existing_prefix_refused():
    client = FakeMinio()
    client.objects[page_key(PULL_ID, 1)] = b"{}"
    server = Server([ok(1, 1)])
    http = httpx.Client(transport=httpx.MockTransport(server))
    with pytest.raises(ExtractError):
        pull_fixtures(
            39, 2025, run_id="r", client=client, bucket=BUCKET, http=http, now=lambda: T0, sleep=lambda s: None
        )
    assert server.calls == 0


def test_missing_key_raises_before_request(monkeypatch):
    monkeypatch.delenv("RAPIDAPI_KEY")
    server = Server([ok(1, 1)])
    http = httpx.Client(transport=httpx.MockTransport(server))
    with pytest.raises(ExtractError):
        pull_fixtures(
            39, 2025, run_id="r", client=FakeMinio(), bucket=BUCKET, http=http, now=lambda: T0, sleep=lambda s: None
        )
    assert server.calls == 0


def test_key_never_in_manifest_or_logs(caplog):
    caplog.set_level(logging.DEBUG)
    _, client, _, _ = run([httpx.Response(500), ok(1, 1)])
    assert b"sekret" not in client.objects[manifest_key(PULL_ID)]
    assert "sekret" not in caplog.text


def test_quota_recorded_and_low_quota_warns(caplog):
    headers = {"x-ratelimit-requests-remaining": "5", "x-ratelimit-requests-limit": "100"}
    with caplog.at_level(logging.WARNING):
        pull, _, _, _ = run([httpx.Response(200, content=body(1, 1), headers=headers)])
    assert pull.manifest["quota"] == {"remaining": 5, "limit": 100}
    assert any(r.levelno == logging.WARNING for r in caplog.records)


def test_pages_response_concatenates():
    pages = [{"response": [1, 2]}, {"response": [3]}]
    assert pages_response(pages) == {"response": [1, 2, 3]}


def test_first_page_sends_no_page_parameter():
    # API-Football's /fixtures rejects `page` ({"page": "The Page field do not exist."}); only send it from page 2.
    pull, _, server, _ = run([ok(1, 2), ok(2, 2)])
    first, second = (dict(r.url.params) for r in server.requests)
    assert first == {"league": "39", "season": "2025"}
    assert second == {"league": "39", "season": "2025", "page": "2"}
    assert pull.manifest["params"] == {"league": 39, "season": 2025}


def test_single_page_league_season_against_an_api_that_rejects_page():
    def api(request: httpx.Request) -> httpx.Response:
        if "page" in request.url.params:
            return httpx.Response(200, content=body(1, 1, errors={"page": "The Page field do not exist."}))
        return ok(1, 1)

    http = httpx.Client(transport=httpx.MockTransport(api))
    pull = pull_fixtures(39, 2026, run_id="r", client=FakeMinio(), bucket=BUCKET, http=http, now=lambda: T0)
    assert len(pull.pages) == 1
