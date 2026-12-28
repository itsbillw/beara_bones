"""In-memory stand-ins for external services used in tests."""

from dataclasses import dataclass
from datetime import UTC, datetime
from io import BytesIO
from typing import Any, cast

from minio.error import S3Error

# Any as the base lets mypy accept the fake wherever the real client goes.
_AnyClient: Any = object


@dataclass
class FakeObject:
    """What ``list_objects`` yields: a key (or a folder prefix) and its modified time."""

    object_name: str
    last_modified: datetime | None = None
    is_dir: bool = False


class _FakeResponse:
    def __init__(self, data: bytes) -> None:
        self._buf = BytesIO(data)

    def read(self, *args: Any) -> bytes:
        return self._buf.read(*args)

    def close(self) -> None:
        pass

    def release_conn(self) -> None:
        pass


def _no_such_key(key: str) -> S3Error:
    return S3Error(
        cast(Any, None),  # no HTTP response behind a fake error
        "NoSuchKey",
        "The specified key does not exist.",
        key,
        "req",
        None,
    )


class FakeMinio(_AnyClient):
    """An in-memory stand-in for the ``minio.Minio`` methods the code uses.

    ``objects`` and ``modified`` are public so tests can seed them. Missing keys
    raise ``S3Error`` (code NoSuchKey) from ``get_object`` and ``stat_object``.
    """

    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}
        self.modified: dict[str, datetime] = {}
        self.buckets: set[str] = set()

    def bucket_exists(self, bucket: str) -> bool:
        return bucket in self.buckets

    def make_bucket(self, bucket: str, *args: Any, **kwargs: Any) -> None:
        self.buckets.add(bucket)

    def put_object(self, bucket: str, key: str, data: Any, length: int, **kwargs: Any) -> None:
        self.objects[key] = data.read(length)
        self.modified[key] = datetime.now(UTC)

    def get_object(self, bucket: str, key: str, *args: Any, **kwargs: Any) -> _FakeResponse:
        if key not in self.objects:
            raise _no_such_key(key)
        return _FakeResponse(self.objects[key])

    def stat_object(self, bucket: str, key: str, *args: Any, **kwargs: Any) -> FakeObject:
        if key not in self.objects:
            raise _no_such_key(key)
        return FakeObject(key, self.modified.get(key))

    def remove_object(self, bucket: str, key: str, *args: Any, **kwargs: Any) -> None:
        self.objects.pop(key, None)
        self.modified.pop(key, None)

    def list_objects(self, bucket: str, prefix: str = "", recursive: bool = False, **kwargs: Any) -> list[FakeObject]:
        keys = sorted(k for k in self.objects if k.startswith(prefix))
        if recursive:
            return [FakeObject(k, self.modified.get(k)) for k in keys]
        out: list[FakeObject] = []
        seen: set[str] = set()
        for k in keys:
            rest = k[len(prefix) :]
            if "/" in rest:
                folder = prefix + rest.split("/", 1)[0] + "/"
                if folder not in seen:
                    seen.add(folder)
                    out.append(FakeObject(folder, None, is_dir=True))
            else:
                out.append(FakeObject(k, self.modified.get(k)))
        return out
