"""The hand-kept lists in the dbt project: their form is checked here, before a merge."""

import csv
import re
from collections import Counter
from collections.abc import Callable
from datetime import date
from itertools import combinations

import pytest

from football.gates import DBT_PROJECT_DIR


def rows(name: str) -> list[dict[str, str]]:
    """A list's lines, as text, one dictionary for each."""
    with (DBT_PROJECT_DIR / "seeds" / f"{name}.csv").open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def _text(line: dict[str, str]) -> str:
    """A line as a message shows it."""
    return ", ".join(str(value) for value in line.values())


def _whole(line: dict[str, str], columns: tuple[str, ...]) -> bool:
    """Whether a line has one value for each column. The CSV reader puts None where there are too many or too few."""
    return None not in line and all(line.get(column) is not None for column in columns)


def _missing_columns(lines: list[dict[str, str]], columns: tuple[str, ...]) -> list[str]:
    """One message for each column that a list lacks."""
    return [f"the list has no column called {column}" for column in columns if lines and column not in lines[0]]


def _leagues() -> set[str]:
    """The leagues with coloured places; none if that list has lost its league column, which its own check reports."""
    return {line["league"] for line in rows("table_places") if "league" in line}


def _line_problems(
    lines: list[dict[str, str]],
    columns: tuple[str, ...],
    key: tuple[str, ...],
    faults_of: Callable[[dict[str, str]], dict[str, bool]],
) -> list[str]:
    """One message for each fault in each line: the faults any list can have, and those `faults_of` finds.

    `columns` are the ones the list must have, and no two lines may have the same values under `key`. A list without
    one of its columns gets that message alone, and so does a line with the wrong number of them, as its values are in
    the wrong places."""
    if missing := _missing_columns(lines, columns):
        return missing
    leagues = _leagues()
    problems = []
    for line in lines:
        if not _whole(line, columns):
            problems.append(f"{_text(line)}: too many or too few columns; words with a comma need double quotes")
            continue
        faults = faults_of(line)
        if "league" in columns:
            faults |= {"its league isn't one in table_places": line["league"] not in leagues}
        if "source" in columns:
            faults |= {
                "its source isn't an https address": not line["source"].startswith("https://"),
                "its source has a comma or a space in it": "," in line["source"] or " " in line["source"],
            }
        problems += [f"{_text(line)}: {fault}" for fault, found in faults.items() if found]
    listed = Counter(tuple(line[column] for column in key) for line in lines if _whole(line, columns))
    return problems + [f"{', '.join(values)}: listed {n} times" for values, n in listed.items() if n > 1]


def _overlap(one: tuple[str, str], other: tuple[str, str]) -> bool:
    """Whether two ranges, each with both ends included, share a number. An empty end has no limit."""
    low = max(int(start or 0) for start, _ in (one, other))
    high = min(int(end or 9999) for _, end in (one, other))
    return low <= high


PLACE_COLUMNS = ("league", "season_from", "season_to", "pos_from", "pos_to", "label", "kind")


def _place_problems(lines: list[dict[str, str]]) -> list[str]:
    """One message for each range that runs backwards, and one for each pair of lines that share a place in a season.
    A list without one of its columns gets that message alone."""
    if missing := _missing_columns(lines, PLACE_COLUMNS):
        return missing
    reversed_ranges = [
        f"league {line['league']}: {start} {line[start]} comes after {end} {line[end]}"
        for line in lines
        for start, end in (("pos_from", "pos_to"), ("season_from", "season_to"))
        if line[start] and line[end] and int(line[start]) > int(line[end])
    ]
    return reversed_ranges + [
        f"league {a['league']}: places {a['pos_from']}-{a['pos_to']} and {b['pos_from']}-{b['pos_to']} overlap"
        for a, b in combinations(lines, 2)
        if a["league"] == b["league"]
        and _overlap((a["season_from"], a["season_to"]), (b["season_from"], b["season_to"]))
        and _overlap((a["pos_from"], a["pos_to"]), (b["pos_from"], b["pos_to"]))
    ]


PLACE = {"league": "40", "season_from": "", "season_to": "2025", "pos_from": "1", "pos_to": "2",
         "label": "Automatic promotion", "kind": "ucl"}  # fmt: skip


