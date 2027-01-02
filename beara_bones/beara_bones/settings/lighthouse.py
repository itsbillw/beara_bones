"""Settings for `make lighthouse`: the site as production serves it, but over plain HTTP on this computer."""

import os
from pathlib import Path

from .base import STORAGES as PRODUCTION_STORAGES
from .dev import *  # noqa: F403

DEBUG = False
ALLOWED_HOSTS = ["127.0.0.1"]
# Whatever .env says: no calls to the monitors, and the policy enforced.
UPTIME_KUMA_URL = ""
NETDATA_URL = ""
SECURE_CSP = CONTENT_SECURITY_POLICY  # noqa: F405
SECURE_CSP_REPORT_ONLY = {}

# Hashed, compressed static files, as in production, collected into the run's own folder.
_TMP = Path(os.environ["LIGHTHOUSE_TMP"])
STORAGES = PRODUCTION_STORAGES
STATIC_ROOT = _TMP / "static"
CACHES["default"]["LOCATION"] = str(_TMP / "cache")  # noqa: F405
CACHES["crests"]["LOCATION"] = str(_TMP / "cache/crests")  # noqa: F405
CACHES["file_store_notes"]["LOCATION"] = str(_TMP / "cache/file_store_notes")  # noqa: F405
CACHES["previews"]["LOCATION"] = str(_TMP / "cache/previews")  # noqa: F405

# NGINX compresses pages and JSON in production (docs/deployment.md).
MIDDLEWARE = ["django.middleware.gzip.GZipMiddleware", *MIDDLEWARE]  # noqa: F405
