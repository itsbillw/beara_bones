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
    skipped: list[tuple[int, int]] = field(default_factory=list)
    failed: list[tuple[int, int]] = field(default_factory=list)

    @property
    def total(self) -> int:
        return self.ok + self.differ + self.loaded + len(self.skipped) + len(self.failed)

    def summary(self, *, check_only: bool) -> str:
        if check_only:
            done = f"{self.ok} identical, {self.differ} differ"
        else:
            done = f"{self.loaded} loaded"
        return (
            f"{self.total} league-season(s): {done}, {len(self.skipped)} skipped (no passed pull), "
            f"{len(self.failed)} failed"
        )

    def skipped_lines(self) -> list[str]:
        return [f"  {line}" for line in group_by_league(self.skipped)]