def test_no_place_has_two_colours_in_one_season():
    clash = PLACE | {"season_from": "2025", "season_to": "", "pos_from": "2", "pos_to": "3"}
    assert len(_place_problems([PLACE, clash])) == 1  # second place, in 2025
    assert _place_problems([PLACE, clash | {"season_from": "2026"}]) == []
    assert _place_problems(rows("table_places")) == []


@pytest.mark.parametrize("slip", [{"pos_from": "3"}, {"season_from": "2026"}])
def test_a_reversed_range_of_places_is_caught(slip):
    assert len(_place_problems([PLACE | slip])) == 1


@pytest.mark.parametrize("column", list(PLACE))
def test_a_list_of_places_without_a_column_is_caught(column):
    line = {name: value for name, value in PLACE.items() if name != column}
    assert _place_problems([line, line]) == [f"the list has no column called {column}"]


def test_a_list_of_places_without_its_leagues_gives_the_other_lists_a_message(monkeypatch):
    places = [{name: value for name, value in PLACE.items() if name != "league"}]
    monkeypatch.setitem(globals(), "rows", lambda name: places)
    assert _points_problems([GOOD]) == [f"{_text(GOOD)}: its league isn't one in table_places"]


# The agreed places: the first and last season of each row of the table and ratings design, and of the rows
# that it left as they were (leagues 39, 78, 135 and 140).
RELEGATION, PLAY_OFF = "Relegation", "Relegation play-off"
UP = [(1, 2, "Automatic promotion", "ucl")]
DOWN = [(22, 24, RELEGATION, "rel")]
EUROPE = [(1, 3, "Champions League", "ucl"), (4, 4, "Champions League qualifying", "ucl")]
TOP_FIVE = [(1, 4, "Champions League", "ucl"), (5, 5, "Europa League", "uel")]
UNCHANGED = {
    39: [*TOP_FIVE, (18, 20, RELEGATION, "rel")],
    78: [*TOP_FIVE, (16, 16, PLAY_OFF, "playoff"), (17, 18, RELEGATION, "rel")],
    135: [*TOP_FIVE, (18, 20, RELEGATION, "rel")],
    140: [*TOP_FIVE, (18, 20, RELEGATION, "rel")],
}
DESIGN_PLACES = {
    **{(league, season): places for league, places in UNCHANGED.items() for season in (2010, 2026)},
    (40, 2011): [*UP, (3, 6, "Promotion play-offs", "uel"), *DOWN],
    (40, 2025): [*UP, (3, 6, "Promotion play-offs", "uel"), *DOWN],
    (40, 2026): [*UP, (3, 8, "Promotion play-offs", "uel"), *DOWN],
    (61, 2010): [*EUROPE, (18, 20, RELEGATION, "rel")],
    (61, 2015): [*EUROPE, (18, 20, RELEGATION, "rel")],
    (61, 2016): [*EUROPE, (18, 18, PLAY_OFF, "playoff"), (19, 20, RELEGATION, "rel")],
    (61, 2021): [*EUROPE, (18, 18, PLAY_OFF, "playoff"), (19, 20, RELEGATION, "rel")],
    (61, 2022): [*EUROPE, (17, 20, RELEGATION, "rel")],
    (61, 2023): [*EUROPE, (16, 16, PLAY_OFF, "playoff"), (17, 18, RELEGATION, "rel")],
    (61, 2026): [*EUROPE, (16, 16, PLAY_OFF, "playoff"), (17, 18, RELEGATION, "rel")],
    (357, 2019): [(1, 4, "Top four", "ucl"), (9, 9, PLAY_OFF, "playoff"), (10, 10, RELEGATION, "rel")],
    (357, 2026): [(1, 4, "Top four", "ucl"), (9, 9, PLAY_OFF, "playoff"), (10, 10, RELEGATION, "rel")],
}  # fmt: skip


