"""
Short output for commands that run over every league-season.

By default a command prints one line per problem (a difference, a failure) and a summary at the end;
`-v 2` prints a line for every league-season as well, and the pipeline's INFO logs. Skipped
league-seasons are grouped by league.
"""

import logging
from collections import defaultdict
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field


@contextmanager
def quiet_pipeline_logs(verbosity: int) -> Iterator[None]:
    """Below -v 2, keep the pipeline's per-league-season INFO lines out of the output; warnings still show."""
    if verbosity >= 2:
        yield
        return
    logger = logging.getLogger("football")
    previous = logger.level
    logger.setLevel(max(logging.WARNING, logger.getEffectiveLevel()))
    try:
        yield
    finally:
        logger.setLevel(previous)


def group_by_league(pairs: list[tuple[int, int]]) -> list[str]:
    """[(39, 2010), (39, 2011), (40, 2010)] -> ["league=39: 2010, 2011", "league=40: 2010"]."""
    seasons: dict[int, list[int]] = defaultdict(list)
    for league, season in pairs:
        seasons[league].append(season)
    return [f"league={league}: {', '.join(map(str, sorted(s)))}" for league, s in sorted(seasons.items())]


@dataclass
class BatchReport:
    """Counts what happened to each league-season; `summary()` is the closing line."""

    ok: int = 0
    differ: int = 0
    loaded: int = 0
    empty: list[tuple[int, int]] = field(default_factory=list)  # the API has no data for these
    skipped: list[tuple[int, int]] = field(default_factory=list)
    failed: list[tuple[int, int]] = field(default_factory=list)
    # check_marts_parity: the two sides were given different fixtures, so they weren't compared
    inputs_differ: list[tuple[int, int]] = field(default_factory=list)

    @property
    def total(self) -> int:
        lists = (self.empty, self.skipped, self.failed, self.inputs_differ)
        return self.ok + self.differ + self.loaded + sum(len(pairs) for pairs in lists)

    def count(self, league: int, season: int, outcome: str) -> None:
        """outcome: "identical", "differ", "loaded", "empty" or "inputs differ"."""
        if outcome == "empty":
            self.empty.append((league, season))
        elif outcome == "inputs differ":
            self.inputs_differ.append((league, season))
        elif outcome == "identical":
            self.ok += 1
        elif outcome == "differ":
            self.differ += 1
        else:
            self.loaded += 1

    def summary(self, *, check_only: bool) -> str:
        if check_only:
            done = f"{self.ok} identical, {self.differ} differ"
        else:
            done = f"{self.loaded} loaded"
        return (
            f"{self.total} league-season(s): {done}, {len(self.empty)} empty, "
            f"{len(self.skipped)} skipped (no passed pull), {len(self.failed)} failed"
        )

    def grouped(self) -> list[tuple[str, list[str]]]:
        """(heading, lines) for the empty and skipped league-seasons, grouped by league; only non-empty groups."""
        groups = [("No data from the API:", self.empty), ("No passed raw pull:", self.skipped)]
        return [(heading, [f"  {line}" for line in group_by_league(pairs)]) for heading, pairs in groups if pairs]
