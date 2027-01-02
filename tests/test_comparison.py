"""What a copy of a league-season holds, and when a new download is refused (football/comparison.py)."""

from collections.abc import Iterable
from typing import Any

import pytest

from football.api_pages import api_page
from football.comparison import (
    EMPTY,
    FEWER_GAMES,
    RESULTS_GONE,
    RESULTS_MISSING,
    TOOL,
    UNDER_ACCEPTED,
    UNREADABLE,
    Accept,
    Contents,
    contents,
    missing_by_club,
    refuse,
    unreadable,
)
from football.gates import GateFailure


def _ids(games: int, results: Iterable[int]) -> Contents:
    """Games 1 to `games`; `results` names the ones with a result."""
    return Contents(frozenset(range(1, games + 1)), frozenset(results))


def _copy(games: int, results: int) -> Contents:
    """Games 1 to `games`, the first `results` of them with a result."""
    return _ids(games, range(1, results + 1))


def _without(copy: Contents, game: int) -> Contents:
    return Contents(copy.games - {game}, copy.results - {game})


@pytest.mark.parametrize(
    "new, ours, refused_for",
    [
        (_copy(361, 0), _copy(380, 0), None),  # exactly 5% fewer
        (_copy(360, 0), _copy(380, 0), FEWER_GAMES),
        (_copy(12, 3), _copy(380, 161), FEWER_GAMES),
        (_without(_copy(380, 160), 1), _copy(380, 160), RESULTS_MISSING),  # one game with a result
        (_without(_copy(380, 160), 380), _copy(380, 160), None),  # one unplayed game
        (_copy(380, 0), _copy(380, 380), RESULTS_GONE),
        (_copy(380, 361), _copy(380, 380), None),  # 19 results: exactly 5%
        (_copy(380, 360), _copy(380, 380), RESULTS_GONE),
        (_copy(380, 9), _copy(380, 10), None),  # one of ten: over 5%, but under three
        (_copy(380, 7), _copy(380, 10), RESULTS_GONE),  # three of ten
        (_ids(380, range(11, 113)), _ids(380, range(1, 101)), RESULTS_GONE),  # 10 of 100 lost, 12 new: more in all
        (_copy(0, 0), _copy(380, 160), EMPTY),
        (_copy(0, 0), _copy(0, 0), None),
        (_copy(0, 0), None, None),
        (_copy(12, 3), None, None),
    ],
)
def test_what_is_refused(new, ours, refused_for):
    failure = refuse(new, ours)
    assert (failure.check if failure else None) == refused_for
    if failure:
        assert failure.tool == TOOL == "comparison"


def test_the_names_of_the_refusals():
    assert (FEWER_GAMES, RESULTS_MISSING, RESULTS_GONE) == (
        "Fewer games than before",
        "Games with a result are missing",
        "Results have gone",
    )
    assert (EMPTY, UNREADABLE, UNDER_ACCEPTED) == (
        "An empty answer",
        "Our copy couldn't be read",
        "Fewer than you accepted",
    )


def _refusal(check: str, detail: str) -> GateFailure:
    return GateFailure("comparison", check, detail)


def test_the_sentences_name_both_numbers():
    # 12 games, two of them among our 160 with a result.
    twelve = Contents(frozenset({159, 160, *range(371, 381)}), frozenset())
    assert refuse(twelve, _copy(380, 160)) == _refusal(
        FEWER_GAMES,
        "The new download has 12 games, and ours has 380. 158 games with a result are missing.",
    )
    assert refuse(_without(_copy(380, 160), 1), _copy(380, 160)) == _refusal(
        RESULTS_MISSING,
        "The new download has 379 games, and ours has 380. 1 game with a result is missing.",
    )
    # No second sentence when no game with a result is missing.
    assert refuse(_copy(360, 0), _copy(380, 0)) == _refusal(
        FEWER_GAMES, "The new download has 360 games, and ours has 380."
    )
    assert refuse(_copy(1, 0), _copy(380, 0)) == _refusal(FEWER_GAMES, "The new download has 1 game, and ours has 380.")
    assert refuse(_copy(380, 80), _copy(380, 160)) == _refusal(
        RESULTS_GONE,
        "80 games that had a result no longer have one. The new download has 80 games with a result, and ours has 160.",
    )
    assert refuse(_copy(0, 0), _copy(380, 160)) == _refusal(EMPTY, "The new download is empty, and ours has 380 games.")
    assert unreadable(_copy(380, 160), "S3Error: NoSuchKey") == _refusal(
        UNREADABLE,
        "Our copy couldn't be read (S3Error: NoSuchKey). The new download has 380 games, 160 of them with a result.",
    )
    assert refuse(_copy(160, 0), _copy(380, 0), Accept(171)) == _refusal(
        UNDER_ACCEPTED, "The new download has 160 games, and you accepted no fewer than 171."
    )
    assert refuse(_copy(380, 79), _copy(380, 160), Accept(380, 80)) == _refusal(
        UNDER_ACCEPTED, "The new download has 79 games with a result, and you accepted no fewer than 80."
    )
    assert refuse(_copy(380, 80), _copy(380, 160), Accept(380)) == _refusal(
        UNDER_ACCEPTED,
        "The new download has no result for 80 games that have one in our copy. "
        "In all, it has 80 games with a result, and ours has 160. To accept that, add ACCEPT_RESULTS=80.",
    )


