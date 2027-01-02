"""
What a copy of a league-season holds, and whether to refuse a new download of it (ADR-0033).

A cut-short answer from the supplier must not replace a full season. This module only compares
what it is handed: it reads no files and calls nothing. The web service reads the names here too,
so it imports nothing that the pipeline alone installs (ADR-0020).

A page is one answer of the API, as `football.extract` stores it.
"""

import re
from collections.abc import Iterator
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from football.gates import GateFailure

TOOL = "comparison"
FEWER_GAMES = "Fewer games than before"
RESULTS_MISSING = "Games with a result are missing"
RESULTS_GONE = "Results have gone"
EMPTY = "An empty answer"
UNREADABLE = "Our copy couldn't be read"
UNDER_ACCEPTED = "Fewer than you accepted"
# Said after a refusal, by football.stages, when the data file is left with no copy of the league-season.
NOT_PUT_BACK = "Our copy couldn't be put back"

# A new download is refused if it has over this many in a hundred fewer games, or if over this many in
# a hundred of the games with a result no longer have one.
_LIMIT_PERCENT = 5
# Early in a season one corrected game can be over the limit, so results have to go from this many games.
_FEWEST_GONE = 3

# With both goals, these two say what `state = 'played'` means in int_matches. A test holds the two together.
_FINISHED = ("FT", "AET", "PEN", "AWD", "WO")
_NO_STATUS = (None, "")

# A number as the warehouse reads one from text: spaces around it, a decimal point, a short exponent.
# The warehouse also reads oddities such as "0x1" and "1_000". The supplier sends numbers, so those are left out.
_NUMBER = re.compile(r"\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d{1,3})?)\s*", re.ASCII | re.IGNORECASE)
_BIGINT_END = 2**63
# As much of a name from the supplier as is shown.
_NAME_LENGTH = 60


@dataclass(frozen=True)
class Contents:
    games: frozenset[int]
    results: frozenset[int]  # the games with a result, as int_matches calls a game "played"


@dataclass(frozen=True)
class Accept:
    """The fewest games, and games with a result, that the owner said to accept."""

    games: int
    results: int | None = None


def _value(item: Any, *path: str) -> Any:
    for key in path:
        item = item.get(key) if isinstance(item, dict) else None
    return item


def _whole_number(value: Any) -> int | None:
    """The value as the staging models read it (a number, or nothing)."""
    found = _NUMBER.fullmatch(str(value))
    if found is None:
        return None
    number = Decimal(found[1])
    if not -_BIGINT_END <= number < _BIGINT_END:  # before int(), so that a huge number costs nothing
        return None
    whole = int(number.to_integral_value(rounding=ROUND_HALF_UP))
    return whole if -_BIGINT_END <= whole < _BIGINT_END else None


def _fixtures(pages: list[dict[str, Any]]) -> Iterator[tuple[int, Any]]:
    """Each item that has a game number, with that number. As in staging, the others don't count."""
    for page in pages:
        for item in page.get("response") or []:
            number = _whole_number(_value(item, "fixture", "id"))
            if number is not None:
                yield number, item


def _has_result(item: Any) -> bool:
    status = _value(item, "fixture", "status", "short")
    if status not in _FINISHED and status not in _NO_STATUS:
        return False
    return all(_whole_number(_value(item, "goals", side)) is not None for side in ("home", "away"))


def contents(pages: list[dict[str, Any]]) -> Contents:
    """The games in the pages, and those of them with a result."""
    games: set[int] = set()
    results: set[int] = set()
    for number, item in _fixtures(pages):
        games.add(number)
        if _has_result(item):
            results.add(number)
    return Contents(frozenset(games), frozenset(results))


def _counted(number: int) -> str:
    return "1 game" if number == 1 else f"{number} games"


def _over_limit(lost: int, total: int) -> bool:
    return lost * 100 > _LIMIT_PERCENT * total


def _refusal(check: str, detail: str) -> GateFailure:
    return GateFailure(TOOL, check, detail)


