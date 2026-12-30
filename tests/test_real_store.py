"""
Tests against a real S3 store: Garage, which production runs.

    make test-store          # needs Docker and rclone; starts a throwaway Garage (scripts/with_garage.sh)

Every other test uses FakeMinio, so the first half runs the same checks on both: if the fake stops
behaving like the store, they fail. (All but one thing: the fake keeps a single set of objects, whatever
the bucket.) The second half runs what matters most on the store alone: a whole
pipeline run, the site's questions about badges and the off-site backup. Without a store, only the
fake's half runs.
"""

import hashlib
import os
import subprocess
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from io import BytesIO
from pathlib import Path
from typing import Any

import pytest
from minio.error import InvalidResponseError, S3Error, ServerError
from urllib3.exceptions import ProtocolError

from football import object_store, raw_store
from football.crests import get_sized_crest
from football.object_store import StoreTrouble
from football.stages import Source
from tests.fakes import FakeMinio
from tests.test_restore_guide import REPO, _boxes_in, _first_block
from tests.test_stages import BUCKET, LEAGUE, SEASON, Chain, _four, _item

ENDPOINT = os.environ.get("TEST_STORE_ENDPOINT", "")
needs_store = pytest.mark.skipif(not ENDPOINT, reason="needs a real store: make test-store")


@pytest.fixture
def real_store(monkeypatch: pytest.MonkeyPatch) -> Any:
    """A client for the real store, made from the settings as production's is, with a new, empty bucket."""
    monkeypatch.delenv("S3_SECURE", raising=False)
    monkeypatch.setenv("S3_ENDPOINT", ENDPOINT)
    monkeypatch.setenv("S3_ACCESS_KEY", os.environ["TEST_STORE_ACCESS_KEY"])
    monkeypatch.setenv("S3_SECRET_KEY", os.environ["TEST_STORE_SECRET_KEY"])
    monkeypatch.setenv("S3_REGION", "garage")
    monkeypatch.setenv("S3_FOOTBALL_BUCKET", f"football-{uuid.uuid4().hex}")
    client = object_store.get_s3_client()
    object_store.ensure_bucket(client, object_store.football_bucket())
    return client


# --- The fake behaves like the store ---


@pytest.fixture(params=["fake", pytest.param("garage", marks=needs_store)])
def store(request: pytest.FixtureRequest) -> tuple[Any, str]:
    if request.param == "fake":
        return FakeMinio(), BUCKET
    return request.getfixturevalue("real_store"), object_store.football_bucket()


def _keys(client: Any, bucket: str, prefix: str, *, recursive: bool = True) -> list[tuple[str, bool]]:
    return [(o.object_name, o.is_dir) for o in client.list_objects(bucket, prefix=prefix, recursive=recursive)]


@pytest.mark.parametrize("key", ["league=39/page-001.json", "Résumé (final) 100% + notes.pdf", "a b/c&d?e#f.md"])
def test_what_is_written_comes_back(store, key):
    client, bucket = store
    data = bytes(range(256)) * 10
    object_store.put_bytes_object(client, bucket, key, data)
    assert object_store.get_bytes_object(client, bucket, key) == data
    assert object_store.object_exists(client, bucket, key)
    assert _keys(client, bucket, "") == [(key, False)]
    written = next(iter(client.list_objects(bucket, recursive=True))).last_modified
    assert abs(datetime.now(UTC) - written) < timedelta(minutes=1)


def test_an_empty_object_is_kept(store):
    client, bucket = store
    object_store.put_bytes_object(client, bucket, "empty", b"")
    assert object_store.get_bytes_object(client, bucket, "empty") == b""


def test_a_missing_key_is_not_found(store):
    client, bucket = store
    for call in (client.stat_object, client.get_object):
        with pytest.raises(S3Error) as caught:
            call(bucket, "missing")
        assert caught.value.code == "NoSuchKey"
    assert not object_store.object_exists(client, bucket, "missing")
    client.remove_object(bucket, "missing")  # quietly


