"""Tests for the Telegram notifier. HTTP is patched; nothing leaves the machine."""

import importlib
import logging
from unittest.mock import MagicMock, patch

import pytest
import requests

from football import notify as notify_module
from football.notify import MAX_LENGTH, notify

TOKEN = "123456:SECRET-token"


@pytest.fixture
def configured(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", TOKEN)
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "42")


def _response(status: int = 200, text: str = "ok") -> MagicMock:
    response = MagicMock()
    response.status_code = status
    response.ok = 200 <= status < 300
    response.text = text
    return response


def test_unset_settings_only_log(monkeypatch, caplog):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    with patch("football.notify.requests.post") as post:
        with caplog.at_level(logging.WARNING):
            notify("pipeline broke")
    post.assert_not_called()
    assert "pipeline broke" in caplog.text


def test_posts_text_to_chat(configured):
    with patch("football.notify.requests.post", return_value=_response()) as post:
        notify("hello")
    post.assert_called_once()
    args, kwargs = post.call_args
    assert args[0] == f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    assert kwargs["json"] == {"chat_id": "42", "text": "hello"}
    assert kwargs["timeout"] == 10


def test_http_error_does_not_raise(configured, caplog):
    body = f"bad request for bot{TOKEN}"
    with patch("football.notify.requests.post", return_value=_response(400, body)):
        with caplog.at_level(logging.WARNING):
            notify("hello")
    assert "400" in caplog.text
    assert TOKEN not in caplog.text


def test_timeout_does_not_raise(configured, caplog):
    with patch("football.notify.requests.post", side_effect=requests.Timeout("slow")):
        with caplog.at_level(logging.WARNING):
            notify("hello")
    assert "slow" in caplog.text


def test_token_never_logged(configured, caplog):
    error = requests.ConnectionError(f"HTTPSConnectionPool: Max retries for /bot{TOKEN}/sendMessage")
    with patch("football.notify.requests.post", side_effect=error):
        with caplog.at_level(logging.DEBUG):
            notify("hello")
    assert TOKEN not in caplog.text
    assert "***" in caplog.text


def test_unexpected_exception_does_not_raise(configured):
    with patch("football.notify.requests.post", side_effect=RuntimeError("boom")):
        notify("hello")


def test_long_text_truncated_under_limit(configured):
    text = "\n".join(f"{i:03d} " + "x" * 36 for i in range(500))
    with patch("football.notify.requests.post", return_value=_response()) as post:
        notify(text)
    sent = post.call_args.kwargs["json"]["text"]
    assert len(sent) <= MAX_LENGTH
    assert sent.endswith("more lines")
    assert sent.startswith("000 ")


def test_short_text_untouched(configured):
    with patch("football.notify.requests.post", return_value=_response()) as post:
        notify("a\nb")
    assert post.call_args.kwargs["json"]["text"] == "a\nb"


def test_module_has_no_django():
    assert "django" not in vars(notify_module)


def test_urllib3_debug_log_is_scrubbed(caplog):
    pool = logging.getLogger("urllib3.connectionpool")
    with caplog.at_level(logging.DEBUG):
        pool.debug('%s "POST /bot%s/sendMessage HTTP/1.1" 200 %s', "h", TOKEN, 5)
    assert TOKEN not in caplog.text
    assert "bot***/sendMessage" in caplog.text


def test_urllib3_filter_installed_once():
    pool = logging.getLogger("urllib3.connectionpool")
    importlib.reload(notify_module)
    scrubbers = [f for f in pool.filters if isinstance(f, notify_module._TokenScrubber)]
    assert len(scrubbers) == 1


def test_non_2xx_body_truncated(configured, caplog):
    with patch("football.notify.requests.post", return_value=_response(500, "e" * 1000)):
        with caplog.at_level(logging.WARNING):
            notify("hello")
    assert "e" * 200 in caplog.text
    assert "e" * 201 not in caplog.text


def test_token_straddling_the_body_limit_is_not_partially_logged(configured, caplog):
    body = "x" * 190 + TOKEN + "y" * 50
    with patch("football.notify.requests.post", return_value=_response(500, body)):
        with caplog.at_level(logging.WARNING):
            notify("hello")
    assert "SECRET" not in caplog.text
    assert "123456" not in caplog.text


def test_single_oversized_line_marked_truncated(configured):
    with patch("football.notify.requests.post", return_value=_response()) as post:
        notify("x" * 10000)
    sent = post.call_args.kwargs["json"]["text"]
    assert len(sent) <= MAX_LENGTH
    assert sent.endswith("\n…(truncated)")


def test_it_says_whether_another_try_could_help(configured, monkeypatch):
    with patch("football.notify.requests.post", return_value=_response()):
        assert notify("x") is True
    with patch("football.notify.requests.post", return_value=_response(500, "no")):
        assert notify("x") is False
    with patch("football.notify.requests.post", side_effect=requests.ConnectionError("down")):
        assert notify("x") is False
    monkeypatch.delenv("TELEGRAM_CHAT_ID")
    assert notify("x") is True
