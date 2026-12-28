"""What `manage.py test` runs: nothing, because pytest runs the tests."""

from typing import Any, NoReturn

from django.core.management.base import CommandError
from django.test.runner import DiscoverRunner


class UsePytest(DiscoverRunner):
    """Stop `manage.py test`: it would load the dev settings, whose pipeline lock and cache are the real ones."""

    def run_tests(self, *args: Any, **kwargs: Any) -> NoReturn:
        raise CommandError("The tests run with pytest: `make test`, or `uv run pytest <path>` for some of them.")
