"""
Compare the rows a pull would make current with the fixtures the site serves (serving.fct_matches),
for check-only runs. Requires Django to be set up.
"""

from dataclasses import dataclass

from football.fixtures_table import COLUMNS, Rows

from .serving_models import Fixture
from .serving_payload import published_version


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


def diff_against_db(rows: Rows, league_id: int, season: int) -> FixtureDiff:
    """Match by fixture_id; a row is changed if any fixtures-table column differs from the served one.
    Before the first publish nothing is served (db=0)."""
    new = {row["fixture_id"]: tuple(row.get(c) for c in COLUMNS) for row in rows}
    served = (
        Fixture.objects.filter(league=league_id, season=season).values_list(*COLUMNS)
        if published_version() is not None
        else []
    )
    db = {values[0]: tuple(values) for values in served}
    return FixtureDiff(
        db_rows=len(db),
        new_rows=len(new),
        added=len(new.keys() - db.keys()),
        removed=len(db.keys() - new.keys()),
        changed=sum(1 for k in new.keys() & db.keys() if new[k] != db[k]),
    )
