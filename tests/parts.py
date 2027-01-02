"""Split the tests into parts, so that GitHub can run them on several computers at once.

TEST_PART=2/3 runs the second of three parts. Unset, all the tests run. conftest.py says which tests belong
together, because they share data that is slow to build.
"""

import re
from collections.abc import Sequence

import pytest


def parse_part(text: str) -> tuple[int, int] | None:
    """`2/3` as (2, 3), or None if there is no part to choose."""
    if not text:
        return None
    match = re.fullmatch(r"(\d+)/(\d+)", text)
    if match:
        part, total = int(match[1]), int(match[2])
        if 1 <= part <= total:
            return part, total
    raise pytest.UsageError(f"TEST_PART must be like 2/3, the second of three parts, not {text!r}")


def in_part(groups: Sequence[str], part: int, total: int) -> list[bool]:
    """For each test, given the group it belongs to, whether it is in this part.

    The groups are dealt out in turn, like cards, so slow neighbours land in different parts.
    """
    turn = {group: number % total for number, group in enumerate(dict.fromkeys(groups))}
    return [turn[group] == part - 1 for group in groups]
