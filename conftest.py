"""For all the tests, the site's and the pipeline's: a clean start, and how pytest shares them out between workers."""

import os

import pytest
from hypothesis import settings

from tests.parts import in_part, parse_part

# No time limit on each made-up example: the workers share a busy machine, so a slow one proves nothing.
settings.register_profile("no_deadline", deadline=None)
settings.load_profile("no_deadline")

# No test reaches the internet, by accident or with somebody's real key.
pytest_plugins = ["tests.no_internet"]


@pytest.fixture(autouse=True)
def _forget_store_trouble() -> None:
    """No test starts with a file store that an earlier one found in trouble."""
    from home import file_store

    file_store.reset()


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Keep each test class on one worker, and spread everything else.

    A class often builds its data once for all its tests (setUpTestData), so splitting one repeats that work.
    The same goes for a module with a module-scoped fixture. Plain test functions go to whichever worker is free.

    The pipeline's tests go first: the slowest are there, and starting them last would leave one worker
    finishing alone. pytest-django has already put the TransactionTestCases after the TestCases, which must
    stay so: they empty the tables the migrations filled.

    With TEST_PART set, as on GitHub, only that part of the tests stays (tests/parts.py).
    """
    groups = []
    for item in items:
        cls = item.getparent(pytest.Class)
        group = cls.nodeid if cls is not None else _module_fixtures(item)
        if group:
            item.add_marker(pytest.mark.xdist_group(group))
        groups.append(group or item.nodeid)
    if chosen := parse_part(os.environ.get("TEST_PART", "")):
        kept = in_part(groups, *chosen)
        config.hook.pytest_deselected(items=[item for item, keep in zip(items, kept, strict=True) if not keep])
        items[:] = [item for item, keep in zip(items, kept, strict=True) if keep]
    items.sort(key=lambda item: not item.nodeid.startswith("tests/"))


def _module_fixtures(item: pytest.Item) -> str:
    """The module's name if the test uses a module-scoped fixture, else empty."""
    if not isinstance(item, pytest.Function):
        return ""
    info = item._fixtureinfo  # pytest has no public name for it
    if any(defs[-1].scope == "module" for defs in info.name2fixturedefs.values()):
        return item.nodeid.split("::")[0]
    return ""