@pytest.mark.parametrize(
    "new, sentence",
    [
        (  # 10 lost and 12 new: the totals alone would read as a gain
            range(11, 113),
            "The new download has no result for 10 games that have one in our copy. "
            "In all, it has 102 games with a result, and ours has 100. To accept that, add ACCEPT_RESULTS=102.",
        ),
        (
            range(2, 103),
            "The new download has no result for 1 game that has one in our copy. "
            "In all, it has 101 games with a result, and ours has 100. To accept that, add ACCEPT_RESULTS=101.",
        ),
        (  # as many new as lost
            range(11, 111),
            "The new download has no result for 10 games that have one in our copy. "
            "In all, it has 100 games with a result, and ours has 100. To accept that, add ACCEPT_RESULTS=100.",
        ),
    ],
)
def test_asking_for_the_results_number_says_what_is_lost(new, sentence):
    ours = _ids(380, range(1, 101))
    assert refuse(_ids(380, new), ours, Accept(380)) == _refusal(UNDER_ACCEPTED, sentence)


def test_accepting_needs_at_least_the_numbers_named():
    ours = _copy(380, 0)
    assert refuse(_copy(171, 0), ours, Accept(171)) is None  # the 5% limit no longer refuses
    assert refuse(_copy(170, 0), ours, Accept(171)).check == UNDER_ACCEPTED

    played = _copy(380, 160)
    assert refuse(_copy(380, 80), played, Accept(380, 80)) is None
    assert refuse(_copy(380, 79), played, Accept(380, 80)).check == UNDER_ACCEPTED
    assert refuse(_copy(380, 80), played, Accept(380)).check == UNDER_ACCEPTED  # results not named
    # Nor do missing games refuse, once their results are named.
    assert refuse(_without(played, 1), played, Accept(379, 159)) is None
    assert refuse(_without(played, 1), played, Accept(379)).check == UNDER_ACCEPTED
    # It is about which games: one lost and two new ones is more results, and still needs naming.
    swapped = _ids(380, range(2, 163))
    assert refuse(swapped, played, Accept(380)).check == UNDER_ACCEPTED
    assert refuse(swapped, played, Accept(380, 161)) is None
    # Nothing lost: the results need not be named. A number that is named still counts.
    assert refuse(_copy(380, 160), played, Accept(380)) is None
    assert refuse(_copy(380, 160), played, Accept(380, 161)).check == UNDER_ACCEPTED
    # The numbers typed are looked at first, so too few games is what is said.
    assert refuse(_copy(170, 0), played, Accept(171, 80)).detail.startswith("The new download has 170 games, and you")


def test_an_empty_answer_is_refused_whatever_is_accepted():
    empty = _copy(0, 0)
    assert refuse(empty, _copy(380, 160), Accept(0, 0)).check == EMPTY
    for ours in (None, empty):
        assert refuse(empty, ours, Accept(0)) == _refusal(EMPTY, "The new download is empty.")
    assert unreadable(empty, "ValueError", Accept(0, 0)) == _refusal(
        EMPTY, "The new download is empty, and our copy couldn't be read (ValueError)."
    )
    assert unreadable(empty, "ValueError").check == EMPTY


def test_with_no_copy_of_ours_only_the_numbers_count():
    for ours in (None, _copy(0, 0)):
        assert refuse(_copy(12, 3), ours, Accept(12)) is None
        assert refuse(_copy(12, 3), ours, Accept(12, 3)) is None
        assert refuse(_copy(12, 3), ours, Accept(13)).check == UNDER_ACCEPTED
        assert refuse(_copy(12, 3), ours, Accept(12, 4)).check == UNDER_ACCEPTED