def test_a_raw_object_is_never_overwritten(store):
    client, bucket = store
    raw_store.write_once(client, bucket, "k", b"first")
    with pytest.raises(FileExistsError):
        raw_store.write_once(client, bucket, "k", b"second")
    assert object_store.get_bytes_object(client, bucket, "k") == b"first"


def test_listing_by_prefix_and_by_folder(store):
    client, bucket = store
    for key in ("league=39/b", "league=3/a", "league=39/a/deep", "top"):
        object_store.put_bytes_object(client, bucket, key, b"x")
    assert _keys(client, bucket, "league=3/") == [("league=3/a", False)]
    assert _keys(client, bucket, "league=39/") == [("league=39/a/deep", False), ("league=39/b", False)]
    folders = _keys(client, bucket, "league=39/", recursive=False)
    assert sorted(folders) == [("league=39/a/", True), ("league=39/b", False)]


def test_a_listing_longer_than_one_page_is_complete(store):
    """S3 answers with at most 1,000 keys at a time."""
    client, bucket = store
    expected = [f"many/{n:04d}" for n in range(1005)]
    client.put_object(bucket, expected[0], BytesIO(b"x"), 1)
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda key: client.put_object(bucket, key, BytesIO(b"x"), 1), expected[1:]))
    assert [key for key, _ in _keys(client, bucket, "many/")] == expected


# --- The store alone ---


@needs_store
def test_a_store_that_refuses_us_is_not_an_empty_one(real_store, monkeypatch):
    """A wrong secret or region must be an error, never look like a key that isn't there yet."""
    bucket = object_store.football_bucket()
    object_store.put_bytes_object(real_store, bucket, "k", b"x")
    for setting, wrong in (("S3_SECRET_KEY", "0" * 64), ("S3_REGION", "us-east-1")):
        with monkeypatch.context() as patch:
            patch.setenv(setting, wrong)
            refused = object_store.get_s3_client()
        for key in ("k", "missing"):
            with pytest.raises(S3Error):
                raw_store._key_exists(refused, bucket, key)


@needs_store
def test_pipeline_end_to_end(real_store, monkeypatch, tmp_path):
    """Pull, gates and a rebuild with nothing faked but the API and the crest downloads."""
    bucket = object_store.football_bucket()
    chain = Chain(monkeypatch, tmp_path, client=real_store, bucket=bucket)
    good = chain.run()
    bad = chain.run(items=[*_four(), _item(2, "FT", 5, 5, (1, 1))])
    assert good.passed and not bad.passed
    pulls = raw_store.list_pulls(real_store, bucket, LEAGUE, SEASON)
    assert [(pull.pull_id, pull.state) for pull in pulls] == [(good.pull_id, "passed"), (bad.pull_id, "failed")]

    chain.db.unlink()
    rebuilt = chain.run(source=Source.RAW)
    assert rebuilt.loaded and rebuilt.pull_id == good.pull_id
    assert chain.query("SELECT count(*) FROM main.fixtures_current") == [(4,)]

    raw_store.delete_pull(real_store, bucket, bad.pull_id)
    assert [pull.pull_id for pull in raw_store.list_pulls(real_store, bucket)] == [good.pull_id]


def _open_as_a_badge(key: str) -> bytes:
    from home.file_store import badge_store

    with badge_store() as client:
        return object_store.get_bytes_object(client, object_store.football_bucket(), key)


@needs_store
def test_a_question_that_the_store_refuses_pauses_it_for_nobody(real_store):
    """Garage gives no reason when an address is too long, only a status. The client raises other errors then."""
    from home.file_store import badge_store

    bucket, refused = object_store.football_bucket(), "a" * 70_000
    object_store.put_bytes_object(real_store, bucket, "another-badge", b"one")
    for ask, error in (  # all that a badge asks: is there a small copy, the picture itself, and keep this small copy
        (lambda client: client.stat_object(bucket, refused), ServerError),
        (lambda client: client.get_object(bucket, refused), InvalidResponseError),
        (lambda client: object_store.put_bytes_object(client, bucket, refused, b"x"), InvalidResponseError),
    ):
        with pytest.raises(StoreTrouble) as caught, badge_store() as client:
            ask(client)
        assert caught.value.untold
        assert isinstance(caught.value.__cause__, error)
        assert _open_as_a_badge("another-badge") == b"one"


