"""Which commit this process is running."""

import functools
import subprocess  # nosec B404
from pathlib import Path

from django.conf import settings


@functools.cache
def release_id() -> str:
    """The deployed commit (RELEASE_ID, else `git rev-parse HEAD`), or "dev" when neither is available.

    Worked out once. wsgi.py asks as the web server starts, because a deploy moves the checkout minutes
    before it restarts the site, and the old code must not answer to the new name in between.
    """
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
