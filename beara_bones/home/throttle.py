"""How django-axes identifies a sign-in attempt (settings: AXES_USERNAME_CALLABLE, AXES_CLIENT_IP_CALLABLE)."""

from typing import Any

from django.conf import settings
from django.http import HttpRequest


def username(request: HttpRequest, credentials: dict[str, Any] | None) -> str:
    """The submitted username, lower-cased: sign-in ignores case, so the lockout must too."""
    value = (credentials or {}).get("username") or request.POST.get("username") or ""
    return str(value).strip().lower()


def client_ip(request: HttpRequest) -> str | None:
    """The client's address. Behind NGINX (TRUST_X_REAL_IP) that is X-Real-IP, which NGINX sets from the
    connection; the app server listens only on 127.0.0.1, so nothing else can set it. Elsewhere REMOTE_ADDR."""
    if getattr(settings, "TRUST_X_REAL_IP", False):
        forwarded = str(request.META.get("HTTP_X_REAL_IP", "")).strip()
        if forwarded:
            return forwarded
    return str(request.META.get("REMOTE_ADDR") or "") or None
