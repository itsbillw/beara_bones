"""Tests for the Uptime Kuma heartbeat. HTTP is patched; nothing leaves the machine."""

import logging
from unittest.mock import MagicMock, patch

import pytest
import requests

from football.heartbeat import MAX_MESSAGE, push

URL = "https://kuma.example/api/push/TOKEN123"


@pytest.fixture
def configured(monkeypatch):
    monkeypatch.setenv("UPTIME_KUMA_PUSH_URL", URL)


def _response(status: int = 200) -> MagicMock:
    response = MagicMock()
    response.status_code = status
    response.ok = 200 <= status < 300
    return response


def test_unset_url_only_logs(monkeypatch):
    monkeypatch.delenv("UPTIME_KUMA_PUSH_URL", raising=False)
    with patch("football.heartbeat.requests.get") as get:
        push("up", "ok")
    get.assert_not_called()


def test_pushes_status_and_message(configured):
    with patch("football.heartbeat.requests.get", return_value=_response()) as get:
        push("up", "ok")
    args, kwargs = get.call_args
    assert args[0] == URL
    assert kwargs["params"] == {"status": "up", "msg": "ok", "ping": ""}
    assert kwargs["timeout"] == 10


def test_query_in_the_configured_url_is_replaced(monkeypatch):
    monkeypatch.setenv("UPTIME_KUMA_PUSH_URL", URL + "?status=up&msg=OK&ping=")
    with patch("football.heartbeat.requests.get", return_value=_response()) as get:
        push("down", "broke")
    assert get.call_args.args[0] == URL
    assert get.call_args.kwargs["params"]["status"] == "down"


def test_long_message_is_cut(configured):
    with patch("football.heartbeat.requests.get", return_value=_response()) as get:
        push("up", "x" * 500)
    assert len(get.call_args.kwargs["params"]["msg"]) == MAX_MESSAGE == 200


def test_http_error_does_not_raise_or_leak(configured, caplog):
    with patch("football.heartbeat.requests.get", return_value=_response(404)):
        with caplog.at_level(logging.WARNING):
            push("up", "ok")
    assert "404" in caplog.text
    assert "TOKEN123" not in caplog.text


def test_connection_error_does_not_raise_or_leak(configured, caplog):
    error = requests.ConnectionError(f"Max retries exceeded with url: {URL}?status=up")
    with patch("football.heartbeat.requests.get", side_effect=error):
        with caplog.at_level(logging.WARNING):
            push("up", "ok")
    assert "heartbeat" in caplog.text.lower()
    assert "TOKEN123" not in caplog.text


def test_urllib3_debug_lines_hide_the_token(configured, caplog):
    import football.heartbeat  # noqa: F401  (installs the scrubber)

    pool = logging.getLogger("urllib3.connectionpool")
    with caplog.at_level(logging.DEBUG, logger="urllib3.connectionpool"):
        pool.debug('"GET /api/push/TOKEN123?status=up HTTP/1.1" 200 11')
    assert "TOKEN123" not in caplog.text
    assert "/api/push/***" in caplog.text


def test_another_monitor_reads_its_own_variable(monkeypatch, configured):
    backup_url = "https://kuma.example/api/push/BACKUP456"
    monkeypatch.setenv("BACKUP_PUSH_URL", backup_url)
    with patch("football.heartbeat.requests.get", return_value=_response()) as get:
        push("up", "copied", url_env="BACKUP_PUSH_URL")
    assert get.call_args.args[0] == backup_url
