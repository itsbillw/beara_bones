"""
Telegram alerts for pipeline failures.

``notify`` never raises and never logs the bot token: an alert that crashes or
leaks is worse than no alert. The settings are read from the environment at call
time, so they can change without re-importing. With either one unset the text is
logged as a warning instead.
"""

import logging
import os

import requests

logger = logging.getLogger(__name__)

MAX_LENGTH = 4096
TIMEOUT_SECONDS = 10


def _truncate(text: str) -> str:
    """Cut ``text`` to ``MAX_LENGTH``, ending with "…and N more lines"."""
    if len(text) <= MAX_LENGTH:
        return text
    lines = text.split("\n")
    kept: list[str] = []
    used = 0
    for line in lines:
        remaining = len(lines) - len(kept) - 1
        footer = f"\n…and {remaining + 1} more lines"
        cost = len(line) + (1 if kept else 0)
        if used + cost + len(footer) > MAX_LENGTH:
            break
        kept.append(line)
        used += cost
    dropped = len(lines) - len(kept)
    footer = f"\n…and {dropped} more lines"
    if not kept:
        # A single enormous line: cut it by characters.
        return text[: MAX_LENGTH - len(footer)] + footer
    return "\n".join(kept) + footer


def notify(text: str) -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "")
    if not token or not chat_id:
        logger.warning("Telegram not configured; alert not sent: %s", text)
        return

    def redact(value: object) -> str:
        return str(value).replace(token, "***")

    try:
        response = requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": _truncate(text)},
            timeout=TIMEOUT_SECONDS,
        )
        if not response.ok:
            logger.warning(
                "Telegram alert failed: HTTP %s %s",
                response.status_code,
                redact(response.text),
            )
    except Exception as exc:  # never let an alert take the pipeline down
        logger.warning("Telegram alert failed: %s", redact(exc))
