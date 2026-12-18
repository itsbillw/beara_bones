"""
Unit tests for the football package (ingest, transform, processed, build logic).

Run from repo root: uv run pytest tests/test_football.py -v
"""

import io
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

import duckdb
import pytest
from PIL import Image

from football.crests import (
    CREST_KEY_TEMPLATE,
    SIZED_CREST_KEY_TEMPLATE,
    get_sized_crest,
    resize_crest,
    sync_crests_from_response,
)
from football.fixtures_table import COLUMNS, to_parquet_bytes
from football.ingest import fetch_fixtures, get_client
from football.ingest_adapters import upload_raw
from football.object_store import ensure_bucket
from football.processed import (
    load_processed_parquet,
    upload_processed_parquet,
)
from football.transform import clean, flatten_fixtures, run_transform


def _png(width: int, height: int) -> bytes:
    """A transparent PNG with an opaque red square in the middle."""
    image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    image.paste((200, 30, 30, 255), (width // 4, height // 4, width * 3 // 4, height * 3 // 4))
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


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
        client.stat_object.side_effect = Exception("NoSuchKey")
        client.get_object.return_value.read.return_value = _png(150, 150)
        sized = get_sized_crest(client, "football", 42, 64)
        client.get_object.assert_called_once_with("football", CREST_KEY_TEMPLATE.format(team_id=42))
        bucket, key, _data, length = client.put_object.call_args.args
        assert (bucket, key, length) == ("football", "crests/team_42_64.webp", len(sized))
        with Image.open(io.BytesIO(sized)) as image:
            assert image.size == (64, 64)

    def test_get_sized_crest_still_serves_when_store_fails(self) -> None:
        client = MagicMock()
        client.stat_object.side_effect = Exception("NoSuchKey")
        client.get_object.return_value.read.return_value = _png(150, 150)
        client.put_object.side_effect = Exception("read-only")
        assert get_sized_crest(client, "football", 42, 64).startswith(b"RIFF")


class TestCrests:
    """sync_crests_from_response and key template."""

    def test_crest_key_template(self) -> None:
        assert CREST_KEY_TEMPLATE.format(team_id=42) == "crests/team_42.png"

    def test_sync_crests_empty_response(self) -> None:
        sync_crests_from_response({})
        sync_crests_from_response({"response": []})

    @patch("football.crests.get_client")
    def test_sync_crests_skips_when_object_exists(
        self,
        mock_get_client: MagicMock,
    ) -> None:
        mock_client = MagicMock()
        mock_client.stat_object.return_value = None  # exists
        mock_get_client.return_value = mock_client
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
        mock_resp = MagicMock()
        mock_resp.content = b"fake-png"
        mock_resp.raise_for_status = MagicMock()
        mock_get.return_value = mock_resp
        _ensure_crest(mock_client, "bucket", 10, "https://example.com/logo.png")
        mock_get.assert_called_once_with("https://example.com/logo.png", timeout=10)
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
        _ensure_crest(mock_client, "bucket", 10, "https://example.com/logo.png")
        mock_client.put_object.assert_not_called()


class TestFlattenFixtures:
    """flatten_fixtures turns API response into fixture rows."""

    def test_empty_response(self) -> None:
        assert flatten_fixtures({}) == []

    def test_response_without_response_key(self) -> None:
        assert flatten_fixtures({"get": "fixtures"}) == []

    def test_single_fixture(self) -> None:
        raw = {
            "response": [
                {
                    "fixture": {
                        "id": 1,
                        "date": "2025-01-15T15:00:00+00:00",
                        "timestamp": 1736953200,
                    },
                    "league": {"id": 39, "name": "Premier League", "season": 2025},
                    "teams": {
                        "home": {"id": 1, "name": "TeamA"},
                        "away": {"id": 2, "name": "TeamB"},
                    },
                    "goals": {"home": 2, "away": 1},
                },
            ],
        }
        rows = flatten_fixtures(raw)
        assert len(rows) == 1
        assert rows[0]["fixture_id"] == 1
        assert rows[0]["home_team_name"] == "TeamA"
        assert rows[0]["away_team_name"] == "TeamB"
        assert rows[0]["goals_home"] == 2
        assert rows[0]["goals_away"] == 1

    def test_missing_optional_fields(self) -> None:
        raw = {
            "response": [
                {"fixture": {"id": 2}, "league": {}, "teams": {}, "goals": {}},
            ],
        }
        rows = flatten_fixtures(raw)
        assert len(rows) == 1
        assert rows[0]["fixture_id"] == 2
        assert rows[0]["home_team_name"] is None
        assert rows[0]["date"] is None
        assert rows[0]["goals_home"] is None


class TestClean:
    """clean() drops duplicates and null fixture_id."""

    def test_no_rows(self) -> None:
        assert clean([]) == []

    def test_drops_null_fixture_id(self) -> None:
        out = clean([{"fixture_id": 1}, {"fixture_id": None}, {"fixture_id": 2}])
        assert [row["fixture_id"] for row in out] == [1, 2]

    def test_drops_duplicates(self) -> None:
        out = clean([{"fixture_id": 1}, {"fixture_id": 1}, {"fixture_id": 2}])
        assert [row["fixture_id"] for row in out] == [1, 2]


class TestIngest:
    """ingest: ensure_bucket, upload_raw, fetch_fixtures with mocks."""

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

    def test_upload_raw(self) -> None:
        mock_client = MagicMock()
        data: dict[str, list[object]] = {"response": []}
        key = upload_raw(mock_client, "bucket", data, league=39, season=2025)
        assert key == "raw/league_39_season_2025.json"
        mock_client.put_object.assert_called_once()

    @patch("football.ingest_adapters.requests.get")
    def test_fetch_fixtures(self, mock_get: MagicMock) -> None:
        mock_resp = MagicMock()
        mock_resp.json.return_value = {"response": [{"fixture": {"id": 1}}]}
        mock_resp.raise_for_status = MagicMock()
        mock_get.return_value = mock_resp
        with patch.dict(
            "os.environ",
            {"RAPIDAPI_KEY": "test-key"},  # pragma: allowlist secret
            clear=False,
        ):
            result = fetch_fixtures(league=39, season=2025)
        assert "response" in result
        assert len(result["response"]) == 1

    @patch("football.ingest_adapters.get_s3_client")
    @patch("football.ingest_adapters.RapidAPIIngest.fetch_fixtures")
    def test_run_ingest_calls_fetch_upload_and_crests(
        self,
        mock_fetch: MagicMock,
        mock_get_client: MagicMock,
    ) -> None:
        mock_fetch.return_value = {"response": []}
        mock_client = MagicMock()
        mock_client.bucket_exists.return_value = True
        mock_get_client.return_value = mock_client
        with patch.dict(
            "os.environ",
            {"S3_FOOTBALL_BUCKET": "football-test", "FOOTBALL_INGEST_SOURCE": "rapidapi"},
            clear=False,
        ):
            from football.ingest import run_ingest

            key = run_ingest(league=39, season=2025, bucket="football-test")
        assert key == "raw/league_39_season_2025.json"
        mock_fetch.assert_called_once_with(league=39, season=2025)
        mock_client.put_object.assert_called_once()

    @patch("football.ingest_adapters.get_s3_client")
    def test_manual_ingest_reads_from_object_store(self, mock_get_client: MagicMock) -> None:
        from football.ingest_adapters import ManualUploadIngest

        payload = b'{"response": [{"fixture": {"id": 99}}]}'
        mock_resp = MagicMock()
        mock_resp.read.return_value = payload
        mock_resp.close = MagicMock()
        mock_resp.release_conn = MagicMock()
        mock_client = MagicMock()
        mock_client.get_object.return_value = mock_resp
        mock_get_client.return_value = mock_client
        adapter = ManualUploadIngest(client=mock_client, bucket="football")
        data = adapter.fetch_fixtures(39, 2025)
        assert data["response"][0]["fixture"]["id"] == 99

    @patch("football.ingest_adapters.get_s3_client")
    def test_get_ingest_adapter_resolves_sources(self, mock_get_client: MagicMock) -> None:
        from football.ingest_adapters import (
            ManualUploadIngest,
            RapidAPIIngest,
            get_ingest_adapter,
        )

        mock_get_client.return_value = MagicMock()

        with patch.dict(
            "os.environ",
            {"FOOTBALL_INGEST_SOURCE": "rapidapi"},
            clear=False,
        ):
            assert isinstance(get_ingest_adapter(), RapidAPIIngest)
        with patch.dict(
            "os.environ",
            {"FOOTBALL_INGEST_SOURCE": "storage"},
            clear=False,
        ):
            assert isinstance(get_ingest_adapter(), ManualUploadIngest)
        with patch.dict(
            "os.environ",
            {"FOOTBALL_INGEST_SOURCE": "minio"},  # deprecated alias
            clear=False,
        ):
            assert isinstance(get_ingest_adapter(), ManualUploadIngest)
        with patch.dict("os.environ", {"FOOTBALL_INGEST_SOURCE": "auto", "RAPIDAPI_KEY": ""}, clear=False):
            assert isinstance(get_ingest_adapter(), ManualUploadIngest)

    def test_get_ingest_adapter_unknown_raises(self) -> None:
        from football.ingest_adapters import get_ingest_adapter

        with patch.dict("os.environ", {"FOOTBALL_INGEST_SOURCE": "bogus"}, clear=False):
            with pytest.raises(ValueError, match="Unknown FOOTBALL_INGEST_SOURCE"):
                get_ingest_adapter()

    @patch("football.ingest_adapters.requests.get")
    def test_rapidapi_ingest_paginates(self, mock_get: MagicMock) -> None:
        from football.ingest_adapters import RapidAPIIngest

        page1 = MagicMock()
        page1.json.return_value = {
            "paging": {"total": 2},
            "response": [{"fixture": {"id": 1}}],
        }
        page1.raise_for_status = MagicMock()
        page2 = MagicMock()
        page2.json.return_value = {"response": [{"fixture": {"id": 2}}]}
        page2.raise_for_status = MagicMock()
        mock_get.side_effect = [page1, page2]
        with patch.dict(
            "os.environ",
            {"RAPIDAPI_KEY": "test-key"},  # pragma: allowlist secret
            clear=False,
        ):
            data = RapidAPIIngest().fetch_fixtures(39, 2025)
        assert len(data["response"]) == 2
        assert mock_get.call_count == 2

    def test_upload_raw_puts_correct_key(self) -> None:
        mock_client = MagicMock()
        key = upload_raw(
            mock_client,
            "b",
            {"response": [{"id": 1}]},
            league=40,
            season=2024,
        )
        assert key == "raw/league_40_season_2024.json"
        mock_client.put_object.assert_called_once()
        call_kw = mock_client.put_object.call_args[1]
        assert call_kw["length"] > 0

    @patch.dict(
        "os.environ",
        {
            "S3_ENDPOINT": "localhost",
            "S3_ACCESS_KEY": "k",
            "S3_SECRET_KEY": "s",
        },
    )
    def test_get_client_returns_s3_client(self) -> None:
        client = get_client()
        assert client is not None


class TestRunTransform:
    """run_transform loads raw JSON, flattens, cleans. Uses a mocked object store."""

    @patch("football.transform.load_raw_json")
    def test_run_transform_returns_rows(
        self,
        mock_load: MagicMock,
        tmp_path: Path,
    ) -> None:
        raw = {
            "response": [
                {
                    "fixture": {"id": 10, "date": "2025-01-15T15:00:00+00:00"},
                    "league": {"id": 39},
                    "teams": {"home": {"name": "A"}, "away": {"name": "B"}},
                    "goals": {"home": 1, "away": 0},
                },
            ],
        }
        mock_load.return_value = raw
        rows = run_transform(
            league=39,
            season=2025,
            output_dir=tmp_path,
            write_files=True,
        )
        assert len(rows) == 1
        assert rows[0]["fixture_id"] == 10
        assert rows[0]["date"] == datetime(2025, 1, 15, 15, 0, tzinfo=UTC)
        # The CSV loads into DuckDB (for Soda/dbt) with the same values and types.
        csv = duckdb.sql(f"SELECT fixture_id, date, goals_home FROM read_csv_auto('{tmp_path / 'fixtures.csv'}')")
        assert csv.types[1] == "TIMESTAMP WITH TIME ZONE"
        assert csv.fetchall()[0][0] == 10
        parquet = duckdb.sql(f"SELECT count(*) FROM read_parquet('{tmp_path / 'fixtures.parquet'}')")
        assert parquet.fetchall() == [(1,)]


def _mock_client_returning(data: bytes) -> MagicMock:
    mock_resp = MagicMock()
    mock_resp.read.return_value = data
    mock_client = MagicMock()
    mock_client.get_object.return_value = mock_resp
    return mock_client


def _parquet_schema(data: bytes, tmp_path: Path) -> dict[str, str]:
    path = tmp_path / "check.parquet"
    path.write_bytes(data)
    rows = duckdb.sql(f"DESCRIBE SELECT * FROM read_parquet('{path}')").fetchall()
    return {name: sql_type for name, sql_type, *_ in rows}


SAMPLE_RAW = {
    "response": [
        {
            "fixture": {
                "id": 1,
                "date": "2025-01-15T15:00:00+00:00",
                "timestamp": 1736953200,
                "venue": {"id": 550, "name": "Anfield"},
                "status": {"short": "FT", "long": "Match Finished"},
            },
            "league": {"id": 39, "name": "Premier League", "season": 2025, "round": "Regular Season - 1"},
            "teams": {"home": {"id": 40, "name": "Liverpool"}, "away": {"id": 35, "name": "Bournemouth"}},
            "goals": {"home": 4, "away": 2},
        },
        {
            "fixture": {
                "id": 2,
                "date": "2025-05-24T16:00:00+01:00",
                "timestamp": 1748098800,
                "venue": {"id": 551, "name": "Elsewhere"},
                "status": {"short": "NS", "long": "Not Started"},
            },
            "league": {"id": 39, "name": "Premier League", "season": 2025, "round": "Regular Season - 38"},
            "teams": {"home": {"id": 35, "name": "Bournemouth"}, "away": {"id": 40, "name": "Liverpool"}},
            "goals": {"home": None, "away": None},
        },
    ],
}


class TestProcessed:
    """upload_processed_parquet and load_processed_parquet with a mocked object store."""

    @patch("football.processed.get_s3_client")
    def test_upload_processed_parquet(self, mock_get_client: MagicMock, tmp_path: Path) -> None:
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client
        rows = clean(flatten_fixtures(SAMPLE_RAW))
        key = upload_processed_parquet(rows, league=39, season=2025, bucket="test-bucket")
        assert key == "processed/league_39_season_2025.parquet"
        mock_client.put_object.assert_called_once()
        bucket, put_key, stream, length = mock_client.put_object.call_args.args
        assert (bucket, put_key) == ("test-bucket", key)
        data = stream.read()
        assert len(data) == length
        # Same column types pandas wrote: ints with a null are DOUBLE, date is a UTC timestamp.
        assert _parquet_schema(data, tmp_path) == {
            "fixture_id": "BIGINT",
            "date": "TIMESTAMP WITH TIME ZONE",
            "timestamp": "BIGINT",
            "venue_id": "BIGINT",
            "venue_name": "VARCHAR",
            "status_short": "VARCHAR",
            "status_long": "VARCHAR",
            "league_id": "BIGINT",
            "league_name": "VARCHAR",
            "league_season": "BIGINT",
            "league_round": "VARCHAR",
            "home_team_id": "BIGINT",
            "home_team_name": "VARCHAR",
            "away_team_id": "BIGINT",
            "away_team_name": "VARCHAR",
            "goals_home": "DOUBLE",
            "goals_away": "DOUBLE",
        }

    @patch("football.processed.get_s3_client")
    def test_load_processed_parquet_not_found(
        self,
        mock_get_client: MagicMock,
    ) -> None:
        mock_client = MagicMock()
        mock_client.get_object.side_effect = Exception("Not found")
        mock_get_client.return_value = mock_client
        result = load_processed_parquet(39, 2025, bucket="test-bucket")
        assert result is None

    @patch("football.processed.get_s3_client")
    def test_round_trip(self, mock_get_client: MagicMock) -> None:
        rows = clean(flatten_fixtures(SAMPLE_RAW))
        mock_get_client.return_value = _mock_client_returning(to_parquet_bytes(rows))
        result = load_processed_parquet(39, 2025, bucket="test-bucket")
        assert result == rows
        assert result[1]["date"] == datetime(2025, 5, 24, 15, 0, tzinfo=UTC)
        assert result[1]["goals_home"] is None

    @patch("football.processed.get_s3_client")
    def test_load_older_file_with_double_ids_and_missing_columns(
        self,
        mock_get_client: MagicMock,
        tmp_path: Path,
    ) -> None:
        path = tmp_path / "old.parquet"
        duckdb.sql(
            "COPY (SELECT 1.0::DOUBLE AS fixture_id, 'TeamA' AS home_team_name, NULL::DOUBLE AS goals_home) "
            f"TO '{path}' (FORMAT parquet)",
        )
        mock_get_client.return_value = _mock_client_returning(path.read_bytes())
        result = load_processed_parquet(39, 2025, bucket="test-bucket")
        assert result is not None
        assert len(result) == 1
        assert result[0]["fixture_id"] == 1
        assert isinstance(result[0]["fixture_id"], int)
        assert result[0]["home_team_name"] == "TeamA"
        assert result[0]["goals_home"] is None
        assert result[0]["venue_name"] is None
        assert list(result[0]) == list(COLUMNS)


class TestPipeline:
    """football.pipeline: run_pipeline, load_csv_to_duckdb, _run."""

    @patch("football.ingest.run_ingest")
    def test_run_pipeline_returns_1_while_another_run_holds_the_lock(
        self,
        mock_ingest: MagicMock,
        tmp_path: Path,
    ) -> None:
        from football import pipeline as pl
        from football.locking import PipelineLock

        lock = tmp_path / "lock"
        with patch.object(pl, "LOCK_FILE", lock), patch.object(pl, "DATA_DIR", tmp_path), PipelineLock(lock):
            rc = pl.run_pipeline(league=39, season=2025)
        assert rc == 1
        mock_ingest.assert_not_called()

    @patch("football.transform.run_transform", return_value=[])
    @patch("football.ingest.run_ingest")
    def test_run_pipeline_runs_despite_a_lock_file_left_by_a_dead_run(
        self,
        mock_ingest: MagicMock,
        mock_transform: MagicMock,
        tmp_path: Path,
    ) -> None:
        from football import pipeline as pl

        lock = tmp_path / "lock"
        lock.write_text("{}")
        with patch.object(pl, "LOCK_FILE", lock), patch.object(pl, "DATA_DIR", tmp_path):
            with patch.object(pl, "_run", return_value=0), patch.object(pl, "REPO_ROOT", tmp_path):
                rc = pl.run_pipeline(league=39, season=2025)
        assert rc == 0
        mock_ingest.assert_called_once()

    @patch("football.pipeline._run")
    @patch("football.pipeline._load_to_mariadb_and_storage")
    @patch("football.build_views.run")
    @patch("football.pipeline.load_csv_to_duckdb")
    @patch("football.transform.run_transform")
    @patch("football.ingest.run_ingest")
    def test_run_pipeline_calls_soda_when_contract_files_exist(
        self,
        mock_ingest: MagicMock,
        mock_transform: MagicMock,
        mock_load_csv: MagicMock,
        mock_build: MagicMock,
        mock_load_mariadb: MagicMock,
        mock_run: MagicMock,
        tmp_path: Path,
    ) -> None:
        from football import pipeline as pl

        (tmp_path / "football" / "soda").mkdir(parents=True)
        (tmp_path / "football" / "soda" / "ds_config.yml").write_text("x")
        (tmp_path / "football" / "soda" / "contracts").mkdir(parents=True)
        (tmp_path / "football" / "soda" / "contracts" / "fixtures.yaml").write_text("y")
        mock_transform.return_value = [{"fixture_id": 1}]
        mock_run.return_value = 0
        with patch.object(pl, "LOCK_FILE", tmp_path / "lock"):
            with patch.object(pl, "DATA_DIR", tmp_path):
                with patch.object(pl, "REPO_ROOT", tmp_path):
                    rc = pl.run_pipeline(league=39, season=2025, skip_ingest=True)
        assert rc == 0
        assert mock_run.called
        call_args = [c[0][0] for c in mock_run.call_args_list if c[0]]
        assert any("soda" in str(a) for a in call_args)

    @patch("football.pipeline._load_to_mariadb_and_storage")
    @patch("football.build_views.run")
    @patch("football.pipeline.load_csv_to_duckdb")
    @patch("football.transform.run_transform")
    @patch("football.ingest.run_ingest")
    def test_run_pipeline_skip_ingest_calls_transform_and_load(
        self,
        mock_ingest: MagicMock,
        mock_transform: MagicMock,
        mock_load_csv: MagicMock,
        mock_build: MagicMock,
        mock_load_mariadb: MagicMock,
        tmp_path: Path,
    ) -> None:
        from football import pipeline as pl

        mock_transform.return_value = [{"fixture_id": 1}]
        with patch.object(pl, "LOCK_FILE", tmp_path / "lock"):
            with patch.object(pl, "DATA_DIR", tmp_path):
                with patch.object(pl, "_run", return_value=0):
                    with patch.object(pl, "REPO_ROOT", tmp_path):
                        rc = pl.run_pipeline(
                            league=39,
                            season=2025,
                            skip_ingest=True,
                        )
        assert rc == 0
        mock_ingest.assert_not_called()
        mock_transform.assert_called_once()
        mock_load_csv.assert_called_once()
        mock_build.assert_called_once()
        mock_load_mariadb.assert_called_once()

    def test_load_csv_to_duckdb_no_csv(self, tmp_path: Path) -> None:
        from football.pipeline import load_csv_to_duckdb

        with patch("football.pipeline.DATA_DIR", tmp_path):
            load_csv_to_duckdb()
        assert not (tmp_path / "football.duckdb").exists()

    def test_load_csv_to_duckdb_with_csv(self, tmp_path: Path) -> None:
        import duckdb

        from football.pipeline import load_csv_to_duckdb

        csv_path = tmp_path / "fixtures.csv"
        csv_path.write_text("fixture_id,date\n1,2025-01-15\n")
        with patch("football.pipeline.DATA_DIR", tmp_path):
            load_csv_to_duckdb()
        db_path = tmp_path / "football.duckdb"
        assert db_path.exists()
        con = duckdb.connect(str(db_path))
        out = con.execute("SELECT COUNT(*) FROM fixtures").fetchone()
        assert out[0] == 1
        con.close()

    def test_run_returns_exit_code(self) -> None:
        from football.pipeline import _run

        rc = _run(["true"])
        assert rc == 0

    @patch("football.pipeline._load_to_mariadb_and_storage")
    @patch("football.build_views.run")
    @patch("football.pipeline.load_csv_to_duckdb")
    @patch("football.transform.run_transform")
    @patch("football.ingest.run_ingest")
    def test_run_pipeline_skips_load_when_no_rows(
        self,
        mock_ingest: MagicMock,
        mock_transform: MagicMock,
        mock_load_csv: MagicMock,
        mock_build: MagicMock,
        mock_load_mariadb: MagicMock,
        tmp_path: Path,
    ) -> None:
        from football import pipeline as pl

        mock_transform.return_value = []
        with patch.object(pl, "LOCK_FILE", tmp_path / "lock"):
            with patch.object(pl, "DATA_DIR", tmp_path):
                with patch.object(pl, "_run", return_value=0):
                    with patch.object(pl, "REPO_ROOT", tmp_path):
                        rc = pl.run_pipeline(league=39, season=2025, skip_ingest=True)
        assert rc == 0
        mock_load_mariadb.assert_not_called()


class TestBuildViews:
    """build_views creates DuckDB views. Uses temp fixtures table."""

    def test_build_views_warns_when_db_missing(self, tmp_path: Path) -> None:
        with patch("football.build_views.DB_PATH", tmp_path / "nonexistent.duckdb"):
            from football.build_views import run

            run()
        assert not (tmp_path / "nonexistent.duckdb").exists()

    def test_build_views_creates_views(self, tmp_path: Path) -> None:
        import duckdb

        db_path = tmp_path / "football.duckdb"
        con = duckdb.connect(str(db_path))
        con.execute(
            """
            CREATE TABLE fixtures (
                fixture_id BIGINT, date DATE, timestamp BIGINT, venue_id INT,
                venue_name VARCHAR, status_short VARCHAR, status_long VARCHAR,
                league_id INT, league_name VARCHAR, league_season INT, league_round VARCHAR,
                home_team_id INT, home_team_name VARCHAR, away_team_id INT, away_team_name VARCHAR,
                goals_home INT, goals_away INT
            )
            """,
        )
        con.execute(
            "INSERT INTO fixtures VALUES (1, '2025-01-15', 0, 1, '', 'FT', '', 39, '', 2025, '', 1, 'A', 2, 'B', 1, 0)",
        )
        con.close()
        with patch("football.build_views.DB_PATH", db_path):
            from football.build_views import run

            run()
        con = duckdb.connect(str(db_path))
        out = con.execute("SELECT COUNT(*) FROM main.fct_fixtures").fetchone()
        assert out[0] == 1
        con.close()


def _quality_row(fixture_id: float = 1, **overrides: object) -> dict[str, object]:
    row: dict[str, object] = dict.fromkeys(COLUMNS)
    row.update(
        fixture_id=fixture_id,
        date=datetime(2025, 8, 16, 15, tzinfo=UTC),
        league_id=39,
        league_season=2025,
        home_team_name="Arsenal",
        away_team_name="Chelsea",
    )
    row.update(overrides)
    return row


class TestQuality:
    """football.quality: the fixtures contract checked before a load replaces anything."""

    def test_complete_rows_pass(self) -> None:
        from football.quality import check_fixtures

        assert check_fixtures([_quality_row(1), _quality_row(2)]) == []

    def test_unplayed_fixture_without_goals_or_team_ids_passes(self) -> None:
        from football.quality import check_fixtures

        row = _quality_row(goals_home=None, goals_away=None, home_team_id=None, venue_name=None)
        assert check_fixtures([row]) == []

    def test_no_rows_fails(self) -> None:
        from football.quality import check_fixtures

        assert check_fixtures([]) == ["no fixtures"]

    def test_counts_rows_missing_each_required_column(self) -> None:
        from football.quality import check_fixtures

        rows = [
            _quality_row(1, date=None, home_team_name=None),
            _quality_row(2, date=None),
            _quality_row(float("nan")),
        ]
        assert check_fixtures(rows) == [
            "1 row missing fixture_id",
            "2 rows missing date",
            "1 row missing home_team_name",
        ]

    def test_duplicate_fixture_ids_fail(self) -> None:
        from football.quality import check_fixtures

        rows = [_quality_row(1), _quality_row(1), _quality_row(1), _quality_row(2)]
        assert check_fixtures(rows) == ["2 duplicate fixture_id values"]

    def test_require_fixtures_ok_names_every_failure(self) -> None:
        from football.quality import QualityCheckFailed, require_fixtures_ok

        with pytest.raises(QualityCheckFailed) as excinfo:
            require_fixtures_ok([_quality_row(1, away_team_name=None), _quality_row(1)])
        assert excinfo.value.failures == ["1 duplicate fixture_id value", "1 row missing away_team_name"]
        assert "1 duplicate fixture_id value; 1 row missing away_team_name" in str(excinfo.value)

    def test_require_fixtures_ok_accepts_good_rows(self) -> None:
        from football.quality import require_fixtures_ok

        require_fixtures_ok([_quality_row()])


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

    def test_get_pipeline_lock_file(self) -> None:
        from football.locking import DEFAULT_LOCK_FILE, get_pipeline_lock_file

        assert get_pipeline_lock_file() == DEFAULT_LOCK_FILE


_S3_ENV_NAMES = (
    "S3_ENDPOINT",
    "S3_ACCESS_KEY",
    "S3_SECRET_KEY",
    "S3_REGION",
    "S3_SECURE",
    "S3_FOOTBALL_BUCKET",
    "S3_LEARNING_BUCKET",
    "MINIO_ENDPOINT",
    "MINIO_ACCESS_KEY",
    "MINIO_SECRET_KEY",
    "MINIO_REGION",
    "MINIO_SECURE",
    "MINIO_BUCKET",
    "MINIO_LEARNING_BUCKET",
)


@pytest.fixture
def s3_env(monkeypatch: pytest.MonkeyPatch):
    """Start every object-store test from an empty S3/MinIO environment."""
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

    def test_legacy_minio_names_still_work(self, s3_env, caplog: pytest.LogCaptureFixture) -> None:
        import football.object_store as store

        s3_env(
            MINIO_ENDPOINT="minio.example.com",
            MINIO_ACCESS_KEY="key",
            MINIO_SECRET_KEY="secret",  # pragma: allowlist secret
            MINIO_BUCKET="old-football",
            MINIO_LEARNING_BUCKET="old-learning",
        )
        store._warned_legacy.clear()
        with patch("football.object_store.Minio") as mock_minio, caplog.at_level("WARNING"):
            store.get_s3_client()
        assert store.is_configured()
        assert store.football_bucket() == "old-football"
        assert store.learning_bucket() == "old-learning"
        mock_minio.assert_called_once_with(
            "minio.example.com",
            access_key="key",
            secret_key="secret",  # pragma: allowlist secret
            secure=True,
            region=None,
        )
        assert "MINIO_ENDPOINT is deprecated" in caplog.text

    def test_s3_names_win_over_legacy(self, s3_env) -> None:
        from football.object_store import football_bucket

        s3_env(S3_FOOTBALL_BUCKET="new", MINIO_BUCKET="old")
        assert football_bucket() == "new"

    def test_bucket_defaults(self, s3_env) -> None:
        from football.object_store import football_bucket, learning_bucket

        assert football_bucket() == "football"
        assert learning_bucket() == "learning"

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


class TestDjangoBridge:
    @patch("django.setup")
    def test_ensure_django_is_idempotent(self, mock_setup: MagicMock) -> None:
        import football.django_bridge as bridge

        bridge._DJANGO_READY = False
        bridge.ensure_django()
        bridge.ensure_django()
        mock_setup.assert_called_once()
        bridge._DJANGO_READY = False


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
        assert season_label(1999) == "1999/00"

    def test_resolve_season_defaults_to_current(self) -> None:
        from football import seasons

        with patch.object(seasons, "current_season", return_value=2031):
            assert seasons.resolve_season(None) == 2031
        assert seasons.resolve_season(2024) == 2024

    @patch("football.pipeline.run_pipeline", return_value=0)
    def test_pipeline_cli_passes_league_season_and_skip(self, mock_run: MagicMock) -> None:
        from football.pipeline import main

        assert main(["--league", "140", "--season", "2026", "--skip-ingest"]) == 0
        mock_run.assert_called_once_with(league=140, season=2026, skip_ingest=True)

    @patch("football.pipeline.run_pipeline", return_value=0)
    def test_pipeline_cli_defaults(self, mock_run: MagicMock) -> None:
        from football.pipeline import main

        main([])
        mock_run.assert_called_once_with(league=39, season=None, skip_ingest=False)

    @patch("football.ingest_adapters.get_s3_client")
    @patch("football.ingest_adapters.RapidAPIIngest.fetch_fixtures")
    def test_run_ingest_defaults_to_current_season(
        self,
        mock_fetch: MagicMock,
        mock_get_client: MagicMock,
    ) -> None:
        from football import seasons
        from football.ingest_adapters import run_ingest

        mock_fetch.return_value = {"response": []}
        mock_get_client.return_value = MagicMock()
        with (
            patch.object(seasons, "current_season", return_value=2026),
            patch.dict("os.environ", {"FOOTBALL_INGEST_SOURCE": "rapidapi"}, clear=False),
        ):
            key = run_ingest(bucket="football-test")
        assert key == "raw/league_39_season_2026.json"
        mock_fetch.assert_called_once_with(league=39, season=2026)
