"""The hand-kept lists in the dbt project: their form is checked here, before a merge."""

import csv
from itertools import combinations

from football.gates import DBT_PROJECT_DIR


def rows(name: str) -> list[dict[str, str]]:
    """A list's lines, as text, one dictionary for each."""
    with (DBT_PROJECT_DIR / "seeds" / f"{name}.csv").open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def _overlap(one: tuple[str, str], other: tuple[str, str]) -> bool:
    """Whether two ranges, each with both ends included, share a number. An empty end has no limit."""
    low = max(int(start or 0) for start, _ in (one, other))
    high = min(int(end or 9999) for _, end in (one, other))
    return low <= high


def _place_problems(lines: list[dict[str, str]]) -> list[str]:
    """One message for each season and place that two lines both colour."""
    return [
        f"league {a['league']}: places {a['pos_from']}-{a['pos_to']} and {b['pos_from']}-{b['pos_to']} overlap"
        for a, b in combinations(lines, 2)
        if a["league"] == b["league"]
        and _overlap((a["season_from"], a["season_to"]), (b["season_from"], b["season_to"]))
        and _overlap((a["pos_from"], a["pos_to"]), (b["pos_from"], b["pos_to"]))
    ]


def test_no_place_has_two_colours_in_one_season():
    line = {"league": "40", "season_from": "", "season_to": "2025", "pos_from": "1", "pos_to": "2"}
    clash = line | {"season_from": "2025", "season_to": "", "pos_from": "2", "pos_to": "3"}
    assert len(_place_problems([line, clash])) == 1  # second place, in 2025
    assert _place_problems([line, clash | {"season_from": "2026"}]) == []
    assert _place_problems(rows("table_places")) == []
