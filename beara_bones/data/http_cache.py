"""HTTP caching for the football JSON APIs.

The data behind them changes only at a publish, when a league is saved (its calendar relabels seasons)
or when a deploy changes the payload's shape. The ETag names all three, plus the request's path and
query, so a returning browser revalidates with If-None-Match and gets a 304 without the payload being
built. Cache-Control is no-cache: the browser keeps the body but asks every time, so a publish, a league
save or a deploy shows at once, and the page's embedded payload never mixes with older prefetched tables.
"""

import functools
import subprocess
import zlib
from collections.abc import Callable
from pathlib import Path
from typing import Any

from django.conf import settings
from django.http import HttpRequest, HttpResponse
from django.views.decorators.http import condition

from .cache_utils import football_dashboard_cache_version
from .serving_payload import published_version


@functools.cache
def release_id() -> str:
    """The deployed commit (RELEASE_ID, else `git rev-parse HEAD`), or "dev" when neither is available."""
    configured = getattr(settings, "RELEASE_ID", "")
    if configured:
        return str(configured)
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short=12", "HEAD"],
            cwd=Path(settings.BASE_DIR),
            capture_output=True,
            text=True,
            timeout=5,
            check=True,
        )
    except OSError, subprocess.SubprocessError:
        return "dev"
    return out.stdout.strip() or "dev"


def api_etag(request: HttpRequest, *args: Any, **kwargs: Any) -> str:
    path = zlib.crc32(request.get_full_path().encode())
    return f"{published_version() or 0}-{football_dashboard_cache_version()}-{release_id()}-{path:08x}"


def cached_api[**P](view: Callable[P, HttpResponse]) -> Callable[P, HttpResponse]:
    """ETag + Cache-Control: no-cache on successful responses; errors get neither."""
    conditional = condition(etag_func=api_etag)(view)

    @functools.wraps(view)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> HttpResponse:
        response = conditional(*args, **kwargs)
        if response.status_code in (200, 304):
            response["Cache-Control"] = "public, no-cache"
        else:
            del response["ETag"]
        return response

    return wrapper
