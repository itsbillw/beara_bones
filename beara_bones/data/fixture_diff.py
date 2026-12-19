"""
Compare the rows a pull would load with the Fixture rows in the database, for check-only runs.
Requires Django to be set up.
"""

from dataclasses import dataclass

from football.fixtures_table import Rows

from .loading import fixture_from_row
from .models import Fixture


@dataclass
class FixtureDiff:
    db_rows: int
    new_rows: int
    added: int
    removed: int
    changed: int

    @property
    def identical(self) -> bool:
        return self.added == self.removed == self.changed == 0

    def __str__(self) -> str:
        return f"db={self.db_rows} new={self.new_rows} added={self.added} removed={self.removed} changed={self.changed}"


def _values(fixture: Fixture) -> tuple:
    return tuple(getattr(fixture, f.attname) for f in Fixture._meta.concrete_fields if f.name != "id")


def diff_against_db(rows: Rows, league_id: int, season: int) -> FixtureDiff:
    """Match by fixture_id; a row is changed if any field except id differs from the database row."""
    new = {f.fixture_id: _values(f) for f in (fixture_from_row(r, league_id, season) for r in rows)}
    db = {f.fixture_id: _values(f) for f in Fixture.objects.filter(league_id=league_id, league_season=season)}
    return FixtureDiff(
        db_rows=len(db),
        new_rows=len(new),
        added=len(new.keys() - db.keys()),
        removed=len(db.keys() - new.keys()),
        changed=sum(1 for k in new.keys() & db.keys() if new[k] != db[k]),
    )