@needs_store
def test_a_missing_bucket_is_not_a_missing_badge(real_store, monkeypatch):
    from home.file_store import badge_store

    monkeypatch.setenv("S3_FOOTBALL_BUCKET", "not-there")
    with pytest.raises(StoreTrouble, match="NoSuchBucket") as caught, badge_store() as client:
        get_sized_crest(client, object_store.football_bucket(), 1, 64)
    assert caught.value.untold


def _damage(piece: bytes, tmp_path: Path) -> None:
    """Empty the file on Garage's disk that holds this piece of an object. Its name comes from what is in it."""
    container, name = os.environ["TEST_STORE_CONTAINER"], hashlib.blake2b(piece).hexdigest()[:64]
    on_disk = subprocess.run(["docker", "diff", container], check=True, capture_output=True, text=True).stdout.split()
    (path,) = [word for word in on_disk if word.endswith(name)]
    empty = tmp_path / "empty"
    empty.touch()
    subprocess.run(["docker", "cp", str(empty), f"{container}:{path}"], check=True, capture_output=True)


@needs_store
@pytest.mark.parametrize("lost", [0, 2])
def test_a_file_that_the_store_has_lost_part_of_pauses_it_for_nobody(real_store, tmp_path, lost):
    """Garage answers that all is well and breaks off, also when nothing is left of the file's first piece."""
    bucket, file, piece = object_store.football_bucket(), os.urandom(3_000_000), 1024 * 1024
    object_store.put_bytes_object(real_store, bucket, "damaged", file)
    object_store.put_bytes_object(real_store, bucket, "sound", b"one")
    assert _open_as_a_badge("damaged") == file
    _damage(file[lost * piece : (lost + 1) * piece], tmp_path)
    with pytest.raises(StoreTrouble) as caught:
        _open_as_a_badge("damaged")
    assert caught.value.untold
    assert isinstance(caught.value.__cause__, ProtocolError)
    assert _open_as_a_badge("sound") == b"one"


@needs_store
def test_the_offsite_backup_copies_the_football_bucket(real_store, tmp_path):
    from home.offsite import copy_offsite

    bucket = object_store.football_bucket()
    name, page = "raw/Résumé (final) 100%.json", "raw/league=39/page-001.json"
    big = os.urandom(6 * 1024 * 1024)  # stored in parts, so it has no plain checksum to compare
    object_store.put_bytes_object(real_store, bucket, name, b"one")
    object_store.put_bytes_object(real_store, bucket, "raw/untouched.bin", big)
    object_store.put_bytes_object(real_store, bucket, page, b"{}")
    backups, remote = tmp_path / "backups", tmp_path / "remote"
    backups.mkdir()
    (backups / "beara-20261222T033000Z.sql.gz").write_bytes(b"dump")

    copy_offsite(str(remote), backups)
    assert (remote / bucket / name).read_bytes() == b"one"
    assert (remote / bucket / "raw/untouched.bin").read_bytes() == big
    assert (remote / bucket / page).read_bytes() == b"{}"
    assert [p.name for p in (remote / "db").iterdir()] == ["beara-20261222T033000Z.sql.gz"]

    # A file replaced in the store, even by one of the same length, keeps its old copy. An untouched one
    # isn't copied again. One deleted there stays in the backup.
    object_store.put_bytes_object(real_store, bucket, name, b"two")
    real_store.remove_object(bucket, page)
    copy_offsite(str(remote), backups)
    assert (remote / bucket / name).read_bytes() == b"two"
    assert [p.read_bytes() for p in (remote / "replaced").rglob("*") if p.is_file()] == [b"one"]
    assert (remote / bucket / page).exists()