def test_the_designs_places_are_included():
    def in_use(line: dict[str, str], league: int, season: int) -> bool:
        return int(line["league"]) == league and _overlap(
            (line["season_from"], line["season_to"]), (str(season), str(season))
        )

    lines = rows("table_places")
    for (league, season), places in DESIGN_PLACES.items():
        listed = {
            (int(line["pos_from"]), int(line["pos_to"]), line["label"], line["kind"])
            for line in lines
            if in_use(line, league, season)
        }
        missing = sorted(set(places) - listed)
        assert not missing, (
            f"Agreed places missing from league {league}, season {season}: {missing}. Put the old line back. "
            "If the league changed its rules, write the old rule's last season in that line's season_to, "
            "and add a line for the new rule. If it changed in 2026 or earlier, tell Claude: this test changes too."
        )


CALENDAR_YEAR = "357"  # the League of Ireland, whose season is one calendar year


def _number(text: str) -> int | None:
    """The whole number that `text` is, or None."""
    return int(text) if re.fullmatch(r"-?[0-9]+", text) else None


def _year(text: str) -> int | None:
    """The year that `text` is, or None."""
    return int(text) if re.fullmatch(r"20[0-9]{2}", text) else None


def _in_season(line: dict[str, str]) -> bool:
    """Whether a line's date is a real one that falls in its season."""
    year = _year(line["season"])
    try:
        day = date.fromisoformat(line["applies_from"])
    except ValueError:
        return False
    if year is None or day.isoformat() != line["applies_from"]:  # fromisoformat also takes 20200804
        return False
    if line["league"] == CALENDAR_YEAR:
        return day.year == year
    return date(year, 6, 1) <= day <= date(year + 1, 8, 31)


POINTS_COLUMNS = ("league", "season", "team_id", "name", "points", "applies_from", "reason", "source")


def _points_problems(lines: list[dict[str, str]]) -> list[str]:
    """One message for each fault in the list of points deductions."""
    ruling = ("league", "season", "team_id", "applies_from", "points")
    problems = _line_problems(lines, POINTS_COLUMNS, ruling, lambda line: {
        "its club number isn't a number": _number(line["team_id"]) is None,
        "it has no name": not line["name"].strip(),
        "its points aren't a whole number, or are 0": not _number(line["points"]),
        "its date isn't a real one in that season": not _in_season(line),
        "it has no reason": not line["reason"].strip(),
    })  # fmt: skip
    lines = [line for line in lines if _whole(line, POINTS_COLUMNS)]

    # In order of date, and off before back on one day, so that points given back too early are caught as well.
    totals: Counter[tuple[str, ...]] = Counter()
    given_back_too_many = set()
    for line in sorted(lines, key=lambda line: (line["applies_from"], -(_number(line["points"]) or 0))):
        club = (line["league"], line["season"], line["team_id"])
        totals[club] += _number(line["points"]) or 0
        if totals[club] < 0:
            given_back_too_many.add(club)
    return problems + [f"{', '.join(club)}: more given back than taken off" for club in sorted(given_back_too_many)]


GOOD = {"league": "40", "season": "2019", "team_id": "61", "name": "Wigan", "points": "12",
        "applies_from": "2020-08-04", "reason": "went into administration",
        "source": "https://example.org"}  # fmt: skip


IRISH = GOOD | {"league": "357", "season": "2026", "applies_from": "2026-03-10"}  # its season is a calendar year


@pytest.mark.parametrize("line", [GOOD, IRISH])
def test_a_good_points_line_passes(line):
    assert _points_problems([line]) == []


@pytest.mark.parametrize("line", [
    *(GOOD | slip for slip in (
        {"applies_from": "2020-13-04"}, {"applies_from": "2024-08-04"}, {"points": "0"}, {"points": "twelve"},
        {"points": "-3"}, {"reason": ""}, {"source": "Sky"}, {"source": "http://example.org"}, {"name": ""},
        {"team_id": "Wigan"}, {"league": "4"}, {"reason": "   "}, {"name": " "},
        {"source": "https://example.org/a,b"}, {"source": "https://example.org a"}, {"season": "20144"})),
    IRISH | {"applies_from": "2027-03-10"},
])  # fmt: skip
def test_a_slip_in_a_points_line_is_caught(line):
    assert len(_points_problems([line])) == 1


def _parsed(header: dict[str, str], line: str) -> list[dict[str, str]]:
    """A line of CSV text under a made-up line's columns, read as `rows` reads a list."""
    return list(csv.DictReader([",".join(header), line]))


