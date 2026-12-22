"""Production settings (Postgres, HTTPS). Used on Raspberry Pi behind NGINX."""

import os

from .base import *  # noqa: F403

_SECRET_KEY = os.getenv("DJANGO_SECRET_KEY")
if not _SECRET_KEY:
    raise ValueError("DJANGO_SECRET_KEY environment variable must be set in production")
SECRET_KEY = _SECRET_KEY

DEBUG = False

_allowed = os.getenv("ALLOWED_HOSTS", "").strip()
ALLOWED_HOSTS = [h.strip() for h in _allowed.split(",") if h.strip()]
if not ALLOWED_HOSTS:
    raise ValueError("ALLOWED_HOSTS must contain at least one host (e.g. itsbillw.eu)")

# base.py falls back to local defaults for these; production must never use them.
for _name in ("DB_NAME", "DB_USER", "DB_PASSWORD"):
    if not os.getenv(_name, "").strip():
        raise ValueError(f"{_name} environment variable must be set in production")

SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 3600
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
# check --deploy warns (W021) without SECURE_HSTS_PRELOAD, but NGINX sends the HSTS header
# browsers get and hides this one (docs/deployment.md), so setting it would change nothing.
# Preloading means adding `preload` there and submitting the domain at hstspreload.org. It
# holds the domain and every subdomain to HTTPS, and takes months to undo: a deliberate step.
SILENCED_SYSTEM_CHECKS = ["security.W021"]
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
# NGINX sets X-Real-IP from the connection, and the app server listens only on 127.0.0.1 (or a socket).
TRUST_X_REAL_IP = True

# A page that fails sends a Telegram message (home/error_alerts.py).
ERROR_ALERTS = True