def _under_accepted(new: Contents, accept: Accept, lost: int | None, theirs: str) -> GateFailure | None:
    """
    Whether the download meets the numbers that the owner typed. `lost` counts the games with a result
    in our copy that have none in the download, or is None if our copy can't be read. Unless it is 0, the
    number of games with a result has to be typed too. `theirs` says what we have, for the message that
    asks for it.
    """
    games, results = len(new.games), len(new.results)
    if games < accept.games:
        detail = f"The new download has {_counted(games)}, and you accepted no fewer than {accept.games}."
    elif accept.results is None and lost != 0:
        if lost is None:
            found = f"The new download has {_counted(results)} with a result, and {theirs}."
        else:
            # The loss comes first: with new results too, the two totals alone can read as a gain.
            have = "has one" if lost == 1 else "have one"
            found = (
                f"The new download has no result for {_counted(lost)} that {have} in our copy. "
                f"In all, it has {_counted(results)} with a result, and {theirs}."
            )
        detail = f"{found} To accept that, add ACCEPT_RESULTS={results}."
    elif accept.results is not None and results < accept.results:
        detail = (
            f"The new download has {_counted(results)} with a result, and you accepted no fewer than {accept.results}."
        )
    else:
        return None
    return _refusal(UNDER_ACCEPTED, detail)


def refuse(new: Contents, ours: Contents | None, accept: Accept | None = None) -> GateFailure | None:
    """
    Why the new download must not replace our copy, or None if it may. `ours` is None with no copy.

    With `accept`, only an empty answer and the numbers in it can refuse. Without it, a season that we
    don't have yet is never refused.
    """
    have = ours is not None and bool(ours.games)
    if not new.games and (have or accept is not None):
        ending = f", and ours has {_counted(len(ours.games))}" if ours is not None and have else ""
        return _refusal(EMPTY, f"The new download is empty{ending}.")
    if accept is not None:
        # About which games, not how many: new results must not hide lost ones.
        lost = len(ours.results - new.results) if ours is not None else 0
        theirs = f"ours has {len(ours.results)}" if ours is not None else ""
        return _under_accepted(new, accept, lost, theirs)
    if ours is None or not ours.games:
        return None

    missing = len(ours.results - new.games)
    fewer = _over_limit(len(ours.games) - len(new.games), len(ours.games))
    if fewer or missing:
        detail = f"The new download has {_counted(len(new.games))}, and ours has {len(ours.games)}."
        if missing:
            verb = "is" if missing == 1 else "are"
            detail += f" {_counted(missing)} with a result {verb} missing."
        return _refusal(FEWER_GAMES if fewer else RESULTS_MISSING, detail)

    gone = len(ours.results - new.results)
    if gone >= _FEWEST_GONE and _over_limit(gone, len(ours.results)):
        return _refusal(
            RESULTS_GONE,
            f"{_counted(gone)} that had a result no longer have one. "
            f"The new download has {_counted(len(new.results))} with a result, and ours has {len(ours.results)}.",
        )
    return None


def unreadable(new: Contents, why: str, accept: Accept | None = None) -> GateFailure | None:
    """As `refuse`, when there is a copy of ours and it can't be read. `why` says what went wrong, in plain words."""
    could_not = f"our copy couldn't be read ({why})"
    if not new.games:
        return _refusal(EMPTY, f"The new download is empty, and {could_not}.")
    if accept is not None:
        # We can't tell what would be lost, so the number of games with a result has to be typed.
        return _under_accepted(new, accept, None, could_not)
    return _refusal(
        UNREADABLE,
        f"{could_not[0].upper()}{could_not[1:]}. The new download has {_counted(len(new.games))}, "
        f"{len(new.results)} of them with a result.",
    )


def _shown(name: str) -> str:
    """
    A name from the supplier, made safe to print: on one line, with no character that a terminal would act on
    or that turns the text round, and short. Only for showing: two names can come out the same.
    """
    printable = "".join(letter if letter.isprintable() else " " for letter in name)
    return " ".join(printable.split())[:_NAME_LENGTH].rstrip() or "(no name)"


def missing_by_club(new: list[dict[str, Any]], ours: list[dict[str, Any]]) -> list[tuple[str, int, int]]:
    """
    For each club with games of ours that aren't in the new pages: its name, how many are missing, and
    how many we have. The most missing first.

    One club missing far more than the others suggests that it left. Many games missing from every club suggest a
    cut-short answer.
    """
    there = contents(new).games
    total: dict[str, int] = {}
    missing: dict[str, int] = {}
    for number, item in dict(_fixtures(ours)).items():
        for side in ("home", "away"):
            club = str(_value(item, "teams", side, "name") or "(no name)")
            total[club] = total.get(club, 0) + 1
            if number not in there:
                missing[club] = missing.get(club, 0) + 1
    # Counted by the names as the supplier sent them, and cleaned only now.
    return [(_shown(club), count, total[club]) for club, count in sorted(missing.items(), key=lambda c: (-c[1], c[0]))]