@pytest.mark.parametrize("line", [
    "40,2019,61,Wigan,12,2020-08-04,broke, rules,https://example.org",  # an unquoted comma
    "40,2019,61,Wigan,12,2020-08-04,https://example.org",  # no reason's column
    "40,2019,61,Wigan",
])  # fmt: skip
def test_a_points_line_with_the_wrong_columns_is_caught(line):
    problems = _points_problems(_parsed(GOOD, line))
    assert len(problems) == 1 and "columns" in problems[0]


@pytest.mark.parametrize("column", list(GOOD))
def test_a_points_list_without_a_column_is_caught(column):
    line = {name: value for name, value in GOOD.items() if name != column}
    assert _points_problems([line, line]) == [f"the list has no column called {column}"]


def test_a_repeated_points_line_is_caught():
    assert len(_points_problems([GOOD, GOOD])) == 1


def test_points_given_back_before_they_were_taken_off_are_caught():
    back = GOOD | {"points": "-12"}
    assert _points_problems([GOOD, back | {"applies_from": "2020-08-05"}]) == []
    assert len(_points_problems([GOOD, back | {"applies_from": "2020-08-03"}])) == 1


def test_the_points_list_is_sound():
    assert _points_problems(rows("points_deductions")) == []


# League, season, club id: the points off at the end, for every finished season in the spec's table.
FINISHED = {
    (39, 2023, 45): 8, (39, 2023, 65): 4, (40, 2011, 1355): 10, (40, 2018, 54): 9, (40, 2019, 61): 12,
    (40, 2020, 74): 6, (40, 2021, 69): 21, (40, 2021, 53): 6, (40, 2022, 53): 6, (40, 2022, 61): 6,
    (40, 2024, 62): 2, (40, 2025, 74): 18, (40, 2025, 46): 6, (40, 2025, 60): 2,
    (135, 2010, 500): 3, (135, 2011, 499): 6, (135, 2012, 1583): 6, (135, 2012, 499): 2, (135, 2012, 498): 1,
    (135, 2012, 503): 1, (135, 2012, 492): 0, (135, 2014, 523): 7, (135, 2018, 491): 3, (135, 2020, 492): 0,
    (135, 2022, 496): 10, (61, 2012, 98): 2, (61, 2016, 112): 0, (61, 2021, 84): 1, (61, 2021, 80): 1,
    (61, 2023, 82): 1, (140, 2014, 723): 3,
}  # fmt: skip


def test_finished_seasons_keep_their_points():
    net = Counter()
    for line in rows("points_deductions"):
        net[int(line["league"]), int(line["season"]), int(line["team_id"])] += int(line["points"])
    changed = {club: net[club] for club, points in FINISHED.items() if net[club] != points}
    assert not changed, f"Finished seasons changed: {changed}. If you meant it, change FINISHED in this file too."


NOTE_COLUMNS = ("league", "season", "kind", "note", "source")
KINDS = ("playoffs", "table", "ties")  # what a note is about; a ties note is about every season


def _note_problems(lines: list[dict[str, str]]) -> list[str]:
    """One message for each fault in the list of notes."""
    return _line_problems(lines, NOTE_COLUMNS, ("league", "season", "kind"), lambda line: {
        "its kind isn't playoffs, table or ties": line["kind"] not in KINDS,
        "a ties note is about every season, so it has none": line["kind"] == "ties" and line["season"] != "",
        "its season isn't a year": line["kind"] != "ties" and _year(line["season"]) is None,
        "it has no note": not line["note"].strip(),
    })  # fmt: skip


NOTE = {"league": "140", "season": "2014", "kind": "table", "note": "A note", "source": "https://example.org"}
TIES = NOTE | {"season": "", "kind": "ties"}


@pytest.mark.parametrize("line", [NOTE, NOTE | {"kind": "playoffs"}, TIES])
def test_a_good_note_passes(line):
    assert _note_problems([line]) == []


