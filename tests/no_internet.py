"""Keep the tests off the internet: a computer's .env may hold real keys, and a real request uses up the allowance.

A pytest plugin, loaded by the root conftest.py. A try to connect or to look up a name fails as it would
offline. The test then fails too, because code that expects trouble may hide the error. This computer stays
open: the tests' servers, the file store and Postgres run on it. Only this Python program's connections are
seen, not those of the browser or of programs that a test starts. A try made after a test has finished, such
as in tearDownClass or a late thread, is refused too, but the next test gets the blame.
"""

import ipaddress
import os
import socket
from collections.abc import Iterator
from typing import Any

import pytest

_tries: list[str] = []
_connect, _connect_ex, _getaddrinfo = socket.socket.connect, socket.socket.connect_ex, socket.getaddrinfo


def _is_here(host: Any) -> bool:
    name = host.decode() if isinstance(host, bytes) else host
    if name in (None, "", "localhost"):
        return True
    try:
        address = ipaddress.ip_address(name)
    except ValueError:
        return False
    return address.is_loopback or address.is_unspecified


def _check(address: Any) -> None:
    """Refuse a (host, port, ...) address elsewhere. Any other kind, such as a socket file's path, is local."""
    if isinstance(address, tuple) and not _is_here(address[0]):
        _tries.append(f"{address[0]}:{address[1]}")
        raise ConnectionRefusedError(f"The tests can't reach the internet: {_tries[-1]}")


def _guarded_connect(self: socket.socket, address: Any) -> None:
    _check(address)
    _connect(self, address)


def _guarded_connect_ex(self: socket.socket, address: Any) -> int:
    _check(address)
    return _connect_ex(self, address)


def _guarded_getaddrinfo(host: Any, port: Any, *args: Any, **kwargs: Any) -> Any:
    if not _is_here(host):
        name = host.decode() if isinstance(host, bytes) else host
        _tries.append(f"{name}:{port}")
        raise socket.gaierror(socket.EAI_NONAME, f"The tests can't reach the internet: {_tries[-1]}")
    return _getaddrinfo(host, port, *args, **kwargs)


def pytest_configure() -> None:
    socket.socket.connect = _guarded_connect  # type: ignore[assignment, method-assign]
    socket.socket.connect_ex = _guarded_connect_ex  # type: ignore[assignment, method-assign]
    socket.getaddrinfo = _guarded_getaddrinfo
    # A proxy usually runs on this computer, which is open, and would pass a request on.
    for name in [name for name in os.environ if name.lower() in ("http_proxy", "https_proxy", "all_proxy")]:
        del os.environ[name]


@pytest.fixture(autouse=True)
def no_internet() -> Iterator[list[str]]:
    """Fail a test that tried, after it has finished. The list is what it tried to reach."""
    yield _tries
    tried = sorted(set(_tries))
    _tries.clear()
    if tried:
        pytest.fail(f"This test tried to reach the internet: {', '.join(tried)}", pytrace=False)
