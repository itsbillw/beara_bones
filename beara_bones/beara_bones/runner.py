"""Django test runner that keeps the football pipeline lock out of the checkout."""

import os
import tempfile
from pathlib import Path
from typing import Any

from django.test.runner import DiscoverRunner

from football.locking import LOCK_FILE_ENV


class TestRunner(DiscoverRunner):
    """
    Run the tests with ``PIPELINE_LOCK_FILE`` in a temporary directory.

    Tests take the pipeline lock and leave its file behind. On the real path they
    would clash with a real run in the same checkout (the deploy checkout, on the
    server): each refusing the other. Processes the tests start inherit the setting.
    """

    def setup_test_environment(self, **kwargs: Any) -> None:
        self._lock_dir = tempfile.TemporaryDirectory(prefix="beara-bones-tests-")
        self._lock_env_before = os.environ.get(LOCK_FILE_ENV)
        os.environ[LOCK_FILE_ENV] = str(Path(self._lock_dir.name) / ".refresh.lock")
        super().setup_test_environment(**kwargs)

    def teardown_test_environment(self, **kwargs: Any) -> None:
        try:
            super().teardown_test_environment(**kwargs)
        finally:
            if self._lock_env_before is None:
                os.environ.pop(LOCK_FILE_ENV, None)
            else:
                os.environ[LOCK_FILE_ENV] = self._lock_env_before
            self._lock_dir.cleanup()