@pytest.mark.parametrize("line", [
    *(NOTE | slip for slip in (
        {"league": "4"}, {"kind": "play-offs"}, {"season": ""}, {"season": "2014/15"}, {"note": ""}, {"note": "  "},
        {"source": "Sky"}, {"source": "http://example.org"}, {"source": "https://example.org/a,b"},
        {"season": "14"}, {"season": "20144"})),
    TIES | {"season": "2014"},
])  # fmt: skip
def test_a_slip_in_a_note_is_caught(line):
    assert len(_note_problems([line])) == 1


@pytest.mark.parametrize("line", [
    "140,2014,table,Level, on points,https://example.org",  # an unquoted comma
    "140,2014,A note,https://example.org",  # no kind's column
])  # fmt: skip
def test_a_note_with_the_wrong_columns_is_caught(line):
    problems = _note_problems(_parsed(NOTE, line))
    assert len(problems) == 1 and "columns" in problems[0]


@pytest.mark.parametrize("column", list(NOTE))
def test_a_list_of_notes_without_a_column_is_caught(column):
    line = {name: value for name, value in NOTE.items() if name != column}
    assert _note_problems([line, line]) == [f"the list has no column called {column}"]


@pytest.mark.parametrize("line", [NOTE, TIES])
def test_a_repeated_note_is_caught(line):
    assert len(_note_problems([line, line | {"note": "Another"}])) == 1


def test_the_notes_are_sound():
    assert _note_problems(rows("league_notes")) == []


# Words that the owner agreed. A note is found by its league, season and kind.
AGREED_NOTES = {
    ("40", "2025", "playoffs"): (
        "Southampton won their semi-final but were then expelled, so Middlesbrough played in the final."
    ),
    ("61", "2019", "table"): (
        "The season was stopped in March 2020. France ranked the clubs by points per game, so Strasbourg were 10th "
        "and Angers 11th. The relegation play-off was called off, so Nîmes, in 18th, stayed up."
    ),
}


@pytest.mark.parametrize("which", list(AGREED_NOTES), ids=",".join)
def test_an_agreed_note_keeps_its_words(which):
    notes = [line["note"] for line in rows("league_notes") if (line["league"], line["season"], line["kind"]) == which]
    assert notes == [AGREED_NOTES[which]], (
        f"The agreed note for {','.join(which)} changed. It should say: {AGREED_NOTES[which]} "
        "If you meant it, change AGREED_NOTES in this file too."
    )


NAPOLI = "match-fixing case, points deduction overturned on appeal"


def test_napolis_points_in_2012_say_that_the_deduction_was_overturned():
    reasons = [
        line["reason"]
        for line in rows("points_deductions")
        if (line["league"], line["season"], line["team_id"]) == ("135", "2012", "492")
    ]
    assert reasons == [NAPOLI, NAPOLI], (
        f"The agreed reason on both of Napoli's lines for 135,2012 changed. It should say: {NAPOLI} "
        "If you meant it, change NAPOLI in this file too."
    )


LADDER_COLUMNS = ("league", "league_above", "clubs_up", "rating_gap")


def _ladder_problems(lines: list[dict[str, str]]) -> list[str]:
    """One message for each fault in the list of which league is above which."""
    above = {line.get("league"): line.get("league_above") for line in lines}

    def goes_round(line: dict[str, str]) -> bool:
        league: str | None = line["league"]
        for _ in lines:
            league = above.get(league)
            if league == line["league"]:
                return True
        return False  # it ends, or it leads into a ring of other lines, which get the message

    leagues = _leagues()
    return _line_problems(lines, LADDER_COLUMNS, ("league",), lambda line: {
        "the league above isn't one in table_places": line["league_above"] not in leagues,
        "its clubs going up aren't a whole number above 0": (_number(line["clubs_up"]) or 0) < 1,
        "its rating gap isn't a whole number above 0": (_number(line["rating_gap"]) or 0) < 1,
        "it is above itself, by way of the other lines": goes_round(line),
    })  # fmt: skip


RUNG = {"league": "40", "league_above": "39", "clubs_up": "3", "rating_gap": "225"}


@pytest.mark.parametrize("slip", [
    {"league": "4"}, {"league_above": "3"}, {"clubs_up": ""}, {"rating_gap": ""}, {"rating_gap": "-225"},
    {"rating_gap": "a lot"}, {"league_above": "40"},
])  # fmt: skip
def test_a_slip_in_a_rung_of_the_ladder_is_caught(slip):
    assert len(_ladder_problems([RUNG | slip])) == 1


