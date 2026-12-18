"""
Phase 2: Load raw JSON from the object store, flatten to rows, clean, write CSV/Parquet.
Output: data/football/fixtures.csv (and optionally fixtures.parquet).
"""

import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from football import fixtures_table
from football.fixtures_table import Rows
from football.object_store import football_bucket, get_json_object, get_s3_client
from football.seasons import DEFAULT_LEAGUE, league_season_parser, resolve_season

load_dotenv()

logger = logging.getLogger(__name__)

# Repo root = parent of football/
REPO_ROOT = Path(__file__).resolve().parents[1]
REPO_DATA_DIR = REPO_ROOT / "data" / "football"


def _data_dir() -> Path:
    return REPO_DATA_DIR


def load_raw_json(bucket: str, object_key: str) -> dict:
    client = get_s3_client()
    return get_json_object(client, bucket, object_key)


def _to_int(value: Any) -> int | None:
    """Integer from an API value; None when missing or not a number."""
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _to_utc_datetime(value: Any) -> datetime | None:
    """Aware UTC datetime from an ISO 8601 string; None when missing or unparsable."""
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def flatten_fixtures(raw: dict) -> Rows:
    """Turn API response array into a flat table (one row per fixture)."""
    rows = raw.get("response") or []
    records: Rows = []
    for item in rows:
        fixture = item.get("fixture") or {}
        league = item.get("league") or {}
        teams = item.get("teams") or {}
        goals = item.get("goals") or {}
        halftime = (item.get("score") or {}).get("halftime") or {}
        venue = fixture.get("venue") or {}
        status = fixture.get("status") or {}
        home = teams.get("home") or {}
        away = teams.get("away") or {}
        records.append(
            {
                "fixture_id": _to_int(fixture.get("id")),
                "date": _to_utc_datetime(fixture.get("date")),
                "timestamp": _to_int(fixture.get("timestamp")),
                "venue_id": _to_int(venue.get("id")),
                "venue_name": venue.get("name"),
                "status_short": status.get("short"),
                "status_long": status.get("long"),
                "league_id": _to_int(league.get("id")),
                "league_name": league.get("name"),
                "league_season": _to_int(league.get("season")),
                "league_round": league.get("round"),
                "home_team_id": _to_int(home.get("id")),
                "home_team_name": home.get("name"),
                "away_team_id": _to_int(away.get("id")),
                "away_team_name": away.get("name"),
                "goals_home": _to_int(goals.get("home")),
                "goals_away": _to_int(goals.get("away")),
                "halftime_home": _to_int(halftime.get("home")),
                "halftime_away": _to_int(halftime.get("away")),
                # As the API gives it, e.g. "Thomas Bramall, England"; often null.
                "referee": fixture.get("referee"),
            },
        )
    return records


def clean(rows: Rows) -> Rows:
    """Drop full duplicates (keeping the first) and rows with a null fixture_id."""
    seen: set[tuple] = set()
    out: Rows = []
    for row in rows:
        key = tuple(sorted(row.items()))
        if key in seen:
            continue
        seen.add(key)
        if row.get("fixture_id") is not None:
            out.append(row)
    return out


def run_transform(
    bucket: str | None = None,
    object_key: str | None = None,
    league: int = DEFAULT_LEAGUE,
    season: int | None = None,
    output_dir: Path | None = None,
    write_parquet: bool = True,
    write_files: bool = True,
) -> Rows:
    """
    Load raw JSON from the object store, flatten and clean, optionally write CSV/Parquet to disk.
    When write_files=False (e.g. when loading to MariaDB), only return the rows.
    """
    season = resolve_season(season)
    resolved_bucket = bucket or football_bucket()
    resolved_key = object_key or f"raw/league_{league}_season_{season}.json"
    out_dir = output_dir or _data_dir()
    out_dir = Path(out_dir)
    if write_files:
        out_dir.mkdir(parents=True, exist_ok=True)

    raw = load_raw_json(resolved_bucket, resolved_key)
    from football.crests import sync_crests_from_response

    sync_crests_from_response(raw, bucket=resolved_bucket)
    rows = clean(flatten_fixtures(raw))

    if write_files:
        csv_path = out_dir / "fixtures.csv"
        fixtures_table.write_csv(rows, csv_path)
        logger.info("Wrote %s (%d rows)", csv_path, len(rows))
        if write_parquet:
            pq_path = out_dir / "fixtures.parquet"
            fixtures_table.write_parquet(rows, pq_path)
            logger.info("Wrote %s", pq_path)

    return rows


if __name__ == "__main__":
    args = league_season_parser("Flatten raw fixtures from the object store into CSV/Parquet.").parse_args()
    logging.basicConfig(level=logging.INFO)
    run_transform(league=args.league, season=args.season)
