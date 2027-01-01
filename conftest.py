"""For all the tests, the site's and the pipeline's: a clean start, and how pytest shares them out between workers."""

import pytest
from hypothesis import settings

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


@pytest.fixture(autouse=True)
def _forget_link_previews() -> None:
    """No test starts with the allowance for link previews used up: every test's visitor has the same address."""
    from data import previews

    previews.reset()


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Keep each test class on one worker, and spread everything else.

    A class often builds its data once for all its tests (setUpTestData), so splitting one repeats that work.
    The same goes for a module with a module-scoped fixture. Plain test functions go to whichever worker is free.

    The pipeline's tests go first: the slowest are there, and starting them last would leave one worker
    finishing alone. pytest-django has already put the TransactionTestCases after the TestCases, which must
    stay so: they empty the tables the migrations filled.
    """
    for item in items:
        cls = item.getparent(pytest.Class)
        if cls is not None:
            item.add_marker(pytest.mark.xdist_group(cls.nodeid))
        elif module_fixtures := _module_fixtures(item):
            item.add_marker(pytest.mark.xdist_group(module_fixtures))
    items.sort(key=lambda item: not item.nodeid.startswith("tests/"))


def _module_fixtures(item: pytest.Item) -> str:
    """The module's name if the test uses a module-scoped fixture, else empty."""
    if not isinstance(item, pytest.Function):
        return ""
    info = item._fixtureinfo  # pytest has no public name for it
    if any(defs[-1].scope == "module" for defs in info.name2fixturedefs.values()):
        return item.nodeid.split("::")[0]
    return ""