@needs_store
@pytest.mark.parametrize("cloud", ["a folder", "a bucket"])
def test_the_restore_guide_brings_the_football_files_back(real_store, monkeypatch, tmp_path, cloud):
    """The guide's own box, from an encrypted off-site copy into the new store ("Restoring from off-site").

    The copy is in a folder, as with SFTP, or in a bucket, as with most storage companies. A folder that isn't
    there is "not found" in the first, and only empty in the second.
    """
    from home import offsite

    guide = (REPO / "docs/deployment.md").read_text()
    boxes = _boxes_in(guide.split("\n### Restoring from off-site\n")[1].split("\n## ")[0])
    (box,) = [box for box in boxes if "NOT COPIED" in box]
    (chosen,) = [box for box in boxes if box.startswith('R="offsite')]
    sites = [line for line in _first_block().splitlines() if line.startswith("site()")]
    assert len(sites) == 1, f"the first block of the guide has {len(sites)} lines that begin with site(), not one"
    site = sites[0].replace("settings.prod", "settings.test")
    bucket, secret = object_store.football_bucket(), os.environ["S3_SECRET_KEY"]
    settings = tmp_path / "rclone.conf"
    monkeypatch.setenv("RCLONE_CONFIG", str(settings))  # HOME isn't enough where XDG_CONFIG_HOME is set
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("UV_NO_SYNC", "1")

    def rclone(*command: str) -> None:
        subprocess.run(["rclone", *command], check=True, capture_output=True)

    def answer(*lines: str) -> list[str]:
        text = "\n".join(["DB=unused", site, chosen, *lines, box])
        shown = subprocess.run(["bash", "-c", text], cwd=REPO, capture_output=True, text=True, check=False)
        assert secret not in shown.stdout + shown.stderr
        return shown.stdout.splitlines()

    place = str(tmp_path / "cloud")
    if cloud == "a bucket":
        for name, value in offsite.store_env().items():
            monkeypatch.setenv(name.replace("BEARASTORE", "CLOUD"), value)
        place = f"cloud:offsite-{uuid.uuid4().hex}/of-the-site"
    rclone("config", "create", "offsite", "crypt", f"remote={place}", "password=made-up", "--obscure")
    before = settings.read_text()
    nothing_there = [f"{bucket}/", "NOT COPIED"]  # the new store answers, and there is no old copy
    rclone("mkdir", "offsite:")
    assert answer() == nothing_there
    rclone("mkdir", f"offsite:beara/{bucket}/raw")
    assert answer() == nothing_there  # empty folders are no copy either

    drive = tmp_path / "my copies"
    files = {
        "raw/Résumé (final) 100%.json": b"one",
        "raw/league=39/page-001.json": b"{}",
        "crests/big": os.urandom(6 << 20),
    }
    for name, data in files.items():
        (drive / bucket / name).parent.mkdir(parents=True, exist_ok=True)
        (drive / bucket / name).write_bytes(data)
    rclone("copy", str(drive / bucket), f"offsite:beara/{bucket}")
    assert answer("R=offsite:another") == nothing_there
    assert list(real_store.list_objects(bucket)) == []
    for old in ("offsite:beara", "offsite:beara/", drive):  # and plain files on a drive
        first, one_of_them, last = answer(f'R="{old}"')
        assert (first, last) == (f"{bucket}/", "COPIED") and one_of_them in files
        assert {key: object_store.get_bytes_object(real_store, bucket, key) for key in files} == files
        real_store.remove_object(bucket, "crests/big")  # as if it had broken off: the same box brings the rest
    assert settings.read_text() == before  # no key is left behind

    assert answer("export S3_FOOTBALL_BUCKET=not-made-yet") == ["NOT COPIED"]
    assert answer("export S3_ACCESS_KEY=GK000000000000000000000000") == ["NOT COPIED"]
    assert answer("export S3_ENDPOINT=") == ["NOT COPIED"]  # not in .env yet
    assert not real_store.bucket_exists("not-made-yet")
