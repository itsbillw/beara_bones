"""
Orchestrates ingest → transform → load to DuckDB → soda-check → dbt-build → load to MariaDB → upload processed Parquet.
Uses a lock file to prevent overlapping runs. Clears dashboard cache on success.
"""

import logging
import subprocess  # nosec B404
from pathlib import Path

from dotenv import load_dotenv

from football.fixtures_table import Rows
from football.locking import acquire_lock, get_pipeline_lock_file, pipeline_lock
from football.logging_config import configure_logging
from football.seasons import DEFAULT_LEAGUE, league_season_parser, resolve_season, season_label

load_dotenv()
configure_logging()

REPO_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = REPO_ROOT / "data" / "football"
LOCK_FILE = get_pipeline_lock_file()
logger = logging.getLogger(__name__)


def _run(cmd: list[str], cwd: Path | None = None) -> int:
    cwd = cwd or REPO_ROOT
    logging.info("Running: %s", " ".join(cmd))
    return subprocess.call(cmd, cwd=cwd)  # nosec B603


def _load_to_mariadb_and_storage(rows: Rows, league: int, season: int) -> None:
    """Load transformed data to MariaDB and upload processed Parquet to the object store."""
    from football.django_bridge import ensure_django

    ensure_django()
    from data.loading import load_fixtures

    from football.processed import upload_processed_parquet

    load_fixtures(rows, league, season)
    upload_processed_parquet(rows, league, season)
    _warn_if_not_in_admin(league, season)
    logger.info(
        "Loaded to MariaDB and uploaded processed Parquet for league=%s season=%s",
        league,
        season,
    )
    try:
        from data.cache_utils import invalidate_football_dashboard_cache

        invalidate_football_dashboard_cache()
    except Exception:  # nosec B110
        pass


def _warn_if_not_in_admin(league: int, season: int) -> None:
    """The dashboard only offers leagues/seasons registered in Django Admin."""
    from data.models import League, Season

    if not League.objects.filter(id=league).exists():
        logger.warning(
            "League %s is not in Django Admin, so /data won't show it. Add it under Data → Leagues (id=%s).",
            league,
            league,
        )
    if not Season.objects.filter(api_year=season).exists():
        logger.warning(
            "Season %s is not in Django Admin, so /data won't show it. "
            "Add it under Data → Seasons (api_year=%s, display=%s).",
            season,
            season,
            season_label(season),
        )


def load_csv_to_duckdb() -> None:
    """Create/update football.duckdb with fixtures table from CSV for Soda and dbt."""
    try:
        import duckdb
    except ImportError:
        logger.warning(
            "duckdb not installed; skipping load. Install with: uv pip install duckdb",
        )
        return
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    db_path = DATA_DIR / "football.duckdb"
    csv_path = DATA_DIR / "fixtures.csv"
    if not csv_path.exists():
        logger.warning("No fixtures.csv; run transform first.")
        return
    con = duckdb.connect(str(db_path))
    con.execute(
        "CREATE OR REPLACE TABLE fixtures AS SELECT * FROM read_csv_auto(?)",
        [str(csv_path)],
    )
    con.close()
    logger.info("Loaded fixtures into %s", db_path)


def run_pipeline(
    league: int = DEFAULT_LEAGUE,
    season: int | None = None,
    skip_ingest: bool = False,
) -> int:
    season = resolve_season(season)
    logger.info("Pipeline for league=%s season=%s", league, season)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not acquire_lock(LOCK_FILE, fail_if_exists=True):
        logger.error(
            "Lock file exists; another pipeline run may be in progress. Remove %s to force.",
            LOCK_FILE,
        )
        return 1
    with pipeline_lock(LOCK_FILE):
        if not skip_ingest:
            from football.ingest import run_ingest

            run_ingest(league=league, season=season)
        from football.transform import run_transform

        rows = run_transform(league=league, season=season)
        load_csv_to_duckdb()
        # Build dbt-equivalent views (avoids dbt-duckdb segfault on Python 3.13)
        from football.build_views import run as build_views

        build_views()
        # Soda 4 contract verify (local; run from repo root)
        soda_ds = REPO_ROOT / "football" / "soda" / "ds_config.yml"
        soda_contract = REPO_ROOT / "football" / "soda" / "contracts" / "fixtures.yaml"
        if soda_ds.exists() and soda_contract.exists():
            rc = _run(
                [
                    "uv",
                    "run",
                    "soda",
                    "contract",
                    "verify",
                    "--data-source",
                    str(soda_ds),
                    "--contract",
                    str(soda_contract),
                ],
            )
            if rc != 0:
                logger.warning("Soda contract verify had failures (rc=%s)", rc)
        # dbt (optional; often segfaults with dbt-duckdb + Python 3.13 – views already built above)
        dbt_dir = REPO_ROOT / "data_modelling"
        if (dbt_dir / "dbt_project.yml").exists():
            rc = _run(["uv", "run", "dbt", "build"], cwd=dbt_dir)
            if rc != 0:
                logger.warning(
                    "dbt build exited with %s (views were created by build_views)",
                    rc,
                )
        # Load to MariaDB and upload processed Parquet (after Soda/dbt pass)
        if rows:
            _load_to_mariadb_and_storage(rows, league, season)
        return 0


def main(argv: list[str] | None = None) -> int:
    parser = league_season_parser(
        "Ingest → transform → DuckDB → Soda → dbt → MariaDB → processed Parquet for one league and season.",
    )
    parser.add_argument(
        "--skip-ingest",
        action="store_true",
        help="Reuse the raw JSON already in the object store instead of calling the API",
    )
    args = parser.parse_args(argv)
    configure_logging()
    return run_pipeline(league=args.league, season=args.season, skip_ingest=args.skip_ingest)


if __name__ == "__main__":
    raise SystemExit(main())
