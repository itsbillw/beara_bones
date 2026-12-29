"""The tests can't reach the internet (no_internet.py): one that tries fails, whatever the code does with the error."""

import os
import socket

import pytest
import requests

pytest_plugins = ["pytester"]

# An address kept for examples (RFC 5737): nothing ever answers there.
FAR_AWAY = "192.0.2.1"


@pytest.fixture
def tries(no_internet):
    """What the block caught in this test, taken back so that the test itself passes."""
    yield no_internet
    no_internet.clear()


@pytest.mark.parametrize("connect", [socket.socket.connect, socket.socket.connect_ex])
def test_an_address_elsewhere_is_refused(tries, connect):
    with socket.socket() as sock, pytest.raises(ConnectionRefusedError, match=FAR_AWAY):
        connect(sock, (FAR_AWAY, 443))
    assert tries == [f"{FAR_AWAY}:443"]


def test_a_name_elsewhere_is_not_even_looked_up(tries):
    with pytest.raises(socket.gaierror, match=r"football\.example"):
        socket.getaddrinfo("football.example", 443)
    assert tries == ["football.example:443"]


def test_a_request_does_not_slip_out_through_a_proxy(tries):
    """A proxy usually runs on this computer, so the way to it would be open."""
    assert not [name for name in os.environ if name.lower() in ("http_proxy", "https_proxy", "all_proxy")]
    with pytest.raises(requests.ConnectionError):
        requests.get("https://football.example/fixtures", timeout=5)
    assert tries == ["football.example:443"]


@pytest.mark.parametrize("host", ["localhost", "127.0.0.1"])
def test_this_computer_is_open(host):
    with socket.create_server(("127.0.0.1", 0)) as server:
        socket.create_connection((host, server.getsockname()[1]), timeout=5).close()


def test_a_socket_file_is_open(tmp_path):
    """Postgres can be reached through one."""
    path = str(tmp_path / "s")
    with socket.socket(socket.AF_UNIX) as server, socket.socket(socket.AF_UNIX) as client:
        server.bind(path)
        server.listen()
        client.connect(path)


def test_a_test_that_hides_the_error_still_fails(pytester, monkeypatch, request):
    monkeypatch.setenv("PYTHONPATH", str(request.config.rootpath))
    pytester.makepyfile("""
        import requests

        def test_quiet():
            try:
                requests.get("https://football.example/", timeout=5)
            except Exception:
                pass

        def test_next():
            pass
    """)
    result = pytester.runpytest_subprocess("-p", "tests.no_internet", "-p", "no:django", "-p", "no:cacheprovider")
    result.assert_outcomes(passed=2, errors=1)
    result.stdout.fnmatch_lines(["*tried to reach the internet: football.example:443*"])
