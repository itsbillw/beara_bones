"""
Unit tests for the football package (crests, ingest, locking, object store, seasons).

Run from repo root: uv run pytest tests/test_football.py -v
"""

import io
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import urllib3
from minio.error import S3Error
from PIL import Image
from urllib3.exceptions import MaxRetryError

from football.crests import (
    CREST_KEY_TEMPLATE,
    SIZED_CREST_KEY_TEMPLATE,
    get_sized_crest,
    resize_crest,
    sync_crests_from_response,
)
from football.object_store import StoreTrouble, ensure_bucket, get_s3_client, is_missing

CREST_URL = "https://media.api-sports.io/football/teams/42.png"


def _png(width: int, height: int) -> bytes:
    """A transparent PNG with an opaque red square in the middle."""
    image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    image.paste((200, 30, 30, 255), (width // 4, height // 4, width * 3 // 4, height * 3 // 4))
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


def s3_error(code: str) -> S3Error:
    """The error the SDK raises when the store answers with this code."""
    return S3Error(response=MagicMock(), code=code, message="", resource="", request_id="", host_id="")


class TestSizedCrests:
    """Small WebP copies of crests, made once and stored next to the original."""

    def test_resize_crest_fits_box_keeps_shape_and_alpha(self) -> None:
        small = resize_crest(_png(78, 150), 64)
        with Image.open(io.BytesIO(small)) as image:
            assert image.format == "WEBP"
            assert image.size == (33, 64)
            assert image.mode == "RGBA"
            assert image.getpixel((0, 0))[3] == 0  # the corner stays transparent

    def test_resize_crest_never_upscales(self) -> None:
        with Image.open(io.BytesIO(resize_crest(_png(150, 150), 160))) as image:
            assert image.size == (150, 150)

    def test_get_sized_crest_uses_stored_copy(self) -> None:
        client = MagicMock()
        client.get_object.return_value.read.return_value = b"stored-webp"
        assert get_sized_crest(client, "football", 42, 64) == b"stored-webp"
        client.get_object.assert_called_once_with("football", SIZED_CREST_KEY_TEMPLATE.format(team_id=42, px=64))
        client.put_object.assert_not_called()

    def test_get_sized_crest_makes_and_stores_copy(self) -> None:
        client = MagicMock()
        client.stat_object.side_effect = s3_error("NoSuchKey")
        client.get_object.return_value.read.return_value = _png(150, 150)
        sized = get_sized_crest(client, "football", 42, 64)
        client.get_object.assert_called_once_with("football", CREST_KEY_TEMPLATE.format(team_id=42))
        bucket, key, _data, length = client.put_object.call_args.args
        assert (bucket, key, length) == ("football", "crests/team_42_64.webp", len(sized))
        with Image.open(io.BytesIO(sized)) as image:
            assert image.size == (64, 64)

    def test_get_sized_crest_still_serves_when_store_fails(self) -> None:
        client = MagicMock()
        client.stat_object.side_effect = s3_error("NoSuchKey")
        client.get_object.return_value.read.return_value = _png(150, 150)
        client.put_object.side_effect = Exception("read-only")
        assert get_sized_crest(client, "football", 42, 64).startswith(b"RIFF")

    @pytest.mark.parametrize("error", [s3_error("InternalError"), MaxRetryError(MagicMock(), "/", None)])
    def test_trouble_is_not_mistaken_for_a_missing_copy(self, error: Exception) -> None:
        client = MagicMock()
        client.stat_object.side_effect = error
        with pytest.raises(type(error)):
            get_sized_crest(client, "football", 42, 64)
        client.get_object.assert_not_called()


class TestCrests:
    """sync_crests_from_response and key template."""

    def test_crest_key_template(self) -> None:
        assert CREST_KEY_TEMPLATE.format(team_id=42) == "crests/team_42.png"

    def test_sync_crests_empty_response(self) -> None:
        sync_crests_from_response({})
        sync_crests_from_response({"response": []})

    def test_sync_crests_skips_when_object_exists(self) -> None:
        mock_client = MagicMock()
        mock_client.stat_object.return_value = None  # exists
        raw = {
            "response": [
                {
                    "teams": {
                        "home": {"id": 1, "logo": "https://example.com/1.png"},
                        "away": {"id": 2, "logo": "https://example.com/2.png"},
                    },
                },
            ],
        }
        sync_crests_from_response(raw, bucket="b", client=mock_client)
        mock_client.stat_object.assert_called()
        mock_client.put_object.assert_not_called()

    def test_object_exists_returns_false_when_stat_raises(self) -> None:
        from football.object_store import object_exists

        mock_client = MagicMock()
        mock_client.stat_object.side_effect = Exception("Not found")
        assert object_exists(mock_client, "b", "k") is False

    @patch("football.crests.requests.get")
    def test_ensure_crest_downloads_and_uploads_when_missing(
        self,
        mock_get: MagicMock,
    ) -> None:
        from football.crests import _ensure_crest

        mock_client = MagicMock()
        mock_client.stat_object.side_effect = Exception("missing")
        mock_get.return_value = MagicMock(status_code=200, content=b"fake-png")
        _ensure_crest(mock_client, "bucket", 10, CREST_URL)
        mock_get.assert_called_once_with(CREST_URL, timeout=10, allow_redirects=False)
        mock_client.put_object.assert_called_once()

    def test_ensure_crest_skips_invalid_url(self) -> None:
        from football.crests import _ensure_crest

        mock_client = MagicMock()
        mock_client.stat_object.side_effect = Exception("missing")
        _ensure_crest(mock_client, "bucket", 10, "")
        _ensure_crest(mock_client, "bucket", 11, "not-http://x.com")
        mock_client.put_object.assert_not_called()

    @patch("football.crests.requests.get")
    def test_ensure_crest_handles_request_failure(self, mock_get: MagicMock) -> None:
        from football.crests import _ensure_crest

        mock_client = MagicMock()
        mock_client.stat_object.side_effect = Exception("missing")
        mock_get.side_effect = Exception("timeout")
        _ensure_crest(mock_client, "bucket", 10, CREST_URL)
        mock_get.assert_called_once()
        mock_client.put_object.assert_not_called()

    @pytest.mark.parametrize(
        ("url", "fetched"),
        [
            (CREST_URL, True),
            ("https://media-4.api-sports.io/football/teams/42.png", True),
            ("https://MEDIA.API-SPORTS.IO/football/teams/42.png", True),
            ("http://media.api-sports.io/football/teams/42.png", False),
            ("https://example.com/42.png", False),
            ("https://api-sports.io.example.com/42.png", False),
            ("https://evil-api-sports.io/42.png", False),
            ("https://media.api-sports.io@example.com/42.png", False),
            ("https://example.com/https://media.api-sports.io/42.png", False),
            ("https://example.com#@media.api-sports.io/42.png", False),
            ("https://example.com\\@media.api-sports.io/42.png", False),
            ("https://media.api-sports.io:8443/42.png", False),
            ("https://127.0.0.1:3900/football", False),
            ("https://[::1/42.png", False),
            ("file:///etc/passwd", False),
        ],
    )
    @patch("football.crests.requests.get")
    def test_ensure_crest_only_downloads_from_api_football(self, mock_get: MagicMock, url: str, fetched: bool) -> None:
        from football.crests import _ensure_crest

        mock_client = MagicMock()
        mock_client.stat_object.side_effect = Exception("missing")
        mock_get.return_value = MagicMock(status_code=200, content=b"fake-png")
        _ensure_crest(mock_client, "bucket", 42, url)
        assert mock_get.called is fetched
        assert mock_client.put_object.called is fetched

    @patch("football.crests.requests.get")
    def test_ensure_crest_does_not_follow_a_redirect(
        self, mock_get: MagicMock, caplog: pytest.LogCaptureFixture
    ) -> None:
        """A redirect could lead anywhere, and its body isn't a crest."""
        from football.crests import _ensure_crest

        mock_client = MagicMock()
        mock_client.stat_object.side_effect = Exception("missing")
        mock_get.return_value = MagicMock(status_code=302, content=b"<html>Moved</html>")
        _ensure_crest(mock_client, "bucket", 42, CREST_URL)
        mock_client.put_object.assert_not_called()
        assert "team 42" in caplog.text
        assert "302" in caplog.text


class TestIngest:
    """ingest: ensure_bucket and the object-store client."""

    def test_ensure_bucket_creates_when_missing(self) -> None:
        mock_client = MagicMock()
        mock_client.bucket_exists.return_value = False
        ensure_bucket(mock_client, "my-bucket")
        mock_client.make_bucket.assert_called_once_with("my-bucket")

    def test_ensure_bucket_skips_when_exists(self) -> None:
        mock_client = MagicMock()
        mock_client.bucket_exists.return_value = True
        ensure_bucket(mock_client, "my-bucket")
        mock_client.make_bucket.assert_not_called()

    @patch.dict(
        "os.environ",
        {
            "S3_ENDPOINT": "localhost",
            "S3_ACCESS_KEY": "k",
            "S3_SECRET_KEY": "s",
        },
    )
    def test_get_client_returns_s3_client(self) -> None:
        client = get_s3_client()
        assert client is not None


class TestLocking:
    """football.locking: one pipeline run at a time, released by the kernel on exit."""

    def test_second_holder_is_refused_while_first_holds(self, tmp_path: Path) -> None:
        from football.locking import PipelineLock

        path = tmp_path / "test.lock"
        first, second = PipelineLock(path), PipelineLock(path)
        assert first.acquire(wait=0) is True
        try:
            assert second.acquire(wait=0) is False
        finally:
            first.release()

    def test_lock_is_free_again_after_release(self, tmp_path: Path) -> None:
        from football.locking import PipelineLock

        path = tmp_path / "test.lock"
        first = PipelineLock(path)
        assert first.acquire(wait=0)
        first.release()
        second = PipelineLock(path)
        assert second.acquire(wait=0) is True
        second.release()

    def test_release_keeps_the_file(self, tmp_path: Path) -> None:
        # Unlinking would let a waiter lock the old inode while a newcomer
        # locks a fresh file: two runs at once.
        from football.locking import PipelineLock

        path = tmp_path / "test.lock"
        lock = PipelineLock(path)
        lock.acquire(wait=0)
        lock.release()
        assert path.exists()

    def test_leftover_file_from_a_dead_run_does_not_block(self, tmp_path: Path) -> None:
        from football.locking import PipelineLock, is_locked

        path = tmp_path / "test.lock"
        path.write_text('{"pid": 999999}')
        assert is_locked(path) is False
        lock = PipelineLock(path)
        assert lock.acquire(wait=0) is True
        lock.release()

    def test_context_manager_raises_when_held(self, tmp_path: Path) -> None:
        from football.locking import PipelineLock, PipelineLocked

        path = tmp_path / "test.lock"
        holder = PipelineLock(path)
        holder.acquire(wait=0)
        try:
            with pytest.raises(PipelineLocked):
                with PipelineLock(path, wait=0):
                    pass
        finally:
            holder.release()

    def test_context_manager_releases_on_error(self, tmp_path: Path) -> None:
        from football.locking import PipelineLock, is_locked

        path = tmp_path / "test.lock"
        with pytest.raises(ValueError):
            with PipelineLock(path):
                assert is_locked(path)
                raise ValueError("boom")
        assert is_locked(path) is False

    def test_acquire_waits_for_holder_to_release(self, tmp_path: Path) -> None:
        import threading

        from football.locking import PipelineLock

        path = tmp_path / "test.lock"
        holder = PipelineLock(path)
        holder.acquire(wait=0)
        threading.Timer(0.2, holder.release).start()
        waiter = PipelineLock(path)
        assert waiter.acquire(wait=5) is True
        waiter.release()

    def test_killed_holder_releases_lock(self, tmp_path: Path) -> None:
        import os
        import signal
        import subprocess
        import sys

        from football.locking import PipelineLock, is_locked

        path = tmp_path / "test.lock"
        script = (
            "import sys, time\n"
            "from pathlib import Path\n"
            "from football.locking import PipelineLock\n"
            "lock = PipelineLock(Path(sys.argv[1]))\n"
            "assert lock.acquire(wait=0)\n"
            "print('held', flush=True)\n"
            "time.sleep(60)\n"
        )
        repo_root = Path(__file__).resolve().parents[1]
        proc = subprocess.Popen(
            [sys.executable, "-c", script, str(path)],
            cwd=repo_root,
            env={**os.environ, "PYTHONPATH": str(repo_root)},
            stdout=subprocess.PIPE,
            text=True,
        )
        try:
            assert proc.stdout is not None
            assert proc.stdout.readline().strip() == "held"
            assert is_locked(path) is True
        finally:
            proc.send_signal(signal.SIGKILL)
            proc.wait(timeout=10)
        assert is_locked(path) is False
        lock = PipelineLock(path)
        assert lock.acquire(wait=0) is True
        lock.release()

    def test_lock_info_is_none_when_free(self, tmp_path: Path) -> None:
        from football.locking import lock_info

        assert lock_info(tmp_path / "missing.lock") is None
        stale = tmp_path / "stale.lock"
        stale.write_text('{"total_pairs": 3}')
        assert lock_info(stale) is None

    def test_lock_info_reads_what_the_holder_wrote(self, tmp_path: Path) -> None:
        import os

        from football.locking import PipelineLock, lock_info

        path = tmp_path / "test.lock"
        with PipelineLock(path) as lock:
            lock.update_info(total_pairs=3)
            info = lock_info(path)
        assert info is not None
        assert info["total_pairs"] == 3
        assert info["pid"] == os.getpid()
        assert datetime.fromisoformat(info["started_at"]).tzinfo is not None

    def test_update_info_replaces_longer_earlier_content(self, tmp_path: Path) -> None:
        from football.locking import PipelineLock, lock_info

        path = tmp_path / "test.lock"
        path.write_text("x" * 500)
        with PipelineLock(path) as lock:
            lock.update_info(total_pairs=1)
            info = lock_info(path)
        assert info is not None
        assert info["total_pairs"] == 1

    def test_get_pipeline_lock_file_defaults_to_the_data_dir(self, monkeypatch: pytest.MonkeyPatch) -> None:
        from football.locking import DEFAULT_LOCK_FILE, LOCK_FILE_ENV, get_pipeline_lock_file

        monkeypatch.delenv(LOCK_FILE_ENV)
        assert get_pipeline_lock_file() == DEFAULT_LOCK_FILE

    def test_lock_file_follows_the_env_var_at_call_time(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        from football.locking import LOCK_FILE_ENV, PipelineLock, get_pipeline_lock_file, is_locked, lock_info

        path = tmp_path / "elsewhere.lock"
        monkeypatch.setenv(LOCK_FILE_ENV, str(path))
        assert get_pipeline_lock_file() == path
        with PipelineLock() as lock:
            assert lock.path == path
            lock.update_info(total_pairs=2)
            assert is_locked() is True
            info = lock_info()
            assert info is not None
            assert info["total_pairs"] == 2
        assert is_locked() is False

    def test_tests_never_use_the_real_lock_file(self) -> None:
        # tests/conftest.py points every test at a temp file. On the server the deploy
        # checkout is where real runs lock data/football/.refresh.lock.
        from football.locking import DEFAULT_LOCK_FILE, get_pipeline_lock_file

        assert get_pipeline_lock_file() != DEFAULT_LOCK_FILE
        assert not get_pipeline_lock_file().is_relative_to(DEFAULT_LOCK_FILE.parent)

    def test_second_process_is_refused_while_first_holds(self) -> None:
        # The child finds the lock through the env var it inherits, as a pipeline run
        # started from a test (or by the web app) would.
        import os
        import subprocess
        import sys

        from football.locking import PipelineLock, get_pipeline_lock_file, is_locked

        script = (
            "import sys\n"
            "from football.locking import PipelineLock\n"
            "lock = PipelineLock()\n"
            "assert lock.acquire(wait=0)\n"
            "print(lock.path, flush=True)\n"
            "sys.stdin.read()\n"
        )
        repo_root = Path(__file__).resolve().parents[1]
        proc = subprocess.Popen(
            [sys.executable, "-c", script],
            cwd=repo_root,
            env={**os.environ, "PYTHONPATH": str(repo_root)},
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
        )
        try:
            assert proc.stdout is not None
            assert Path(proc.stdout.readline().strip()) == get_pipeline_lock_file()
            assert is_locked() is True
            assert PipelineLock().acquire(wait=0) is False
        finally:
            assert proc.stdin is not None
            proc.stdin.close()
            proc.wait(timeout=10)
        assert proc.returncode == 0
        assert is_locked() is False


_S3_ENV_NAMES = (
    "S3_ENDPOINT",
    "S3_ACCESS_KEY",
    "S3_SECRET_KEY",
    "S3_REGION",
    "S3_SECURE",
    "S3_FOOTBALL_BUCKET",
    "S3_LEARNING_BUCKET",
)


@pytest.fixture
def s3_env(monkeypatch: pytest.MonkeyPatch):
    """Start every object-store test from an empty S3 environment."""
    for name in _S3_ENV_NAMES:
        monkeypatch.delenv(name, raising=False)

    def set_env(**values: str) -> None:
        for name, value in values.items():
            monkeypatch.setenv(name, value)

    return set_env


class TestObjectStore:
    """football.object_store: configuration and shared helpers."""

    def test_garage_settings(self, s3_env) -> None:
        from football.object_store import get_s3_client

        s3_env(
            S3_ENDPOINT="127.0.0.1:3900",
            S3_ACCESS_KEY="GKtest",
            S3_SECRET_KEY="secret",  # pragma: allowlist secret
            S3_REGION="garage",
            S3_SECURE="false",
        )
        with patch("football.object_store.Minio") as mock_minio:
            get_s3_client()
        mock_minio.assert_called_once_with(
            "127.0.0.1:3900",
            access_key="GKtest",
            secret_key="secret",  # pragma: allowlist secret
            secure=False,
            region="garage",
        )

    @pytest.mark.parametrize(
        ("error", "missing"),
        [
            (s3_error("NoSuchKey"), True),
            (s3_error("NoSuchBucket"), True),
            (s3_error("InternalError"), False),
            (s3_error("AccessDenied"), False),
            (OSError("refused"), False),
        ],
    )
    def test_only_no_such_file_means_missing(self, error: Exception, missing: bool) -> None:
        assert is_missing(error) is missing

    def test_store_trouble_says_whether_the_page_should_tell_of_it(self) -> None:
        assert StoreTrouble("no answer").untold is False
        assert StoreTrouble("no answer", untold=True).untold is True
        assert str(StoreTrouble("no answer")) == "no answer"

    def test_the_caller_can_bring_its_own_time_limits(self, s3_env) -> None:
        s3_env(S3_ENDPOINT="127.0.0.1:3900", S3_ACCESS_KEY="k", S3_SECRET_KEY="s")  # pragma: allowlist secret
        pool = urllib3.PoolManager()
        with patch("football.object_store.Minio") as mock_minio:
            get_s3_client(http_client=pool)
        assert mock_minio.call_args.kwargs["http_client"] is pool

    def test_the_endpoint_and_keys_are_enough(self, s3_env) -> None:
        from football.object_store import connection_settings, is_configured

        s3_env(S3_ENDPOINT="s3.example.com", S3_ACCESS_KEY="key", S3_SECRET_KEY="secret")  # pragma: allowlist secret
        assert is_configured()
        assert connection_settings() == {
            "endpoint": "s3.example.com",
            "secure": True,
            "access_key": "key",
            "secret_key": "secret",  # pragma: allowlist secret
            "region": None,
        }

    def test_the_old_minio_names_are_not_read(self, s3_env) -> None:
        from football.object_store import football_bucket, is_configured

        s3_env(
            MINIO_ENDPOINT="minio.example.com",
            MINIO_ACCESS_KEY="key",
            MINIO_SECRET_KEY="secret",  # pragma: allowlist secret
            MINIO_BUCKET="old",
        )
        assert not is_configured()
        assert football_bucket() == "football"

    def test_the_buckets_can_be_renamed(self, s3_env) -> None:
        from football.object_store import football_bucket, learning_bucket

        s3_env(S3_FOOTBALL_BUCKET="pulls", S3_LEARNING_BUCKET="vault")
        assert (football_bucket(), learning_bucket()) == ("pulls", "vault")

    def test_bucket_defaults(self, s3_env) -> None:
        from football.object_store import football_bucket, learning_bucket

        assert football_bucket() == "football"
        assert learning_bucket() == "learning"
        s3_env(S3_FOOTBALL_BUCKET="", S3_LEARNING_BUCKET="")  # as in .env.example: the same as unset
        assert (football_bucket(), learning_bucket()) == ("football", "learning")

    @pytest.mark.parametrize(
        ("endpoint", "secure_env", "expected_host", "expected_secure"),
        [
            ("http://127.0.0.1:3900", None, "127.0.0.1:3900", False),
            ("https://s3.example.com/", None, "s3.example.com", True),
            ("s3.example.com", None, "s3.example.com", True),
            ("https://localhost:9000", "false", "localhost:9000", False),
        ],
    )
    def test_endpoint_scheme_and_secure(
        self,
        s3_env,
        endpoint: str,
        secure_env: str | None,
        expected_host: str,
        expected_secure: bool,
    ) -> None:
        from football.object_store import get_s3_client

        s3_env(S3_ENDPOINT=endpoint, S3_ACCESS_KEY="k", S3_SECRET_KEY="s")
        if secure_env is not None:
            s3_env(S3_SECURE=secure_env)
        with patch("football.object_store.Minio") as mock_minio:
            get_s3_client()
        args, kwargs = mock_minio.call_args
        assert args == (expected_host,)
        assert kwargs["secure"] is expected_secure

    def test_unconfigured_raises(self, s3_env) -> None:
        from football.object_store import ObjectStoreNotConfigured, get_s3_client, is_configured

        assert not is_configured()
        with pytest.raises(ObjectStoreNotConfigured):
            get_s3_client()

    def test_real_client_construction(self, s3_env) -> None:
        from football.object_store import get_s3_client

        s3_env(S3_ENDPOINT="https://localhost:9000", S3_ACCESS_KEY="k", S3_SECRET_KEY="s", S3_REGION="garage")
        assert get_s3_client() is not None

    def test_ensure_bucket_creates_when_missing(self) -> None:
        from football.object_store import ensure_bucket

        mock_client = MagicMock()
        mock_client.bucket_exists.return_value = False
        ensure_bucket(mock_client, "new-bucket")
        mock_client.make_bucket.assert_called_once_with("new-bucket")

    def test_get_json_object(self) -> None:
        from football.object_store import get_json_object

        mock_client = MagicMock()
        mock_resp = MagicMock()
        mock_resp.read.return_value = b'{"ok": true}'
        mock_client.get_object.return_value = mock_resp
        data = get_json_object(mock_client, "b", "k.json")
        assert data == {"ok": True}
        mock_resp.close.assert_called_once()

    def test_get_json_object_rejects_non_dict(self) -> None:
        from football.object_store import get_json_object

        mock_client = MagicMock()
        mock_resp = MagicMock()
        mock_resp.read.return_value = b"[1, 2]"
        mock_client.get_object.return_value = mock_resp
        with pytest.raises(TypeError):
            get_json_object(mock_client, "b", "k.json")

    def test_get_bytes_object(self) -> None:
        from football.object_store import get_bytes_object

        mock_client = MagicMock()
        mock_resp = MagicMock()
        mock_resp.read.return_value = b"raw-bytes"
        mock_client.get_object.return_value = mock_resp
        assert get_bytes_object(mock_client, "b", "k") == b"raw-bytes"

    def test_put_bytes_object(self) -> None:
        from football.object_store import put_bytes_object

        mock_client = MagicMock()
        put_bytes_object(mock_client, "b", "k", b"payload")
        mock_client.put_object.assert_called_once()


class TestSeasons:
    """football.seasons: current-season default and CLI options."""

    @pytest.mark.parametrize(
        ("today", "expected"),
        [
            ((2026, 12, 14), 2026),  # mid-season
            ((2027, 3, 1), 2026),  # second half of 2026/27
            ((2027, 6, 30), 2026),  # off-season, still last season
            ((2027, 7, 1), 2027),  # new season's fixtures are out
        ],
    )
    def test_current_season(self, today: tuple[int, int, int], expected: int) -> None:
        from datetime import date

        from football.seasons import current_season

        assert current_season(date(*today)) == expected

    def test_season_label(self) -> None:
        from football.seasons import season_label

        assert season_label(2026) == "2026/27"
        assert season_label(2026, "split") == "2026/27"
        assert season_label(2026, "calendar") == "2026"
        assert season_label(1999) == "1999/00"

    def test_resolve_season_defaults_to_current(self) -> None:
        from football import seasons

        with patch.object(seasons, "current_season", return_value=2031):
            assert seasons.resolve_season(None) == 2031
        assert seasons.resolve_season(2024) == 2024


class TestRunIngest:
    """football.ingest.run_ingest: a diagnostic pull, under the pipeline lock, with no outcome."""

    def _patch(self, monkeypatch: pytest.MonkeyPatch, calls: list) -> None:
        from football import ingest
        from tests.fakes import FakeMinio

        client = FakeMinio()
        monkeypatch.setattr(ingest, "get_s3_client", lambda: client)
        monkeypatch.setattr(ingest, "football_bucket", lambda: "football")

        def pull(league, season, *, run_id, client, bucket):
            calls.append((league, season, run_id, bucket, is_locked()))
            return MagicMock(pull_id=f"league={league}/season={season}/pulled_at=20261219T060000Z")

        from football.locking import is_locked

        monkeypatch.setattr(ingest, "pull_fixtures", pull)
        self.client = client

    def test_pulls_under_the_lock_and_returns_the_pull_id(self, monkeypatch: pytest.MonkeyPatch) -> None:
        from football.ingest import run_ingest

        calls: list = []
        self._patch(monkeypatch, calls)
        pull_id = run_ingest(league=40, season=2024)
        assert pull_id == "league=40/season=2024/pulled_at=20261219T060000Z"
        [(league, season, run_id, bucket, locked)] = calls
        assert (league, season, bucket, locked) == (40, 2024, "football", True)
        assert len(run_id) == 36  # a fresh uuid4
        assert "football" in self.client.buckets
        assert not any(k.endswith("_outcome.json") for k in self.client.objects)

    def test_defaults_to_current_season(self, monkeypatch: pytest.MonkeyPatch) -> None:
        from football import seasons
        from football.ingest import run_ingest

        calls: list = []
        self._patch(monkeypatch, calls)
        monkeypatch.setattr(seasons, "current_season", lambda: 2026)
        run_ingest()
        assert calls[0][:2] == (39, 2026)

    def test_refuses_while_the_lock_is_held(self, monkeypatch: pytest.MonkeyPatch) -> None:
        from football.ingest import run_ingest
        from football.locking import PipelineLock, PipelineLocked

        calls: list = []
        self._patch(monkeypatch, calls)
        with PipelineLock(), pytest.raises(PipelineLocked, match="Another pipeline run"):
            run_ingest(league=39, season=2025)
        assert calls == []
