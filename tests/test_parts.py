"""GitHub runs the tests in parts, each on a computer of its own. Together the parts must be all the tests."""

import pytest

from tests.parts import in_part, parse_part

# Two classes, whose tests must stay together, among functions that stand alone.
GROUPS = ["A", "A", "A", "b", "c", "D", "D", "e", "f", "g", "A"]


@pytest.mark.parametrize("total", [1, 2, 3, 4, 20])
def test_every_test_is_in_exactly_one_part(total: int) -> None:
    parts = [in_part(GROUPS, part, total) for part in range(1, total + 1)]
    assert [sum(chosen) for chosen in zip(*parts, strict=True)] == [1] * len(GROUPS)


def test_a_group_is_never_split() -> None:
    for part in (1, 2, 3):
        chosen = in_part(GROUPS, part, 3)
        for group in ("A", "D"):
            assert len({kept for kept, name in zip(chosen, GROUPS, strict=True) if name == group}) == 1


def test_a_part_is_written_as_number_and_total() -> None:
    assert parse_part("2/3") == (2, 3)
    assert parse_part("") is None


@pytest.mark.parametrize("wrong", ["0/3", "4/3", "2", "a/b", "1/0", "-1/3", "/"])
def test_a_part_that_makes_no_sense_stops_the_run(wrong: str) -> None:
    """Running everything, or nothing, would hide the mistake."""
    with pytest.raises(pytest.UsageError, match="TEST_PART"):
        parse_part(wrong)
