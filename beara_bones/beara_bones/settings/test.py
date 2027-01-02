"""Settings for the tests (pytest reads them; see pyproject.toml): dev's, with nothing left in the checkout.

pytest runs several worker processes at once. Each loads this file, so each gets its own cache and
pipeline lock file here, and pytest-django gives each its own database.

Two runs at once on one computer don't meet either: each names its databases after itself.
"""

import os
import tempfile
import uuid

from football.locking import LOCK_FILE_ENV

from .dev import *  # noqa: F403

# xdist gives all the workers of a run the same id, and pytest-django adds each worker's name. A run that is
# killed outright leaves its databases behind (docs/development.md says how to clear them).
_RUN = os.environ.get("PYTEST_XDIST_TESTRUNUID") or uuid.uuid4().hex
DATABASES["default"]["TEST"] = {"NAME": f"test_{DATABASES['default']['NAME']}_{_RUN[:8]}"}  # noqa: F405

# Kept in a name for as long as the process: the folder is removed when the object goes.
_TMP = tempfile.TemporaryDirectory(prefix="beara-bones-tests-", ignore_cleanup_errors=True)

CACHES["default"]["LOCATION"] = f"{_TMP.name}/cache"  # noqa: F405
CACHES["crests"]["LOCATION"] = f"{_TMP.name}/cache/crests"  # noqa: F405
CACHES["file_store_notes"]["LOCATION"] = f"{_TMP.name}/cache/file_store_notes"  # noqa: F405

# Tests take the pipeline lock. On the real path they would clash with a real run in the same checkout,
# each refusing the other. football.locking reads the path from the environment. A process that a test
# starts shares the lock, unless it loads these settings itself: then it gets a lock of its own.
os.environ[LOCK_FILE_ENV] = f"{_TMP.name}/.refresh.lock"

# Nor should a developer's own Dagster fill up with test runs.
os.environ.pop("DAGSTER_HOME", None)

# The real one is slow on purpose; tests sign in often.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

# Every contact link is on the page, whatever a developer's own .env says.
CONTACT_EMAIL = "hello@example.com"
MASTODON_URL = "https://mastodon.example/@me"
INSTAGRAM_URL = "https://instagram.example/me"

# No start-up banner from each worker.
AXES_VERBOSE = False