def test_a_ladder_that_goes_round_is_caught():
    assert _ladder_problems([RUNG, RUNG | {"league": "39", "league_above": "78"}]) == []
    assert len(_ladder_problems([RUNG, RUNG | {"league": "39", "league_above": "40"}])) == 2


def test_a_sound_rung_below_a_ring_is_not_blamed_for_it():
    ring = [RUNG | {"league": "39", "league_above": "78"}, RUNG | {"league": "78", "league_above": "39"}]
    problems = _ladder_problems([RUNG, *ring])
    assert [problem.split(",")[0] for problem in problems] == ["39", "78"]


def test_the_ladder_is_sound():
    assert _ladder_problems(rows("league_ladder")) == []


def test_the_agreed_rung_is_included():
    assert RUNG in rows("league_ladder"), (
        "The line 40,39,3,225 is missing or changed. Put it back. rating_gap is decided in ADR-0029, and "
        "clubs_up counts for every season, so tell Claude rather than change it."
    )


CODE_COLUMNS = ("team_id", "name", "code")


def _code_problems(lines: list[dict[str, str]]) -> list[str]:
    """One message for each fault in the list of clubs' three-letter codes."""
    return _line_problems(lines, CODE_COLUMNS, ("team_id",), lambda line: {
        "its club number isn't a whole number above 0": (_number(line["team_id"]) or 0) < 1,
        "it has no name": not line["name"].strip(),
        "its code isn't three capital letters": not _is_code(line["code"]),
    })  # fmt: skip


def _is_code(text: str) -> bool:
    """Three capital letters. One may have an accent, as in the codes made from names."""
    return len(text) == 3 and text.isalpha() and text.isupper()


CODE = {"team_id": "1356", "name": "Blackpool", "code": "BPL"}


@pytest.mark.parametrize("line", [CODE, CODE | {"name": "1. FC Köln", "code": "KÖL"}])
def test_a_good_code_passes(line):
    assert _code_problems([line]) == []


@pytest.mark.parametrize("slip", [
    {"team_id": "Blackpool"}, {"team_id": ""}, {"team_id": "0"}, {"team_id": "-1356"}, {"name": ""}, {"name": " "},
    {"code": ""}, {"code": "BP"}, {"code": "BPOO"}, {"code": "bpl"}, {"code": "Bpl"}, {"code": "BP1"}, {"code": "BP "},
])  # fmt: skip
def test_a_slip_in_a_code_is_caught(slip):
    assert len(_code_problems([CODE | slip])) == 1


@pytest.mark.parametrize("line", ["1356,Blackpool, the club,BPL", "1356,BPL"])
def test_a_code_with_the_wrong_columns_is_caught(line):
    problems = _code_problems(_parsed(CODE, line))
    assert len(problems) == 1 and "columns" in problems[0]


@pytest.mark.parametrize("column", list(CODE))
def test_a_list_of_codes_without_a_column_is_caught(column):
    line = {name: value for name, value in CODE.items() if name != column}
    assert _code_problems([line, line]) == [f"the list has no column called {column}"]


def test_a_club_with_two_codes_is_caught():
    assert len(_code_problems([CODE, CODE | {"code": "BLP"}])) == 1


def test_the_codes_are_sound():
    assert _code_problems(rows("team_codes")) == []


# The fixtures card's design gave these clubs a code of their own.
DESIGN_CODES = {
    ("1356", "Blackpool"): "BPL", ("3850", "Drogheda United"): "DRO", ("535", "Malaga"): "MGA",
    ("82", "Montpellier"): "MTP", ("102", "Nancy"): "NCY", ("652", "Shamrock Rovers"): "SHA",
    ("3842", "Sligo Rovers"): "SLI", ("720", "Valladolid"): "VLD",
}  # fmt: skip


def test_the_designs_codes_are_included():
    listed = {(line["team_id"], line["name"]): line["code"] for line in rows("team_codes")}
    changed = {club: listed.get(club) for club, code in DESIGN_CODES.items() if listed.get(club) != code}
    assert not changed, f"Agreed codes changed: {changed}. If you meant it, change DESIGN_CODES in this file too."