def test_accepting_when_our_copy_cannot_be_read():
    new = _copy(380, 80)
    assert unreadable(new, "ValueError", Accept(380, 80)) is None
    assert unreadable(new, "ValueError", Accept(381, 80)).detail == (
        "The new download has 380 games, and you accepted no fewer than 381."
    )
    assert unreadable(new, "ValueError", Accept(380, 81)).check == UNDER_ACCEPTED
    assert unreadable(new, "ValueError", Accept(380)) == _refusal(
        UNDER_ACCEPTED,
        "The new download has 80 games with a result, and our copy couldn't be read (ValueError). "
        "To accept that, add ACCEPT_RESULTS=80.",
    )


def _game(fixture_id: Any, home: str = "Alpha", away: str = "Beta", **more: Any) -> dict[str, Any]:
    return {"fixture_id": fixture_id, "home_team_name": home, "away_team_name": away, "status_short": "NS"} | more


def test_a_game_twice_or_without_a_number_counts_once_or_not_at_all():
    finished: dict[str, Any] = {"status_short": "FT", "goals_home": 1, "goals_away": 0}
    first = api_page(39, 2025, [_game(1), _game(1, **finished), _game(None, **finished), _game(2)])
    second = api_page(39, 2025, [_game(2), _game("x", **finished)])
    assert contents([first, second]) == Contents(frozenset({1, 2}), frozenset({1}))


def test_a_page_with_nothing_usable_holds_nothing():
    nothing = Contents(frozenset(), frozenset())
    assert contents([]) == nothing
    assert contents([{}, {"response": None}, {"response": []}, {"response": ["x", 3, {}, {"fixture": "x"}]}]) == nothing


@pytest.mark.parametrize("number", ["1e999999999", "9223372036854775808", "nan", "inf", True, "", [], {}])
def test_what_is_not_a_number_is_no_game(number):
    assert contents([api_page(39, 2025, [_game(number)])]).games == frozenset()


def _season(clubs: list[str]) -> list[dict[str, Any]]:
    """Every club at home to every other, once."""
    pairs = [(home, away) for home in clubs for away in clubs if home != away]
    return [_game(n, home, away) for n, (home, away) in enumerate(pairs, start=1)]


def test_missing_by_club_tells_a_club_that_left_from_a_cut_short_answer():
    season = _season(["Delta", "Charlie", "Bravo", "Alpha"])
    ours = [api_page(39, 2025, season)]

    left = [g for g in season if "Delta" not in (g["home_team_name"], g["away_team_name"])]
    assert missing_by_club([api_page(39, 2025, left)], ours) == [
        ("Delta", 6, 6),
        ("Alpha", 2, 6),
        ("Bravo", 2, 6),
        ("Charlie", 2, 6),
    ]
    cut_short = missing_by_club([api_page(39, 2025, season[:3])], ours)
    assert [club for club, *_ in cut_short] == ["Alpha", "Bravo", "Charlie", "Delta"]
    assert cut_short[0] == ("Alpha", 5, 6)
    # A game listed twice counts once, and nothing missing lists nobody.
    assert missing_by_club(ours, [api_page(39, 2025, season + season)]) == []


@pytest.mark.parametrize(
    ("name", "shown"),
    [
        ("Alpha\nBravo\r\nCharlie", "Alpha Bravo Charlie"),
        ("Alpha\x1b[8m\x07", "Alpha [8m"),
        ("Alpha \u202eovarB", "Alpha ovarB"),  # turns the text round
        ("  Alpha \t\u00a0\u2028 Rovers  ", "Alpha Rovers"),
        ("A" * 5000, "A" * 60),
        ("\x1b\n\u202e", "(no name)"),
        ("Atlético de Madrid", "Atlético de Madrid"),
        ("Atle\u0301tico", "Atle\u0301tico"),  # the accent as a character of its own
        ("1. FC Köln", "1. FC Köln"),
        ("St Patrick's Athl.", "St Patrick's Athl."),
    ],
)
def test_missing_by_club_shows_a_name_that_is_safe_to_print(name, shown):
    ours = [api_page(39, 2025, [_game(1, name, "Zulu")])]
    assert sorted(club for club, *_ in missing_by_club([], ours)) == sorted([shown, "Zulu"])


def test_clubs_whose_shown_names_are_the_same_are_still_counted_apart():
    ours = [api_page(39, 2025, [_game(1, "Alpha\n", "Zulu"), _game(2, "Alpha\x1b", "Zulu")])]
    assert missing_by_club([], ours) == [("Zulu", 2, 2), ("Alpha", 1, 1), ("Alpha", 1, 1)]
