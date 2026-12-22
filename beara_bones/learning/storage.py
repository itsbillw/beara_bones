"""Storage abstraction for learning documents: S3 object store (Garage) in production, local media in dev."""

import logging
from collections.abc import Iterable
from io import BytesIO
from pathlib import Path
from typing import BinaryIO

from django.conf import settings

logger = logging.getLogger(__name__)


def _object_store_available() -> bool:
    from football.object_store import is_configured

    return is_configured()


def learning_bucket() -> str:
    from football.object_store import learning_bucket as _learning_bucket

    return _learning_bucket()


def build_storage_key(
    user_id: int,
    directory_uuid: str,
    document_uuid: str,
    filename: str,
) -> str:
    safe_name = Path(filename).name
    return f"users/{user_id}/{directory_uuid}/{document_uuid}_{safe_name}"


def build_thumbnail_key(document_uuid: str) -> str:
    return f"thumbnails/{document_uuid}.png"


def _local_path(storage_key: str) -> Path:
    return Path(settings.MEDIA_ROOT) / "learning" / storage_key


def _put_bytes(storage_key: str, data: bytes) -> None:
    if _object_store_available():
        from football.object_store import ensure_bucket, get_s3_client

        client = get_s3_client()
        bucket = learning_bucket()
        ensure_bucket(client, bucket)
        client.put_object(bucket, storage_key, BytesIO(data), len(data))
        logger.debug("Saved learning file to object store: %s/%s", bucket, storage_key)
    else:
        path = _local_path(storage_key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        logger.debug("Saved learning file locally: %s", path)


def save_file(
    user_id: int,
    directory_uuid: str,
    document_uuid: str,
    filename: str,
    file_obj: BinaryIO,
) -> str:
    """Persist file bytes and return the storage key."""
    storage_key = build_storage_key(user_id, directory_uuid, document_uuid, filename)
    data = file_obj.read()
    _put_bytes(storage_key, data)
    return storage_key


def overwrite_file(storage_key: str, file_obj: BinaryIO) -> int:
    """Replace file bytes at an existing storage key. Returns byte count."""
    data = file_obj.read()
    _put_bytes(storage_key, data)
    return len(data)


def save_thumbnail(document_uuid: str, png_bytes: bytes) -> str:
    """Save a PNG thumbnail and return its storage key."""
    storage_key = build_thumbnail_key(document_uuid)
    _put_bytes(storage_key, png_bytes)
    return storage_key


def open_file(storage_key: str) -> bytes:
    """Load file bytes from the object store or local media."""
    if _object_store_available():
        from football.object_store import get_bytes_object, get_s3_client

        return get_bytes_object(get_s3_client(), learning_bucket(), storage_key)

    path = _local_path(storage_key)
    if not path.is_file():
        raise FileNotFoundError(storage_key)
    return path.read_bytes()


def undo_files(storage_keys: Iterable[str]) -> None:
    """Remove the files of an upload that failed. Never raises: the failure itself is what gets reported.

    Stops at the first file that can't be removed. With the store down each try takes seconds, and an
    import can hold hundreds of files. The log names the ones left behind.
    """
    left = [key for key in storage_keys if key]
    while left:
        try:
            _remove(left[0])
        except Exception:
            logger.exception("Could not undo an upload; files left without a document: %s", ", ".join(left))
            return
        left.pop(0)


def _remove(storage_key: str) -> None:
    """Remove a file; one that isn't there is no error."""
    if _object_store_available():
        from football.object_store import get_s3_client

        get_s3_client().remove_object(learning_bucket(), storage_key)
    else:
        _local_path(storage_key).unlink(missing_ok=True)


def delete_file(storage_key: str) -> None:
    """Remove file from the object store or local media."""
    if _object_store_available():
        from football.object_store import get_s3_client

        client = get_s3_client()
        bucket = learning_bucket()
        try:
            client.remove_object(bucket, storage_key)
        except Exception:
            logger.exception("Failed to delete object %s/%s", bucket, storage_key)
        return

    path = _local_path(storage_key)
    if path.is_file():
        path.unlink()
