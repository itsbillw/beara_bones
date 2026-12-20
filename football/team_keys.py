"""Team identity for fixtures where the API gave no team id.

Such a team gets a stable negative key made from its name. DuckDB has no CRC-32, so dbt's
`int_team_keys` model calls this. The rule is the one the site used before the marts.
"""

import zlib


def team_key(team_id: int | None, name: str) -> int:
    """The team's id, or a stable negative id from its name when the API gave none."""
    return team_id if team_id is not None else -(zlib.crc32(name.encode()) % 10**8) - 1
